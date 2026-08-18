"""The exception a service raises when a rule is broken.

It renders in the same shape FastAPI already uses for validation errors, so a
client parses exactly one error format no matter what went wrong:

    {"detail": [{"type": ..., "loc": [...], "msg": ...}]}
"""

from __future__ import annotations

from fastapi import HTTPException
from starlette.status import HTTP_400_BAD_REQUEST


class AppException(HTTPException):
    def __init__(
        self,
        msg: str,
        status_code: int = HTTP_400_BAD_REQUEST,
        error_type: str | None = None,
        loc: list[str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        detail = [{"type": error_type, "loc": loc, "msg": msg}]
        super().__init__(status_code=status_code, detail=detail, headers=headers)
