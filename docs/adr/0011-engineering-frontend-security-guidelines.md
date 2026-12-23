# ADR 0011: Engineering, feature-based frontend, and security guidelines

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

The project needs persistent implementation instructions. The BaseTCG reference in `/home/doug/Work/.agents` contains useful practices but uses a different stack and data boundaries.

## Decision

Keep root `AGENTS.md` as the entry point and `.agents/` documents for engineering, frontend, security, and tooling. Organize the frontend by feature with thin routes, cohesive components, public contracts, and separation of presentation, integration, and pure rules. Avoid god components/hooks. Apply server authorization, data minimization, and upload/financial integration protections.

Interpret the requested JS/TS style as no statement-ending semicolons or trailing commas, preserving required syntax and ASI safety. Supply an ESLint flat config template for scaffold integration without claiming lint is active.

Use BaseTCG as a reference and record adaptations in `.agents/reference-review.md`, preserving Django/Next.js, BemFarma tokens, UUID identifiers, and current module-boundary decisions. Keep documentation, comments, docstrings, identifiers, and commit messages in English, retaining official Brazilian acronyms and proper names. Stage explicit reviewed paths and commit/push only when explicitly requested.

## Alternatives considered

Copying the entire BaseTCG directory would introduce conflicts in stack, FKs, tooling, commands, and infrastructure. One large instructions file would hinder focused reading. Rigid line limits do not guarantee cohesion and can merely move complexity into hooks. Mixed-language technical documents and comments complicate consistency.

## Consequences

Instructions are local and independent of Work. Automated checks will be integrated as the scaffold becomes available. Documentation does not implicitly select libraries, CI, cloud, or protocols. Guidelines do not replace tests or constitute a completed security audit. English filenames and updated links keep records consistently discoverable.

## Implementation status

Guidelines, comparison, and ESLint template exist. Documents/comments have been translated to English and ADR filenames updated. The frontend scaffold has a package.json with a lockfile and an active ESLint configuration adapted from the template; the backend scaffold uses ruff, strict mypy, and import-linter. Remote CI is not configured, and features are not implemented. Backend authentication is implemented: JWT access tokens, rotating revocable refresh tokens with reuse detection, rate-limited credential endpoints, and coded authentication errors (`backend/README.md`, Authentication). Roles and staff permissions are not implemented yet.

Amended on 2026-12-22: a staff flag now exists. `StaffSubject` ([ADR 0015](0015-fastapi-sqlalchemy-migration.md), amendment of 2026-12-22) restricts the inventory staff routes, the pricing staff routes, and the architecture explorer to active staff users. Distinct roles, such as store owner and pharmacist, are still not implemented. The first frontend feature is the architecture explorer ([ADR 0014](0014-architecture-explorer.md)).
