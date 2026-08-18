"""`Database` owns the engine and the session factory.

Apis reach it with `Depends(get_db)` and open a transaction explicitly:

    async with database.begin() as session:
        ...

Nothing below the api layer opens its own transaction, so one request is one
transaction and any two services compose into a single atomic operation.
"""

from __future__ import annotations

import datetime
import json
import uuid
from decimal import Decimal
from enum import Enum
from functools import lru_cache
from typing import Any

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

def json_default(value: Any) -> Any:
    """Serialise the python types a JSONB column cannot take verbatim.

    Raising on anything unrecognised is the point: silently stringifying an
    unexpected object is how a column ends up holding `<object at 0x7f...>`.
    """
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, datetime.timedelta):
        return value.total_seconds()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=str)
    raise TypeError(f"cannot serialise {type(value).__name__} into a JSON column")


def dumps(value: Any) -> str:
    return json.dumps(value, default=json_default)


class Database:
    def __init__(self, url: str | URL, **engine_options: Any) -> None:
        self.url = url
        self.engine: AsyncEngine = create_async_engine(url, **engine_options)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    def begin(self) -> Any:
        """A session inside a transaction: commits on exit, rolls back on error."""
        return self.session_factory.begin()

    async def ping(self) -> None:
        """Round-trip a trivial query on a pooled connection.

        Deliberately does not dispose the engine: this runs on every readiness
        probe, and tearing the pool down every few seconds is not a health check.
        """
        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def dispose(self) -> None:
        """Close every pooled connection. Only at shutdown."""
        await self.engine.dispose()

    async def create_all(self, metadata: Any) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(metadata.create_all)

    async def drop_all(self, metadata: Any) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(metadata.drop_all)


@lru_cache
def get_db() -> Database:
    """FastAPI dependency. Cached, so the whole process shares one pool."""
    return Database(
        settings.DATABASE_URL,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=True,  # notices a connection the server already dropped
        json_serializer=dumps,
        json_deserializer=json.loads,
        echo=settings.DB_ECHO,
    )


__all__ = ["AsyncSession", "Database", "dumps", "get_db", "json_default"]
