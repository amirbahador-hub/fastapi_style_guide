import asyncio

import typer

from app.core.config import Environment, settings
from app.core.database import SQLBase, get_db


async def _reset() -> None:
    db = get_db()
    await db.drop_all(SQLBase.metadata)
    await db.create_all(SQLBase.metadata)


def reset_db() -> None:
    """Drop and recreate every table. Refuses to run outside local/test."""
    if settings.ENVIRONMENT not in (Environment.LOCAL, Environment.TEST):
        typer.secho(
            f"Refusing to reset the database in {settings.ENVIRONMENT}.", fg=typer.colors.RED
        )
        raise typer.Exit(code=1)

    if not typer.confirm(f"Drop every table in {settings.DB_NAME}?"):
        typer.echo("Operation cancelled.")
        raise typer.Exit()

    asyncio.run(_reset())
    typer.secho("Database reset.", fg=typer.colors.GREEN)
