"""The cache, behind one interface.

Nothing in the app talks to a cache client directly: everything depends on the
`CacheBackend` protocol and gets an implementation through `get_cache()`. That
is what lets the backend be a configuration choice, and what lets the test suite
swap in an in-process fake through `dependency_overrides`.
{%- if cookiecutter.cache_backend == 'postgres-unlogged' %}

This project caches in postgres, in an UNLOGGED table. An unlogged table skips
the write-ahead log: writes are markedly cheaper, nothing is replicated to a
standby, and the table is truncated if the server crashes. For a cache that
trade is exactly right -- losing the contents costs a few slow requests, and it
means one less service to run, monitor and secure.

    https://www.postgresql.org/docs/current/sql-createtable.html

The table is created by `initialize_cache()` at startup rather than by a
migration. It holds no domain data and its lifetime is tied to the choice of
backend, so keeping it out of the migration history means switching backends
does not churn migrations.
{%- endif %}
"""

from __future__ import annotations

{%- if cookiecutter.cache_backend == 'postgres-unlogged' %}
import datetime
{%- endif %}
{% if cookiecutter.cache_backend == 'redis' -%}
from typing import Protocol, cast, runtime_checkable
{%- else -%}
from typing import Protocol, runtime_checkable
{%- endif %}

{% if cookiecutter.cache_backend == 'redis' -%}
from redis.asyncio.client import Redis

from app.core.config import settings
from app.core.utils import async_lru_cache
{%- elif cookiecutter.cache_backend == 'postgres-unlogged' -%}
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import settings
from app.core.database.session import Database, get_db
from app.core.utils import async_lru_cache
{%- endif %}


@runtime_checkable
class CacheBackend(Protocol):
    """What the rest of the app is allowed to assume about the cache."""

    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, expire: int | None = None) -> bool: ...

    async def delete(self, key: str) -> bool: ...

    async def clear(self, namespace: str | None = None, key: str | None = None) -> int: ...

    async def close(self) -> None: ...
{%- if cookiecutter.cache_backend == 'redis' %}


