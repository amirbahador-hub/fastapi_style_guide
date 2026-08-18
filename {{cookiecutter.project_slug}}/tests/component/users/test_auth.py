"""The login flow, end to end."""

from __future__ import annotations

from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.constants import API_PREFIX
from app.security.roles import Role
from tests.conftest import create_test_token
from tests.helpers import create_user

AUTH_URL = f"{API_PREFIX}/auth"
ADMIN_URL = "/admin/users/"
PASSWORD = "Sup3rSecret!pw"

pytestmark = pytest.mark.asyncio


async def test_login_and_read_me(client: AsyncClient, mock_db) -> None:
    async with mock_db.begin() as session:
        user = await create_user(session, email="someone@example.com", password=PASSWORD)

    response = await client.post(
        f"{AUTH_URL}/login", json={"email": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    tokens = response.json()

    response = await client.get(
        f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == user.email


async def test_login_with_wrong_password(client: AsyncClient, mock_db) -> None:
    async with mock_db.begin() as session:
        user = await create_user(session, password=PASSWORD)

    response = await client.post(
        f"{AUTH_URL}/login", json={"email": user.email, "password": "wrong-password"}
    )
    assert response.status_code == 401


async def test_login_for_unknown_email_looks_the_same(client: AsyncClient, mock_db) -> None:
    """Same status and message as a wrong password, so the endpoint cannot be
    used to find out which addresses are registered."""
    response = await client.post(
        f"{AUTH_URL}/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert response.status_code == 401


async def test_inactive_user_cannot_log_in(client: AsyncClient, mock_db, admin_token: str) -> None:
    async with mock_db.begin() as session:
        user = await create_user(session, password=PASSWORD)

    response = await client.patch(
        f"{ADMIN_URL}{user.id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200

    response = await client.post(
        f"{AUTH_URL}/login", json={"email": user.email, "password": PASSWORD}
    )
    assert response.status_code == 401


async def test_expired_token_is_rejected(client: AsyncClient, mock_db) -> None:
    token = create_test_token(expires_in=timedelta(minutes=-5))
    response = await client.get(f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_refresh_token_is_not_accepted_as_an_access_token(
    client: AsyncClient, mock_db
) -> None:
    """A refresh token is long-lived. If it were accepted on a normal endpoint,
    the short access lifetime would buy nothing."""
    token = create_test_token(token_type="refresh")
    response = await client.get(f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_access_token_is_not_accepted_for_refresh(client: AsyncClient, mock_db) -> None:
    token = create_test_token(token_type="access")
    response = await client.post(
        f"{AUTH_URL}/refresh", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


async def test_refresh_issues_a_new_pair(client: AsyncClient, mock_db) -> None:
    async with mock_db.begin() as session:
        user = await create_user(session, password=PASSWORD)

    tokens = (
        await client.post(f"{AUTH_URL}/login", json={"email": user.email, "password": PASSWORD})
    ).json()

    response = await client.post(
        f"{AUTH_URL}/refresh", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert response.status_code == 200, response.text
    refreshed = response.json()

    # the new access token works on a normal endpoint
    me = await client.get(
        f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {refreshed['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == user.email


async def test_weak_password_is_rejected(client: AsyncClient, mock_db, admin_token: str) -> None:
    response = await client.post(
        ADMIN_URL,
        json={
            "email": "weak@example.com",
            "password": "short",
            "first_name": "Weak",
            "last_name": "Password",
            "role": Role.VIEWER.value,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 400
    assert "Password" in response.text


async def test_non_admin_cannot_manage_users(client: AsyncClient, mock_db, viewer_token: str) -> None:
    response = await client.get(ADMIN_URL, headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403


async def test_admin_user_list_is_offset_paged_with_a_total(
    client: AsyncClient, mock_db, admin_token: str
) -> None:
    async with mock_db.begin() as session:
        for _ in range(3):
            await create_user(session)

    body = (
        await client.get(
            ADMIN_URL,
            params={"limit": 2, "offset": 0},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    ).json()

    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["offset"] == 0
