"""Statement builders. Nothing here touches a session.

Every query that reaches the {{ cookiecutter.example_module }} table is built here, which makes
"where could this row be read without the owner filter?" a question you can
answer by reading one file.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa

{% if cookiecutter.use_auth == 'y' -%}
from app.core.database.base import UserId, column_values, {{ cookiecutter.example_model }}Id
{%- else -%}
from app.core.database.base import column_values, {{ cookiecutter.example_model }}Id
{%- endif %}
from app.core.pagination import Keyset

from .models import {{ cookiecutter.example_model }}

# Newest first, with the primary key breaking ties. Two rows can share a
# `created_at`; without the tiebreak their relative order is undefined and one
# of them can slip across a page boundary and never be returned.
# `{{ cookiecutter.example_module }}_listing_idx` in models.py exists to serve exactly this order.
LISTING_ORDER = Keyset(sort={{ cookiecutter.example_model }}.created_at, tiebreak={{ cookiecutter.example_model }}.id)


def get_{{ cookiecutter.example_module }}_query(
    *,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
    is_active: bool | None = None,
    name_contains: str | None = None,
) -> sa.Select[tuple[{{ cookiecutter.example_model }}]]:
    query = sa.select({{ cookiecutter.example_model }})
{%- if cookiecutter.use_auth == 'y' %}
    query = query.where({{ cookiecutter.example_model }}.owner_id == owner_id)
{%- endif %}

    if is_active is not None:
        query = query.where({{ cookiecutter.example_model }}.is_active.is_(is_active))
    if name_contains:
        query = query.where({{ cookiecutter.example_model }}.name.ilike(f"%{name_contains}%"))

    # No ORDER BY here: the paginator owns ordering, because the sort has to
    # agree with the cursor comparison and with the index.
    return query


def get_{{ cookiecutter.example_module }}_by_id_query(
    *,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
) -> sa.Select[tuple[{{ cookiecutter.example_model }}]]:
    return sa.select({{ cookiecutter.example_model }}).where(
        {{ cookiecutter.example_model }}.id == {{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
        {{ cookiecutter.example_model }}.owner_id == owner_id,
{%- endif %}
    )


def create_{{ cookiecutter.example_module }}_query(*, data: {{ cookiecutter.example_model }}) -> sa.Insert:
    return sa.insert({{ cookiecutter.example_model }}).values(**column_values(data))


def update_{{ cookiecutter.example_module }}_query(
    *,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
    data: dict[str, Any],
) -> sa.Update:
    return (
        sa.update({{ cookiecutter.example_model }})
        .where(
            {{ cookiecutter.example_model }}.id == {{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
            {{ cookiecutter.example_model }}.owner_id == owner_id,
{%- endif %}
        )
        .values(data)
    )


def delete_{{ cookiecutter.example_module }}_query(
    *,
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
) -> sa.Delete:
    return sa.delete({{ cookiecutter.example_model }}).where(
        {{ cookiecutter.example_model }}.id == {{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
        {{ cookiecutter.example_model }}.owner_id == owner_id,
{%- endif %}
    )
