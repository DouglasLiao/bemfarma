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

The inventory context has `StockItem` (batch, expiry, `quantity_on_hand`, `quantity_reserved` with a `reserved <= on_hand` check), `Reservation`, and `ReservationAllocation`, plus the atomic FEFO `reserve(...)` command. It locks eligible batches with `select_for_update()` in `(sku_id, expires_at, id)` order and keeps the guarded conditional update. PostgreSQL concurrency tests cover the last unit, multiple batches, opposite line order, and multi-item rollback. `release_reservation`, `consume_reservation`, and `expire_reservations` share one lock protocol: reservation row first, then its batches in `(sku_id, expires_at, id)` order, with conditional `ACTIVE` transitions. Consumption rejects reservations whose TTL elapsed, independently of the worker. A Celery beat task runs expiration, claiming reservations with `skip_locked` in short per-reservation transactions. Concurrency tests cover consume/release, release/expiration, parallel expiration workers, and release against a competing checkout. Stock-entry and adjustment commands, movement records, and the late-confirmation reallocation of ADR 0007 are not implemented.

## Amendment 2026-12-22: schema integrity and consumption movements

The status above is corrected: stock movements are implemented for consumption. `consume_reservation` records one `CONSUMPTION` movement per allocated batch, with the negative quantity and the reservation id as `reference_id`, in the same transaction as the deduction; stock-entry and adjustment commands remain skeletons. Movement uniqueness is `(kind, reference_id, stock_item_id)` with a required `reference_id`, so one business fact moves each batch at most once. A partial unique index allows one `ACTIVE` reservation per order; a second `reserve` for that order raises `InvalidReservationRequestError`, because retried checkouts replay ordering's persisted response rather than reserving again. Named CHECK constraints restrict reservation status, movement kind, and adjustment reason to their enum values.

## Amendment 2026-12-22: bounded retry

`run_with_transient_retry` (`bemfarma/platform/database.py`) reruns a whole transaction after SQLSTATE `40P01` (deadlock) or `40001` (serialization failure), up to three runs by default with jittered exponential backoff, and refuses to start inside an open transaction. Only the `inventory.expire_reservations` task calls it. `reserve`, `release_reservation`, and `consume_reservation` do not retry themselves, because they may run inside the caller's transaction: the outermost caller (checkout, once ordering exists) must wrap them.
