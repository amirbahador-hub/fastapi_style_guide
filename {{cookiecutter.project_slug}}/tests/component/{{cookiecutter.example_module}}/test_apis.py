"""Component tests: real app, real database, HTTP in and JSON out.

These are the tests that catch what unit tests cannot -- the route wiring, the
permission dependency, the constraint that only exists in postgres.
"""

from __future__ import annotations

import pytest
{%- if cookiecutter.use_auth == 'y' %}
import pytest_asyncio
{%- endif %}
from httpx import AsyncClient

from app.constants import API_PREFIX
{%- if cookiecutter.use_auth == 'y' %}

from tests.conftest import create_test_token
from tests.helpers import create_user
{%- endif %}

URL = f"{API_PREFIX}/{{ cookiecutter.example_module }}/"

pytestmark = pytest.mark.asyncio


{% if cookiecutter.use_auth == 'y' -%}
@pytest_asyncio.fixture
async def headers(mock_db) -> dict[str, str]:
    """A real user, and a token that belongs to them.

    The token has to carry a *persisted* user id: every row this suite creates
    is owned by it, and the owner is a foreign key.
    """
    async with mock_db.begin() as session:
        user = await create_user(session)
    return {"Authorization": f"Bearer {create_test_token(user_id=user.id, email=user.email)}"}
{%- else -%}
@pytest.fixture
def headers() -> dict[str, str]:
    """This project has no authentication; the fixture keeps the tests uniform."""
    return {}
{%- endif %}


