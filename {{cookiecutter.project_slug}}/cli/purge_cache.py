import asyncio

import typer

from app.core.database import get_db
from app.core.cache import PostgresCacheBackend


async def _purge() -> int:
    return await PostgresCacheBackend(get_db()).purge_expired()


def purge_cache() -> None:
    """Delete expired cache rows.

    Expired entries are never *served* -- the read filters them out -- so this
    only reclaims space. Run it from a cron job or a kubernetes CronJob.
    """
    removed = asyncio.run(_purge())
    typer.secho(f"Removed {removed} expired cache entries.", fg=typer.colors.GREEN)
