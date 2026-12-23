# ADR 0002: Modular monolith with lightweight CQRS

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

The study needs separated responsibilities without independent databases or services from the outset.

## Decision

Use Django/DRF with one PostgreSQL database, Celery, Redis, and Kafka. Each context is a Django app with private models, migrations, and a logical PostgreSQL schema, plus a public API in `services.py`. Separate commands in `commands.py` from side-effect-free queries in `queries.py`, returning DTOs. Initially use the same context-owned tables for reads and writes, without event sourcing or a separate physical database per context. DRF translates HTTP; domain/services hold rules. Use UUIDs, integer cents with Money, and creation/update timestamps. Use public APIs for synchronous cross-context reads and the transactional outbox/Kafka path for asynchronous event synchronization.

## Alternatives considered

CRUD without explicit command/query separation provides less learning value. Microservices, separate databases, and event sourcing add complexity that does not serve the first increment.

## Consequences

UI queries may evolve into eventually consistent projections; checkout validates invariants against transactional truth. Redis provides caching, Celery brokering, and rate limiting; Kafka distributes committed domain events. Neither is inventory truth. CQRS does not imply asynchronous command processing.

## Implementation status

The scaffold exists: each context is an empty Django app under `backend/bemfarma/modules/` with `services.py`, `commands.py`, `queries.py`, and a thin `api/` package, and import-linter enforces public-service boundaries. Handlers, models, and contracts remain to be implemented.

Amended by [ADR 0015](0015-fastapi-sqlalchemy-migration.md): the backend now uses FastAPI, Pydantic, SQLAlchemy, and Alembic instead of Django/DRF; each context is a package with private SQLAlchemy models, its own Alembic branch, and an `api/` package with `routes.py` and `schemas.py`. The boundaries, CQRS split, and import contracts are unchanged.

Amended on 2026-12-22: the contexts are no longer all empty. Accounts, catalog, and the inventory reservation lifecycle are implemented; the inventory staff operations and pricing are skeletons whose handlers raise `NotImplementedError` (HTTP 501); ordering, prescriptions, payments, fulfillment, compliance, and notifications are empty packages.
