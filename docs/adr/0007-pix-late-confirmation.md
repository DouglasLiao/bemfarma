# ADR 0007: Reallocation and refunds after late Pix confirmation

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

A reservation may expire before payment confirmation arrives. Another customer may have reserved the paid item.

## Decision

Reconcile confirmation with the provider and record receipt. Try a new FEFO reservation for items whose reservations expired, consuming reallocated stock transactionally. If unavailable, initiate refunds for affected items and prevent their release for shipment. Preserve fulfillable items and prescription gates. Never resurrect terminal reservations or consume/release twice.

## Alternatives considered

Ignoring payment after expiry loses the financial fact. Reusing expired reservations without checking stock allows overselling. Always refunding without attempting reallocation was not selected.

## Consequences

A delayed webhook does not prove late payment: record provider timestamps and reconcile when needed. External calls stay outside inventory transactions. A shortage must not erase the receipt record; use an appropriate transaction/savepoint boundary. A charge or displayed QR code does not prove payment. Exact expiration is an operational policy in ADR 0010.

## Implementation status

This policy was explicitly approved; processing is not implemented.
