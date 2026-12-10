# Architecture explorer security

The graph describes the internals of the system: routes, permissions, models, and infrastructure. It
is documentation for developers, not a public page.

## Access control

| Setting | Values | Default |
| --- | --- | --- |
| `DOCS_DIAGRAM_ACCESS` | `staff`: active staff users only. `disabled`: the endpoints answer 404. | `staff` when `APP_DEBUG=true`, otherwise `disabled` |

- The endpoints accept only JWT access tokens (`Authorization: Bearer`) of active staff users. No
  cookie is involved, so there is no CSRF surface. The explorer page signs staff in with the regular
  login endpoint (rate limited) and keeps the access token in memory only, never in storage.
- Authorization is decided only by the backend (`bemfarma/architecture/api/dependencies.py`). The
  Next.js page has no access logic of its own; it forwards the request and the token through the
  same-origin rewrites in `frontend/next.config.ts`, and shows the error code the backend returns.
- Responses use the standard envelope: `success.docs_diagram_retrieved`,
  `success.docs_diagram_metadata_retrieved`, `error.not_authenticated` (anonymous, 401), `error.auth_token_invalid` and
  `error.auth_token_expired` (401),
  `error.forbidden` (authenticated but not staff, 403), `error.not_found` (disabled, 404), and
  `error.docs_diagram_unavailable` (the JSON is missing or invalid, 503).
- An unsupported `DOCS_DIAGRAM_ACCESS` value stops startup with a settings validation error.
- The page sets `robots: noindex`.

## What the graph never contains

`validation.py` runs before the file is written and in `--check`; generation fails if any rule is
broken.

- **Secrets and environment values.** The generator reads setting and environment variable *names*
  only. Values of `JWT_SIGNING_KEY`, `POSTGRES_PASSWORD`, `REDIS_URL`, `REDIS_CACHE_URL`, and
  `KAFKA_BOOTSTRAP_SERVERS` are loaded in memory solely to assert that none of them appears in the
  output. Compose `environment` and `env_file` entries are ignored. The broker node records only the
  URL scheme.
- **Secret-like patterns:** private key headers, credentials embedded in URLs, AWS access key ids,
  and `password=`/`token=` style assignments.
- **Absolute paths.** Every source reference is relative to the repository root.
- **HTML.** Labels, descriptions, and metadata are plain text; React renders them as text, never with
  `dangerouslySetInnerHTML`.
- **Data.** The generator does not query the database, so no record content can leak.

## Operational notes

- The generator runs in a throwaway container with the repository mounted read-only
  (`make docs-diagram`), and only writes `backend/generated/architecture.json`.
- `BACKEND_INTERNAL_URL` (default `http://backend:8000`) is read by Next.js when the server starts
  or the app is built; it must point to a backend on a private network.
- Enabling the explorer outside local development is an explicit decision: set
  `DOCS_DIAGRAM_ACCESS=staff` and keep staff accounts limited.
