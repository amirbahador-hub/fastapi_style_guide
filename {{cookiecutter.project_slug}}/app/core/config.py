"""Application configuration.

Settings are grouped into small `BaseSettings` classes per concern and composed
into a single `Settings` object. Every value can be overridden by an environment
variable of the same name, or by an entry in `.env`.
"""

from __future__ import annotations

import os
from enum import StrEnum
from urllib.parse import quote_plus

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class LogFormat(StrEnum):
    CONSOLE = "console"
    JSON = "json"


class DatabaseConfiguration(BaseSettings):
    DB_USERNAME: str = "{{ cookiecutter.postgres_user }}"
    DB_PASSWORD: str = "{{ cookiecutter.postgres_password }}"
    DB_HOST: str = "localhost"
    DB_PORT: str = "{{ cookiecutter.postgres_port }}"
    DB_NAME: str = "{{ cookiecutter.postgres_db }}"

    # Set this to override the parts above with a ready-made URL (a managed
    # database usually hands you one). Left empty, it is assembled below.
    DATABASE_URL: str = ""

    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 300
    DB_ECHO: bool = False

    @model_validator(mode="after")
    def _assemble_database_url(self) -> DatabaseConfiguration:
        """Build DATABASE_URL from the parts, unless one was given.

        This has to be a validator rather than a default computed in the class
        body: a default is evaluated once, at import, against the *class*
        attributes, so setting DB_HOST in the environment would be silently
        ignored and the app would quietly connect to localhost.
        """
        if not self.DATABASE_URL:
            self.DATABASE_URL = (
                f"postgresql+asyncpg://{quote_plus(self.DB_USERNAME)}:"
                f"{quote_plus(self.DB_PASSWORD)}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            )
        return self
{%- if cookiecutter.cache_backend == 'redis' %}


class CacheConfiguration(BaseSettings):
    CACHE_HOST: str = "localhost"
    CACHE_PORT: int = 6379
    CACHE_PASSWORD: str = ""
    CACHE_NAME: int = 0
    CACHE_TIMEOUT: int = 20
{%- elif cookiecutter.cache_backend == 'postgres-unlogged' %}


class CacheConfiguration(BaseSettings):
    # The cache lives in an UNLOGGED table in the application's own database, so
    # there is no host, port or password to configure -- it reuses DATABASE_URL.
    CACHE_TABLE_NAME: str = "cache_entries"
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}


class JwtConfiguration(BaseSettings):
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_VERIFY_SIGNATURE: bool = True  # Only set this to false for local debugging!
    ACCESS_TOKEN_TTL_MINUTES: int = 15
    REFRESH_TOKEN_TTL_MINUTES: int = 60 * 24 * 7  # one week
{%- endif %}


class Settings(
    DatabaseConfiguration,
{%- if cookiecutter.cache_backend != 'none' %}
    CacheConfiguration,
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}
    JwtConfiguration,
{%- endif %}
):
    PROJECT_NAME: str = "{{ cookiecutter.project_name }}"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = "{{ cookiecutter.project_description }}"

    ENVIRONMENT: Environment = Environment.LOCAL
    DEBUG: bool = True

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    RELOAD: bool = True
    WORKERS: int = 1

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: LogFormat = LogFormat.CONSOLE

    BACKEND_CORS_ORIGIN_REGEX: str = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"

    TEST_DATABASE_URL: str = (
        "postgresql+asyncpg://{{ cookiecutter.postgres_user }}:"
        "{{ cookiecutter.postgres_password }}@localhost:"
        "{{ cookiecutter.test_postgres_port }}/{{ cookiecutter.postgres_db }}_test"
    )

    # ENV_FILE lets a caller point at a different file entirely -- the test
    # suite sets it so a developer's real `.env` cannot leak into a test run.
    # Real environment variables still win over whatever the file says.
    model_config = SettingsConfigDict(
        env_file=os.environ.get("ENV_FILE", ".env"), extra="ignore"
    )


# Settings are process-wide and read once, at import. Nothing injects them as a
# dependency: a setting that can differ between two requests in the same process
# is a bug, not a feature, and pretending otherwise only adds indirection.
settings = Settings()


# `alembic/env.py` imports each of these so autogenerate can see the tables.
# A model whose module is missing here is invisible to alembic: it will never
# get a migration, and the table simply will not exist.
MODEL_MODULES = [
{%- if cookiecutter.use_auth == 'y' %}
    "app.users.models",
{%- endif %}
    "app.{{ cookiecutter.example_module }}.models",
]
