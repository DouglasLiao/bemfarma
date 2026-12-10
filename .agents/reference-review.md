# Comparison with BaseTCG rules

Reference inspected on 2026-11-09: `/home/doug/Work/.agents/rules/` and `/home/doug/Work/AGENTS.md`. It contains 13 development-rule documents, not independent executor-agent profiles. A `plugins/tcg-mcp` directory also exists; the plugin was not installed, executed, or copied.

The reference was read only; no BaseTCG files were changed. Another project's specific rules do not become global BemFarma instructions.

| Source rule | Application to BemFarma |
| --- | --- |
| frontend-architecture | Vertical features, thin routes, and presentation/state separation; retain App Router instead of React Router/Vite |
| frontend-code-standards | Typing, colocated tests, and semantic selectors; use size as a review signal rather than a rigid quota; effects/memoization only as needed |
| frontend-components-and-tables | Reuse primitives and extract complex cells; do not assume components or libraries already exist |
| frontend-design-system | Reuse BemFarma tokens and Heroicons; do not import Ocean Amber or BaseTCG visual dependencies |
| mobile-first | Progressive layouts, 320px, 44px targets, and separate presentations where needed with shared logic |
| backend-architecture | Isolated contexts, public APIs, configuration, and logs; retain FastAPI/SQLAlchemy (ADR 0015), Celery/Redis, and outbox |
| backend-code-standards | Typing, contracts, and domain errors; keep the context anatomy instead of six generic SQLAlchemy layers |
| backend-database | UUIDs, timestamps, and N+1 prevention; use module-owned schemas and cross-context soft links under ADR 0013 |
| integration-and-testing | Synchronize HTTP contracts and isolate tests through a shared harness; do not assume Orval/Jest or arbitrary coverage targets |
| development-workflow-and-commands | Document real commands and check working directories; do not copy targets, ports, example credentials, or BaseTCG services |
| act-pipeline | Validate CI when it exists; do not require missing Act/Docker/workflows for documentation tasks |
| devops-and-cloud-infrastructure | Environment configuration, separate secrets, and Kustomize rendering; do not assume AWS, Skaffold, or three approved environments |
| security-and-anti-bot | Object authorization, secrets, and rate limits; do not treat robots.txt, navigator.webdriver, or honeypots as authorization/payment controls |

Use the shared localization layer and `Intl` APIs for user-facing text and locale-sensitive formatting. Do not impose arbitrary line limits, a blanket ban on table-cell JSX, global stores, a frontend event bus, CAPTCHA, or a specific cloud without a need and a BemFarma decision. BaseTCG credentials, paths, and commands are not project defaults.

The effective instructions are in the [local index](README.md) and [AGENTS.md](../AGENTS.md). Future BemFarma development does not depend on reading the Work directory.
