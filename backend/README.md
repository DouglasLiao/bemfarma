# Backend

Django modular monolith. Run everything through the root [Makefile](../Makefile); see the
[handoff](../handoff-backend.md) and [ADRs](../docs/adr/README.md) for the architecture.

## Layout

```text
backend/
  config/                  # Django project: settings (validated env), URLs, Celery app
  bemfarma/
    shared/                # shared kernel: domain-neutral contracts, no context imports
    platform/messaging/    # transactional outbox, Kafka relay, inbox (not implemented)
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
| `errors.py` | Explicit domain errors, translated to HTTP in `api/` |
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
