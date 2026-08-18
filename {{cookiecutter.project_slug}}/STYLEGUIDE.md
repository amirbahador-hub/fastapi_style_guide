# FastAPI Style Guide

The rules this project follows, and the reasoning behind them. It is the
[HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide)
layered the same way, adapted to FastAPI, SQLAlchemy 2.0 and pydantic v2.

The short version: **an api is a contract, a service is a decision, a selector
is a question, and a query is SQL.** Keep those four apart and the codebase
stays navigable no matter how large it gets.

---

## 1. The six files

Every domain module has the same shape:

```
app/orders/
    __init__.py
    models.py       tables, columns, constraints
    queries.py      statement builders, execute nothing
    schemas.py      request/response schemas
    selectors.py    reads
    services.py     writes and business rules
    apis.py         routes
    exceptions.py   the domain's AppException subclasses (optional)
    dependencies.py FastAPI dependencies specific to this domain (optional)
```

Consistency is the point. A file name tells you what is inside before you open
it, and a reviewer knows where a change should have gone.

When a file grows past comfortable reading, split it into a package rather than
breaking the convention:

```
app/orders/
    apis/
        __init__.py     re-exports the routers
        admin.py
        customer.py
    services/
        __init__.py
        checkout.py
        refunds.py
```

---

## 2. Apis are thin

An api function does exactly four things:

1. declares the contract - path, status code, `response_model`, permissions,
2. opens **one** transaction,
3. calls **one** service or selector,
4. serialises the result.

```python
@router.post("/", status_code=HTTP_201_CREATED, response_model=OrderResponse)
async def create_order(
    body: CreateOrderRequest,
    current_user: Annotated[JwtPayload, Depends(authenticated_caller)],
    database: Database = Depends(get_db),
) -> OrderResponse:
    async with database.begin() as session:
        order = await create_order_service(
            session=session, request=body, owner_id=current_user.user_id
        )
    return OrderResponse.from_orm(order)
```

If a branch appears in an api, ask whether it is about HTTP or about the domain.
`404 when the row is missing` is HTTP. `a customer cannot have two open orders`
is the domain, and belongs in the service.

**Import services under an explicit alias**, so the api function and the service
can share a name without shadowing:

```python
from .services import create_order as create_order_service
```

---

## 3. Services own the rules

A service takes a `session` and plain arguments, does one thing, and raises an
`AppException` subclass when a rule is broken. It never imports from FastAPI and
never returns a `Response`. That is what makes it callable from a CLI command, a
background worker, or a test, not only from a route.

```python
async def create_order(
    *, session: AsyncSession, request: CreateOrderRequest, owner_id: UserId
) -> Order:
    if await has_open_order(session=session, owner_id=owner_id):
        raise OrderAlreadyOpenError()

    query = create_order_query(data=Order(owner_id=owner_id, **request.model_dump()))
    order = await session.scalar(query.returning(Order))
    assert order is not None
    return order
```

Keyword-only arguments (`*`) on every service and selector: call sites read as
`create_order(session=session, request=body)` rather than three positional
values whose order you have to remember, and adding a parameter never silently
shifts an argument.

---

## 4. Selectors answer questions

Reads live in `selectors.py`. A selector fetches and returns; it does not write
and it does not decide. Splitting reads out means the write path is small enough
to audit, and a read used by three services is written once.

---

## 5. Queries build statements, and nothing else

```python
def get_orders_query(*, owner_id: UserId, is_open: bool | None = None) -> sa.Select[tuple[Order]]:
    query = sa.select(Order).where(Order.owner_id == owner_id)
    if is_open is not None:
        query = query.where(Order.is_open.is_(is_open))
    return query.order_by(Order.created_at.desc())
```

Why bother, when the selector could inline this?

- A builder is composable: the selector adds `.limit()`, the service adds
  `.returning()`, the paginator wraps it in a `count()`.
- It is unit testable without a database - compile it and assert on the SQL.
- Every statement touching a table is in one file, so *"where could a row be
  read without the owner filter?"* is a question you can actually answer.

---

## 6. Transactions belong to the api

`async with database.begin() as session:` appears in api functions, CLI
commands, and test fixtures. Nowhere else.

Services take a session rather than making one, which means two services compose
into a single atomic operation for free:

```python
async with database.begin() as session:
    order = await create_order(session=session, request=body, owner_id=user_id)
    await reserve_stock(session=session, order=order)
# both committed, or neither
```

A service that opened its own transaction would make that impossible.

---

## 7. Let the database enforce what the database can enforce

A `UniqueConstraint` holds under concurrency. A `SELECT` followed by an `INSERT`
does not - two requests can both see "not taken" before either inserts.

So: declare the constraint, attempt the write, and translate the violation.

