# Engineering and backend

## Responsibilities and contracts

- Apply the single responsibility principle, high cohesion, explicit dependencies, and composition. Use SOLID to address concrete needs; avoid unused interfaces and layers.
- Prefer simplicity, small functions with intention-revealing names, and explicit return values. Do not deduplicate similar code when it represents rules that evolve independently.
- Separate pure policies, persistence, and integrations. Do not hide writes inside queries, schemas, properties, or ORM event hooks.
- Each context owns its models, migrations, and logical database schema. `services.py` exposes commands, queries, and DTOs; do not return models or open query objects to another context.
- Use UUID soft links for cross-context references. Do not create physical foreign keys, joins, or ORM relationships across schemas; validate references through the owning context's public contract, as defined in ADR 0013.
- Avoid generic `utils` or `helpers` files that accumulate unrelated rules. Name code after its domain; share it only after identifying a stable contract.

## Typing and dependencies

- Annotate Python parameters and return types, especially at public contracts. Never use `typing.Any` or untyped escape hatches; prefer domain types, dataclasses, TypedDict, Protocols, generics, and validated `object` values where appropriate.
- Keep every import at module scope. Inline imports inside functions, methods, classes, or conditional blocks are prohibited. Resolve cycles by moving contracts and inverting dependencies; do not hide architectural cycles with local imports.
- Keep Python modules cohesive, with explicit dependency direction and no cross-context model imports. Separate domain rules, persistence, transport, and integrations; add abstractions only for real contracts.
- Validate configuration at startup and document canonical commands once they exist. Do not copy ports, Make targets, test wrappers, or paths from other projects.
- Changes to endpoints, payloads, and error codes require reviewing consumers, OpenAPI documentation, and relevant contract tests.

## Persistence and integrations

- Critical invariants need constraints, transactions, and authorization in addition to input validation. Do not rely solely on model `clean()`.
- Use integer cents, never floats, for money. Define currency, rounding, allocation, and sum invariants.
- Use timezone-aware timestamps and preserve provider timestamps when relevant.
- Inventory owns reservations; ordering coordinates them. Consolidate SKUs and follow the handoff's lock/FEFO protocol. Review confirmation and expiration together.
- Keep transactions short, without HTTP, email, or gateway calls while holding locks. Persist outbox records with local effects; make consumers idempotent through an inbox.
- Set integration timeouts and bounded retries, with backoff and jitter where appropriate. Do not retry external mutations without idempotency or reconciliation.
- Keep migrations small and rollout-compatible; separate large backfills. Destructive changes require a concrete migration and data-preservation plan.
- Bound and paginate queries. Avoid N+1 within each context; indexes must match actual queries. Measure before optimizing.

## Errors and observability

- Define explicit domain errors and translate them at the HTTP boundary. Do not catch `Exception` to silently return success, empty results, or fallbacks.
- Use structured logs with a correlation ID and necessary opaque identifiers. Do not log complete sensitive payloads.
- Measure failures, latency, reservation conflicts, queue/outbox health, and pending refunds without personal data in metric labels.

## Testing and delivery

- Test behavior and invariants rather than mirroring internals. Unit-test pure policies; use integration tests for persistence and contracts when relevant.
- Authorization tests include denied access, another user's object, and filtered lists. Financial tests cover duplicates, out-of-order events, and partial cancellations.
- Test concurrency with PostgreSQL, independent connections, barriers, and timeouts. Do not use sleeps as the only synchronization. Cover the last unit, multiple batches, multi-item rollback, and confirmation/expiration races.
- Keep lockfiles and compatible versions. Do not add a dependency for a trivial function or run installations, migrations, or deployments unrelated to the request.
- Run application and tooling commands through Docker and documented Makefile targets. Do not introduce host-only development workflows; keep targets discoverable and document required variables and effects.
- CI should run configured checks for affected areas, including import contracts. Do not write tests solely for documentation changes.
- Review correctness, readability, accessibility, security, compatibility, and operational effects. Complete available checks and report those that could not run.
