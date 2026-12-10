# Architecture graph schema (version 1.0)

`backend/generated/architecture.json` is the single source the explorer reads. The generator writes
it deterministically: keys and lists are sorted, there is no timestamp, and the file ends with a
newline, so two runs on the same code produce identical bytes. The frontend validates the document in
`frontend/src/features/architecture/model/parseGraph.ts` and refuses a schema whose major version is
not `1`.

## Top level

| Key | Type | Meaning |
| --- | --- | --- |
| `schemaVersion` | string | `"1.0"`. Bump the minor version for additive changes and the major version for breaking ones. |
| `project` | object | `name`, `languages`, and `frameworks` detected from `backend/pyproject.toml` and `frontend/package.json`. |
| `layers` | string[] | Layer identifiers in display order. |
| `nodeTypes`, `edgeTypes` | string[] | Vocabulary used by the document. |
| `groups` | Group[] | Bounded contexts and other groupings. |
| `nodes` | Node[] | Architecture elements. |
| `edges` | Edge[] | Directed relationships between nodes. |
| `stats` | object | Counts by type and confidence, and the number of endpoints. |
| `limitations` | string[] | What the generator cannot see; shown in the metadata view. |

## Node

```json
{
  "id": "endpoint:GET /api/v1/catalog/products/",
  "type": "endpoint",
  "layer": "api",
  "label": "GET /api/v1/catalog/products/",
  "group": "catalog",
  "description": "…",
  "method": "GET",
  "path": "/api/v1/catalog/products/",
  "confidence": "verified",
  "source": { "file": "backend/bemfarma/modules/catalog/api/urls.py", "line": 8, "symbol": null },
  "metadata": { "permissionClasses": ["AllowAny"], "successCodes": ["success.catalog_products_listed"] },
  "layout": { "column": 1, "row": 0 }
}
```

- `id` is stable and readable: `<kind>:<qualified name>`. Ids never contain filesystem paths.
- `method` and `path` are set only for endpoints; `method` is `ANY` for the Django admin mount.
- `source.file` is relative to the repository root. Absolute paths are rejected by validation.
- `metadata` holds type-specific facts (endpoint permissions, path and query parameters, serializers,
  response codes; model table and fields; task names; schedule setting names; container images and
  build contexts; implementation status). Values are plain JSON, never HTML.
- `layout` is a suggested column and row; the frontend compacts rows after filtering.

## Edge

```json
{
  "id": "calls:command:accounts.add_address->policy:accounts.normalize_address",
  "source": "command:accounts.add_address",
  "target": "policy:accounts.normalize_address",
  "type": "calls",
  "label": null,
  "confidence": "verified",
  "evidence": { "file": "backend/bemfarma/modules/accounts/commands.py", "line": 58, "symbol": "add_address" }
}
```

`id` is `<type>:<source>-><target>`, so one relationship of a type exists per pair. When two
collectors find the same relationship, the stronger confidence wins.

## Group

`{ "id", "label", "kind", "status", "description" }`. `kind` is one of `frontend`,
`bounded_context`, `shared_kernel`, `platform`, `project`, `infrastructure`. `status` is
`implemented` or `scaffold` for code groups.

## Vocabulary

| Layer | Node types |
| --- | --- |
| `frontend` | `page`, frontend `module` (feature) |
| `api` | `endpoint`, `handler` |
| `application` | `service`, `use_case`, `task`, `scheduled_job` |
| `domain` | `policy`, `event` |
| `data` | `model`, `database` |
| `infrastructure` | `queue`, `container`, backend `module` |

| Edge type | Meaning |
| --- | --- |
| `imports` | A module imports another module's public contract. |
| `calls` | A function calls another traced function. |
| `exposes` | A context's public facade exposes a use case or service. |
| `routes_to` | An endpoint is served by a handler. |
| `reads`, `writes`, `uses` | A use case or service touches a model (queries read, commands write, others use). |
| `relates_to` | A model has a foreign key to another model in the same context. |
| `references` | A model holds a soft link (UUID, no foreign key) to another context's model. |
| `stored_in` | A model is stored in the database. |
| `triggers` | A schedule triggers a task. |
| `executes` | A worker or beat container executes a task or schedule. |
| `publishes`, `consumes` | Messages flow to or from a broker or Kafka. |
| `depends_on` | A Compose service depends on another. |
| `connects_to` | Configuration connects code to a database, broker, or Kafka. |

## Confidence

| Level | Meaning | Rendering |
| --- | --- | --- |
| `verified` | Read directly from code or a framework registry (URL resolver, model registry, decorator, import). | Solid line |
| `inferred` | Derived from a convention or naming rule (CQRS file names, soft-link help text, image names, indirect calls through dependency providers). | Dashed line |
| `unknown` | Reserved for relationships whose target could not be resolved. The current generator does not emit any; unresolved calls are dropped and listed under limitations. | Dashed line |

## Changing the schema

Additive changes (a new node type, edge type, or metadata key) bump the minor version and require:
the enum in `backend/bemfarma/architecture/constants.py`, the TypeScript union in
`frontend/src/features/architecture/model/types.ts`, colors in `model/appearance.ts`, labels in
`frontend/src/shared/i18n/messages/pt-BR.json` (`docsDiagram`), and a test. Breaking changes bump
the major version together with the frontend parser.
