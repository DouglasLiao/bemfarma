# ADR 0010: Operational parameters and physical stock deduction

- Status: Proposed
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

Core decisions are approved, but some handoff details remain suggested defaults. This record prevents treating them as confirmed decisions.

## Decision

Propose a configurable initial 15-minute TTL aligned with the Pix charge, without calling it a Pix requirement. Propose deducting on_hand and reserved on payment confirmation while keeping Rx items allocated pending review. Propose blocking medications without an applicable required PMC and an initial zero expiry margin beyond the delivery estimate. Allocate cents deterministically; shipping, discounts, and rounding residues for partial cancellation still need a policy.

## Alternatives considered

Different TTLs by method, physical deduction during picking/dispensing, positive per-medication margins, and other shipping policies remain open alternatives.

## Consequences

Deduction timing affects on_hand semantics and accounting for paid goods still in the store. The model must make this distinction explicit while the proposal is unresolved. Zero margin is an initial hypothesis, not pharmacist validation. Do not implement allocation without sum invariants and partial-cancellation examples. Refine these proposals in the relevant increment and state the choice as directed by the handoff.

## Implementation status

Two proposals are implemented as configurable defaults, without implying approval: the reservation TTL (`INVENTORY_RESERVATION_TTL_SECONDS`, default 900) and physical deduction of `quantity_on_hand` and `quantity_reserved` in `consume_reservation`. Rx allocation retention, the PMC block, the expiry margin, and partial-cancellation allocation are not implemented.