class RedisBackend:
    """The client is created with `decode_responses=True`, so every value that
    comes back is `str`. redis-py's annotations still say `str | bytes`, hence
    the casts -- they are documenting a guarantee, not papering over one."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def get(self, key: str) -> str | None:
        return cast("str | None", await self.redis.get(key))

    async def get_with_ttl(self, key: str) -> tuple[int, str | None]:
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.ttl(key)
            pipe.get(key)
            ttl, value = await pipe.execute()
        return int(ttl), cast("str | None", value)

    async def set(self, key: str, value: str, expire: int | None = None) -> bool:
        return bool(await self.redis.set(key, value, ex=expire))

    async def delete(self, key: str) -> bool:
        return bool(await self.redis.delete(key) == 1)

    async def clear(self, namespace: str | None = None, key: str | None = None) -> int:
        if namespace:
            lua = (
                f"for i, name in ipairs(redis.call('KEYS', '{namespace}:*')) "
                "do redis.call('DEL', name); end"
            )
            return await self.redis.eval(lua, 0)
        if key:
            return await self.redis.delete(key)
        return 0

    async def close(self) -> None:
        await self.redis.aclose()


@async_lru_cache
async def get_cache() -> CacheBackend:
    """FastAPI dependency. Cached, so the process shares one connection pool."""
    client = Redis(
        host=settings.CACHE_HOST,
        port=settings.CACHE_PORT,
        password=settings.CACHE_PASSWORD,
        db=settings.CACHE_NAME,
        socket_timeout=settings.CACHE_TIMEOUT,
        decode_responses=True,
    )
    await client.ping()
    return RedisBackend(client)


async def initialize_cache() -> None:
    """Called from the lifespan. Fails fast if redis is unreachable."""
    await get_cache()
{%- elif cookiecutter.cache_backend == 'postgres-unlogged' %}


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


CACHE_TABLE = sa.table(
    settings.CACHE_TABLE_NAME,
    sa.column("key", sa.Text),
    sa.column("value", sa.Text),
    sa.column("expires_at", sa.DateTime(timezone=True)),
)

# Advisory lock id, so two replicas starting at once do not race on the DDL.
# Any constant works; it only has to be unique within this database.
_INIT_LOCK_ID = 8_413_207_744_001


class PostgresCacheBackend:
    """A cache in an UNLOGGED postgres table.

    Expiry is enforced on read (`expires_at > now()`), not by a background
    sweeper, so a stale row is never served even if nothing has purged it yet.
    Call `purge_expired()` periodically to reclaim the space.

    Each method opens its own transaction, which is the one deliberate exception
    to "transactions belong to the api". A cache write must not be rolled back
    because the request that happened to trigger it failed, and a cache read
    must not hold the request's transaction open.
    """

    def __init__(self, database: Database) -> None:
        self.database = database

    async def get(self, key: str) -> str | None:
        query = sa.select(CACHE_TABLE.c.value).where(
            CACHE_TABLE.c.key == key,
            sa.or_(CACHE_TABLE.c.expires_at.is_(None), CACHE_TABLE.c.expires_at > _utcnow()),
        )
        async with self.database.begin() as session:
            return await session.scalar(query)

    async def get_with_ttl(self, key: str) -> tuple[int, str | None]:
        query = sa.select(CACHE_TABLE.c.value, CACHE_TABLE.c.expires_at).where(
            CACHE_TABLE.c.key == key,
            sa.or_(CACHE_TABLE.c.expires_at.is_(None), CACHE_TABLE.c.expires_at > _utcnow()),
        )
        async with self.database.begin() as session:
            row = (await session.execute(query)).first()

        if row is None:
            return -2, None  # same convention as redis: -2 means "no such key"
        if row.expires_at is None:
            return -1, row.value  # -1 means "no expiry"
        return int((row.expires_at - _utcnow()).total_seconds()), row.value

    async def set(self, key: str, value: str, expire: int | None = None) -> bool:
        expires_at = (
            _utcnow() + datetime.timedelta(seconds=expire) if expire is not None else None
        )
        # UPSERT: a cache write is "make this the value", never "fail, it exists".
        query = (
            pg_insert(CACHE_TABLE)
            .values(key=key, value=value, expires_at=expires_at)
            .on_conflict_do_update(
                index_elements=[CACHE_TABLE.c.key],
                set_={"value": value, "expires_at": expires_at},
            )
        )
        async with self.database.begin() as session:
            await session.execute(query)
        return True

    async def delete(self, key: str) -> bool:
        query = sa.delete(CACHE_TABLE).where(CACHE_TABLE.c.key == key)
        async with self.database.begin() as session:
            result = await session.execute(query)
        return result.rowcount == 1

    async def clear(self, namespace: str | None = None, key: str | None = None) -> int:
        query = sa.delete(CACHE_TABLE)
        if namespace:
            query = query.where(CACHE_TABLE.c.key.like(f"{namespace}:%"))
        elif key:
            query = query.where(CACHE_TABLE.c.key == key)

        async with self.database.begin() as session:
            result = await session.execute(query)
        return result.rowcount

    async def purge_expired(self) -> int:
        """Reclaim rows that are past their expiry. Safe to run at any time."""
        query = sa.delete(CACHE_TABLE).where(
            CACHE_TABLE.c.expires_at.is_not(None), CACHE_TABLE.c.expires_at <= _utcnow()
        )
        async with self.database.begin() as session:
            result = await session.execute(query)
        return result.rowcount

    async def close(self) -> None:
        # The engine belongs to the Database, which the app shuts down itself.
        return None


async def create_cache_table(database: Database) -> None:
    """Create the UNLOGGED cache table if it is not there yet.

    `ALTER TABLE ... SET UNLOGGED` at the end is not redundant: it makes the
    table unlogged even if an earlier version of this project, or a restore from
    a dump, created it as a normal logged table. Postgres skips the rewrite when
    it already is unlogged, so this is cheap on every start but the first.
    """
    table = settings.CACHE_TABLE_NAME
    async with database.engine.begin() as conn:
        await conn.execute(sa.text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": _INIT_LOCK_ID})
        await conn.execute(
            sa.text(
                f'CREATE UNLOGGED TABLE IF NOT EXISTS "{table}" ('
                "  key text PRIMARY KEY,"
                "  value text NOT NULL,"
                "  expires_at timestamptz"
                ")"
            )
        )
        await conn.execute(
            sa.text(
                f'CREATE INDEX IF NOT EXISTS "{table}_expires_at_idx" '
                f'ON "{table}" (expires_at) WHERE expires_at IS NOT NULL'
            )
        )
        await conn.execute(sa.text(f'ALTER TABLE "{table}" SET UNLOGGED'))


@async_lru_cache
async def get_cache() -> CacheBackend:
    """FastAPI dependency. Shares the application's connection pool."""
    return PostgresCacheBackend(get_db())


async def initialize_cache() -> None:
    """Called from the lifespan, after the database connection is up."""
    await create_cache_table(get_db())
    await get_cache()
{%- endif %}
