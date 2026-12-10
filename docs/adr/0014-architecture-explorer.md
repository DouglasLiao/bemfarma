# ADR 0014: Generated architecture explorer at /docs-diagram

- Status: Accepted
- Date: 2026-12-10
- Related: [ADR 0002](0002-modular-monolith-lightweight-cqrs.md), [ADR 0011](0011-engineering-frontend-security-guidelines.md), [ADR 0013](0013-module-owned-schemas-and-soft-links.md)

## Context

The modular monolith now spans bounded contexts, platform services, Celery tasks, Kafka events, and a Next.js frontend. Hand-drawn diagrams drift from the code, and the boundaries enforced by import-linter are not visible to a reader. The project needs an architecture view that is derived from the code, shows how confident each relationship is, and stays current without manual upkeep.

## Decision

- A Django management command, `build_architecture_graph`, statically analyzes the repository (Python `ast`, Django URL resolver, app registry, and settings, `compose.yaml`, and frontend sources) and writes a normalized graph to `backend/generated/architecture.json` (schema 1.0). It never executes requests, tasks, or queries and never reads environment values.
- Every node and edge carries a source reference and a confidence level: `verified` (read from code or a framework registry), `inferred` (derived from a convention), or `unknown`. Validation rejects dangling edges, duplicates, missing sources, secrets, and absolute paths.
- The JSON is versioned in git and must be regenerated in every pull request (`make docs-diagram`). `make ci` fails when it is stale (`make docs-diagram-check`).
- Django serves the graph at `/docs-diagram/data.json` and `/docs-diagram/metadata` with the standard response envelope. Access is configured by `DOCS_DIAGRAM_ACCESS`: `staff` (active staff only) by default when `DEBUG` is on, `disabled` (404) otherwise.
- The Next.js route `/docs-diagram` renders the graph with React Flow (`@xyflow/react`) in the `architecture` feature. It reads the data through a same-origin rewrite, so the Django session decides access.
- Application code must not depend on the generator; an import-linter contract enforces this.

## Alternatives considered

- Mermaid or static diagrams in Markdown: no filtering, search, or per-node evidence, and large graphs become unreadable.
- Generating the graph at request time: slower, couples the web process to filesystem analysis, and hides architectural change from pull request diffs.
- Cytoscape.js or a custom canvas: React Flow fits the existing React stack, supports keyboard navigation and custom nodes, and needs one dependency.
- Runtime tracing: more precise call data, but it requires executing code paths and still misses code that tests do not exercise.

## Consequences

Each pull request carries a regenerated JSON diff that shows how the architecture changed. Static analysis cannot see dynamic dispatch, callbacks, or Celery `.delay()` calls; these limitations are listed in the graph and in [the discovery document](../architecture-discovery.md). New conventions (file names, decorators) need collector updates to appear in the graph. The explorer exposes internal structure, so it stays restricted to staff and disabled outside development unless configured.

## Implementation status

Implemented: generator, validation, command with `--check`, Make targets, backend endpoints with access control, and the Next.js explorer (search, filters, legend, details, metadata, light and dark themes, reduced motion). Documentation: [explorer](../architecture-diagram.md), [schema](../architecture-schema.md), [discovery](../architecture-discovery.md), [security](../architecture-security.md), [maintenance](../architecture-maintenance.md). The frontend has no unit test framework yet; the page was verified with lint, type checks, a production build, and a manual browser session.

Amended by [ADR 0015](0015-fastapi-sqlalchemy-migration.md): the generator is `python -m config.cli build-architecture-graph` and reads the FastAPI route table and SQLAlchemy models; the endpoints are a FastAPI router that accepts only JWT bearer tokens of active staff users (anonymous: 401 `error.not_authenticated`), and the explorer page has its own staff sign-in form that keeps the access token in memory.
