"""Writes and business rules. This is where the domain lives.

A service takes a session and plain arguments, does one thing, and raises an
`AppException` subclass when a rule is broken. It knows nothing about HTTP.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.base import UserId
from app.security.tokens import generate_token
from app.security.caller import JwtPayload

from .exceptions import InactiveUserError, InvalidLoginError, UserNotFoundError
from .models import User
from .queries import create_user_query, delete_user_query, update_user_query
from .schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterUserRequest,
    TokenResponse,
    UpdateUserRequest,
)
from .selectors import get_user_by_email, get_user_by_id
from .utils import hash_password, validate_password, verify_password


async def register_user(*, session: AsyncSession, request: RegisterUserRequest) -> User:
    validate_password(request.password)

    query = create_user_query(
        data=User(
            email=request.email,
            password=hash_password(request.password.get_secret_value()),
            first_name=request.first_name,
            last_name=request.last_name,
            role=request.role.value,
        )
    )
    user = await session.scalar(query.returning(User))
    assert user is not None
    return user


async def authenticate_user(*, session: AsyncSession, request: LoginRequest) -> TokenResponse:
    user = await get_user_by_email(session=session, email=request.email)

    if user is None or not verify_password(request.password.get_secret_value(), user.password):
        raise InvalidLoginError()
    if not user.is_active:
        raise InactiveUserError()

    return issue_tokens(user=user)


def issue_tokens(*, user: User) -> TokenResponse:
    payload = JwtPayload(user_id=user.id, email=user.email, role=user.role).to_dict()
    return TokenResponse(
        access_token=generate_token(payload, "access"),
        refresh_token=generate_token(payload, "refresh"),
    )


async def update_user(
    *, session: AsyncSession, user_id: UserId, request: UpdateUserRequest
) -> User:
    changes = request.changes()
    if not changes:
        user = await get_user_by_id(session=session, user_id=user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    query = update_user_query(user_id=user_id, data=changes)
    user = await session.scalar(query.returning(User))
    if user is None:
        raise UserNotFoundError()
    return user


async def change_password(
    *, session: AsyncSession, user_id: UserId, request: ChangePasswordRequest
) -> None:
    user = await get_user_by_id(session=session, user_id=user_id)
    if user is None:
        raise UserNotFoundError()

    if not verify_password(request.current_password.get_secret_value(), user.password):
        raise InvalidLoginError()

    validate_password(request.new_password)
    query = update_user_query(
        user_id=user_id,
        data={"password": hash_password(request.new_password.get_secret_value())},
    )
    await session.execute(query)


async def delete_user(*, session: AsyncSession, user_id: UserId) -> None:
    query = delete_user_query(user_id=user_id)
    user = await session.scalar(query.returning(User))
    if user is None:
        raise UserNotFoundError()
