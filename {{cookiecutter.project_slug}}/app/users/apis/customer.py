"""Endpoints the authenticated user calls for themselves."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from starlette.status import HTTP_204_NO_CONTENT

from app.core.database import Database, get_db
from app.security.tokens import authenticate_refresh_token
from app.security.context import authenticated_caller
from app.security.caller import JwtPayload
from app.schemas import HTTPExceptionResponse

from ..exceptions import UserNotFoundError
from ..schemas import ChangePasswordRequest, LoginRequest, TokenResponse, UserResponse
from ..selectors import get_user_by_id
from ..services import authenticate_user, issue_tokens
from ..services import change_password as change_password_service

router = APIRouter(prefix="/auth")


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={401: {"model": HTTPExceptionResponse, "description": "Invalid credentials"}},
)
async def login(body: LoginRequest, database: Database = Depends(get_db)) -> TokenResponse:
    async with database.begin() as session:
        return await authenticate_user(session=session, request=body)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    responses={401: {"model": HTTPExceptionResponse, "description": "Invalid refresh token"}},
)
async def refresh_token(
    current_user: Annotated[JwtPayload, Depends(authenticate_refresh_token)],
    database: Database = Depends(get_db),
) -> TokenResponse:
    async with database.begin() as session:
        user = await get_user_by_id(session=session, user_id=current_user.user_id)

    if user is None:
        raise UserNotFoundError()
    return issue_tokens(user=user)


@router.get("/me", response_model=UserResponse)
async def read_me(
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
    database: Database = Depends(get_db),
) -> UserResponse:
    async with database.begin() as session:
        user = await get_user_by_id(session=session, user_id=current_user.user_id)

    if user is None:
        raise UserNotFoundError()
    return UserResponse.from_orm(user)


@router.post("/change-password", status_code=HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest,
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
    database: Database = Depends(get_db),
) -> None:
    async with database.begin() as session:
        await change_password_service(
            session=session, user_id=current_user.user_id, request=body
        )
