# Architecture discovery

`python -m config.cli build-architecture-graph` (run through `make docs-diagram`) builds the graph by
reading files. It never sends requests, runs tasks, or opens database connections, and it writes no
environment variable value to the output. Python sources are parsed with `ast`; the FastAPI route
table (from `create_app`), the SQLAlchemy mappers, and the settings object are inspected in memory.

Code: `backend/bemfarma/architecture/`.

| File | Responsibility |
| --- | --- |
| `generator.py` | Orchestrates the collectors, validates, and renders the JSON. |
| `python_ast.py` | Indexes Python modules: functions, classes, imports, calls, and re-exports. |
| `collectors/contexts.py` | Bounded contexts, shared kernel, platform apps, use cases, policies, services, and models. |
| `collectors/routes.py` | Endpoints and handlers from the FastAPI route table. |
| `collectors/tasks.py` | Celery tasks and beat schedules. |
| `collectors/infrastructure.py` | Database, broker, Compose services, Kafka, and domain events. |
| `collectors/frontend.py` | Next.js pages, frontend features, and their calls to backend endpoints. |
| `builder.py` | Deduplicates nodes and edges, keeps the strongest confidence, and assigns layout. |
| `validation.py` | Rejects inconsistent or unsafe graphs (see [security](architecture-security.md)). |

## What is discovered

| Element | Source | Confidence |
| --- | --- | --- |
| Bounded contexts | `CONTEXT_PACKAGES` in `config/constants.py`; `scaffold` when the context has no use cases, models, or public services | verified |
| Use cases | Public functions in a context's `commands.py` (command) and `queries.py` (query) | verified |
| Policies | Public functions in `policies.py` | verified |
| Services | Public functions and classes in `services.py` and in platform apps (`bemfarma.platform.*`) | verified |
| Models | SQLAlchemy mappers, with table, columns, and schema | verified |
| Foreign keys | Columns with a `ForeignKey` inside a context | verified |
| Soft links | Columns whose `doc` declares a soft link to another context | inferred |
| Endpoints | Every route of the application, one node per HTTP method | verified |
| Endpoint metadata | Authentication (bearer dependency), rate limiting, path and query parameters, request and response Pydantic schemas, success codes, error codes from constants and the domain exceptions caught by the route and its dependencies | verified |
| Handlers | Route functions | verified |
| Calls | Calls resolved through module-level imports, followed transitively | verified |
| Indirect calls | Methods called on objects that a traced dependency provider constructs | inferred |
| Model access | `queries.py` reads models; `commands.py` writes models; other services use them | reads and uses: verified, writes: inferred |
| Tasks | `@shared_task` functions with their registered names | verified |
| Schedules | The `beat_schedule` in `config/celery.py`, with the environment variable that defines the interval (never its value) | verified |
| Domain events | `MESSAGING_EVENT_CONTRACTS` (`config/constants.py`) with their Kafka topic and dead-letter topic | verified |
| Containers | `compose.yaml` services (image, build context, Celery role, `depends_on`); Kafka is `in_use` only when code imports a Kafka client | verified |
| Infrastructure links | Database engine to the Postgres image, broker URL scheme to the Redis image, Kafka clients to the Kafka image | inferred |
| Frontend pages | `frontend/src/app/**/page.tsx` and the features they import | verified |
| Frontend calls | Path literals in `frontend/src/features/*/api/` matching an endpoint path | inferred |

## Rules that keep the graph honest

- An import is not a runtime dependency and a declared integration is not an active connection: the
  generator records imports as `imports`, calls as `calls`, and configuration as `connects_to`, each
  with its own confidence.
- Nothing is invented. A call whose target cannot be resolved is dropped rather than guessed; the
  limitation is recorded in the graph's `limitations` list.
- Every node and edge carries a source file and line, so a reader can verify it.
- Scaffold contexts appear with `status: scaffold` instead of being skipped.

## Known limitations

The current list is in the graph itself (`limitations`) and in the explorer's metadata view. In
short: `getattr`, callbacks, and `.delay()`/`.apply_async()` calls are not traced; write versus read
access follows the CQRS file convention rather than ORM operations; frontend calls are found only in
string literals; request and response schemas come from the Pydantic models a route declares.

## Adding a new kind of element

1. Add the node or edge type to `constants.py` (`NodeType`/`EdgeType`, `LAYER_BY_NODE_TYPE`,
   `LAYOUT_COLUMN_BY_NODE_TYPE`).
2. Collect it in the collector that owns its source, with a `SourceRef` and the right confidence.
3. Add a test in `bemfarma/architecture/tests/` against the synthetic repository fixture.
4. Update the frontend types, colors, and `docsDiagram` labels in `pt-BR.json`.
5. Update [the schema](architecture-schema.md) and regenerate the graph with `make docs-diagram`.
