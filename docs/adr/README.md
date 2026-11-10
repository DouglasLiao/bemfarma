# Architecture decisions — BemFarma

ADRs record context, decisions, alternatives, and consequences. **Accepted** means an architectural decision was approved during review or adopted in the handoff; it does not mean implementation is complete. Implementation status describes the state at the record date. **Proposed** identifies unresolved details without presumed approval.

Review date: 2026-11-09, America/Sao_Paulo.

| ADR | Subject | Status |
| --- | --- | --- |
| [0001](0001-single-pharmacy-scope.md) | Single-pharmacy scope | Accepted |
| [0002](0002-modular-monolith-lightweight-cqrs.md) | Modular monolith with lightweight CQRS | Accepted |
| [0003](0003-uuid-foreign-keys-module-boundaries.md) | UUID foreign keys and public module contracts | Accepted |
| [0004](0004-transactions-outbox-idempotency.md) | Local transactions, outbox, and idempotency | Accepted |
| [0005](0005-inventory-fefo-concurrency.md) | Inventory-owned reservations and FEFO | Accepted |
| [0006](0006-payment-prescription-partial-cancellation.md) | Independent payment, prescription, and shipment states | Accepted |
| [0007](0007-pix-late-confirmation.md) | Reallocation and refunds after late Pix confirmation | Accepted |
| [0008](0008-state-eligibility-mocked-policies.md) | Pharmacy state eligibility and mocked medication policies | Accepted |
| [0009](0009-python-go-feature-flags-kustomize.md) | Initial Python backend and a Go experiment through flags and Kustomize | Accepted |
| [0010](0010-operational-parameters-stock-deduction.md) | Operational parameters and physical stock deduction | Proposed |
| [0011](0011-engineering-frontend-security-guidelines.md) | Engineering, feature-based frontend, and security guidelines | Accepted |

## Handoff mapping

| Handoff section | ADRs |
| --- | --- |
| 1 — Context | 0001 |
| 2 and 3 — Stack and principles | 0002, 0003, 0004, 0009 |
| 4 — Module responsibilities | 0002, 0005, 0006, 0008 |
| 5 — Concurrency and idempotency | 0004, 0005, 0007, 0010 |
| 6 — Domain rules | 0006, 0008, 0010 |
| 7 — States | 0006, 0007 |
| 8 to 10 — Conventions and construction | 0002 to 0005 |
| 11 — Decisions and proposals | All; proposals in 0010 |
| 12 — Flags and Go | 0009 |
| 13 — ADRs and development guidelines | 0011 |

## Maintenance

Create new ADRs with sequential numbering. When replacing an accepted decision, preserve the old record, mark it superseded, and link the new ADR. When resolving a proposal, record the decision and update the [handoff](../../handoff-backend.md). Do not accept a proposal merely because it was documented.

Technical references consulted during review are in the handoff. Existing configuration: [Kustomize](../../deploy/kustomize/README.md). Development instructions: [AGENTS.md](../../AGENTS.md).
