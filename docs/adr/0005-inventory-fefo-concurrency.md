# ADR 0005: Inventory-owned reservations and FEFO

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

The store owner is the human inventory operator. Reservations need one technical owner to prevent duplicate release and overselling.

## Decision

`inventory` owns batches, reservations, expiration, consumption, and release; `ordering` coordinates through public contracts. Allocate FEFO in PostgreSQL, considering delivery estimates and expiry. Lock batches before computing availability in deterministic `(sku_id, expires_at, batch_id)` order and retain conditional UPDATE protection. Checkout reservations are atomic across all items. Define a shared lock protocol for confirmation, expiration, adjustments, and cancellation. Do not use `skip_locked` at checkout. Enforce `0 <= reserved <= on_hand` and positive quantities.

## Alternatives considered

Reading availability and updating without a lock can use stale values. Redis as authoritative inventory and duplicated ownership in ordering were rejected.

## Consequences

Concurrent reservations may wait for locks. The complete lock/retry protocol will be specified during implementation. Validate the last unit, multiple batches, multi-item rollback, concurrent confirmation/expiration, and repeated release using independent PostgreSQL connections. TTL and physical stock deduction timing remain in ADR 0010.

## Implementation status

Ownership and strategy are approved; models, commands, and tests do not exist yet.
