"""Logging filters.

They live next to the app rather than in `core` because what counts as noise is
an application decision, not an infrastructural one.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar

import asgi_correlation_id

# Paths whose access-log lines say nothing: a load balancer and a metrics
# scraper hit them constantly and a human never reads the result.
QUIET_PATHS = frozenset({"/health/", "/health/ready", "/metrics", "/favicon.ico"})

request_id: ContextVar[str | None] = asgi_correlation_id.correlation_id


class QuietProbesFilter(logging.Filter):
    """Drop access-log records for probe endpoints.

    Reads the path out of `record.args` rather than searching the formatted
    message for a substring: uvicorn's access records carry
    `(client, method, path, http_version, status)`, so this matches the path
    exactly and cannot be fooled by a query string or a URL that merely
    mentions `/health`.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if not isinstance(args, tuple) or len(args) < 3:
            return True

        path = str(args[2]).split("?", 1)[0]
        return path not in QUIET_PATHS


class RequestIdFilter(logging.Filter):
    """Stamp every record with the id of the request that produced it."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True
