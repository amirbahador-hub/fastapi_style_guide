"""Builders for test data, so the arrange step of a test stays one line."""

from __future__ import annotations

from faker import Faker
from sqlalchemy.ext.asyncio import AsyncSession

{% if cookiecutter.use_auth == 'y' -%}
from app.core.database.base import UserId
from app.security.roles import Role
from app.users.models import User
from app.users.queries import create_user_query
from app.users.utils import hash_password
{% endif -%}
from app.{{ cookiecutter.example_module }}.models import {{ cookiecutter.example_model }}
from app.{{ cookiecutter.example_module }}.queries import create_{{ cookiecutter.example_module }}_query

faker = Faker()
{% if cookiecutter.use_auth == 'y' %}
# Meets the password policy, so tests exercise the happy path unless they mean
# not to. `tests/unit/users/test_passwords.py` covers the policy itself.
VALID_PASSWORD = "Sup3rSecret!pw"


async def create_user(
    session: AsyncSession,
    *,
    email: str | None = None,
    password: str = VALID_PASSWORD,
    role: Role = Role.ADMIN,
) -> User:
    query = create_user_query(
        data=User(
            email=email or faker.unique.email(),
            password=hash_password(password),
            first_name=faker.first_name(),
            last_name=faker.last_name(),
            role=role.value,
        )
    )
    user = await session.scalar(query.returning(User))
    assert user is not None
    return user

{% endif %}
async def create_{{ cookiecutter.example_module }}(
    session: AsyncSession,
    *,
{%- if cookiecutter.use_auth == 'y' %}
    owner_id: UserId,
{%- endif %}
    name: str | None = None,
    quantity: int = 1,
) -> {{ cookiecutter.example_model }}:
    query = create_{{ cookiecutter.example_module }}_query(
        data={{ cookiecutter.example_model }}(
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=owner_id,
{%- endif %}
            name=name or faker.unique.word(),
            quantity=quantity,
        )
    )
    instance = await session.scalar(query.returning({{ cookiecutter.example_model }}))
    assert instance is not None
    return instance
