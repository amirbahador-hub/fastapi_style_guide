"""Pulling the bearer token off the request.

`HTTPBearer(auto_error=False)` does the parsing and returns None instead of
raising, which lets a missing token render as the project's own error shape
rather than FastAPI's default `{"detail": "Not authenticated"}` string.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.status import HTTP_401_UNAUTHORIZED

from app.exceptions import AppException

_scheme = HTTPBearer(auto_error=False, description="A JWT access token.")


def bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_scheme)],
) -> str:
    """The raw token, or a 401 if the header is missing or malformed."""
    if credentials is None:
        raise AppException(
            msg="Not authenticated",
            status_code=HTTP_401_UNAUTHORIZED,
            error_type="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials
