"""Query builders. Each returns a SQLAlchemy statement and executes nothing.

Keeping construction separate from execution means a selector can add
`.limit()`, a service can add `.returning()`, and a test can assert on the
compiled SQL, all against the same builder.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa

from app.core.database.base import UserId, column_values

from .models import User


def get_users_query() -> sa.Select[tuple[User]]:
    # The id tiebreak is not decoration: offset paging over a non-total order
    # lets the database return equal-timestamp rows in a different sequence
    # between two requests, which drops rows from one page and repeats them on
    # the next.
    return sa.select(User).order_by(User.created_at.desc(), User.id.desc())


def get_user_by_id_query(*, user_id: UserId) -> sa.Select[tuple[User]]:
    return sa.select(User).where(User.id == user_id)


def get_user_by_email_query(*, email: str) -> sa.Select[tuple[User]]:
    return sa.select(User).where(User.email == email)


def create_user_query(*, data: User) -> sa.Insert:
    return sa.insert(User).values(**column_values(data))


def update_user_query(*, user_id: UserId, data: dict[str, Any]) -> sa.Update:
    return sa.update(User).where(User.id == user_id).values(data)


def delete_user_query(*, user_id: UserId) -> sa.Delete:
    return sa.delete(User).where(User.id == user_id)