```python
# orders/models.py
REFERENCE_IS_UNIQUE = "orders_reference_uc"

# orders/apis.py
try:
    order = await create_order_service(...)
except IntegrityError as exc:
    if violates_unique(exc, REFERENCE_IS_UNIQUE):
        raise AppException(msg="Reference already used", loc=["body", "reference"]) from exc
    raise
```

The constraint name is declared once, in `models.py`, and imported by the api,
so the table and the code that interprets its failures cannot drift apart. The
match is on the constraint name the driver reports, never on words in the error
message -- that message is prose, it is not part of postgres' contract, and a
substring check against it starts silently passing the day someone renames a
column.

Note the bare `raise` at the end. Only the violation this endpoint can
legitimately produce is translated; anything else is a bug and should surface as
a 500 rather than be reported to the client as their mistake.

The same reasoning applies to updates and deletes: `UPDATE ... RETURNING` in one
statement, and "no row came back" *is* the not-found case. No read-then-write.

---

## 8. Requests and responses are different types

Never one schema for both directions. A shared schema makes it easy to accept a
field you only meant to return - `id`, `role`, `is_admin` - and it couples the
two contracts so a response change breaks request validation.

Response schemas build themselves explicitly:

```python
@classmethod
def from_orm(cls, instance: Order) -> "OrderResponse":
    return cls(id=instance.id, reference=instance.reference, total=instance.total)
```

More typing than `model_validate`, and worth it: adding a column to the model
never silently starts returning it.

### PATCH and the difference between "omitted" and "null"

`PatchSchema` gives every field a default of `UNSET`, and `.changes()` returns
only what the client actually sent:

```python
class UpdateOrderRequest(PatchSchema):
    reference: String255 = Field(default=UNSET)
    note: String1024 | None = Field(default=UNSET)
```

`{"note": null}` clears the note. `{}` leaves it alone. Without this, both look
identical by the time they reach the service.

### `extra="forbid"`

`BaseSchema` rejects unknown fields. A client that sends `quantitiy` gets a 422
instead of a silent no-op that someone debugs three weeks later.

---

## 9. Ids are distinct types

```python
UserId = NewType("UserId", uuid.UUID)
OrderId = NewType("OrderId", uuid.UUID)
```

Both are UUIDs at runtime, but the type checker refuses to pass an `OrderId`
where a `UserId` belongs. Register each in `SQLBase.type_annotation_map` and
SQLAlchemy maps it to `UUID` automatically.

The bug this prevents - passing the wrong id to a lookup that finds nothing, or
worse, finds something - is exactly the bug that is hardest to spot in review.

---

## 10. Models are tables

`models.py` holds columns and constraints. No queries, no `classmethod` that
runs a `SELECT`, no business rules. A derived value with no database access
(`full_name`) is fine as a `@property`.

Models are dataclasses (`MappedAsDataclass`), so `Order(owner_id=...)` is
type-checked at construction rather than blowing up at flush time.

---

## 11. Errors have one shape

Everything a client sees looks like FastAPI's own validation errors:

```json
{"detail": [{"type": "value_error.password", "loc": ["body", "password"], "msg": "..."}]}
```

`AppException` produces that shape; domain modules subclass it
(`OrderNotFoundError`) so the status code and message live next to the domain
rather than being spelled out at each call site.

---

## 12. Page with a cursor, not an offset

`LIMIT 25 OFFSET 400000` makes postgres produce and discard 400 000 rows to
return 25, and a `count(*)` for the total reads the whole filtered set. Both
costs grow with the table, and the offset cost also grows with the page number.

Keyset (or "seek") paging asks for rows *after the last one you saw*, so the
database jumps straight there through the index. Measured on 500 000 rows at
depth 400 000:

| | rows read | time |
| --- | --- | --- |
| keyset | 26 | 0.046 ms |
| offset | 400 025 | 33 ms |
| `count(*)` for the total | 500 000 | 14 ms |

Keyset is also *correct* under concurrent writes. With offset, a row inserted
between two requests shifts everything along, so a row can appear on two
consecutive pages or be skipped entirely. A cursor names a position in the
ordering, so that cannot happen.

Three things make it work, and all three are required:

1. **A total order.** Sort on a timestamp *and* tie-break on the primary key.
   Two rows can share a `created_at`, and if their relative order is undefined
   one of them can slip across a page boundary and never be returned.
2. **A row-value comparison.** `(created_at, id) < (:last_created, :last_id)`,
   not `created_at < :x OR (created_at = :x AND id < :y)`. Postgres drives a
   composite index directly from the first form.
3. **An index in exactly that order**, including any column the listing always
   filters on: `(owner_id, created_at DESC, id DESC)`. Without it the query is a
   sort over the whole table and none of the above buys anything.

