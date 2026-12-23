# BemFarma — backend implementation handoff

You are the project's engineering assistant. Read this entire brief before writing code. When a decision is missing, choose the simplest option consistent with these rules and state the assumption. Do not invent regulatory requirements.

## 1. Context

An educational e-commerce project for a single Brazilian pharmacy, named **BemFarma** (local directory: `bemfarma`). There is no marketplace, multiple sellers, or split settlement. The store owner manages inventory through the UI; this does not change technical module ownership. Design tokens are available in `frontend/src/shared/theme/tokens.css`, `frontend/src/shared/theme/theme.ts`, and `frontend/tailwind.config.ts`, with Heroicons, WCAG AA, a 16px baseline, and 44px touch targets. The [README](README.md#project-status) records what is implemented.

## 2. Stack

- **Backend:** FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, Celery, Redis, and Kafka (Django/DRF until ADR 0015). **Modular monolith** with bounded contexts.
- **Frontend:** Next.js App Router, React, TypeScript, and Tailwind.
- One PostgreSQL database with schema and migration ownership per bounded context. Redis provides the Celery broker, cache, and rate limits; Kafka distributes committed domain events. Neither Redis nor Kafka is authoritative inventory storage.

## 3. Architecture principles

1. **Modular monolith with lightweight CQRS.** Commands change state; queries return DTOs without side effects. Separate handlers into `commands.py` and `queries.py`, exposed through a public API. Initially use one PostgreSQL database with a logical schema owned by each context; use the same context-owned tables for reads and writes, without event sourcing. Asynchronous projections may serve screens, but checkout validates inventory, price, and eligibility against transactional truth. Each bounded context is a package with private models, Alembic revisions, and a public `services.py` API. **Importing another module's models is prohibited.** Communicate through public services for synchronous reads and Kafka events for asynchronous synchronization. Enforce import contracts with import-linter in CI. Cross-context references use UUID soft links without physical foreign keys between schemas; validate existence through the owning context's public API. Relationship traversal or querying another module's models violates the boundary. Complement linting with architectural review/checks. Avoid cross-context cascades; preserve history through protection/archiving.
2. **Modular persistence and Kafka event synchronization.** Each bounded context owns its models, migrations, and schema in the shared PostgreSQL database; modules never query or mutate another context's tables. Use public services for synchronous reads needed to enforce transactional invariants. For asynchronous replication/projections, record a versioned event in the outbox in the same transaction as its state change, then publish it to Kafka after commit. Consumers maintain an inbox unique by `(consumer, event_id)` and apply local effects atomically. Delivery is at least once: handle duplicates and out-of-order events, version event contracts, and make retries, dead letters, failures, and replay observable. Kafka-fed projections are eventually consistent and cannot authorize checkout, payment, or inventory decisions. External calls require idempotency keys and reconciliation; do not assume exactly-once delivery.
3. **Integer cents** with a `Money` value object, UUID IDs, and `created_at`/`updated_at` timestamps.
4. **Transactions:** order creation, all-item reservation, idempotency, and outbox records are atomic through synchronous public API calls. Do not call gateways or Kafka inside that transaction; persist local intent and publish after commit through outbox. Keep transactions short with conditional Python/PostgreSQL transitions. A future Go experiment will be selected through a Kustomize-configured feature flag, defaulting to Python. Preserve public contracts; configuration alone neither implements nor activates Go.
5. **Thin HTTP adapter:** FastAPI routes and Pydantic schemas translate HTTP; services own business rules. Validate inputs rigorously in schemas and preserve domain invariants in commands/database constraints.

## 4. Modules and responsibilities

- **accounts:** users, CPF (Brazilian taxpayer identifier), addresses, JWT authentication. Prescriptions belong exclusively to `prescriptions`.
- **catalog:** products. Medication attributes include active ingredient, concentration, presentation, manufacturer, ANVISA registration, EAN, package label classification (OTC/red/black), type (generic/similar/reference), continuous-use flag, and **PMC** (maximum consumer price, applicable by state).
- **inventory:** stock by batch and expiry; the concurrency core. Owns reservation, expiration, consumption, and release. Store owners operate audited stock-entry/adjustment commands.
- **pricing:** base price, PMC cap, club prices, promotions, and coupons. A missing required PMC (`PmcRequiredError`) answers 422 on both the public price route and the quote route, and staff pricing writes record the acting staff member as `created_by`.
- **ordering:** carts, orders, and items. Coordinates reservations through inventory's API and manages order lifecycle. Order creation is idempotent.
- **prescriptions:** prescription upload, assessment, and links to items requiring prescriptions. Assessment is mocked through versioned per-medication policies/test scenarios with decision reasons. Requirements, retention, quantities, and eligibility are explicit policies; do not infer everything from label color. A mock does not certify legal compliance.
- **payments:** payment intents, Pix/card gateway integration, idempotent webhooks, reconciliation, and partial refunds. Charge the entire order upfront; rejected items trigger partial refunds.
- **fulfillment:** picking with batch allocation, same-day courier/postal delivery, tracking, and delivery confirmation.
- **compliance:** append-only controlled-medication dispensing records and a simulated SNGPC transmission adapter. No real ANVISA submission in this study.
- **notifications:** event-driven email/SMS/push notifications.

## 5. Concurrency core

Inventory is tracked **by batch**, each with its own expiry. `available(sku) = sum(on_hand - reserved)` over eligible unexpired batches, excluding batches that expire within the delivery window.

**Prevent overselling:** guard availability and increment the reservation atomically; inspect the affected-row count:

```sql
UPDATE stock_item
   SET quantity_reserved = quantity_reserved + :quantity
 WHERE id = :batch_id
   AND quantity_on_hand - quantity_reserved >= :quantity
   AND expires_at > :minimum_delivery_date
RETURNING id;
```

Zero returned rows means the requested quantity cannot be reserved from that batch under these conditions.

**Checkout reservation:** inventory operates inside `atomic(session)`, participating in the checkout transaction. Consolidate quantities by SKU and lock in one deterministic order: `(sku_id, expires_at, batch_id)`. Evaluate eligible batches with `with_for_update()` before computing availability; allocate FEFO using locked values. Keep the conditional UPDATE above as additional protection. Do not use `skip_locked` at checkout: skipping locked stock can produce artificial shortages or break FEFO. Require positive quantities and constraints enforcing `0 <= reserved <= on_hand`.

Create order and reservation records in the same transaction. A shortage in any item rolls back all allocations. Expiration, confirmation, cancellation, and adjustments share a lock protocol with an explicit reservation/batch order to prevent inversions. Test deadlocks and define bounded retries for transient database errors.

**Expiration:** proposed initial reservation TTL is 15 minutes, configurable and aligned with the immediate Pix charge expiry. This is a study policy, not a Pix requirement. A worker conditionally claims expired active reservations and releases `quantity_reserved` in the same transaction. Commands also check expiry, without relying on Celery beat running exactly on time.

**Payment and sale:** reservation is not a sale. Only provider-confirmed payment can mark an item paid. Prescription approval is a separate gate for picking/shipping. Proposal: confirmed payment consumes an active reservation, atomically decrementing `quantity_on_hand` and `quantity_reserved`; paid Rx items remain allocated to the order and unavailable for resale while awaiting assessment. Rejection causes partial cancellation/refund and restocking only if the item remains suitable and in store custody. Record movements to prevent duplicate restocking.

**Pix confirmation after expiration — accepted:** reconcile with the provider, record receipt, and try new FEFO allocation/consumption in a transaction. If stock is unavailable, initiate a refund for affected items and do not release them for delivery. A failed allocation must not roll back the financial receipt record; use an appropriate transaction/savepoint boundary. A delayed webhook does not necessarily mean late payment: retain provider timestamps and reconcile its state when needed. A created charge, displayed QR code, or browser return does not prove payment.

**Idempotency:**

- `POST /orders`: uniqueness by `(customer_id, operation, key)`, canonical payload hash, and persisted response. Reusing a key with a different payload returns a conflict; in-progress requests have an explicit retry response. Claim, local effects, and completion are atomic.
- Webhooks: authenticate origin under the provider contract; uniqueness by `(provider, provider_event_id)` and atomic local processing. Distinct events for the same payment must not duplicate effects: also use conditional transitions and financial transaction identity. Handle duplicates and out-of-order events through reconciliation.
- Partial cancellation uses per-item checkout snapshots. Discount/shipping allocation must be deterministic in cents; cumulative refunds cannot exceed the received amount. Refund confirmation has its own state and may be repeated by the provider.

## 6. Pharmacy domain rules

- **Prescriptions:** mocked medication policies determine approval, retention, and recording requirements. Payment does not waive approval: prescription-required items proceed to picking/shipping only after approval. Label color alone is not a universal classifier.
- **State eligibility:** accept delivery only within the pharmacy's registered Brazilian state (UF), as a study scope rule rather than a claim of a general tax prohibition. Derive pricing state from the server-validated delivery address. Customers cannot independently choose a pricing state. Address changes require revalidation of price, delivery, and eligibility.
- **PMC:** use product/state test data with source and effective dates. Validate in pricing and checkout, retaining value/policy snapshots. Conservative proposal: block medications missing an applicable required cap rather than assuming unrestricted pricing.
- **CPF/time-window limits:** explicit mocked-policy parameters with concurrent transactional checks. Do not invent legal limits.
- **Expiry:** FEFO with expiry after the estimated delivery date plus a configurable margin. Proposed initial margin: zero until a scenario is defined. Calculate estimates on the server and snapshot them in the order. Changed delivery estimates require batch revalidation before shipping.
- **Split shipment and partial cancellation:** OTC items may ship while prescription-required items await assessment. Rejection cancels only affected items, releases/reverses the appropriate allocations, and starts partial refunds while preserving the rest.

## 7. Independent state dimensions

All mutations use conditional transitions.

- **Payment:** `PENDING → CONFIRMED | EXPIRED | FAILED`. A confirmed payment may have separate partial/full refunds. Reconcile late confirmation even after local expiration.
- **Refund:** `REQUESTED → PROCESSING → CONFIRMED | FAILED`, with idempotent retries.
- **Reservation:** `ACTIVE → CONSUMED | EXPIRED | RELEASED`; terminal reservations cannot release/consume again.
- **Prescription:** `SUBMITTED → UNDER_REVIEW → APPROVED | REJECTED | NEEDS_ADJUSTMENT`; adjustments allow resubmission/review with history.
- **Item:** commercial state, payment, and prescription approval are separate dimensions. Canceled items cannot ship; paid items with required prescription approval can be picked. Track canceled/fulfilled quantities for partial operations.
- **Shipment:** `PENDING → PICKING → SHIPPED → DELIVERED`, with cancellation before shipment and a post-shipment return flow still to be defined.
- **Order:** aggregate summary of items, payments, and shipments, including `PARTIALLY_CANCELED`. Avoid a linear machine mixing prescription review, payment, and delivery.

## 8. Conventions

UUIDs; cents and Money; validated Pydantic schemas; testable handlers; pure calculation/policy functions and transactional persistence services. Threaded concurrency tests must prove that two buyers competing for the last unit yield exactly one successful reservation. Use small migrations and import-linter in CI.

All documentation, comments, docstrings, identifiers, and commit messages use English. Retain official Brazilian acronyms and proper names. Follow root [AGENTS.md](AGENTS.md) and the linked `.agents/` guidelines.

## 9. Suggested construction order

1. Lightweight CQRS scaffold, module contracts, PostgreSQL, outbox/inbox, and minimal accounts/catalog with UUID soft links, mocked policies, and PMC data.
2. Inventory: StockItem by batch/expiry, atomic FEFO reservation, and concurrency tests.
3. Ordering: carts, idempotent order creation, and independent state dimensions.
4. Prescriptions: upload, assessment queue, and item gating.
5. Payments: intents, idempotent webhooks, reconciliation, and confirmation.
6. Fulfillment, partial cancellation/refund, simulated compliance, and notifications.

## 10. First implementation task

**Done:** the scaffold and the inventory task below are implemented ([ADR 0005](docs/adr/0005-inventory-fefo-concurrency.md)). The original brief is kept for context.

**Core architecture review is complete.** Initial Python, a future Go experiment behind a Kustomize-configured flag, and late-confirmation policy are approved. Remaining operational proposals below are suggested defaults to make explicit when implementing them.

Generate the modular scaffold with empty module packages and import-linter configuration. Implement inventory: StockItem (SKU, batch, expiry, `quantity_on_hand`, `quantity_reserved`), Reservation, an atomic FEFO `reserve(...)` command, and a concurrency test proving exactly one successful reservation when two orders simultaneously request the last unit.

## 11. Accepted decisions and open proposals

Accepted: one pharmacy; owner-operated inventory; inventory-owned reservations; CQRS within the monolith; UUID soft links between contexts (ADR 0013); separate payment/prescription states; full upfront payment with partial refunds; delivery restricted to the pharmacy state; mocked pharmacist assessment; expanded concurrency testing; initial Python; future Go behind a feature flag configured with Kustomize; new FEFO allocation after late confirmation and refunds for unavailable items.

Proposed operational defaults: initial 15-minute TTL; physical deduction on payment confirmation with Rx allocation retained; blocking missing required PMC; initial expiry margin; shipping/discount allocation on partial cancellation.

Technical references consulted during review:

- [Row locks in SQLAlchemy](https://docs.sqlalchemy.org/en/20/core/selectable.html#sqlalchemy.sql.expression.GenerativeSelect.with_for_update)
- [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [Pix API reference contract](https://github.com/bacen/pix-api/blob/master/openapi.yaml), to adapt to the selected payment service provider.

## 12. Feature flags, Kustomize, and the Go experiment

- Initial configuration is in `deploy/kustomize/base` with the `study` overlay, generating a ConfigMap containing `TRANSITIONS_BACKEND=python`. The application must validate the value at startup and resolve the adapter through a public contract rather than scattered domain conditionals. Until a validated Go adapter exists, values other than `python` must prevent startup.
- Kustomize configures values per environment/deployment; the application interprets the flag. This is not dynamic per-request switching. Once a Deployment exists, reference the generated ConfigMap with its default hash so configuration changes trigger rollouts. No resources have been applied to a cluster.
- Go is not a Python package: it will be a separate process, possibly a sidecar, in the same repository/delivery unit. This adds a process boundary; record the concrete topology before activation while preserving logical module boundaries.
- Do not move part of inventory/checkout to Go through RPC expecting to share the Python database transaction. Start with pure calculations or side-effect-free queries. Before moving transactional commands, define the complete transaction unit, its sole owner, and integration/compensation strategy.
- Never execute the same mutation in Python and Go to compare results. Shadow comparisons apply only to pure functions/side-effect-free queries. Switching command implementations requires draining in-flight operations and preserving idempotency/contracts across versions. A timeout after possible commit requires reconciliation, not blind fallback to Python.
- Future activation requires contract/concurrency tests and measurement. The first increment needs no Go implementation.
- [Kustomize reference](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)

## 13. Architecture decision records

The [ADR index](docs/adr/README.md) maps this handoff to context, alternatives, consequences, and implementation status. ADRs 0001–0009 and 0011–0015 record accepted decisions (0003 is superseded by 0013); ADR 0010 contains open operational proposals. ADR 0011 covers `.agents/` guidelines and their relationship to `AGENTS.md`. Acceptance does not imply implementation. Keep ADRs and this handoff consistent as the architecture evolves.
