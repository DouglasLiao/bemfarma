# Backend

Django modular monolith. Run everything through the root [Makefile](../Makefile); see the
[handoff](../handoff-backend.md) and [ADRs](../docs/adr/README.md) for the architecture.

## Layout

```text
backend/
  config/                  # Django project: settings (validated env), URLs, Celery app
  bemfarma/
    shared/                # shared kernel: domain-neutral contracts, no context imports
    platform/messaging/    # transactional outbox, Kafka relay, idempotent inbox (ADR 0004, 0012)
    data_imports/          # pandas CSV workflows that call public services only
    modules/<context>/     # one bounded context = one Django app
  tests/
    architecture/          # cross-cutting tests (feature flags, contracts)
    concurrency/           # PostgreSQL concurrency tests (marker: concurrency)
```

## Anatomy of a bounded context

| File | Responsibility |
| --- | --- |
| `services.py` | Public API: the only module other contexts may import. Exposes commands, queries, and DTOs |
| `commands.py` | State-changing handlers; own transactions, outbox records, and conditional transitions |
| `queries.py` | Side-effect-free reads returning DTOs, never models or lazy QuerySets |
| `dtos.py` | Immutable data transfer objects of the public API |
| `exceptions.py` | Domain exceptions with stable `error.<context>_<detail>` codes, translated to HTTP in `api/` |
| `interfaces.py` | Protocols the HTTP adapter depends on (added when a context exposes HTTP) |
| `dependencies.py` | Factories returning the concrete implementation of each interface |
| `models.py` | Private models in the context's own PostgreSQL schema; UUID soft links across contexts |
| `api/` | Thin DRF adapter: `serializers.py`, `views.py`, `urls.py` mounted at `/api/v1/<context>/` |
| `ports/`, `adapters/` | Only in contexts with external boundaries (payments, prescriptions, compliance, notifications) |
| `migrations/`, `tests/` | Context-owned migrations and tests |

## PostgreSQL schemas

Each context keeps its tables in its own schema (ADR 0013). The context's first migration runs
`CREATE SCHEMA IF NOT EXISTS <context>`, and models set `db_table` to `<context>"."<table>`, which
Django quotes as `"<context>"."<table>"` (see `bemfarma/modules/inventory/models.py`). Django's test
flush only sees tables on the search path, so `conftest.py` truncates context schemas after
transactional tests. Keep index names within Django's 30-character limit.

`AUTH_USER_MODEL` is `accounts.User` (UUID id, email login, CPF stored as digits and exposed only
masked). A database migrated before this model existed must be recreated: `docker compose down -v`,
then `make up` and `make migrate`. This deletes local data.

Contexts: accounts, catalog, inventory, pricing, ordering, prescriptions, payments, fulfillment,
compliance, notifications. Add pure policy modules, ports, or adapters only when a concrete rule or
boundary needs them.

## HTTP responses

Every API body carries a stable `detail` code that the frontend translates; human-readable text
never crosses the boundary (see `bemfarma/platform/http/`):

| Case | Body |
| --- | --- |
| Success | `{"detail": "success.<context>_<detail>", "data": ...}` |
| Domain error | `{"detail": "error.<context>_<detail>"}`, with the status chosen by the view |
| Validation error | `400 {"detail": "error.validation_failed", "fields": {"limit": ["error.validation_max_value"]}}` |
| Framework error | `error.not_authenticated`, `error.forbidden`, `error.not_found`, `error.method_not_allowed`, `error.throttled`, ... |
| Unexpected error | `500 {"detail": "error.internal"}`, logged with the stack trace |

Views follow one shape: obtain the context service from `dependencies.py` (typed by the Protocol in
`interfaces.py`, so tests can substitute it), call it inside `try`, log the event with `logger.info`
and return `success_response(code, data, http_status=status.HTTP_...)`. On a domain exception they log
`logger.warning` and `raise HttpError(status.HTTP_..., error.code)` from
`bemfarma.platform.http.exceptions`; the exception handler renders it. Success codes live in the
context's `api/codes.py`; domain exceptions in `exceptions.py` carry their `error.*` code.
Every new code needs a translation key in
`frontend/src/shared/i18n/messages/pt-BR.json` in the same change; `translateCode` resolves it.

## Money and timestamps

