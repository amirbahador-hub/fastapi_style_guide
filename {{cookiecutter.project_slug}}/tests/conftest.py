"""Shared fixtures.

The important one is `mock_db`. Tests run under `pytest-xdist`, and each worker
gets its own postgres *schema* rather than its own database: creating a schema
is cheap, dropping it is one statement, and the workers cannot see each other's
rows. `api.dependency_overrides[get_db]` then points the app at that schema for
the duration of the test.
"""

from __future__ import annotations

import json
import os
{%- if cookiecutter.use_auth == 'y' %}
import uuid
{%- endif %}
from collections.abc import AsyncIterator
{%- if cookiecutter.use_auth == 'y' %}
from datetime import UTC, datetime, timedelta
{%- endif %}
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

# Point the settings at the test env file *before* anything imports the app,
# which is when settings are read. Real environment variables still take
# precedence, so CI can override any of it.
os.environ.setdefault("ENV_FILE", str(Path(__file__).parent / ".test.env"))

# Everything below is imported after ENV_FILE is set, on purpose.
{%- if cookiecutter.use_auth == 'y' %}
import jwt
{%- endif %}

from app.api import api
from app.core.config import settings
from app.core.database import Database, SQLBase, get_db
{%- if cookiecutter.use_auth == 'y' %}
from app.core.database.base import UserId
{%- endif %}
from app.core.database.session import dumps
{%- if cookiecutter.cache_backend != 'none' %}
from app.core.cache import get_cache
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}
from app.security.caller import JwtPayload
from app.security.roles import Role
{%- endif %}
{%- if cookiecutter.cache_backend != 'none' %}
from tests.mocks import MockCacheBackend
{%- endif %}


@pytest.fixture(scope="session")
def worker_schema(worker_id: str) -> str:
    """An isolated postgres schema per xdist worker (`gw0`, `gw1`, ... / `master`)."""
    return f"pytest_{worker_id}"


@pytest_asyncio.fixture
async def mock_db(worker_schema: str) -> AsyncIterator[Database]:
    db = Database(
        settings.TEST_DATABASE_URL,
        # Every connection this engine hands out resolves unqualified table
        # names inside the worker's own schema, so the app under test needs to
        # know nothing about the isolation.
        connect_args={"server_settings": {"search_path": worker_schema}},
        json_serializer=dumps,
        json_deserializer=json.loads,
    )

    try:
        async with db.engine.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA IF EXISTS "{worker_schema}" CASCADE'))
            await conn.execute(text(f'CREATE SCHEMA "{worker_schema}"'))
            await conn.run_sync(SQLBase.metadata.create_all)

        api.dependency_overrides[get_db] = lambda: db
        yield db
    finally:
        api.dependency_overrides.pop(get_db, None)
        await db.dispose()


@pytest_asyncio.fixture
async def client(mock_db: Database) -> AsyncIterator[AsyncClient]:
    """An httpx client wired straight to the ASGI app, no socket involved.

    `mock_db` is requested first on purpose: the override has to be installed
    before the app handles a request.
    """
    transport = ASGITransport(app=api)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest.fixture(scope="session")
def root_dir() -> Path:
    return Path(__file__).parent.parent
{%- if cookiecutter.cache_backend != 'none' %}


@pytest_asyncio.fixture
async def mock_cache() -> AsyncIterator[MockCacheBackend]:
    backend = MockCacheBackend()
    api.dependency_overrides[get_cache] = lambda: backend
    yield backend
    api.dependency_overrides.pop(get_cache, None)
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}


def create_test_token(
    *,
    user_id: UserId | None = None,
    email: str = "admin@example.com",
    role: str = Role.ADMIN.value,
    token_type: str = "access",
    expires_in: timedelta = timedelta(minutes=30),
) -> str:
    """A signed token, without going through the login endpoint.

    Most tests are about a domain endpoint, not about logging in; minting the
    token directly keeps the failure of one from looking like the failure of the
    other. `tests/component/users` covers the real login flow.
    """
    payload = JwtPayload(
        user_id=user_id or UserId(uuid.uuid4()),
        email=email,
        role=role,
    ).to_dict()

    return jwt.encode(
        {**payload, "token_type": token_type, "exp": datetime.now(tz=UTC) + expires_in},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


@pytest.fixture
def admin_token() -> str:
    return create_test_token(role=Role.ADMIN.value)


@pytest.fixture
def editor_token() -> str:
    return create_test_token(role=Role.EDITOR.value, email="editor@example.com")


@pytest.fixture
def viewer_token() -> str:
    return create_test_token(role=Role.VIEWER.value, email="viewer@example.com")


@pytest.fixture
def auth_headers(admin_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}
{%- endif %}
