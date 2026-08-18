# {{ cookiecutter.project_name }}

{{ cookiecutter.project_description }}

Built on the [FastAPI Style Guide](./STYLEGUIDE.md) layout: business logic lives
in services and selectors, apis stay thin, and every domain looks the same.

## Getting started

```bash
cp .env.example .env
make install          # dependencies + the pre-push hook
make up               # postgres{% if cookiecutter.cache_backend == 'redis' %} and redis{% endif %} in docker
make migrate          # apply migrations
{%- if cookiecutter.use_auth == 'y' %}
make add-admin        # create the first user
{%- endif %}
make run              # http://localhost:8000/docs
```

`make help` lists every target.

## Layout

```
app/
  api.py                    the FastAPI app, and the only full route map
  constants.py              non-configurable constants
  exceptions.py             AppException, the error shape every api returns
  health.py                 liveness and readiness
  logging.py                logging filters
  schemas.py                shared response envelopes
  types.py                  constrained scalar types (String255, ...)
  core/
    config.py               settings, and MODEL_MODULES for alembic
    database/               declarative base, id types, Database
    logger.py               logging setup
    pagination.py           keyset (default) and offset pagination
    schema.py               BaseSchema, PatchSchema, UNSET
{%- if cookiecutter.cache_backend == 'redis' %}
    cache.py                the cache: redis, behind the CacheBackend protocol
{%- elif cookiecutter.cache_backend == 'postgres-unlogged' %}
    cache.py                the cache: an UNLOGGED postgres table
{%- endif %}
{%- if cookiecutter.use_auth == 'y' %}
  security/                 tokens, roles, permission dependencies
  users/                    the users domain
{%- endif %}
  {{ cookiecutter.example_module }}/                  the reference domain module
cli/                        management commands (python -m cli)
alembic/                    migrations
scripts/                    repo checks and the test runner
tests/
  unit/                     no database
  component/                real app, real database
```

## A domain module

Every domain is the same six files. Copy `app/{{ cookiecutter.example_module }}/` when you add one.

| File            | Holds                                        | Never does            |
| --------------- | -------------------------------------------- | --------------------- |
| `models.py`     | tables, columns, constraints                  | queries, rules        |
| `queries.py`    | statement builders                            | execute anything      |
| `selectors.py`  | reads                                         | write                 |
| `services.py`   | writes and business rules                     | know about HTTP       |
| `schemas.py`    | request/response schemas                      | touch the database    |
| `apis.py`       | routes, permissions, transaction boundary     | contain domain logic  |

Read [STYLEGUIDE.md](./STYLEGUIDE.md) for why, and for the rules that are easy
to break.

## Adding a domain

```bash
mkdir app/orders && touch app/orders/{__init__,models,queries,schemas,selectors,services,apis}.py
```

1. Add an id type in `app/core/database/base.py` and register it in
   `SQLBase.type_annotation_map`.
2. Add `"app.orders.models"` to `MODEL_MODULES` in `app/core/config.py`, or
   alembic will not see the table.
3. Include the router in `app/api.py`.
4. `make makemigrations && make migrate`.

{%- if cookiecutter.cache_backend == 'postgres-unlogged' %}
## The cache

There is no redis. The cache is an
[UNLOGGED table](https://www.postgresql.org/docs/current/sql-createtable.html)
in this project's own database: writes skip the write-ahead log, nothing is
replicated, and postgres truncates the table if the server crashes -- which for
a cache costs a few slow requests and saves running a second datastore.

Everything depends on the `CacheBackend` protocol in `app/core/cache.py`,
so swapping in redis later is a new class and one dependency override, not a
change at every call site.

The table is created at startup (`initialize_cache()`), not by a migration.
Expired entries are filtered out on read, so they are never served; `make
purge-cache` reclaims the space and is worth running from a cron job.

{% endif -%}
## Listing endpoints

`{{ cookiecutter.example_module }}` pages with a **cursor** (keyset), which costs the same at page 1
and page 10 000 and cannot skip or repeat rows when something is inserted
mid-walk. It needs the `{{ cookiecutter.example_module }}_listing_idx` index in `models.py` to stay
cheap -- keep the index and `LISTING_ORDER` in `queries.py` in agreement.

The admin user list pages with an **offset**, deliberately: that table is small
and bounded and the screen wants "page 3 of 12". `app/core/pagination.py`
explains the trade-off; pick per endpoint.

## Tests

```bash
make test                    # throwaway postgres, full suite, parallel
make test_crud_happy_path    # one test by name
make pytest                  # against an already running test database
```

Each xdist worker gets its own postgres schema, so tests run in parallel without
seeing each other's rows.

Settings come from `tests/.test.env` (the suite points `ENV_FILE` at it before
importing the app), so your own `.env` cannot change what the tests do. Real
environment variables still win, which is how CI overrides the database URL.

## Checks

```bash
make lint     # ruff + mypy
make fix      # autofix formatting and lints
make checks   # everything CI runs
```

`make install` puts these on a pre-push hook. `git push --no-verify` skips it.
