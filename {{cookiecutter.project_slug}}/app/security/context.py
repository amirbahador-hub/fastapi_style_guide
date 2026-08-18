"""Authenticate, and put the caller into the logging context.

Use `authenticated_caller` in place of `authenticate` on routes where every
log line the request produces should say who caused it.
"""

from __future__ import annotations

from contextvars import ContextVar
from logging import Filter, LogRecord
from typing import Annotated

from fastapi import Depends

from app.security.tokens import authenticate
from app.security.caller import JwtPayload

# One variable holding the whole caller, rather than one per attribute: adding a
# claim later is then a change in this file only.
caller: ContextVar[JwtPayload | None] = ContextVar("caller", default=None)


async def authenticated_caller(
    current_user: Annotated[JwtPayload, Depends(authenticate)],
) -> JwtPayload:
    caller.set(current_user)
    return current_user


class CallerFilter(Filter):
    """Attach the authenticated caller to every record.

    Identifies them by id and role, not by email: the log is for correlating
    requests, and an address in it is personal data that then has to be managed
    wherever the logs end up.
    """

    def filter(self, record: LogRecord) -> bool:
        current = caller.get()
        record.caller_id = str(current.user_id) if current else None
        record.caller_role = current.role if current else None
        return True
