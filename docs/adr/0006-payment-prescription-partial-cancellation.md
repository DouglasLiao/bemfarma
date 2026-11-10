# ADR 0006: Independent payment, prescription, and shipment states

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

An order may contain OTC and prescription-required items. One linear state machine cannot represent received payment, prescription review, and partial shipments simultaneously.

## Decision

Charge the entire order upfront. Treat an item as sold only after the provider confirms payment. Separate payment, prescription, reservation, item, shipment, and refund states; the order summarizes these dimensions. Prescription-required items proceed to picking/shipping only after approval. Ship released items and partially cancel/refund rejected items while preserving the rest.

## Alternatives considered

Waiting for prescription review before charging all items and charging item groups were not selected. A single status mixing prescription, payment, and delivery does not represent the approved workflow.

## Consequences

Store per-item amounts and transition history; cumulative refunds cannot exceed receipts. A requested refund is not a confirmed refund. Restocking depends on item condition/custody and must not repeat on retry. Shipping/discount allocation and physical deduction timing remain in ADR 0010.

## Implementation status

The workflow is approved; payment, prescription, and shipment integrations are not implemented.
