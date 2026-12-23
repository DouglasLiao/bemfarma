# BemFarma

BemFarma is an educational project for studying the design and implementation of an e-commerce
platform for a single Brazilian pharmacy. Its focus is software architecture, data workflows, and
correct behavior under concurrent operations. It is a study project, not a production pharmacy,
payment, prescription, or regulatory system.

## Learning goals

- Build a modular monolith with bounded contexts and lightweight CQRS.
- Apply hexagonal architecture within modules: keep domain rules behind clear contracts and isolate
  persistence, messaging, payment providers, and data import/export in adapters.
- Model pharmacy inventory by batch and expiration date, and enforce reservation rules in
  PostgreSQL transactions.
- Write concurrency tests that exercise competing operations against PostgreSQL using independent
  connections. A key scenario is two checkouts competing for the last available unit: exactly one
  reservation should succeed.
- Use pandas to inspect, clean, validate, and transform CSV datasets for loading synthetic catalog
  and warehouse/inventory data. CSV imports should call the owning module's public commands rather
  than write directly to its tables.
- Study reliable asynchronous synchronization with Kafka, a transactional outbox, and idempotent
  consumers.

## Architecture

The stack is:

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic, and PostgreSQL (ADR 0015).
- **Frontend:** Next.js, React, TypeScript, and Tailwind CSS.
- **Background work and messaging:** Celery with Redis, plus Kafka for committed domain events.
- **Data preparation:** pandas for CSV-based study datasets and import workflows.

The backend is a modular monolith. Bounded contexts own their models and migrations,
communicate through public contracts, and keep domain rules independent from transport and
infrastructure. Each module may use ports and adapters where it has an external or infrastructure
boundary. PostgreSQL remains the transactional source of truth; Kafka is for asynchronous events
and derived data, not checkout or inventory decisions.

The initial domain includes accounts, catalog, inventory, pricing, ordering, prescriptions, payments,
fulfillment, compliance, and notifications. Inventory owns batch stock and reservations. Checkout
coordinates through module contracts and must preserve atomicity and idempotency.

## CSV and warehouse study workflows

CSV workflows are intended for synthetic learning data, such as product catalogs and inventory
batches. pandas can help profile and transform files, report invalid rows, and prepare validated
records for module commands. Imports must respect module ownership and should make validation errors
actionable. Do not use real personal data, prescriptions, or credentials in fixtures.

## Project status

The repository contains architecture guidance, decision records, a Kustomize study configuration, and
the application scaffold: a FastAPI backend with bounded-context packages and import contracts, a Next.js
frontend wired to the design tokens and localization layer, synthetic CSV samples, a Docker Compose
development environment, and the root Makefile.

| Area | State |
| --- | --- |
| Accounts | Implemented: registration, JWT login with rotating refresh tokens, profile, addresses |
| Catalog | Implemented: product listing and detail, PMC reference data |
| Inventory | FEFO reservation lifecycle implemented with PostgreSQL concurrency tests; staff stock routes are skeletons that answer 501 |
| Pricing | Skeleton: tables, schemas, and routes exist; every route that passes validation and authorization answers 501 |
| Ordering, prescriptions, payments, fulfillment, compliance, notifications | Empty packages, no routes |
| Messaging | Transactional outbox and Kafka relay run; the consumer inbox is library code that no service runs yet |
| Architecture explorer | Implemented at `/docs-diagram`, staff only |
| Frontend | Home page and architecture explorer; the store features are placeholders |
| CSV import pipeline | Not implemented |

## Repository layout

```text
backend/            FastAPI modular monolith (see backend/README.md)
frontend/           Next.js feature-based frontend and design tokens (see frontend/README.md)
data/               synthetic CSV datasets for pandas workflows (see data/README.md)
deploy/kustomize/   Kustomize study configuration
docs/               architecture explorer documentation
docs/adr/           architecture decision records
.agents/            development guidelines referenced by AGENTS.md
compose.yaml        local services: backend, worker, beat, frontend, PostgreSQL, Redis, Kafka
Makefile            canonical command interface
```

## Development workflow

Docker and the Makefile are the only supported workflow. Run `make help` to list targets.

```sh
make setup   # create .env from .env.example and build images
make up      # start backend (:8000), frontend (:3000), worker, PostgreSQL, Redis, and Kafka
make migrate # apply the Alembic revisions of every context
make kafka-topics  # create the Kafka topics of the declared event contracts (idempotent)
make docs-diagram  # regenerate the architecture graph (required in every pull request)
make ci      # lint, type checks, import contracts, graph freshness, and tests
```

With `APP_DEBUG=true`, the default in `.env.example`:

| Address | What it is |
| --- | --- |
| `http://localhost:3000/docs-diagram` | [Architecture explorer](docs/architecture-diagram.md); create an account with `make staff-user` |
| `http://localhost:8000/api/docs` | Swagger UI of the backend API, without sign-in ([what it covers](backend/README.md#openapi)) |
| `http://localhost:8000/api/v1/health/` | Health check, including PostgreSQL |

## Project documents

- [Backend handoff](handoff-backend.md) — domain scope, architecture, concurrency, and implementation
  guidance.
- [Architecture decision records](docs/adr/README.md) — accepted decisions and open proposals.
- [Architecture template](ARCHITECTURE_TEMPLATE.md) — generic pattern from another
  project, in Portuguese; the code follows the ADRs and [backend/README.md](backend/README.md) instead.
- [Architecture explorer](docs/architecture-diagram.md) — interactive, generated map of the code at
  `/docs-diagram` (staff only, local development).
- [Development instructions](AGENTS.md) — repository-wide rules and links to focused guidelines.
- [Kustomize study configuration](deploy/kustomize/README.md) — current deployment configuration status.
