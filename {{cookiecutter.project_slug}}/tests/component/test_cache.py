"""The postgres-backed cache, against a real postgres.

The point of these tests is the two things that are easy to get wrong in a
table-backed cache: writing the same key twice must overwrite rather than fail,
and an expired row must never be served even though it is still on disk.
"""

from __future__ import annotations

import datetime

import pytest
import sqlalchemy as sa

from app.core.config import settings
from app.core.cache import PostgresCacheBackend, create_cache_table

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def cache(mock_db) -> PostgresCacheBackend:
    await create_cache_table(mock_db)
    return PostgresCacheBackend(mock_db)


async def test_set_and_get(cache: PostgresCacheBackend) -> None:
    assert await cache.get("missing") is None

    await cache.set("k", "v")
    assert await cache.get("k") == "v"


async def test_set_overwrites(cache: PostgresCacheBackend) -> None:
    await cache.set("k", "first")
    await cache.set("k", "second")
    assert await cache.get("k") == "second"


async def test_expired_entry_is_not_served(cache: PostgresCacheBackend, mock_db) -> None:
    await cache.set("k", "v", expire=60)
    assert await cache.get("k") == "v"

    # Move the expiry into the past rather than sleeping.
    async with mock_db.begin() as session:
        await session.execute(
            sa.text(
                f'UPDATE "{settings.CACHE_TABLE_NAME}" SET expires_at = :past WHERE key = :key'
            ),
            {"past": datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=1), "key": "k"},
        )

    assert await cache.get("k") is None

    # ... and it is still on disk until something purges it.
    assert await cache.purge_expired() == 1
    assert await cache.purge_expired() == 0


async def test_delete_and_clear_namespace(cache: PostgresCacheBackend) -> None:
    await cache.set("a:1", "x")
    await cache.set("a:2", "y")
    await cache.set("b:1", "z")

    assert await cache.delete("a:1") is True
    assert await cache.delete("a:1") is False

    assert await cache.clear(namespace="a") == 1
    assert await cache.get("b:1") == "z"


async def test_table_is_unlogged(cache: PostgresCacheBackend, mock_db) -> None:
    """The whole reason this backend is viable: no WAL traffic for cache writes."""
    async with mock_db.begin() as session:
        persistence = await session.scalar(
            # ::text because relpersistence is a `"char"`, which asyncpg hands back as bytes
            sa.text("SELECT relpersistence::text FROM pg_class WHERE relname = :name"),
            {"name": settings.CACHE_TABLE_NAME},
        )
    assert persistence == "u"  # 'u' = unlogged, 'p' = permanent
