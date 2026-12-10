# BemFarma — development instructions

## Required reading

Before changing code, consult the [handoff](handoff-backend.md), the [ADR index](docs/adr/README.md), and the applicable guidelines:

- [Engineering and backend](.agents/engineering.md)
- [React, Next.js, and feature-based architecture](.agents/frontend.md)
- [Security](.agents/security.md)
- [Style, linting, and validation](.agents/tooling.md)

This file is the entry point for project instructions. Documents under `.agents/` are part of these instructions. Explicit user requests take precedence; architectural changes must be reflected in ADRs. Proposals are not accepted decisions.

## Core rules

- Keep source code, identifiers, comments, docstrings, technical documentation, and commit messages in English. Preserve official Brazilian acronyms and proper names. Put user-facing copy in the product's localization resources.
- Preserve the modular monolith, lightweight CQRS, and bounded contexts. Do not import another module's models or bypass its services by navigating foreign keys.
- Organize the frontend by feature, keep routes thin, and use functional React components. Do not use class components or create god components, god hooks, or services that absorb the entire domain.
- Use modern JavaScript/TypeScript practices. Omit statement-ending semicolons and trailing commas; preserve required syntax and safeguards against automatic semicolon insertion (ASI) ambiguity.
- Require ESLint and TypeScript checking for frontend work. Use the shared localization layer and `Intl` APIs for locale-aware formatting.
- Develop and run application workflows only through Docker and documented Makefile targets. Keep backend, frontend, shared tooling, and deployment concerns in clear, purpose-based directories. Do not invent or document commands that the repository does not provide.
- Prohibit `Any`/`any` and inline imports. Python imports belong at module scope; resolve cycles through explicit contracts and dependency direction.
- Validate authorization and invariants on the server. Never trust the frontend for prices, inventory, state eligibility, identity, prescriptions, or payment confirmation.
- Never commit secrets, real personal data, real prescriptions, or credentials. Use synthetic fixtures.
- Python is the initial backend. The Go flag is preparation; do not activate missing implementations or share database transactions through RPC.

## Working process

1. Inspect existing code and decisions before proposing abstractions or new dependencies.
2. Implement the smallest complete change that meets the request, with explicit interfaces and actionable errors.
3. Validate behavior with checks appropriate to the risk; concurrency tests use a real test PostgreSQL database, not SQLite.
4. Update documentation and ADRs when contracts or architecture change. Regenerate the architecture graph with `make docs-diagram` in every pull request and commit `backend/generated/architecture.json`; `make ci` fails when it is stale ([maintenance](docs/architecture-maintenance.md)).
5. Report changes, validation, and concrete limitations. Never claim linting or tests passed unless they were run.

Development commands must be reproducible through Docker and the repository Makefile. When the
scaffold is introduced, provide targets for setup, linting, type checking, tests, and common services;
do not treat direct host execution as the supported application workflow.

Do not implement hypothetical features, launch a full security audit, or apply cluster resources as a side effect of documentation work. Preserve existing work and avoid unrelated formatting.

## Git hygiene

Stage explicit paths after reviewing the diff; do not use `git add .` or `git add -A`. Commit or push only when the user explicitly requests it. Do not include secrets, generated artifacts, or unrelated files; the architecture graph (`backend/generated/architecture.json`) is the exception and is versioned on purpose. Use concise English commit messages describing the resulting change.
