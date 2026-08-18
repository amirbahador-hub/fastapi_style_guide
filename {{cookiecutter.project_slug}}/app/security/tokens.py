"""Token encode/decode and the `authenticate` dependency."""

from __future__ import annotations

import datetime
import logging
import uuid
from typing import Annotated, Any, Literal

import jwt
from fastapi import Depends
from jwt import InvalidTokenError
from starlette import status

from app.core.config import settings
from app.core.database.base import UserId
from app.exceptions import AppException
from app.security.bearer import bearer_token
from app.security.caller import JwtPayload

logger = logging.getLogger(__name__)

REQUIRED_CLAIMS = ("user_id", "email", "role")

TokenType = Literal["access", "refresh"]


class InvalidCredentialsException(AppException):
    def __init__(self) -> None:
        # Deliberately says nothing about *why* the token was rejected: the
        # difference between "expired", "wrong type" and "bad signature" is
        # useful to an attacker and not to a client, which has to re-login
        # either way. The reason is logged instead.
        super().__init__(
            msg="Could not validate credentials",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_type="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        jwt=token,
        key=settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"verify_signature": settings.JWT_VERIFY_SIGNATURE, "require": ["exp"]},
    )


def generate_token(payload: dict[str, Any], token_type: TokenType) -> str:
    expire_minutes = (
        settings.ACCESS_TOKEN_TTL_MINUTES
        if token_type == "access"
        else settings.REFRESH_TOKEN_TTL_MINUTES
    )
    expire = datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=expire_minutes)
    return jwt.encode(
        {**payload, "exp": expire, "token_type": token_type},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def get_payload(token: str, expected_type: TokenType = "access") -> JwtPayload:
    try:
        claims = decode_token(token=token)
    except InvalidTokenError as exc:
        logger.warning("invalid token", exc_info=exc)
        raise InvalidCredentialsException() from exc

    # Without this check a refresh token -- which is long-lived by design --
    # would be accepted anywhere an access token is, quietly turning the short
    # access lifetime into the long refresh one.
    if claims.get("token_type") != expected_type:
        logger.warning("token of type %r used where %r was required",
                       claims.get("token_type"), expected_type)
        raise InvalidCredentialsException()

    if any(claims.get(claim) is None for claim in REQUIRED_CLAIMS):
        raise InvalidCredentialsException()

    try:
        user_id = UserId(uuid.UUID(claims["user_id"]))
    except (ValueError, AttributeError, TypeError) as exc:
        raise InvalidCredentialsException() from exc

    return JwtPayload(user_id=user_id, email=claims["email"], role=claims["role"])


def authenticate(token: Annotated[str, Depends(bearer_token)]) -> JwtPayload:
    """Authenticate the caller from the bearer access token.

    Raises
    ------
    InvalidCredentialsException
        If the token is missing a claim, is of the wrong type, is malformed, or
        has expired.
    """
    return get_payload(token, expected_type="access")


def authenticate_refresh_token(token: Annotated[str, Depends(bearer_token)]) -> JwtPayload:
    """Authenticate the caller from a refresh token, for the refresh endpoint.

    The refresh token itself must still be valid; an expired one means the
    caller has to log in again, which is the point of having two lifetimes.
    """
    return get_payload(token, expected_type="refresh")
