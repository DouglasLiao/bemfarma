# Project guidelines

The entry point is [AGENTS.md](../AGENTS.md). This directory contains BemFarma-specific instructions, not installed skills or autonomous processes.

| Document | Scope |
| --- | --- |
| [engineering.md](engineering.md) | Principles, backend, data, and tests |
| [frontend.md](frontend.md) | React/Next.js, feature architecture, localization, and components |
| [security.md](security.md) | Authorization, sensitive data, uploads, and integrations |
| [reference-review.md](reference-review.md) | Comparison with and adaptations from BaseTCG |
| [tooling.md](tooling.md) | JS/TS style, ESLint, Docker/Makefile workflows, and checks |
| [templates/eslint.config.mjs](templates/eslint.config.mjs) | Flat config template that `frontend/eslint.config.mjs` is adapted from |

These are development guidelines. The backend and frontend scaffold, Docker development environment, and root Makefile exist; remote CI is not configured. ESLint is active in `frontend/eslint.config.mjs`, adapted from the template.

Keep source code, identifiers, comments, docstrings, technical documents, and commit messages in English. Put user-facing text in localization resources. Retain official acronyms such as CPF, PMC, ANVISA, and SNGPC.
