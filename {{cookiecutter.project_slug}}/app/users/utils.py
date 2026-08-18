"""Password hashing and the password policy.

`bcrypt` directly rather than `passlib`: passlib is unmaintained and imports the
stdlib `crypt` module, which was removed in python 3.13.
"""

from __future__ import annotations

import re

import bcrypt
from pydantic import SecretStr

from app.exceptions import AppException

MIN_PASSWORD_LENGTH = 10

# bcrypt hashes at most 72 bytes and silently ignores the rest, which would make
# two different long passwords interchangeable. Reject them instead.
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except ValueError:
        # A stored value that is not a bcrypt hash at all: treat as no match
        # rather than a 500, so a corrupt row cannot take the endpoint down.
        return False


def validate_password(password: SecretStr) -> None:
    """Raise `AppException` when the password does not meet the policy."""
    value = password.get_secret_value()
    problems = []

    if len(value) < MIN_PASSWORD_LENGTH:
        problems.append(f"must be at least {MIN_PASSWORD_LENGTH} characters long")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        problems.append(f"must be at most {MAX_PASSWORD_BYTES} bytes long")
    if not re.search(r"[a-z]", value):
        problems.append("must contain a lowercase letter")
    if not re.search(r"[A-Z]", value):
        problems.append("must contain an uppercase letter")
    if not re.search(r"[0-9]", value):
        problems.append("must contain a digit")
    if not re.search(r"[^A-Za-z0-9]", value):
        problems.append("must contain a special character")

    if problems:
        raise AppException(
            msg="Password " + ", ".join(problems),
            error_type="value_error.password",
            loc=["body", "password"],
        )