Offset paging is still right when the set is small and bounded and the user
genuinely wants "page 3 of 12" -- the admin user list in this project uses it,
deliberately. Choose per endpoint, and write down why.

Do not ship an unbounded `get_all()` selector next to the paginated one. It is
fine on fifty rows, takes the process down on fifty million, and nothing in its
signature tells you which you have.

---

## 13. Two kinds of tests

**Unit** (`tests/unit/`) - no database, no app. Query builders, schema
validation, pure functions. Fast enough to run on every save.

**Component** (`tests/component/`) - real app, real postgres, HTTP in and JSON
out. These catch what unit tests cannot: route wiring, permission dependencies,
constraints that only exist in the database.

Each xdist worker gets its own postgres *schema* rather than its own database.
Creating a schema is cheap, dropping it is one statement, and workers cannot see
each other's rows.

Dependencies are swapped through `api.dependency_overrides`, not by patching
module globals - the same mechanism the framework uses, so a test cannot get out
of step with how the app actually resolves them.

Settings are the exception, because they are not a dependency: they are read
once, at import, into `app.core.config.settings`. A setting that can differ
between two requests in the same process is a bug, not a feature. Tests
configure them by pointing `ENV_FILE` at `tests/.test.env` before importing the
app, which is also what stops a developer's own `.env` from changing what the
test suite does.

Worth writing for every domain: a test that a caller cannot read another
caller's rows. That is the one bug a missing `where` clause causes and no type
checker catches.

---

## 14. Infrastructure sits behind a protocol

The cache is reached through the `CacheBackend` protocol in
`app/core/cache.py`, never through a client object. That is what makes the
backend a configuration choice rather than a rewrite, and it is what lets tests
substitute an in-process fake through `dependency_overrides`.

It also makes a cheaper option available. A cache does not need durability, so
it does not need its own server: an
[UNLOGGED postgres table](https://www.postgresql.org/docs/current/sql-createtable.html)
skips the write-ahead log, is not replicated to standbys, and is truncated if
the server crashes. For cached data that trade is right - losing it costs a few
slow requests - and it removes a service to run, monitor and secure.

Two rules make a table-backed cache behave like one:

- **Writes upsert.** `INSERT ... ON CONFLICT DO UPDATE`. A cache write means
  "make this the value", never "fail, it already exists".
- **Expiry is enforced on read.** Every read carries
  `expires_at IS NULL OR expires_at > now()`, so a stale row is never served
  even though it is still on disk. Purging is only about reclaiming space, and
  can therefore be a cron job rather than a correctness requirement.

Apply the same reasoning to anything else you are tempted to add a service for.

---

## 15. Tokens carry their type

`generate_token` stamps `token_type` on every token, and `get_payload` refuses a
token whose type is not the one the endpoint asked for. Without that check a
refresh token -- long-lived on purpose -- is accepted anywhere an access token
is, and the short access lifetime buys nothing.

The 401 body says only "Could not validate credentials". Whether the token was
expired, of the wrong type, or forged is useful to an attacker and useless to a
client, which has to log in again either way; the reason goes to the log.

---

## 16. Operational work is a CLI command

`python -m cli <command>`, not a shell one-liner in a runbook. A command runs
identically on a laptop, in CI, and in a kubernetes job, and it is reviewed like
any other code.

Destructive commands check the environment before doing anything - `reset-db`
refuses to run outside `local` and `test`.

---

## 17. Migrations

Autogenerated from the models, always reviewed before committing. Revision ids
are timestamps, so `ls alembic/versions/` is chronological and two branches
rarely collide.

`MODEL_MODULES` in `app/core/config.py` is what alembic imports. **A model
whose module is not in that list is invisible to autogenerate** - it will never
get a migration, and the table will simply not exist in production. Add the
module when you add the domain.

`scripts/check_migrations.py` fails the build when the history has more than one
head, which is what happens when two branches each add a migration.

---

## Quick reference

| Question | Answer |
| --- | --- |
| Where does this rule go? | `services.py` |
| Where does this read go? | `selectors.py` |
| Where does this `where` clause go? | `queries.py` |
| Who opens the transaction? | the api function |
| Who catches `IntegrityError`? | the api function, for one specific violation |
| Request and response schema? | always separate |
| Omitted vs null in a PATCH? | `PatchSchema` + `UNSET` + `.changes()` |
| New table? | model + `MODEL_MODULES` + migration + router |
| Access vs refresh token? | both carry `token_type`; endpoints demand one |
| Readiness check? | a pooled `SELECT 1`, never `engine.dispose()` |
| Listing endpoint? | keyset by default; offset only for small bounded sets |
