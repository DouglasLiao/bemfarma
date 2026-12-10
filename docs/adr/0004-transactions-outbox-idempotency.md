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
