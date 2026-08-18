"""The declarative base, the shared mixins, and the project's id types.

Ids are `NewType`s over `uuid.UUID`, not bare `UUID`. That way a
`{{ cookiecutter.example_model }}Id` cannot be passed where a `UserId` is expected, and the type
checker catches the mix-up that a database foreign key would only catch at
runtime. Register each new id type in `SQLBase.type_annotation_map`.
"""

from __future__ import annotations

import dataclasses
import datetime
import uuid
from typing import Any, ClassVar, NewType

import sqlalchemy as sa
from sqlalchemy import DateTime
from sqlalchemy import types as t
from sqlalchemy.orm import DeclarativeBase, Mapped, MappedAsDataclass, mapped_column

{% if cookiecutter.use_auth == 'y' -%}
UserId = NewType("UserId", uuid.UUID)
{% endif -%}
{{ cookiecutter.example_model }}Id = NewType("{{ cookiecutter.example_model }}Id", uuid.UUID)


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


class TimestampMixin(MappedAsDataclass, kw_only=True):
    """Mixins that carry mapped attributes must be `MappedAsDataclass` too,
    otherwise SQLAlchemy cannot fold their columns into the dataclass.

    `kw_only=True` matters: these columns have defaults, and without it every
    column on a model using this mixin would have to have a default as well.
    """

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        default_factory=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        onupdate=utcnow,
    )


def column_values(instance: Any) -> dict[str, Any]:
    """The instance's own column values, for `insert().values(**...)`.

    Not `dataclasses.asdict`: that deep-copies and recurses into nested
    dataclasses, so the moment a model grows a relationship it either explodes
    or silently drags a whole object graph into the INSERT.
    """
    return {field.name: getattr(instance, field.name) for field in dataclasses.fields(instance)}


class SQLBase(DeclarativeBase, MappedAsDataclass, kw_only=True):
    """Models are dataclasses: `{{ cookiecutter.example_model }}(name="x")` is checked at type-check time."""

    type_annotation_map: ClassVar[dict] = {
{%- if cookiecutter.use_auth == 'y' %}
        UserId: t.UUID,
{%- endif %}
        {{ cookiecutter.example_model }}Id: t.UUID,
    }
