# ADR 0015: Migrate the backend from Django/DRF to FastAPI and SQLAlchemy

- Status: Accepted
- Date: 2026-12-10
- Would amend: [ADR 0002](0002-modular-monolith-lightweight-cqrs.md) (stack), [ADR 0013](0013-module-owned-schemas-and-soft-links.md) (migrations and test flush), [ADR 0009](0009-python-go-feature-flags-kustomize.md) (settings validation)
- Related: [ADR 0014](0014-architecture-explorer.md), [ADR 0004](0004-transactions-outbox-idempotency.md), [ADR 0005](0005-inventory-fefo-concurrency.md), [ADR 0012](0012-modular-persistence-kafka-events.md)

## Context

The backend is a Django 6.1/DRF 3.18 modular monolith. The architecture it implements (bounded
contexts with private models and PostgreSQL schemas, public `services.py`, lightweight CQRS with
DTOs, coded response envelope, JSON logging, Money in cents, PyJWT with rotating refresh tokens,
FEFO reservations with row locks, Celery, transactional outbox, Kafka relay and idempotent inbox)
does not depend on Django. Django is used for:

| Concern | Django/DRF piece | Where |
| --- | --- | --- |
| Persistence | ORM models, `transaction.atomic`, `select_for_update`, `F()` guarded updates | accounts, catalog, inventory, messaging |
| Schema changes | Django migrations, one per context, creating the context schema | 4 apps |
| HTTP | `APIView`, serializers, URL routing, exception handler | 8 endpoints (accounts 6, catalog 2) |
| Auth | `BaseAuthentication`, `AbstractBaseUser`, password hashers and validators | platform/auth, accounts |
| Rate limiting | `ScopedRateThrottle` on the Redis cache | accounts auth endpoints |
| Configuration | `settings.py`, `apps.py`, `manage.py`, management commands | config, messaging |
| Tooling | pytest-django, django-stubs/drf-stubs mypy plugins, ruff `DJ` rules | backend |

The owner asked to move the backend to FastAPI. This ADR proposes how to do that while
preserving architecture, behavior, and test coverage. It changes the stack decision in ADR 0002
and must be accepted before code is rewritten.

## Decision

Replace Django/DRF with **FastAPI + Pydantic v2** for HTTP, **SQLAlchemy 2.1** for persistence,
and **Alembic** for migrations. Keep everything else: module layout, import-linter contracts,
PyJWT, Celery/beat, confluent-kafka, Redis, pandas imports, Money, logging, and the envelope.

### 1. Persistence: SQLAlchemy 2.1, synchronous, psycopg 3

- Use the **synchronous** ORM (`Session`, psycopg 3 driver) and plain `def` endpoints, which
  FastAPI runs in its threadpool. Reasons: Celery tasks, the Kafka relay, and the concurrency
  tests are synchronous; the lock protocol of ADR 0005 maps one to one; mypy strict works without
  `AsyncAttrs`/greenlet caveats. Moving to `AsyncSession` later is a separate decision.
- Each context keeps a private `models.py` with typed declarative models (`Mapped[...]`,
  `mapped_column`) and `__table_args__ = {'schema': '<context>'}`. One shared `DeclarativeBase`
  lives in `bemfarma/platform/persistence.py` with a `TimestampedMixin`
  (`created_at` server default, `updated_at` set on update). No `relationship()` and no
  `ForeignKey` across schemas (ADR 0013 unchanged).
- Lock protocol (ADR 0005) translates directly:
  `select(StockItem).where(...).order_by(StockItem.sku_id, StockItem.expires_at, StockItem.id).with_for_update()`;
  guarded increments become `update(StockItem).where(..., StockItem.quantity_on_hand >= StockItem.quantity_reserved + n).values(...)`
  and keep checking `rowcount == 1`. The relay keeps `FOR UPDATE SKIP LOCKED` via
  `with_for_update(skip_locked=True)`.
