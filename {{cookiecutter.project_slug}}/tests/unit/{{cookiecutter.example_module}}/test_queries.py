"""Unit tests: no database, no app. Just the statement builders.

These are fast enough to run on every save and they pin down the part that is
easiest to break silently -- a filter that stops being applied.
"""

from __future__ import annotations

{% if cookiecutter.use_auth == 'y' -%}
import uuid

from app.core.database.base import UserId, {{ cookiecutter.example_model }}Id
from app.{{ cookiecutter.example_module }}.queries import (
    get_{{ cookiecutter.example_module }}_by_id_query,
    get_{{ cookiecutter.example_module }}_query,
)

OWNER_ID = UserId(uuid.uuid4())
{%- else -%}
from app.{{ cookiecutter.example_module }}.queries import get_{{ cookiecutter.example_module }}_query
{%- endif %}


def _where(query) -> str:
    """The WHERE clause only.

    Asserting on the whole statement would match the column list too, so a test
    for "this filter is applied" would pass on any query that merely selects
    the column.
    """
    sql = str(query.compile(compile_kwargs={"literal_binds": True}))
    _, _, predicate = sql.partition("WHERE")
    return predicate


def test_list_query_filters_are_optional() -> None:
    where = _where(get_{{ cookiecutter.example_module }}_query({% if cookiecutter.use_auth == 'y' %}owner_id=OWNER_ID{% endif %}))
    assert "is_active" not in where
    assert "like" not in where.lower()


def test_list_query_applies_active_filter() -> None:
    where = _where(
        get_{{ cookiecutter.example_module }}_query(
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=OWNER_ID,
{%- endif %}
            is_active=True,
        )
    )
    assert "is_active IS true" in where


def test_list_query_applies_name_filter() -> None:
    where = _where(
        get_{{ cookiecutter.example_module }}_query(
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=OWNER_ID,
{%- endif %}
            name_contains="abc",
        )
    ).lower()
    assert "like" in where
    assert "%abc%" in where
{%- if cookiecutter.use_auth == 'y' %}


def test_every_read_is_scoped_to_the_owner() -> None:
    """If this ever fails, one user can read another user's rows."""
    list_where = _where(get_{{ cookiecutter.example_module }}_query(owner_id=OWNER_ID))
    single_where = _where(
        get_{{ cookiecutter.example_module }}_by_id_query(
            {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model }}Id(uuid.uuid4()),
            owner_id=OWNER_ID,
        )
    )
    assert "owner_id" in list_where
    assert "owner_id" in single_where
{%- endif %}
