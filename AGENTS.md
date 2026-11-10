# BemFarma — development instructions

## Required reading

Before changing code, consult the [handoff](handoff-backend.md), the [ADR index](docs/adr/README.md), and the applicable guidelines:

- [Engineering and backend](.agents/engineering.md)
- [React, Next.js, and feature-based architecture](.agents/frontend.md)
- [Security](.agents/security.md)
- [Style, linting, and validation](.agents/tooling.md)

This file is the entry point for project instructions. Documents under `.agents/` are part of these instructions. Explicit user requests take precedence; architectural changes must be reflected in ADRs. Proposals are not accepted decisions.

## Core rules

- Keep all documentation, comments, docstrings, identifiers, and commit messages in English. Preserve official Brazilian acronyms and proper names where applicable. User-facing localization is a separate product decision.
- Preserve the modular monolith, lightweight CQRS, and bounded contexts. Do not import another module's models or bypass its services by navigating foreign keys.
- Organize the frontend by feature, keep routes thin, and give components cohesive responsibilities. Do not create god components, god hooks, or services that absorb the entire domain.
- In JS/TS, omit statement-ending semicolons and trailing commas. Preserve required syntax and safeguards against automatic semicolon insertion (ASI) ambiguity.
- Validate authorization and invariants on the server. Never trust the frontend for prices, inventory, state eligibility, identity, prescriptions, or payment confirmation.
- Never commit secrets, real personal data, real prescriptions, or credentials. Use synthetic fixtures.
- Python is the initial backend. The Go flag is preparation; do not activate missing implementations or share Django transactions through RPC.

## Working process

1. Inspect existing code and decisions before proposing abstractions or new dependencies.
2. Implement the smallest complete change that meets the request, with explicit interfaces and actionable errors.
3. Validate behavior with checks appropriate to the risk; concurrency tests use a real test PostgreSQL database, not SQLite.
4. Update documentation and ADRs when contracts or architecture change.
5. Report changes, validation, and concrete limitations. Never claim linting or tests passed unless they were run.

Do not implement hypothetical features, launch a full security audit, or apply cluster resources as a side effect of documentation work. Preserve existing work and avoid unrelated formatting.

## Git hygiene

Stage explicit paths after reviewing the diff; do not use `git add .` or `git add -A`. Commit or push only when the user explicitly requests it. Do not include secrets, generated artifacts, or unrelated files. Use concise English commit messages describing the resulting change.
