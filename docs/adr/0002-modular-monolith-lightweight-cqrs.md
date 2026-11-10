# ADR 0002: Modular monolith with lightweight CQRS

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

The study needs separated responsibilities without independent databases or services from the outset.

## Decision

Use Django/DRF with one PostgreSQL database, Celery, and Redis. Each context is a Django app with private models and a public API in `services.py`. Separate commands in `commands.py` from side-effect-free queries in `queries.py`, returning DTOs. Initially use the same tables for reads and writes, without event sourcing. DRF translates HTTP; domain/services hold rules. Use UUIDs, integer cents with Money, and creation/update timestamps.

## Alternatives considered

CRUD without explicit command/query separation provides less learning value. Microservices, separate databases, and event sourcing add complexity that does not serve the first increment.

## Consequences

UI queries may evolve into projections; checkout validates invariants against transactional truth. Redis provides caching, brokering, and rate limiting, never inventory truth. CQRS does not imply asynchronous command processing.

## Implementation status

The decision is documented; the scaffold, handlers, and contracts remain to be implemented.
