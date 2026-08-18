"""HTTP layer for the {{ cookiecutter.example_module }} domain.

The whole job of a function here is:

1. declare the contract (path, status code, response model, permissions),
2. open exactly one transaction,
3. call one selector or one service,
4. serialise the result.

If a function here grows an `if` that is about the domain rather than about
HTTP, that `if` belongs in `services.py`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.exc import IntegrityError as SqlaIntegrityError
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app.core.database import Database, get_db
from app.core.database.base import {{ cookiecutter.example_model }}Id
from app.core.database.exceptions import violates_unique
from app.core.pagination import KeysetPage, KeysetParams, get_keyset_params
from app.exceptions import AppException
{%- if cookiecutter.use_auth == 'y' %}
from app.security.context import authenticated_caller
from app.security.permissions import require_roles
from app.security.roles import Role
from app.security.caller import JwtPayload
{%- endif %}
from app.schemas import HTTPExceptionResponse

from .exceptions import {{ cookiecutter.example_model }}NotFoundError
from .models import NAME_IS_UNIQUE
from .schemas import (
    Create{{ cookiecutter.example_model }}Request,
    Update{{ cookiecutter.example_model }}Request,
    {{ cookiecutter.example_model }}Filters,
    {{ cookiecutter.example_model }}Response,
)
from .selectors import get_{{ cookiecutter.example_module }}_by_id as get_{{ cookiecutter.example_module }}_by_id_selector
from .selectors import list_{{ cookiecutter.example_module }} as list_{{ cookiecutter.example_module }}_selector
from .services import create_{{ cookiecutter.example_module }} as create_{{ cookiecutter.example_module }}_service
from .services import delete_{{ cookiecutter.example_module }} as delete_{{ cookiecutter.example_module }}_service
from .services import update_{{ cookiecutter.example_module }} as update_{{ cookiecutter.example_module }}_service

router = APIRouter(prefix="/{{ cookiecutter.example_module }}")


def get_filters(
    is_active: bool | None = None,
    name_contains: str | None = None,
) -> {{ cookiecutter.example_model }}Filters:
    return {{ cookiecutter.example_model }}Filters(is_active=is_active, name_contains=name_contains)


@router.get(
    "/",
    response_model=KeysetPage[{{ cookiecutter.example_model }}Response],
{%- if cookiecutter.use_auth == 'y' %}
    dependencies=[Depends(require_roles(Role.ADMIN, Role.EDITOR, Role.VIEWER))],
{%- endif %}
)
async def list_{{ cookiecutter.example_module }}(
{%- if cookiecutter.use_auth == 'y' %}
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
{%- endif %}
    pagination: Annotated[KeysetParams, Depends(get_keyset_params)],
    filters: Annotated[{{ cookiecutter.example_model }}Filters, Depends(get_filters)],
    database: Database = Depends(get_db),
) -> KeysetPage[{{ cookiecutter.example_model }}Response]:
    async with database.begin() as session:
        return await list_{{ cookiecutter.example_module }}_selector(
            session=session,
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=current_user.user_id,
{%- endif %}
            pagination=pagination,
            filters=filters,
        )


@router.get(
    "/{ {{- cookiecutter.example_model|lower }}_id}",
    response_model={{ cookiecutter.example_model }}Response,
{%- if cookiecutter.use_auth == 'y' %}
    dependencies=[Depends(require_roles(Role.ADMIN, Role.EDITOR, Role.VIEWER))],
{%- endif %}
    responses={404: {"model": HTTPExceptionResponse, "description": "Not found"}},
)
async def get_{{ cookiecutter.example_module }}(
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
{%- endif %}
    database: Database = Depends(get_db),
) -> {{ cookiecutter.example_model }}Response:
    async with database.begin() as session:
        instance = await get_{{ cookiecutter.example_module }}_by_id_selector(
            session=session,
            {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=current_user.user_id,
{%- endif %}
        )

    if instance is None:
        raise {{ cookiecutter.example_model }}NotFoundError()
    return {{ cookiecutter.example_model }}Response.from_orm(instance)


@router.post(
    "/",
    status_code=HTTP_201_CREATED,
    response_model={{ cookiecutter.example_model }}Response,
{%- if cookiecutter.use_auth == 'y' %}
    dependencies=[Depends(require_roles(Role.ADMIN, Role.EDITOR))],
{%- endif %}
    responses={400: {"model": HTTPExceptionResponse, "description": "Name already taken"}},
)
async def create_{{ cookiecutter.example_module }}(
    body: Create{{ cookiecutter.example_model }}Request,
{%- if cookiecutter.use_auth == 'y' %}
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
{%- endif %}
    database: Database = Depends(get_db),
) -> {{ cookiecutter.example_model }}Response:
    async with database.begin() as session:
        try:
            instance = await create_{{ cookiecutter.example_module }}_service(
                session=session,
                request=body,
{%- if cookiecutter.use_auth == 'y' %}
                owner_id=current_user.user_id,
{%- endif %}
            )
        except SqlaIntegrityError as exc:
            # Let the unique index be the source of truth and translate the one
            # violation this endpoint can produce. A pre-flight SELECT here
            # would still lose the race against a concurrent insert.
            if violates_unique(exc, NAME_IS_UNIQUE):
                raise AppException(
                    msg=f"{{ cookiecutter.example_model }} '{body.name}' already exists",
                    error_type="value_error.unique",
                    loc=["body", "name"],
                ) from exc
            raise

    return {{ cookiecutter.example_model }}Response.from_orm(instance)


@router.patch(
    "/{ {{- cookiecutter.example_model|lower }}_id}",
    response_model={{ cookiecutter.example_model }}Response,
{%- if cookiecutter.use_auth == 'y' %}
    dependencies=[Depends(require_roles(Role.ADMIN, Role.EDITOR))],
{%- endif %}
    responses={404: {"model": HTTPExceptionResponse, "description": "Not found"}},
)
async def patch_{{ cookiecutter.example_module }}(
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
    body: Update{{ cookiecutter.example_model }}Request,
{%- if cookiecutter.use_auth == 'y' %}
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
{%- endif %}
    database: Database = Depends(get_db),
) -> {{ cookiecutter.example_model }}Response:
    async with database.begin() as session:
        instance = await update_{{ cookiecutter.example_module }}_service(
            session=session,
            {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=current_user.user_id,
{%- endif %}
            request=body,
        )

    return {{ cookiecutter.example_model }}Response.from_orm(instance)


@router.delete(
    "/{ {{- cookiecutter.example_model|lower }}_id}",
    status_code=HTTP_204_NO_CONTENT,
{%- if cookiecutter.use_auth == 'y' %}
    dependencies=[Depends(require_roles(Role.ADMIN, Role.EDITOR))],
{%- endif %}
    responses={404: {"model": HTTPExceptionResponse, "description": "Not found"}},
)
async def delete_{{ cookiecutter.example_module }}(
    {{ cookiecutter.example_model|lower }}_id: {{ cookiecutter.example_model }}Id,
{%- if cookiecutter.use_auth == 'y' %}
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
{%- endif %}
    database: Database = Depends(get_db),
) -> Response:
    async with database.begin() as session:
        await delete_{{ cookiecutter.example_module }}_service(
            session=session,
            {{ cookiecutter.example_model|lower }}_id={{ cookiecutter.example_model|lower }}_id,
{%- if cookiecutter.use_auth == 'y' %}
            owner_id=current_user.user_id,
{%- endif %}
        )

    return Response(status_code=HTTP_204_NO_CONTENT)
