# ADR 0013: Module-owned schemas and cross-context soft links

- Status: Accepted
- Date: 2026-12-10
- Supersedes: [ADR 0003](0003-uuid-foreign-keys-module-boundaries.md)
- Related: [ADR 0002](0002-modular-monolith-lightweight-cqrs.md), [ADR 0012](0012-modular-persistence-kafka-events.md)

## Context

The modular monolith uses one PostgreSQL database with a logical schema for each bounded context. Physical foreign keys between schemas and ORM relationship traversal couple modules through persistence and make schema ownership and later extraction harder.

## Decision

Each bounded context owns its models, migrations, and tables in its logical schema. Do not create physical foreign keys between schemas. Represent cross-context references as UUID fields and validate existence or eligibility through the owning context's public service contract. Do not join, query, mutate, or traverse another context's models or tables.

Use synchronous public service calls when a command needs current data to enforce a transaction invariant. Use the transactional outbox and Kafka for asynchronous facts and derived projections as defined in ADR 0012. Kafka projections do not replace reads from the context that owns authoritative state.

## Alternatives considered

- Cross-schema foreign keys provide database-enforced referential integrity but couple migrations and physical schemas across ownership boundaries.
- Cross-context ORM relationships and joins make module internals part of consumers' persistence contracts.
- Separate physical databases per module add operational and transaction complexity before independent deployment is needed.

## Consequences

The owning service validates referenced IDs, and each context must define how it handles missing or retired references. Database migrations remain locally owned. Cross-context operations requiring multiple authoritative writes must use public synchronous contracts and explicit transaction coordination; Kafka is reserved for asynchronous synchronization and projections.

## Implementation status

The boundary is defined in the handoff and architecture template. Inventory, accounts, and catalog models live in their own schemas: the context migration creates the schema and `db_table` uses the `schema"."table` form. Django's test flush ignores tables outside the search path, so `backend/conftest.py` truncates context schemas after transactional tests. import-linter enforces public-service imports; the custom user model (`accounts.User`) omits Django's group/permission links so that no foreign key points from the accounts schema to framework tables; until explicit roles exist, only active superusers hold admin permissions. Reference validation by consumers is not implemented.

Amended by [ADR 0015](0015-fastapi-sqlalchemy-migration.md): models are SQLAlchemy classes with `__table_args__ = {'schema': ...}`, and each context's Alembic baseline creates its schema. The user table no longer carries Django permission columns beyond `is_staff` and `is_superuser`; staff access is checked by `accounts.services.is_active_staff`.
