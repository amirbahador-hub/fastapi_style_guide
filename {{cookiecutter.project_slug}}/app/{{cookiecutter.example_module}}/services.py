"""Writes and business rules for the {{ cookiecutter.example_module }} domain.

Note the shape every write follows: build a query, execute it with
`.returning(Model)`, and treat "no row came back" as the not-found case. That
turns the read-then-write race into a single statement.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

{% if cookiecutter.use_auth == 'y' -%}
from app.core.database.base import UserId, {{ cookiecutter.example_model }}Id
{%- else -%}
from app.core.database.base import {{ cookiecutter.example_model }}Id
{%- endif %}

from .exceptions import {{ cookiecutter.example_model }}NotFoundError
from .models import {{ cookiecutter.example_model }}
from .queries import (
    create_{{ cookiecutter.example_module }}_query,
    delete_{{ cookiecutter.example_module }}_query,
    update_{{ cookiecutter.example_module }}_query,
)
from .schemas import Create{{ cookiecutter.example_model }}Request, Update{{ cookiecutter.example_model }}Request
from .selectors import get_{{ cookiecutter.example_module }}_by_id


async def create_{{ cookiecutter.example_module }}(
    *,
    session: AsyncSession,
    request: Create{{ cookiecutter.example_model }}Request,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
) -> {{ cookiecutter.example_model }}:
    query = create_{{ cookiecutter.example_module }}_query(
        data={{ cookiecutter.example_model }}(
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=owner_id,
{%- endif %}
            **request.model_dump(),
        )
    )
    instance = await session.scalar(query.returning({{ cookiecutter.example_model }}))
    assert instance is not None  # an INSERT ... RETURNING either returns a row or raises
    return instance


async def update_{{ cookiecutter.example_module }}(
    *,
    session: AsyncSession,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
    request: Update{{ cookiecutter.example_model }}Request,
) -> {{ cookiecutter.example_model }}:
    changes = request.changes()
    if not changes:
        # An empty PATCH is a no-op, not an error, but `UPDATE ... SET` with no
        # columns is invalid SQL. Read the row back instead.
        instance = await get_{{ cookiecutter.example_module }}_by_id(
            session=session,
            {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=owner_id,
{%- endif %}
        )
        if instance is None:
            raise {{ cookiecutter.example_model }}NotFoundError()
        return instance

    query = update_{{ cookiecutter.example_module }}_query(
        {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
        owner_id=owner_id,
{%- endif %}
        data=changes,
    )
    instance = await session.scalar(query.returning({{ cookiecutter.example_model }}))
    if instance is None:
        raise {{ cookiecutter.example_model }}NotFoundError()
    return instance


async def delete_{{ cookiecutter.example_module }}(
    *,
    session: AsyncSession,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
) -> None:
    query = delete_{{ cookiecutter.example_module }}_query(
        {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
        owner_id=owner_id,
{%- endif %}
    )
    instance = await session.scalar(query.returning({{ cookiecutter.example_model }}))
    if instance is None:
        raise {{ cookiecutter.example_model }}NotFoundError()
