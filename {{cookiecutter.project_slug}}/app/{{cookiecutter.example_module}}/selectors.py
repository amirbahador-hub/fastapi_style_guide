"""Reads for the {{ cookiecutter.example_module }} domain."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

{% if cookiecutter.use_auth == 'y' -%}
from app.core.database.base import UserId, {{ cookiecutter.example_model }}Id
{%- else -%}
from app.core.database.base import {{ cookiecutter.example_model }}Id
{%- endif %}
from app.core.pagination import KeysetPage, KeysetParams, paginate_by_keyset

from .models import {{ cookiecutter.example_model }}
from .queries import (
    LISTING_ORDER,
    get_{{ cookiecutter.example_module }}_by_id_query,
    get_{{ cookiecutter.example_module }}_query,
)
from .schemas import {{ cookiecutter.example_model }}Filters, {{ cookiecutter.example_model }}Response


async def list_{{ cookiecutter.example_module }}(
    *,
    session: AsyncSession,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
    pagination: KeysetParams,
    filters: {{ cookiecutter.example_model }}Filters | None = None,
) -> KeysetPage[{{ cookiecutter.example_model }}Response]:
    """One page of {{ cookiecutter.example_module }}, newest first.

    There is deliberately no "fetch them all" selector next to this one. An
    unbounded read is fine on a table with fifty rows and takes the process down
    on a table with fifty million, and nothing in the signature warns you which
    one you have.
    """
    filters = filters or {{ cookiecutter.example_model }}Filters()
    query = get_{{ cookiecutter.example_module }}_query(
{%- if cookiecutter.use_auth == 'y' %}
        owner_id=owner_id,
{%- endif %}
        is_active=filters.is_active,
        name_contains=filters.name_contains,
    )
    return await paginate_by_keyset(
        session=session,
        query=query,
        keyset=LISTING_ORDER,
        params=pagination,
        serializer={{ cookiecutter.example_model }}Response.from_orm,
    )


async def get_{{ cookiecutter.example_module }}_by_id(
    *,
    session: AsyncSession,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
) -> {{ cookiecutter.example_model }} | None:
    query = get_{{ cookiecutter.example_module }}_by_id_query(
        {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
        owner_id=owner_id,
{%- endif %}
    )
    return await session.scalar(query)
