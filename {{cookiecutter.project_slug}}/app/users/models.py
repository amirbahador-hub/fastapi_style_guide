"""SQLAlchemy models. Tables and constraints only.

No queries here, no business rules. A model knows its columns and its
constraints; everything else lives in `queries.py`, `selectors.py` and
`services.py`.
"""

from __future__ import annotations

import uuid

from sqlalchemy import PrimaryKeyConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database.base import SQLBase, TimestampMixin, UserId
from app.security.roles import Role

EMAIL_IS_UNIQUE = "users_email_uc"


class User(SQLBase, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="users_pk"),
        UniqueConstraint("email", name=EMAIL_IS_UNIQUE),
    )

    email: Mapped[str]
    password: Mapped[str]
    first_name: Mapped[str]
    last_name: Mapped[str]
    role: Mapped[str] = mapped_column(default=Role.VIEWER.value)
    is_active: Mapped[bool] = mapped_column(default=True)
    id: Mapped[UserId] = mapped_column(default_factory=uuid.uuid4)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()
