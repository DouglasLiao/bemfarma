# Architecture explorer security

The graph describes the internals of the system: routes, permissions, models, and infrastructure. It
is documentation for developers, not a public page.

## Access control

| Setting | Values | Default |
| --- | --- | --- |
| `DOCS_DIAGRAM_ACCESS` | `staff`: active staff users only. `disabled`: the endpoints answer 404. | `staff` when `APP_DEBUG=true`, otherwise `disabled` |

- The endpoints accept only JWT access tokens (`Authorization: Bearer`) of active staff users. No
  cookie is involved, so there is no CSRF surface. The explorer page signs staff in with the regular
  login endpoint (rate limited) and keeps the access and refresh tokens in memory only, never in
  storage. Signing out, leaving the page, or a rejected token drops them and revokes the refresh token
  through the logout endpoint. Revocation is best effort: if that request fails, the refresh token
  stays valid on the server until it expires (`JWT_REFRESH_TOKEN_TTL_SECONDS`, default 7 days).
- Authorization is decided only by the backend: `bemfarma/architecture/api/dependencies.py` checks the
  access mode first and then requires the platform's `StaffSubject`, the same dependency that protects
  the staff routes of inventory and pricing (ADR 0015). The
  Next.js page has no access logic of its own; it forwards the request and the token through the
  same-origin rewrites in `frontend/next.config.ts`, and shows the error code the backend returns.
- Responses use the standard envelope: `success.docs_diagram_retrieved`,
  `success.docs_diagram_metadata_retrieved`, `error.not_authenticated` (anonymous, 401), `error.auth_token_invalid` and
  `error.auth_token_expired` (401),
  `error.forbidden` (authenticated but not staff, 403), `error.not_found` (disabled, 404), and
  `error.docs_diagram_unavailable` (the JSON is missing or invalid, 503).
- An unsupported `DOCS_DIAGRAM_ACCESS` value stops startup with a settings validation error.
- The page sets `robots: noindex`.

## Related surface: OpenAPI

FastAPI publishes the API contract at `/api/openapi.json` and Swagger UI at `/api/docs` on the backend
port. Both exist only when `APP_DEBUG=true`, **need no sign-in**, and do not follow
`DOCS_DIAGRAM_ACCESS`. They list every route, including the staff ones and `/docs-diagram`, but
calling a protected route still requires a token. Compose publishes the backend port on every host
interface, so a machine running `make up` with debug on shows the contract to its network. Keep
`APP_DEBUG=false` anywhere else.

## What the graph never contains

`validation.py` runs before the file is written and in `--check`; generation fails if any rule is
broken.

- **Secrets and environment values.** The generator reads setting and environment variable *names*
  only. Values of `JWT_SIGNING_KEY`, `POSTGRES_PASSWORD`, `REDIS_URL`, `REDIS_CACHE_URL`, and
  `KAFKA_BOOTSTRAP_SERVERS` are loaded in memory solely to assert that none of them appears in the
  output. Compose `environment` and `env_file` entries are ignored. The broker node comes from the Redis
  service in `compose.yaml`, not from `REDIS_URL`, so the graph is the same in every environment.
- **Secret-like patterns:** private key headers, credentials embedded in URLs, AWS access key ids,
  and `password=`/`token=` style assignments.
- **Absolute paths.** Every source reference is relative to the repository root.
- **HTML.** Labels, descriptions, and metadata are plain text; React renders them as text, never with
  `dangerouslySetInnerHTML`.
- **Data.** The generator does not query the database, so no record content can leak.

## Operational notes

- The API code (`bemfarma.architecture.api`) cannot import the generator; an import-linter contract
  enforces it, so the web process never analyzes the repository.
- The generator runs in a throwaway container with the repository mounted read-only
  (`make docs-diagram`), and only writes `backend/generated/architecture.json`.
- `BACKEND_INTERNAL_URL` (default `http://backend:8000`) is read by Next.js when the server starts
  or the app is built; it must point to a backend on a private network.
- Enabling the explorer outside local development is an explicit decision: set
  `DOCS_DIAGRAM_ACCESS=staff` and keep staff accounts limited.
