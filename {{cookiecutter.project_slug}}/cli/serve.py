import uvicorn

from app.core.config import settings


def serve() -> None:
    """Start the HTTP server."""
    uvicorn.run(
        "app.api:api",
        host=settings.HOST,
        port=settings.PORT,
        # uvicorn ignores `workers` under `reload` and warns about it, so only
        # one of the two is ever passed.
        reload=settings.RELOAD,
        workers=None if settings.RELOAD else settings.WORKERS,
        # Trust X-Forwarded-* -- the app runs behind an ingress, and without
        # this every client IP in the logs is the proxy's.
        proxy_headers=True,
        forwarded_allow_ips="*",
        # Access logs stay on; `InternalEndpointsFilter` drops the health and
        # metrics lines so what is left is real traffic.
        access_log=True,
        log_config=None,  # keep the handlers installed by initialize_logging()
    )
