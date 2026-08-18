import asyncio
import getpass

import typer
from pydantic import SecretStr

from app.core.database import Database, get_db
from app.security.roles import Role
from app.users.models import User
from app.users.queries import create_user_query
from app.users.utils import hash_password, validate_password


async def _create_admin(
    database: Database, email: str, password: str, first_name: str, last_name: str
) -> User:
    async with database.begin() as session:
        query = create_user_query(
            data=User(
                email=email,
                password=hash_password(password),
                first_name=first_name,
                last_name=last_name,
                role=Role.ADMIN.value,
            )
        )
        user = await session.scalar(query.returning(User))

    assert user is not None
    return user


def add_admin() -> None:
    """Create an admin user interactively."""
    email = typer.prompt("Email")
    first_name = typer.prompt("First name")
    last_name = typer.prompt("Last name")
    password = getpass.getpass("Password: ")

    validate_password(SecretStr(password))

    user = asyncio.run(
        _create_admin(get_db(), email, password, first_name, last_name)
    )
    typer.secho(f"Created admin {user.email} ({user.id})", fg=typer.colors.GREEN)
