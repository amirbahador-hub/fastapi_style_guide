"""Assembles the FastAPI application.

This is the only module that knows the full route map. Domain modules export a
plain `APIRouter` and never import each other's routers, so the shape of the
public api is readable in one place.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.status import HTTP_400_BAD_REQUEST
{%- if cookiecutter.use_prometheus == 'y' %}
from prometheus_fastapi_instrumentator import Instrumentator
{%- endif %}

from app.constants import API_PREFIX
from app.core.config import settings
from app.core.database import Database, get_db
from app.core.database.exceptions import DatabaseUnavailableError
{%- if cookiecutter.cache_backend != 'none' %}
from app.core.cache import initialize_cache
{%- endif %}
from app.core.logger import initialize_logging
from app.core.pagination import InvalidCursor
from app.health import router as health_router
from app.schemas import HTTPExceptionResponse
from app.{{ cookiecutter.example_module }}.apis import router as {{ cookiecutter.example_module }}_router
{%- if cookiecutter.use_auth == 'y' %}
from app.users.apis import admin_router as users_admin_router
from app.users.apis import customer_router as users_customer_router
{%- endif %}

logger = logging.getLogger(__name__)

ADMIN_PREFIX = "/admin"


async def handle_invalid_cursor(request: Request, exc: Exception) -> JSONResponse:
    """A malformed `cursor` is the client's mistake, not a server error.

    Handled centrally rather than in each list endpoint: the paginator lives in
    `core` and has no business knowing about HTTP status codes.
    """
    logger.info("rejected an invalid pagination cursor: %s", exc)
    return JSONResponse(
        status_code=HTTP_400_BAD_REQUEST,
        content={
            "detail": [
                {
                    "type": "value_error.cursor",
                    "loc": ["query", "cursor"],
                    "msg": "Invalid or expired cursor",
                }
            ]
        },
    )

DB_CONNECT_RETRIES = 5
DB_CONNECT_BACKOFF_SECONDS = 1


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    database: Database = get_db()
    for attempt in range(DB_CONNECT_RETRIES):
        try:
            await database.ping()
            break
        except (ConnectionRefusedError, OSError):
            logger.warning(
                "database not reachable (attempt %s/%s), retrying",
                attempt + 1,
                DB_CONNECT_RETRIES,
            )
            await asyncio.sleep(DB_CONNECT_BACKOFF_SECONDS)
    else:
        raise DatabaseUnavailableError(
            f"database unreachable after {DB_CONNECT_RETRIES} attempts"
        )
{%- if cookiecutter.cache_backend != 'none' %}

    # After the database: the postgres-backed cache provisions its table here.
    await initialize_cache()
{%- endif %}

    yield

    await database.dispose()


def get_api_router() -> APIRouter:
    """Everything a normal client can reach."""
    api_router = APIRouter(prefix=API_PREFIX)
{%- if cookiecutter.use_auth == 'y' %}
    api_router.include_router(users_customer_router, tags=["Auth"])
{%- endif %}
    api_router.include_router({{ cookiecutter.example_module }}_router, tags=["{{ cookiecutter.example_model }}"])
    return api_router


def get_admin_router() -> APIRouter:
    """Everything only an operator can reach. Mounted under a separate prefix so
    it is trivial to keep off the public ingress."""
    admin_router = APIRouter(prefix=ADMIN_PREFIX)
{%- if cookiecutter.use_auth == 'y' %}
    admin_router.include_router(users_admin_router, tags=["Users"])
{%- endif %}
    return admin_router


def get_api() -> FastAPI:
    # Before anything else, so that startup logs are formatted like every other
    # log line rather than however the last-imported library left logging.
    initialize_logging()

    api = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        debug=settings.DEBUG,
        separate_input_output_schemas=False,
        lifespan=lifespan,
    )

    # Documented on every route, so a client sees the error shape once.
    responses: dict[int | str, dict[str, Any]] = {
        401: {"model": HTTPExceptionResponse, "description": "Invalid credentials"},
        403: {"model": HTTPExceptionResponse, "description": "Permission denied"},
        404: {"model": HTTPExceptionResponse, "description": "Not found"},
        422: {"model": HTTPExceptionResponse, "description": "Validation error"},
    }

    router = APIRouter(responses=responses)
    router.include_router(get_api_router())
    router.include_router(get_admin_router())

    api.include_router(router)
    api.include_router(health_router, tags=["Health"])

    api.add_middleware(
        CORSMiddleware,
        allow_origin_regex=settings.BACKEND_CORS_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Adds X-Request-ID and puts it in a ContextVar the log filters read.
    api.add_middleware(CorrelationIdMiddleware)

    api.add_exception_handler(InvalidCursor, handle_invalid_cursor)
{%- if cookiecutter.use_prometheus == 'y' %}

    Instrumentator(
        excluded_handlers=["/health", "/health/ready", "/metrics"],
    ).instrument(api).expose(api, include_in_schema=False)
{%- endif %}

    return api


api = get_api()
