"""Admin-facing user management.

Apis are thin on purpose: authorise, open a transaction, call one service or
selector, serialise. Anything that looks like a rule belongs in `services.py`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.exc import IntegrityError as SqlaIntegrityError
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app.core.database import Database, get_db
from app.core.database.base import UserId
from app.core.database.exceptions import violates_unique
from app.core.pagination import OffsetPage, OffsetParams, get_offset_params
from app.exceptions import AppException
from app.security.permissions import require_roles
from app.security.roles import Role
from app.schemas import HTTPExceptionResponse

from ..models import EMAIL_IS_UNIQUE
from ..schemas import RegisterUserRequest, UpdateUserRequest, UserResponse
from ..selectors import list_users as list_users_selector
from ..services import delete_user as delete_user_service
from ..services import register_user as register_user_service
from ..services import update_user as update_user_service

router = APIRouter(
    prefix="/users",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)


@router.get("/", response_model=OffsetPage[UserResponse])
async def list_users(
    pagination: Annotated[OffsetParams, Depends(get_offset_params)],
    database: Database = Depends(get_db),
) -> OffsetPage[UserResponse]:
    async with database.begin() as session:
        return await list_users_selector(session=session, params=pagination)


@router.post(
    "/",
    status_code=HTTP_201_CREATED,
    response_model=UserResponse,
    responses={400: {"model": HTTPExceptionResponse, "description": "Email already registered"}},
)
async def register_user(
    body: RegisterUserRequest,
    database: Database = Depends(get_db),
) -> UserResponse:
    async with database.begin() as session:
        try:
            user = await register_user_service(session=session, request=body)
        except SqlaIntegrityError as exc:
            # Only translate the one violation this endpoint can legitimately
            # produce. Anything else is a bug and should surface as a 500.
            if violates_unique(exc, EMAIL_IS_UNIQUE):
                raise AppException(
                    msg=f"User '{body.email}' already exists",
                    error_type="value_error.unique",
                    loc=["body", "email"],
                ) from exc
            raise

    return UserResponse.from_orm(user)


@router.patch("/{user_id}", response_model=UserResponse)
async def patch_user(
    user_id: UserId,
    body: UpdateUserRequest,
    database: Database = Depends(get_db),
) -> UserResponse:
    async with database.begin() as session:
        user = await update_user_service(session=session, user_id=user_id, request=body)

    return UserResponse.from_orm(user)


@router.delete("/{user_id}", status_code=HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UserId,
    database: Database = Depends(get_db),
) -> Response:
    async with database.begin() as session:
        await delete_user_service(session=session, user_id=user_id)

    return Response(status_code=HTTP_204_NO_CONTENT)
