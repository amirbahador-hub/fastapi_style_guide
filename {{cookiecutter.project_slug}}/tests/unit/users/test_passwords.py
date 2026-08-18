"""The password policy and the hashing round trip. No database involved."""

from __future__ import annotations

import pytest
from pydantic import SecretStr

from app.exceptions import AppException
from app.users.utils import (
    MAX_PASSWORD_BYTES,
    hash_password,
    validate_password,
    verify_password,
)


def test_hash_round_trip() -> None:
    hashed = hash_password("Sup3rSecret!pw")
    assert hashed != "Sup3rSecret!pw"
    assert verify_password("Sup3rSecret!pw", hashed)
    assert not verify_password("Sup3rSecret!pX", hashed)


def test_hash_is_salted() -> None:
    """Two users with the same password must not share a hash."""
    assert hash_password("Sup3rSecret!pw") != hash_password("Sup3rSecret!pw")


def test_verify_against_a_non_hash_is_false_not_an_error() -> None:
    assert verify_password("anything", "not-a-bcrypt-hash") is False


@pytest.mark.parametrize(
    "password",
    [
        "short1!A",  # too short
        "alllowercase1!",  # no uppercase
        "ALLUPPERCASE1!",  # no lowercase
        "NoDigitsHere!!",  # no digit
        "NoSpecialChar1",  # no special character
        "A1!" + "x" * MAX_PASSWORD_BYTES,  # longer than bcrypt can hash
    ],
)
def test_policy_rejects(password: str) -> None:
    with pytest.raises(AppException):
        validate_password(SecretStr(password))


def test_policy_accepts_a_good_password() -> None:
    validate_password(SecretStr("Sup3rSecret!pw"))
