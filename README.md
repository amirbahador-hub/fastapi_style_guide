# fastapi_style_guide

A cookiecutter for FastAPI services, laid out the way
[django_style_guide](../django_style_guide) lays out Django ones — the
[HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide)
layering, adapted to FastAPI, SQLAlchemy 2.0 (async) and pydantic v2.

Every domain is the same six files:

| File           | Holds                                      | Never does           |
| -------------- | ------------------------------------------ | -------------------- |
| `models.py`    | tables, columns, constraints               | queries, rules       |
| `queries.py`   | statement builders                         | execute anything     |
| `selectors.py` | reads                                      | write                |
| `services.py`  | writes and business rules                  | know about HTTP      |
| `schemas.py`   | request/response schemas                   | touch the database   |
| `apis.py`      | routes, permissions, transaction boundary  | contain domain logic |

## Usage

```bash
pip install cookiecutter
cookiecutter gh:amirbahador-hub/fastapi_style_guide
# or, locally:
cookiecutter /path/to/cookiecutters/fastapi_style_guide
```

Then:

```bash
cd <project-slug>
cp .env.example .env
make install
make up
make migrate
make run     # http://localhost:8000/docs
```

## Options

| Key | Default | What it does |
| --- | --- | --- |
| `project_name` | `My Service` | Human-readable name, used in the OpenAPI title |
| `project_slug` | derived | Directory and package-distribution name |
| `project_description` | … | OpenAPI description |
| `author_name` / `author_email` | | pyproject authors |
| `python_version` | `3.12` | Pins `.python-version`, ruff target, mypy, Docker |
| `example_module` | `widgets` | Name of the reference domain package and its table |
| `example_model` | `Widget` | Class name of the reference model |
| `use_auth` | `y` | JWT auth: `app/security`, `app/users`, role permissions, `add-admin` |
| `cache_backend` | `redis` | `redis`, `postgres-unlogged`, or `none` — see below |
| `use_prometheus` | `y` | `/metrics` endpoint |
| `use_github_actions` | `y` | `.github/workflows/ci.yml` |
| `postgres_*` | `postgres` | Local database credentials |
| `test_postgres_port` | `64217` | Port for the throwaway test database |
| `api_prefix` | `/api/v1` | Prefix for the public router |
| `license` | `MIT` | `MIT`, `Apache-2.0`, `Proprietary` or `None` |

Answering `n` to a toggle removes the code, the dependency and the settings —
the generated project has no dead branches to read past.

### `cache_backend`

Everything depends on a `CacheBackend` protocol, so the backend is a
configuration choice rather than a shape the call sites can see.

- **`redis`** — the usual thing. Adds the `redis` dependency and a redis service
  to `docker-compose.dev.yml`.
- **`postgres-unlogged`** — no second datastore. The cache is an
  [UNLOGGED table](https://www.postgresql.org/docs/current/sql-createtable.html)
  in the project's own database: writes skip the write-ahead log, nothing is
  replicated, and postgres truncates it on crash recovery — which for a cache is
  a good trade. Writes upsert, expiry is enforced on read so a stale row is never
  served, and the table is created at startup rather than by a migration. Ships
  with `make purge-cache` and tests that assert `relpersistence = 'u'`.
- **`none`** — no cache at all.

## What you get

```
app/
  api.py            the app, and the only full route map
  core/             config, database, schema bases, pagination, tracing, logging
  security/         JWT decode, roles, permission dependencies
  users/            the auth domain (apis split admin / customer)
  <example_module>/ the reference domain module
cli/                typer commands: run, migrate, makemigrations, reset-db, add-admin
alembic/            async env, timestamp revision ids, models from MODEL_MODULES
scripts/            pre-push hook, migration-tree check, table-name check, test runner
tests/
  unit/             no database
  component/        real app, real postgres, one schema per xdist worker
```

Plus `Makefile`, multi-stage `Dockerfile` (non-root, healthcheck),
`docker-compose.dev.yml`, `.env.example`, ruff + mypy config, and
`STYLEGUIDE.md` in the generated project explaining every rule.

## Notes

- The generated project depends only on public packages. Where the reference
  implementation used a private shared library, the equivalent is vendored into
  `app/core/` (`schema.py`, `pagination.py`).
- Password hashing uses `bcrypt` directly, not `passlib` — passlib is
  unmaintained and imports the stdlib `crypt` module, removed in python 3.13.
- `make test` starts a throwaway postgres on a tmpfs with `fsync=off`, runs the
  suite in parallel, and tears it down.
- The pre-push hook is installed by `make install` and skipped with
  `git push --no-verify`.

## Developing the template

```bash
cookiecutter --no-input --overwrite-if-exists -o /tmp/out /path/to/fastapi_style_guide
```

Add `use_auth=n` and friends to check the toggles produce valid code.
