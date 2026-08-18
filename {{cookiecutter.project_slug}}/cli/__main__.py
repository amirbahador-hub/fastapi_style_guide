"""The project's entry point: `python -m cli <command>`.

Every operational task is a command here rather than a shell one-liner, so it
runs the same on a laptop, in CI, and in a kubernetes job.
"""

import typer

{% if cookiecutter.use_auth == 'y' and cookiecutter.cache_backend == 'postgres-unlogged' -%}
from cli import (
    check_db,
    create_admin,
    makemigrations,
    migrate,
    purge_cache,
    reset_db,
    serve,
)
{%- elif cookiecutter.use_auth == 'y' -%}
from cli import check_db, create_admin, makemigrations, migrate, reset_db, serve
{%- elif cookiecutter.cache_backend == 'postgres-unlogged' -%}
from cli import check_db, makemigrations, migrate, purge_cache, reset_db, serve
{%- else -%}
from cli import check_db, makemigrations, migrate, reset_db, serve
{%- endif %}

app = typer.Typer(help="{{ cookiecutter.project_name }} management commands")

app.command()(serve.serve)
app.command()(migrate.migrate)
app.command()(makemigrations.makemigrations)
app.command()(reset_db.reset_db)
app.command()(check_db.check_db)
{%- if cookiecutter.cache_backend == 'postgres-unlogged' %}
app.command()(purge_cache.purge_cache)
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}
app.command()(create_admin.add_admin)
{%- endif %}

if __name__ == "__main__":
    app()
