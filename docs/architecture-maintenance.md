# Architecture graph maintenance

## Rule: every pull request regenerates the graph

Run `make docs-diagram` before opening or updating a pull request and commit
`backend/generated/architecture.json` with the change. `make ci` runs `make docs-diagram-check`,
which regenerates the graph in memory and fails when it differs from the committed file:

```text
architecture.json is out of date with the code. Run `make docs-diagram` and commit the result.
```

The file is a generated artifact that is versioned on purpose: the explorer works without running
the generator at request time, and the diff in each pull request shows how the architecture changed.
When the only change in the diff is the graph, review it like any other generated file: confirm the
new nodes and edges match the code change.

## Commands

| Command | What it does |
| --- | --- |
| `make docs-diagram` | Regenerates `backend/generated/architecture.json`. |
| `make docs-diagram-check` | Fails if the committed graph is out of date or invalid. Part of `make ci`. |
| `make backend-test` | Runs the generator, validation, and API tests in `bemfarma/architecture/tests/`. |
| `make frontend-lint`, `make frontend-typecheck`, `make frontend-build` | Check the explorer page. |

## When generation fails

- **Validation error** (duplicate id, dangling edge, missing source, secret, absolute path): the
  message names the node or edge. Fix the collector or the code that produced it; never edit the
  JSON by hand.
- **Repository layout error:** the command expects `compose.yaml`, `frontend/src/app`, and `backend`
  under `--repo-root`. `make docs-diagram` mounts the repository at `/repo` for this reason.
- **Unexpected new nodes:** a new module, endpoint, task, or page appears automatically. If it is
  missing, check the conventions in [discovery](architecture-discovery.md) (file names such as
  `commands.py`, `queries.py`, `policies.py`, `services.py`, `tasks.py`, and `api/routes.py`).

## Evolving the explorer

- New element types: follow "Adding a new kind of element" in [discovery](architecture-discovery.md).
- Schema changes: see [schema](architecture-schema.md#changing-the-schema).
- New user-facing copy goes in the `docsDiagram` section of
  `frontend/src/shared/i18n/messages/pt-BR.json`.
- Keep `@xyflow/react` pinned to an exact version and test the page after upgrades.
