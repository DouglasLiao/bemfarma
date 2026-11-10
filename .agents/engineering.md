# Engineering and backend

## Responsibilities and contracts

- Apply the single responsibility principle, high cohesion, explicit dependencies, and composition. Use SOLID to address concrete needs; avoid unused interfaces and layers.
- Prefer simplicity, small functions with intention-revealing names, and explicit return values. Do not deduplicate similar code when it represents rules that evolve independently.
- Separate pure policies, persistence, and integrations. Do not hide writes inside queries, serializers, properties, or Django signals.
- Each context keeps its models private. `services.py` exposes commands, queries, and DTOs; do not return lazy QuerySets or models to another context.
- Use string foreign-key references and UUIDs according to ADR 0003. Schema dependencies are explicit; do not bypass module contracts through cross-module joins.
- Avoid generic `utils` or `helpers` files that accumulate unrelated rules. Name code after its domain; share it only after identifying a stable contract.

## Typing and dependencies

- Annotate Python contract parameters and return types. Prefer dataclasses, TypedDict, and Protocols to unstructured dictionaries or Any. Configure Django-compatible linting and typing before requiring automated checks.
- Resolve cycles by moving contracts and inverting dependencies, rather than hiding local imports. Prefer top-level imports; exceptions required by Django initialization must be localized and justified.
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
- CI should run configured checks for affected areas, including import contracts. Do not write tests solely for documentation changes.
- Review correctness, readability, accessibility, security, compatibility, and operational effects. Complete available checks and report those that could not run.
