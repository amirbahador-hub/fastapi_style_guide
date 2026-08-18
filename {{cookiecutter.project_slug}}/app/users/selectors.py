"""Reads. A selector fetches and returns; it never writes and never decides.

Selectors take a session so the caller controls the transaction.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.base import UserId
from app.core.pagination import OffsetPage, OffsetParams, paginate_by_offset

from .models import User
from .schemas import UserResponse
from .queries import get_user_by_email_query, get_user_by_id_query, get_users_query


async def list_users(*, session: AsyncSession, params: OffsetParams) -> OffsetPage[UserResponse]:
    """One page of users, with a total.

    Offset paging on purpose: the user table is small and bounded, and an admin
    screen genuinely wants "page 3 of 12". The scaling argument against offset
    (see `core/pagination.py`) does not bite at this size -- and if it ever
    does, that is the signal to switch this one endpoint to keyset.
    """
    return await paginate_by_offset(
        session=session,
        query=get_users_query(),
        params=params,
        serializer=UserResponse.from_orm,
    )


async def get_user_by_id(*, session: AsyncSession, user_id: UserId) -> User | None:
    return await session.scalar(get_user_by_id_query(user_id=user_id))


async def get_user_by_email(*, session: AsyncSession, email: str) -> User | None:
    return await session.scalar(get_user_by_email_query(email=email))