Monetary values are `bemfarma.shared.money.Money`: integer cents plus an ISO 4217 currency, never
floats. Columns store cents (`*_cents` integer fields) and map to `Money` in DTOs; on the wire,
`bemfarma.platform.http.fields.MoneyField` uses `{"cents": 1290, "currency": "BRL"}`.
`Money.from_decimal('12.34')` is exact and rejects fractions of a cent; `apply_rate(Decimal)` rounds
half up; `allocate(weights)` splits an amount (shipping, discounts) without losing a cent.

Every model with mutable state inherits `bemfarma.platform.persistence.TimestampedModel`
(`created_at`, `updated_at`). `QuerySet.update()` skips `auto_now`, so guarded updates set
`updated_at` explicitly.

## Authentication

`bemfarma.platform.auth` signs and verifies HS256 JWTs with `JWT_SIGNING_KEY` (at least 32
characters) and provides `JwtAuthentication` (`Authorization: Bearer <access token>`), the default DRF
authentication class. Access tokens are stateless and short-lived (`JWT_ACCESS_TOKEN_TTL_SECONDS`,
default 5 minutes). Refresh tokens are stored by `jti` in `accounts.refresh_token` and rotate on every
use; presenting a rotated token again revokes its whole session family. Endpoints under
`/api/v1/accounts/`: `register/`, `auth/login/`, `auth/refresh/`, `auth/logout/` (rate limited by the
`accounts_auth` throttle scope, counters in Redis), `me/`, and `me/addresses/`. Failed logins answer
`error.accounts_invalid_credentials` whether the email exists or not; token failures answer
`error.auth_token_invalid` or `error.auth_token_expired`.

## Events: outbox, Kafka relay, and inbox

`bemfarma.platform.messaging` (schema `messaging`) implements ADR 0004 and ADR 0012:

1. **Record.** A command calls `record_event(DomainEvent(...))` inside the same `transaction.atomic()`
   as the state change; it refuses to run outside a transaction. Events are versioned contracts named
   `<context>.<fact>` (for example `inventory.reservation_created` v1), built in the context's
   `events.py` from constants in `constants.py`.
2. **Relay.** The Celery beat task `messaging.relay_outbox` (every `MESSAGING_RELAY_INTERVAL_SECONDS`)
   publishes pending rows in outbox order to `bemfarma.<event_type>.v<version>`, keyed by aggregate ID,
   with an idempotent `acks=all` producer. A PostgreSQL advisory lock admits one relay at a time. Rows
   are marked published only after the broker's ack, so delivery is at least once. After
   `MESSAGING_MAX_PUBLISH_ATTEMPTS` failures a row is marked `dead`; `requeue_dead_events()` replays it.
3. **Consume.** `run_consumer` commits each Kafka offset only after `consume_record` handled it.
   `apply_once` inserts the unique `(consumer, event_id)` inbox row in the same transaction as the
   handler's writes, so duplicates are skipped. Handler failures are retried with backoff and then copied
   to `<topic>.dlq` with the reason, as are malformed envelopes.

The broker does not auto-create topics: declare a context's `PUBLISHED_EVENTS` in
`MESSAGING_EVENT_CONTRACTS` (`config/settings.py`) and run `make kafka-topics`. Consumers must tolerate
duplicates and out-of-order events; Kafka-fed projections never authorize checkout, payment, or
inventory decisions. Inventory publishes `reservation_created`, `_released`, `_consumed`, and
`_expired`; no consumer exists yet.

## Logging

All processes (web, worker, beat) write one JSON object per line to stdout through
`bemfarma.platform.logging.JsonFormatter`, configured in `config/settings.py` (`LOG_LEVEL`, default
`INFO`). Use `logging.getLogger(__name__)`, log an event name such as
`inventory.reservation_transitioned` as the message, and pass opaque identifiers through `extra`.
Never log complete sensitive payloads. Correlation IDs are not wired yet.

Module constants live in each context's `constants.py`; shared test values live in the context's
`tests/constants.py`.

## Enforced rules

- `make import-contracts` runs import-linter (configured in `pyproject.toml`): contexts are independent
  except through `<context>.services`; `shared` and `platform` import no context; `data_imports` uses
  only public services.
- `make backend-lint` runs ruff, including annotations, module-scope imports (`PLC0415`), and Django rules.
- `make backend-typecheck` runs mypy in strict mode with explicit `Any` disallowed.
- Settings fail at startup when a required variable is missing or `TRANSITIONS_BACKEND` is not
  `python` (ADR 0009).

Dependencies are managed with uv; `uv.lock` is the lockfile used by the Docker image.
