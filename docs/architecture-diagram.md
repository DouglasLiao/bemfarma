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
- **API:** `bemfarma/architecture/api/` serves the JSON in the standard response envelope. See
  [HTTP API](#http-api).
- **Page:** `frontend/src/app/docs-diagram/page.tsx` renders the `architecture` feature in
  `frontend/src/features/architecture/`, built on [React Flow](https://reactflow.dev)
  (`@xyflow/react`).

## Opening the explorer

1. Start the environment: `make up` and `make migrate`.
2. Create a staff user if you do not have one:
   `make staff-user email=you@example.com name="Your Name"` (asks for the password).
3. Open `http://localhost:3000/docs-diagram` and sign in with the staff account.

The page signs in through `/api/v1/accounts/auth/login/` and reads its data through the Next.js
server, which forwards the request and the bearer token to the backend. The tokens stay in the page's
memory, so reloading asks for the credentials again. The page does not refresh the session: the graph
stays on screen after the access token expires (5 minutes by default), but the next request that the
backend refuses returns to the sign-in form. **Sair** (sign out), a reload, or closing the page revokes
the refresh token, best effort. Non-staff users see an access message instead of the graph. The explorer is available only when `APP_DEBUG=true`, unless
`DOCS_DIAGRAM_ACCESS` says otherwise;
see [security](architecture-security.md).

## Using the explorer

- **Search** by name, id, route, description, source file, or group. Every term must match. Picking a result selects the node and centers it.
- **Filters** hide or show layers, HTTP methods, confidence levels, and groups
  (bounded contexts, platform, shared kernel, frontend, infrastructure).
- **Selection** highlights the node's direct relationships and dims the rest. The details panel shows
  the node's description, source file and line, metadata (for endpoints: authentication, rate
  limiting, parameters, schemas, and response codes), and its incoming and outgoing relationships; each relationship
  links to the other node.
- **Legend** explains colors, line styles, and confidence levels. Dashed edges are inferred.
- **Canvas controls:** zoom, fit view, reset (clears selection and filters and fits the whole graph),
  minimap on wider screens, and keyboard navigation (Tab to a node, Enter to select it).
- **Header** shows the detected stack, the schema version, and the main counts. The sidebar ends with
  the generator's known limitations.
- The page follows the system light or dark theme and disables edge animation when the system asks
  for reduced motion.

## HTTP API

Two read-only endpoints serve the committed file; nothing is analyzed at request time. They are the
backend's own routes (`http://localhost:8000`), and the Next.js server rewrites the same paths on
`http://localhost:3000`. Neither is under `/api/v1`, and neither is public: both need the access token of
an active staff user.

| Endpoint | `data` in the response |
| --- | --- |
| `GET /docs-diagram/data.json` | The whole graph, as described in the [schema](architecture-schema.md). |
| `GET /docs-diagram/metadata` | The graph without `nodes` and `edges`: version, project, vocabulary, groups, counts, and limitations. |

To call them outside the page, sign in and send the token:

```http
POST /api/v1/accounts/auth/login/
Content-Type: application/json

{"email": "staff@example.com", "password": "<password>"}
```

```http
GET /docs-diagram/metadata
Authorization: Bearer <data.access_token from the login response>
```

```json
{"detail": "success.docs_diagram_metadata_retrieved", "data": {"schemaVersion": "1.0", "stats": {}}}
```

(`data` is shortened here.) Errors use the same envelope, without `data`:

| Status | `detail` | When |
| --- | --- | --- |
| 401 | `error.not_authenticated` | No bearer token. |
| 401 | `error.auth_token_invalid`, `error.auth_token_expired` | The token is rejected or expired. |
| 403 | `error.forbidden` | The token is valid, but its user is not an active staff member. |
| 404 | `error.not_found` | The explorer is disabled; checked before the token. |
| 503 | `error.docs_diagram_unavailable` | `architecture.json` is missing or unreadable. |

Clients should check the major part of `schemaVersion` and ignore unknown metadata keys. The rest of the
backend API is described by the graph's endpoint nodes and by the
[OpenAPI document](../backend/README.md#openapi).

## Keeping the graph current

Every pull request regenerates the graph. `make ci` runs `make docs-diagram-check`, which fails
when the committed JSON differs from what the code produces. See
[maintenance](architecture-maintenance.md).

## Related documents

- [Graph schema](architecture-schema.md)
- [Discovery rules and confidence](architecture-discovery.md)
- [Security and access control](architecture-security.md)
- [Maintenance](architecture-maintenance.md)