- **Unit of work.** Commands receive a `Session` and run inside `session.begin()` (or a nested
  `begin_nested()` when the caller already opened one, which replaces nested `atomic()`).
  `record_event` keeps its guard by checking `session.in_transaction()` and writes the outbox row
  with the same session, so the event commits if and only if the state change commits.
- **Session lifetime.** HTTP: one session per request from a FastAPI dependency
  (`get_session`), closed in `finally`. Celery and Kafka consumers: `with session_factory() as session`.
  Services get the session through the existing `dependencies.py` factories, so views stay thin.

### 2. Migrations: Alembic with a baseline

- One Alembic environment for the backend (`alembic.ini`, `migrations/env.py`), with
  `version_locations` per context (`bemfarma/modules/<ctx>/revisions/`,
  `bemfarma/platform/messaging/revisions/`; Django keeps `migrations/` until cleanup) and one
  branch label per context, so migrations stay locally owned as ADR 0013 requires.
  `include_schemas=True` and `include_object` restricted to the context schemas.
- The first revision is a **baseline** that reproduces the schema the Django migrations create
  today (schemas, tables, indexes, constraints, check constraints). It is verified by migrating
  one database with Django and another with Alembic and comparing their columns, constraints,
  and indexes from the PostgreSQL catalog in an automated test.
  Existing local databases are stamped (`alembic stamp`) instead of recreated.
- Django migrations are deleted only in the final cleanup step.
- Migration file names end with their creation timestamp in UTC:
  `<revision>_<slug>_<YYYYMMDDHHMMSS>.py`, configured through `file_template` in `alembic.ini`
  (`%%(rev)s_%%(slug)s_%%(year)d%%(month).2d%%(day).2d%%(hour).2d%%(minute).2d%%(second).2d`,
  with `timezone = UTC`).

### 3. HTTP: FastAPI routers, Pydantic schemas, same envelope

- Each context's `api/` package keeps its shape: `api/schemas.py` (Pydantic, replaces
  `serializers.py`), `api/routes.py` (an `APIRouter`, replaces `views.py` + `urls.py`), `api/codes.py`.
  `config/app.py` builds the app and mounts the routers under the same `API_PREFIX`; URLs keep their
  trailing slashes so the frontend does not change.
- Endpoint shape follows the owner's review convention: service injected through its Protocol
  in `interfaces.py` via `Depends(get_<ctx>_service)`; `try` → `logger.info` +
  `success_response(code, data, http_status=status.HTTP_...)`; `except DomainError` →
  `logger.warning` + `raise HttpError(status.HTTP_..., error.code)`. `status` comes from
  `fastapi.status` instead of `rest_framework.status`.
- `bemfarma/platform/http` keeps `success_response`, `HttpError`, and `codes.py`, and registers
  exception handlers for `HttpError`, `RequestValidationError` (field errors keep the current
  `error.validation` format), Starlette `HTTPException` (404/405), rate limiting, and unhandled
  exceptions (`error.internal`, logged). `tests/architecture/test_http_envelopes.py` is ported first
  and must stay green.
- The OpenAPI schema becomes available at `/api/docs` in non-production settings only.

### 4. Authentication and accounts

- `platform/auth/tokens.py` (PyJWT, rotating refresh tokens) stays as is. `JwtAuthentication`
  becomes the dependency `authenticated_subject` (`HTTPBearer(auto_error=False)` + `decode_token`
  + active-user lookup through the accounts public service), returning the same coded 401s.
