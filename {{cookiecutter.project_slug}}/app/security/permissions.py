"""Role checks, as route dependencies."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from starlette.status import HTTP_403_FORBIDDEN

from app.exceptions import AppException
from app.security.tokens import authenticate
from app.security.roles import Role
from app.security.caller import JwtPayload


class PermissionDenied(AppException):
    def __init__(self) -> None:
        super().__init__(
            msg="Permission denied",
            status_code=HTTP_403_FORBIDDEN,
            error_type="forbidden",
        )


def require_roles(*allowed: Role) -> Callable[[JwtPayload], JwtPayload]:
    """Allow the call only for these roles.

        @router.get("/", dependencies=[Depends(require_roles(Role.ADMIN))])

    A factory rather than a callable class: the returned function is a plain
    dependency, so FastAPI reads its signature directly and the allowed set is
    closed over instead of stored on an instance.
    """
    permitted = frozenset(allowed)

    def check(current_user: Annotated[JwtPayload, Depends(authenticate)]) -> JwtPayload:
        if current_user.role not in permitted:
            raise PermissionDenied()
        return current_user

    return check
