# Architecture explorer (`/docs-diagram`)

The architecture explorer is an interactive map of the BemFarma code: bounded contexts, endpoints,
handlers, services, use cases, policies, models, Celery tasks and schedules, domain events, the
database, the broker, Compose services, and the frontend pages and features, with the relationships
between them. It is generated from the source code, not drawn by hand. The decision is recorded in
[ADR 0014](adr/0014-architecture-explorer.md).

## How it works

```text
backend/  frontend/  compose.yaml
        │  static analysis (ast + FastAPI routes + SQLAlchemy mappers, no code paths executed)
        ▼
make docs-diagram ──► backend/generated/architecture.json   (versioned in git)
        │
        ▼
FastAPI: GET /docs-diagram/data.json, GET /docs-diagram/metadata   (staff bearer token)
        │  same-origin rewrite in frontend/next.config.ts
        ▼
Next.js: /docs-diagram  (React Flow canvas)
```

- **Generator:** `python -m config.cli build-architecture-graph`, implemented in
  `backend/bemfarma/architecture/`. See [discovery](architecture-discovery.md).
- **Data:** `backend/generated/architecture.json`, schema 1.0. See [schema](architecture-schema.md).
- **API:** `bemfarma/architecture/api/` serves the JSON in the standard response envelope.
- **Page:** `frontend/src/app/docs-diagram/page.tsx` renders the `architecture` feature in
  `frontend/src/features/architecture/`, built on [React Flow](https://reactflow.dev)
  (`@xyflow/react`).

## Opening the explorer

1. Start the environment: `make up` and `make migrate`.
2. Create a staff user if you do not have one:
   `make staff-user email=you@example.com name="Your Name"` (asks for the password).
3. Open `http://localhost:3000/docs-diagram` and sign in with the staff account.

The page signs in through `/api/v1/accounts/auth/login/` and reads its data through the Next.js
server, which forwards the request and the bearer token to the backend. The access token stays in the
page's memory, so reloading asks for the credentials again. Non-staff users see an access message
instead of the graph. The explorer is available only when `APP_DEBUG=true`, unless
`DOCS_DIAGRAM_ACCESS` says otherwise;
see [security](architecture-security.md).

## Using the explorer

- **Search** by name, path, file, or symbol. Picking a result selects the node and centers it.
- **Filters** hide or show layers, node types, HTTP methods, confidence levels, and groups
  (bounded contexts, platform, shared kernel, frontend, infrastructure).
- **Selection** highlights the node's direct relationships and dims the rest. The details panel shows
  the node's description, source file and line, metadata (for endpoints: authentication, rate
  limiting, parameters, schemas, and response codes), and its incoming and outgoing relationships; each relationship
  links to the other node.
- **Legend** explains colors, line styles, and confidence levels. Dashed edges are inferred.
- **Canvas controls:** zoom, fit view, reset (clears selection and filters and fits the whole graph),
  minimap on wider screens, and keyboard navigation (Tab to a node, Enter to select it).
- **Metadata view** lists the detected stack, counts, and the generator's known limitations.
- The page follows the system light or dark theme and disables edge animation when the system asks
  for reduced motion.

## Keeping the graph current

Every pull request regenerates the graph. `make ci` runs `make docs-diagram-check`, which fails
when the committed JSON differs from what the code produces. See
[maintenance](architecture-maintenance.md).

## Related documents

- [Graph schema](architecture-schema.md)
- [Discovery rules and confidence](architecture-discovery.md)
- [Security and access control](architecture-security.md)
- [Maintenance](architecture-maintenance.md)
