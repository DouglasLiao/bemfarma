# ADR 0012: Modular persistence and Kafka event synchronization

- Status: Accepted
- Date: 2026-12-10
- Origin: requested architecture update to the [handoff](../../handoff-backend.md).

## Context

Bounded contexts need clear persistence ownership and a safe way to synchronize derived data. Direct cross-context table access creates coupling, while direct broker publishing can lose events when a database commit succeeds but publishing fails.

## Decision

Keep one PostgreSQL database initially, with each bounded context owning its models, migrations, and schema. Modules use public services for synchronous reads required by critical invariants. They do not query or mutate another context's tables.

Use a transactional outbox to publish versioned domain events to Kafka after commit. Consumers use an inbox keyed by consumer and event ID and commit deduplication with their local effects. Assume at-least-once delivery, tolerate duplicates and out-of-order events, and provide bounded retries, dead-letter handling, observability, and replay. Kafka-fed projections are eventually consistent and never replace transactional reads for checkout, payment, or inventory decisions. Kafka does not imply event sourcing or a separate database per module.

## Alternatives considered

- Direct Kafka publishing inside a database transaction has no atomic commit across PostgreSQL and Kafka and can lose or duplicate events.
- A shared schema with unrestricted cross-module queries weakens ownership and makes later extraction harder.
- A separate physical database per context increases operational and transactional complexity before independent deployment is needed.

## Consequences

The foundation needs an outbox relay, Kafka contracts/serialization, inbox persistence, and operational handling for lag, retries, dead letters, and replay. Event schemas require compatibility/versioning discipline. The initial shared PostgreSQL deployment preserves local transaction boundaries while schemas and APIs enforce logical ownership.

## Implementation status

Implemented: versioned envelopes on `bemfarma.<context>.<fact>.v<version>` topics keyed by aggregate ID, the outbox relay, idempotent inbox consumption, bounded handler retries, `.dlq` dead-letter topics, structured logs for each step, and topic provisioning (`make kafka-topics`). Inventory reservation events are the first producer. No projection consumer exists yet; lag metrics are not wired.

## Amendment 2026-12-22: dead-letter handling, consumers, and replay deferred

The implementation status above lists the consumer side as implemented; it exists only as library code. What runs: the outbox written in the command's transaction and the Celery beat relay, which claims due rows in one short transaction, publishes with no transaction open, records outcomes in a second one, and retries failures with capped exponential backoff before marking a row dead ([ADR 0004](0004-transactions-outbox-idempotency.md), amendments of 2026-12-22). What exists but does not run: `run_consumer` (`bemfarma/platform/messaging/kafka.py`), `consume_record` (`consumer.py`), and `apply_once` (`inbox.py`) (inbox deduplication by consumer and event ID, bounded handler retries, and publishing to the `.dlq` topic, which `make kafka-topics` creates), and `requeue_dead_events` in `relay.py`. No Compose service, `config.cli` command, or Celery beat task starts a consumer, replays dead events, or purges old rows.

Deferred, by decision of 2026-12-22: a deployed consumer service, an operator replay command for dead outbox rows and `.dlq` records, retention purges of published outbox rows, inbox rows, and expired refresh tokens, and lag metrics. Revisit when the first real consumer or projection lands.

Known ordering caveat: a dead event no longer blocks later events of its aggregate, so a replay publishes it after them. Consumers must tolerate this as they tolerate other out-of-order events.
