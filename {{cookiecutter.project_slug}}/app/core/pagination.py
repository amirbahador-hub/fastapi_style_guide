"""Two ways to page, with different costs.

**Keyset (`paginate_by_keyset`)** is the default. It remembers *where the last
page ended* and asks the database for rows after that point, so every page costs
the same no matter how deep it is, and rows cannot be skipped or repeated when
something is inserted between requests. It cannot jump to "page 500".

**Offset (`paginate_by_offset`)** is for the cases that genuinely need page
numbers or a total. It costs more, and the cost grows with the page number:

* `OFFSET 10000` makes postgres produce and throw away 10 000 rows before it
  reaches the ones you want, so page 500 costs 500 times page 1.
* `COUNT(*)` over a filtered set reads the whole set, every request.
* Between two requests an insert shifts every row along, so a row can appear
  on two consecutive pages, or never appear at all.

Reach for offset when the set is small and bounded (an admin table) and the
user genuinely wants a count. Reach for keyset for anything that grows.

Keyset only pays off with an index in the same order as the sort. See
`{{ cookiecutter.example_module }}/models.py` for the matching `Index(...)`.
"""

from __future__ import annotations

import base64
import binascii
import datetime
import json
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import sqlalchemy as sa
from fastapi import Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.schema import BaseSchema

T = TypeVar("T")

DEFAULT_LIMIT = 25
MAX_LIMIT = 200


class InvalidCursor(ValueError):
    """The cursor was not produced by this api, or was edited in transit."""


class KeysetParams(BaseModel):
    limit: int = DEFAULT_LIMIT
    cursor: str | None = None


def get_keyset_params(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    cursor: str | None = Query(None, description="`next_cursor` from the previous page."),
) -> KeysetParams:
    return KeysetParams(limit=limit, cursor=cursor)


# --------------------------------------------------------------------------
# keyset
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Keyset:
    """The columns that give rows a stable total order.

    `sort` is what the user cares about (usually a timestamp). `tiebreak` makes
    the order *total*: two rows can share a timestamp, and if the order between
    them is not pinned down, a row can slip across a page boundary and never be
    returned. Use the primary key.
    """

    sort: InstrumentedAttribute
    tiebreak: InstrumentedAttribute
    descending: bool = True


class KeysetPage(BaseSchema, Generic[T]):
    """A page, and where to resume.

    Deliberately no total: producing one would reintroduce the full scan that
    keyset pagination exists to avoid.
    """

    items: list[T]
    next_cursor: str | None
    has_more: bool


def _encode_cursor(row: Any, keyset: Keyset) -> str:
    payload = {
        "s": _to_json(getattr(row, keyset.sort.key)),
        "t": _to_json(getattr(row, keyset.tiebreak.key)),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(cursor: str, keyset: Keyset) -> tuple[Any, Any]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded))
        return (
            _from_json(payload["s"], keyset.sort),
            _from_json(payload["t"], keyset.tiebreak),
        )
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise InvalidCursor(str(exc)) from exc


def _to_json(value: Any) -> Any:
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def _from_json(value: Any, column: InstrumentedAttribute) -> Any:
    """Rebuild the python value so the driver binds it with the right type."""
    try:
        python_type = column.type.python_type
    except NotImplementedError:  # a custom type that does not declare one
        return value

    try:
        if python_type is uuid.UUID:
            return uuid.UUID(value)
        if python_type is datetime.datetime:
            return datetime.datetime.fromisoformat(value)
        if python_type is datetime.date:
            return datetime.date.fromisoformat(value)
        if python_type in (int, float, str, bool):
            return python_type(value)
    except (ValueError, AttributeError, TypeError) as exc:
        raise InvalidCursor(f"cursor value {value!r} is not a valid {python_type}") from exc

    return value


async def paginate_by_keyset(
    *,
    session: AsyncSession,
    query: sa.Select,
    keyset: Keyset,
    serializer: Callable[[Any], T],
    params: KeysetParams,
) -> KeysetPage[T]:
    """One page, plus the cursor that resumes after it.

    Fetches `limit + 1` rows: the extra one is never returned, it only answers
    "is there more?" without a second query.
    """
    sort, tiebreak = keyset.sort, keyset.tiebreak

    # The paginator owns the ordering: it has to match the comparison below, and
    # any ordering the caller's query already had would silently break that.
    query = query.order_by(None)
    query = query.order_by(*(c.desc() if keyset.descending else c.asc() for c in (sort, tiebreak)))

    if params.cursor:
        last_sort, last_tiebreak = _decode_cursor(params.cursor, keyset)
        # A row-value comparison, not `sort < x OR (sort = x AND tiebreak < y)`.
        # Postgres can drive a composite index straight from this form.
        position = sa.tuple_(sort, tiebreak)
        marker = sa.tuple_(sa.literal(last_sort, sort.type), sa.literal(last_tiebreak, tiebreak.type))
        query = query.where(position < marker if keyset.descending else position > marker)

    rows: Sequence[Any] = (await session.scalars(query.limit(params.limit + 1))).all()

    has_more = len(rows) > params.limit
    page = list(rows[: params.limit])

    return KeysetPage[T](
        items=[serializer(row) for row in page],
        next_cursor=_encode_cursor(page[-1], keyset) if page and has_more else None,
        has_more=has_more,
    )


# --------------------------------------------------------------------------
# offset
# --------------------------------------------------------------------------


class OffsetParams(BaseModel):
    limit: int = DEFAULT_LIMIT
    offset: int = 0


def get_offset_params(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
) -> OffsetParams:
    return OffsetParams(limit=limit, offset=offset)


class OffsetPage(BaseSchema, Generic[T]):
    limit: int
    offset: int
    total: int
    items: list[T]


async def paginate_by_offset(
    *,
    session: AsyncSession,
    query: sa.Select,
    params: OffsetParams,
    serializer: Callable[[Any], T],
) -> OffsetPage[T]:
    """One page plus a total, at the cost of two scans. See the module docstring."""
    total_query = sa.select(sa.func.count()).select_from(query.order_by(None).subquery())
    total = (await session.scalar(total_query)) or 0

    rows: Sequence[Any] = (
        await session.scalars(query.limit(params.limit).offset(params.offset))
    ).all()

    return OffsetPage[T](
        limit=params.limit,
        offset=params.offset,
        total=total,
        items=[serializer(row) for row in rows],
    )