- `accounts.User` becomes a plain SQLAlchemy model in the accounts schema (it already avoids
  Django's group/permission tables). Password hashing moves to **pwdlib with Argon2**. A small
  verifier for Django's `pbkdf2_sha256$...` format lets existing users log in once; their hash is
  rewritten to Argon2 on successful login. Password rules (minimum length 10, common, numeric)
  are reimplemented in `accounts/policies.py` with the same error codes.
- Django admin is removed. Until staff tooling is needed, superuser-only operations stay as CLI
  commands. (sqladmin can be evaluated later; not part of this migration.)

### 5. Rate limiting

Replace `ScopedRateThrottle` with a small Redis fixed-window dependency in
`bemfarma/platform/http/rate_limit.py` (`INCR` + `EXPIRE`, keyed by scope and client IP),
configured from the same `ACCOUNTS_AUTH_THROTTLE_RATE` variable and answering 429 with
`error.throttled`. No third-party limiter: slowapi is lightly maintained and would add a second
configuration style.

### 6. Configuration, CLI, workers

- `config/settings.py` becomes a `pydantic-settings` `Settings` class (validated at startup,
  including the `TRANSITIONS_BACKEND` rule of ADR 0009), exposed by a cached `get_settings()`.
  `require_env` semantics are preserved: missing required variables fail at startup.
- `apps.py` and `manage.py` are removed. Management commands (`ensure_kafka_topics`, CSV imports)
  become plain `python -m bemfarma.cli <command>` entry points (no new dependency); Makefile targets keep their names (`make migrate` runs `alembic upgrade heads`).
- Celery keeps its app in `config/celery.py`; tasks open their own session. Beat schedules are
  unchanged.
- Uvicorn replaces the Django server in the Dockerfile and Compose; the
  application is built by the factory `config.app:create_app` (`uvicorn --factory`).

### 7. Logging and observability

`platform/logging.py` stays. A middleware adds `request_id` (from `X-Request-ID` or generated)
and logs `http.request_completed` with method, route template, status, and duration in `extra`.
Uvicorn's access log is disabled to avoid duplicate lines.

### 8. Tests and quality gates

- pytest-django goes away. A `conftest.py` creates the test database once, runs
  `alembic upgrade heads`, and gives each test a session bound to a connection whose outer
  transaction is rolled back (`join_transaction_mode='create_savepoint'`), so commands that call
  `session.begin()` still work.
- Tests marked `concurrency` and `kafka` use independent connections from the real engine and
  truncate the context schemas afterwards, as `backend/conftest.py` does today.
- API tests use `fastapi.testclient.TestClient` with `app.dependency_overrides` for the session.
- Every existing test is ported with the same assertions (150 collected tests today, Kafka included); the
  migration is not done while any is missing or weakened.
- mypy strict with `disallow_any_explicit` stays; the django/drf plugins and stubs are removed.
  ruff drops the `DJ` rules. import-linter gains one contract: only `bemfarma.modules.*.api`,
  `bemfarma.platform.http`, `bemfarma.platform.auth`, and `config` may import `fastapi`.

### 9. Incremental delivery

The outbox write must share the inventory command's transaction, and Django and SQLAlchemy cannot
share one transaction, so messaging and inventory move together. Contexts cannot run on two
frameworks against one connection without that kind of seam everywhere, so the work goes to an
**integration branch** (`migration/fastapi`) through stacked, individually reviewed PRs, and
reaches `master` in one final PR when the full CI is green:

1. **Foundations.** Dependencies, `Settings`, engine/session, declarative base, Alembic env and
   verified baseline, FastAPI app with envelope handlers, logging middleware, health route,
   ported architecture tests.
2. **Messaging + inventory.** Outbox, relay, inbox, Celery tasks, FEFO commands/queries, all
   concurrency and Kafka tests.
3. **Catalog.** Models, queries, routes, CSV import.
4. **Accounts + auth + rate limit.** User model, password hashing compatibility, JWT dependency,
   six routes and their tests.
5. **Empty contexts.** The six scaffold contexts get `routes.py` placeholders instead of `urls.py`.
6. **Cleanup and cutover.** Remove Django code, migrations, settings, stubs; update Dockerfile,
   Compose, Makefile, README, AGENTS.md, `.agents/`, handoff, and ADRs 0002/0009/0013
   (amended, with links here); regenerate the `/docs-diagram` graph.

### 10. `/docs-diagram` generator

The architecture graph generator reads Django URL resolvers and models. After this migration it
must read `app.routes` (FastAPI) and `Base.metadata` (SQLAlchemy) instead. The graph's JSON format
does not need to change. Route and model discovery are already isolated in
`bemfarma/architecture/collectors/routes.py` and `collectors/contexts.py`, so only those change in
step 6. The explorer endpoints currently accept Django session authentication because staff log in
through Django admin; without admin, they use the JWT dependency plus a staff check
(`require_staff`, backed by the accounts public service), and the frontend sends the bearer token.

## Alternatives considered

- **Keep Django, add django-ninja.** Gives Pydantic schemas and OpenAPI with no ORM migration,
  but it is not the FastAPI stack the owner asked for.
- **SQLModel.** Couples API schemas and tables, which conflicts with private models and
  DTO-returning services. Its typing under mypy strict is weaker than plain SQLAlchemy 2.
- **Async SQLAlchemy (asyncpg).** Better I/O concurrency, but Celery and the relay are
  synchronous and would need two engines; locks and the test isolation pattern get more complex.
  Revisit with measurements.
- **Tortoise ORM / Piccolo.** Smaller ecosystems, weaker typing and migration tooling.
- **Strangler with both frameworks on master.** Possible only per whole transaction unit and
  doubles models during the transition; not worth it for 8 endpoints and 4 persistent modules.

## Consequences

- The business code (`policies.py`, DTOs, Money, codes) moves almost unchanged; the effort is in
  models, commands/queries, views, auth, and tests (about 2,700 lines of application code).
- Explicit sessions replace Django's implicit connection; every command signature that writes gains
  a session parameter, or receives it through its service.
- Alembic autogenerate needs review: it does not detect every change (for example, some check
  constraints and server defaults), so migrations are reviewed by hand.
- Losing Django admin and its password validators means reimplementing the small parts we use.
- Existing developer databases survive through `alembic stamp`; production data does not exist yet.
- Risks: behavioral drift in error envelopes (mitigated by porting envelope tests first), lock
  semantic regressions (concurrency tests ported in step 2 before anything else depends on them),
  and a long-lived branch diverging from master (keep other backend work paused or rebased on it).

## Implementation status

Accepted on 2026-12-10. Implemented; steps 1 and 2 were reviewed as separate pull requests, and steps 3 to 6 were delivered together with them in one pull request to `master`:

- Step 1 (foundations): settings, engine and session factory, Alembic environment with baselines
  verified against the Django schema, FastAPI application with coded envelopes and request logging.
- Step 2 (messaging and inventory): both run on SQLAlchemy and are migrated only by Alembic
  (`ALEMBIC_OWNED_BRANCHES`); their Django migrations were removed and `python -m config.migrate`
  adopts schemas that Django created by stamping the baselines. Decisions taken while porting:
  sessions use `autobegin=False` and every unit of work runs in `atomic(session)` (transaction or
  savepoint), which keeps the outbox guard of ADR 0004 exact; commands take the session as their
  first argument; Celery tasks and Kafka consumers get sessions from the factory that each process
  entry point configures; inbox handlers receive the session that holds the inbox row. The
  `/docs-diagram` generator reads SQLAlchemy models alongside Django ones.
- Steps 3 to 5 (catalog, accounts and authentication, empty contexts): every context exposes an
  `APIRouter` under `/api/v1/<context>/` with Pydantic schemas; services are injected through
  FastAPI dependencies that wrap the framework-free `dependencies.py`. Passwords use pwdlib with
  Argon2; Django `pbkdf2_sha256` hashes are verified once and rewritten on login, unusable hashes
  are rejected, and an unknown email still costs one hash so timing does not reveal accounts. The
  password policy (minimum length, similarity to email and name, common-password list, all-numeric)
  is reimplemented in `accounts/policies.py`. The authentication throttle is a Redis fixed window
  (`bemfarma.platform.http.rate_limit`) answering 429 `error.throttled` with `Retry-After`. Request
  emails are validated with `EmailStr`, which rejects reserved domains such as `.test`, so test
  fixtures use `example.com`.
- Step 6 (cleanup and cutover): Django, DRF, their stubs, `settings.py`, `urls.py`, `manage.py`,
  `apps.py`, the Django migrations, and the DRF helpers are removed; `ALEMBIC_BRANCHES` lists every
  branch. Uvicorn serves the backend in the Dockerfile and Compose (the temporary `api` service and
  `API_PORT` are gone); Celery loads `config.celery`. Management commands became `python -m
  config.cli` subcommands (`ensure-kafka-topics`, `create-staff-user`, `build-architecture-graph`);
  `config.cli` replaces the `bemfarma.cli` module proposed above so that application code keeps not
  importing `config`. The Alembic baseline comparison test was removed with Django, since nothing
  can build the Django schema any more; the baselines stay as the first revisions. The
  `/docs-diagram` generator reads the FastAPI route table and SQLAlchemy mappers only, and the
  explorer endpoints authenticate with the JWT bearer dependency plus a staff check: anonymous
  requests now answer 401 instead of 403, and staff sign in from the explorer page itself.

Amended on 2026-12-22: the `authenticated_subject` dependency of §4 is implemented in
`bemfarma.platform.auth.dependencies` as `AuthenticatedSubject` (an active user's id) and
`StaffSubject` (an active staff member's id; the `require_staff` check of §10). Both verify the
access token and then ask a `SubjectDirectory` protocol, resolved from `app.state`, which
`config.app` wires to the accounts public service so that platform code does not import
`bemfarma.modules`. Inactive subjects keep the 401 `error.auth_token_invalid` with a `Bearer`
challenge, and non-staff users get 403 `error.forbidden`. Routes no longer repeat the check, and
the pricing and inventory service contracts no longer expose `is_active_user`/`is_active_staff`.

Amended on 2026-12-22: the outbox relay of §1 does not use `FOR UPDATE SKIP LOCKED`. A
session-level PostgreSQL advisory lock, held on a dedicated connection across the claim, publish,
and outcome steps, admits one relay at a time, and no row lock or transaction is open while it
publishes ([ADR 0004](0004-transactions-outbox-idempotency.md), amendment of 2026-12-22).

Amended on 2026-12-22: the rate limits of §5 have a second scope. Besides `accounts_auth`, keyed
by scope and client address, login counts against `accounts_login_account`, keyed by an HMAC-SHA256
digest of the normalized email (`login_identifier_digest` in `accounts/commands.py`, keyed by the
JWT signing key), at the same `ACCOUNTS_AUTH_THROTTLE_RATE`, so Redis keys and logs never hold the
address. The client address is the ASGI peer; uvicorn runs with `--proxy-headers` and replaces it
with the `X-Forwarded-For` client only for peers listed in `FORWARDED_ALLOW_IPS` (empty by default,
validated at startup, `*` refused). The Next.js rewrite must not be listed, because it passes the
browser's `X-Forwarded-For` through unchanged.

Amended on 2026-12-22: the entry points of §6 are, as the implementation status records,
`python -m config.cli <command>` (not `bemfarma.cli`), and `make migrate` runs `python -m
config.migrate`, which upgrades each branch to `<branch>@head` in turn and adopts Django-created
schemas by stamping their baselines, rather than calling `alembic upgrade heads` directly.

Amended on 2026-12-22: autogenerate is scoped to one context. `migrations/env.py` requires
`--head=<context>@head` with `--autogenerate` and then compares only that context's schema;
`make revision context=<context> m="..."` passes it. Upgrades, downgrades, and stamps still see
every context schema.

Amended on 2026-12-22: the logging of §7 is correlated end to end. The request middleware sets
`request_id` in a context variable that a logging filter adds to every record emitted while the
request is handled, and it answers unhandled exceptions itself, so the 500 `error.internal`
response also carries `X-Request-ID`. The engine is created with `hide_parameters=True`, so bound
SQL values do not appear in error messages or logs.
