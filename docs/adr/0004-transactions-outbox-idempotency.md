# ADR 0004: Local transactions, outbox, and idempotency

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

Checkout, events, and integrations must tolerate concurrency, retries, failures after commit, and duplicate notifications.

## Decision

Create the order, reserve all items, and record idempotency/outbox entries in one PostgreSQL transaction through synchronous public API calls. Call gateways and publish events only after commit. The outbox relay publishes versioned events to Kafka; delivery is at least once. Consumers use an inbox unique by consumer/event and commit deduplication with local effects. Order keys are scoped by customer/operation with a payload hash and stored response. Webhooks use provider/event identity, financial identity, and conditional transitions; authenticate and reconcile according to the provider contract. See ADR 0012 for event synchronization details.

## Alternatives considered

Publishing tasks without an outbox leaves a post-commit loss window. Promising exactly-once delivery does not eliminate duplicates or repeated external effects. A saga for local checkout would add unnecessary intermediate states to this increment.

## Consequences

Outbox/inbox require retries, observability, and reprocessing. Local transactions do not cover providers: use idempotency and reconciliation. Payment confirmation must persist even if local reallocation fails; separate that record from the transaction segment that can roll back on stock shortage.

## Implementation status

Implemented in `backend/bemfarma/platform/messaging`: outbox written in the command's transaction, Celery relay to Kafka (at least once, advisory-locked, dead rows with replay), and an inbox unique by `(consumer, event_id)` committed with local effects. Order idempotency keys, gateways, and webhooks are not implemented yet.

## Amendment 2026-12-22: relay mechanics

The relay no longer publishes inside a database transaction. A session-level advisory lock, held on a dedicated connection for the whole run, still admits a single relay. Each run claims due pending rows in outbox order in one short transaction, publishes with no transaction or row lock open, and records the outcomes in a second short transaction. A failed publish schedules `next_attempt_at` with capped exponential backoff and the row goes dead after the maximum attempts. Per-aggregate order is enforced: after a failure, later events of that aggregate are held back, stay pending, and spend no attempt until the earlier event is published or dead.

## Amendment 2026-12-22: dead-letter replay, consumers, and retention deferred

The "dead rows with replay" wording of the implementation status overstates what runs. Today the outbox is written in the command's transaction, the Celery beat relay claims, publishes, and marks rows as described in the amendment above, and the inbox deduplicates by `(consumer, event_id)` with the handler's writes. `requeue_dead_events` in `bemfarma/platform/messaging/relay.py` puts dead rows back to pending with a fresh attempt budget, but it is only a library function called from tests: no CLI command (`config/cli.py`), Celery beat entry (`config/celery.py`), or Compose service runs it, and none runs a consumer or a purge.

Deferred until the first real consumer or projection lands, when this record is revisited: an operator replay command for dead events; a deployed consumer service; and retention purges of published outbox rows, inbox rows, and expired refresh tokens, which until then grow without bound.

Known ordering caveat: only a pending earlier event holds back later events of its aggregate. Once an event goes dead, later events of that aggregate are published, so replaying the dead event later delivers it after them. Consumers must already tolerate out-of-order events (ADR 0012); a replay tool must take this into account.
