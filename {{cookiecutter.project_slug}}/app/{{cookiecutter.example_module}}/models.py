"""Tables and constraints for the {{ cookiecutter.example_module }} domain.

Put invariants that the database can enforce *in* the database. A
`UniqueConstraint` or a `CheckConstraint` holds under concurrency; the same
check written in python does not.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa

{% if cookiecutter.use_auth == 'y' -%}
from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    PrimaryKeyConstraint,
    UniqueConstraint,
)
{%- else -%}
from sqlalchemy import CheckConstraint, Index, PrimaryKeyConstraint, UniqueConstraint
{%- endif %}
from sqlalchemy.orm import Mapped, mapped_column

{% if cookiecutter.use_auth == 'y' -%}
from app.core.database.base import SQLBase, TimestampMixin, UserId, {{ cookiecutter.example_model }}Id
{%- else -%}
from app.core.database.base import SQLBase, TimestampMixin, {{ cookiecutter.example_model }}Id
{%- endif %}

# Named here rather than inline, so the api that translates the violation and
# the table that raises it cannot drift apart.
{%- if cookiecutter.use_auth == 'y' %}
NAME_IS_UNIQUE = "{{ cookiecutter.example_module }}_name_owner_uc"
{%- else %}
NAME_IS_UNIQUE = "{{ cookiecutter.example_module }}_name_uc"
{%- endif %}
QUANTITY_IS_NON_NEGATIVE = "{{ cookiecutter.example_module }}_quantity_non_negative"


class {{ cookiecutter.example_model }}(SQLBase, TimestampMixin):
    __tablename__ = "{{ cookiecutter.example_module }}"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="{{ cookiecutter.example_module }}_pk"),
{%- if cookiecutter.use_auth == 'y' %}
        ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        UniqueConstraint("name", "owner_id", name=NAME_IS_UNIQUE),
{%- else %}
        UniqueConstraint("name", name=NAME_IS_UNIQUE),
{%- endif %}
        CheckConstraint("quantity >= 0", name=QUANTITY_IS_NON_NEGATIVE),
        # Keyset pagination is only cheap when an index is in exactly the order
        # the listing asks for. The columns must match `LISTING_ORDER` in
        # queries.py -- filter columns first, then the sort, then the tiebreak.
        Index(
            "{{ cookiecutter.example_module }}_listing_idx",
{%- if cookiecutter.use_auth == 'y' %}
            "owner_id",
{%- endif %}
            sa.desc("created_at"),
            sa.desc("id"),
        ),
    )

{%- if cookiecutter.use_auth == 'y' %}

    owner_id: Mapped[UserId]
{%- endif %}
    name: Mapped[str]
    description: Mapped[str | None] = mapped_column(default=None)
    quantity: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)
    id: Mapped[{{ cookiecutter.example_model }}Id] = mapped_column(default_factory=uuid.uuid4)
