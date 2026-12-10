# ADR 0003: UUID foreign keys and public module contracts

- Status: Superseded by [ADR 0013](0013-module-owned-schemas-and-soft-links.md)
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

Database references must remain valid without making every module model accessible throughout the application.

## Decision

Use UUID primary keys and foreign keys, including across apps, declared with string references such as `"catalog.Product"`. Consumers use `_id` and public APIs. Prohibit imports of another module's models, relationship traversal, and queries bypassing these contracts. Configure import-linter and complement it with architectural review/checks. Preserve history through protection/archiving and avoid cross-context cascades.

## Alternatives considered

UUIDs without FKs move existence validation and orphan handling into application code but simplify future database separation. FKs were chosen for this monolith.

## Consequences

FKs preserve integrity and introduce schema/migration dependencies between modules. String references avoid Python imports without eliminating this coupling. Import-linter alone cannot identify ORM relationship traversal.

## Implementation status

UUIDs with FKs are approved; models and lint rules do not exist yet.