async def test_crud_happy_path(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.post(URL, json={"name": "first", "quantity": 3}, headers=headers)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["name"] == "first"
    assert created["quantity"] == 3
    instance_id = created["id"]

    response = await client.get(f"{URL}{instance_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == instance_id

    response = await client.get(URL, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["id"] == instance_id
    assert body["has_more"] is False
    assert body["next_cursor"] is None

    # quantity changes, name is untouched because it was omitted
    response = await client.patch(f"{URL}{instance_id}", json={"quantity": 10}, headers=headers)
    assert response.status_code == 200
    assert response.json() == {**created, "quantity": 10}

    response = await client.delete(f"{URL}{instance_id}", headers=headers)
    assert response.status_code == 204

    response = await client.get(f"{URL}{instance_id}", headers=headers)
    assert response.status_code == 404


async def test_empty_patch_is_a_no_op_not_an_error(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    """`UPDATE ... SET` with no columns is invalid SQL, so this is a real risk."""
    created = (await client.post(URL, json={"name": "x"}, headers=headers)).json()

    response = await client.patch(f"{URL}{created['id']}", json={}, headers=headers)
    assert response.status_code == 200
    assert response.json() == created


async def test_patch_can_set_a_nullable_field_to_null(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    """The reason UNSET exists: omitted and explicitly-null must differ."""
    created = (
        await client.post(URL, json={"name": "x", "description": "here"}, headers=headers)
    ).json()
    assert created["description"] == "here"

    unchanged = await client.patch(f"{URL}{created['id']}", json={"quantity": 1}, headers=headers)
    assert unchanged.json()["description"] == "here"

    cleared = await client.patch(
        f"{URL}{created['id']}", json={"description": None}, headers=headers
    )
    assert cleared.json()["description"] is None


async def test_duplicate_name_is_rejected(client: AsyncClient, headers: dict[str, str]) -> None:
    assert (await client.post(URL, json={"name": "taken"}, headers=headers)).status_code == 201

    response = await client.post(URL, json={"name": "taken"}, headers=headers)
    assert response.status_code == 400
    assert "already exists" in response.text
    # the project's one error shape, not a bare string
    assert response.json()["detail"][0]["loc"] == ["body", "name"]


async def test_negative_quantity_is_rejected(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.post(URL, json={"name": "bad", "quantity": -1}, headers=headers)
    assert response.status_code == 422


async def test_unknown_field_is_rejected(client: AsyncClient, headers: dict[str, str]) -> None:
    """`extra="forbid"`: a typo in a payload is an error, not a silent drop."""
    response = await client.post(URL, json={"name": "x", "quantitiy": 2}, headers=headers)
    assert response.status_code == 422


async def test_filtering(client: AsyncClient, headers: dict[str, str]) -> None:
    for name in ("alpha", "alphabet", "beta"):
        await client.post(URL, json={"name": name}, headers=headers)

    filtered = await client.get(URL, params={"name_contains": "alpha"}, headers=headers)
    assert filtered.status_code == 200
    assert {item["name"] for item in filtered.json()["items"]} == {"alpha", "alphabet"}


async def test_keyset_walks_every_row_exactly_once(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    """The property that matters: no row skipped, none repeated, across pages."""
    created = []
    for n in range(7):
        response = await client.post(URL, json={"name": f"item-{n}"}, headers=headers)
        created.append(response.json()["id"])

    seen: list[str] = []
    cursor: str | None = None
    for _ in range(10):  # bounded, so a paging bug fails instead of hanging
        params: dict[str, object] = {"limit": 3}
        if cursor:
            params["cursor"] = cursor
        body = (await client.get(URL, params=params, headers=headers)).json()
        seen.extend(item["id"] for item in body["items"])
        cursor = body["next_cursor"]
        if not cursor:
            break

    assert len(seen) == len(set(seen)) == len(created)
    assert set(seen) == set(created)
    # newest first
    assert seen == list(reversed(created))


async def test_keyset_is_stable_when_rows_are_inserted_midway(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    """An insert between pages must not shift rows onto a page already read.

    This is the bug offset paging has and keyset paging does not.
    """
    for n in range(4):
        await client.post(URL, json={"name": f"old-{n}"}, headers=headers)

    first = (await client.get(URL, params={"limit": 2}, headers=headers)).json()
    first_ids = [item["id"] for item in first["items"]]

    # something new arrives at the top of the ordering
    await client.post(URL, json={"name": "brand-new"}, headers=headers)

    second = (
        await client.get(
            URL, params={"limit": 2, "cursor": first["next_cursor"]}, headers=headers
        )
    ).json()
    second_ids = [item["id"] for item in second["items"]]

    assert not set(first_ids) & set(second_ids)


async def test_limit_is_capped(client: AsyncClient, headers: dict[str, str]) -> None:
    """A client cannot ask for the whole table in one request."""
    response = await client.get(URL, params={"limit": 10_000}, headers=headers)
    assert response.status_code == 422


async def test_a_garbage_cursor_is_a_400(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.get(URL, params={"cursor": "not-a-real-cursor"}, headers=headers)
    assert response.status_code == 400
    assert response.json()["detail"][0]["loc"] == ["query", "cursor"]
{%- if cookiecutter.use_auth == 'y' %}


async def test_requires_authentication(client: AsyncClient, mock_db) -> None:
    """No credentials at all is a 401, and the reply says how to supply them."""
    response = await client.get(URL)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_viewer_cannot_create(client: AsyncClient, mock_db, viewer_token: str) -> None:
    """Credentials that are valid but insufficient is a 403, not a 401."""
    response = await client.post(
        URL, json={"name": "nope"}, headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert response.status_code == 403


async def test_one_owner_cannot_see_anothers(
    client: AsyncClient, mock_db, headers: dict[str, str]
) -> None:
    """The owner filter lives in `queries.py`; this is the test that it is applied."""
    async with mock_db.begin() as session:
        other = await create_user(session)
    other_headers = {
        "Authorization": f"Bearer {create_test_token(user_id=other.id, email=other.email)}"
    }

    created = await client.post(URL, json={"name": "private"}, headers=headers)
    instance_id = created.json()["id"]

    assert (await client.get(f"{URL}{instance_id}", headers=other_headers)).status_code == 404
    assert (await client.get(URL, headers=other_headers)).json()["items"] == []
{%- endif %}
