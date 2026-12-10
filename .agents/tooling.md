# Style, ESLint, and checks

## JavaScript and TypeScript

- ESLint is required for every frontend JavaScript/TypeScript workspace and must run locally and in CI through the documented Docker/Makefile workflow. Keep framework, TypeScript, React Hooks, and accessibility rules enabled; style rules supplement these presets.
- Omit statement-ending semicolons (`semi: never`) and trailing commas (`comma-dangle: never`). Prefer single quotes and two-space indentation. Semicolons required by JavaScript grammar, such as separators in classic `for` statements, remain valid; prefer syntax that avoids them when clear.
- This does not remove property-access dots, required object/import separators, or semicolons required by classic `for` statements. ASI can require a protective semicolon; prefer rewriting ambiguous expressions without compromising syntax.
- Use type-only imports where appropriate, const by default, and strict equality. Do not ignore rejected promises, hook dependencies, or type errors to make CI pass.
- ESLint detects problems and validates conventions. Any formatter must agree with `semi: false`, `trailingComma: none`, `singleQuote: true`, and `tabWidth: 2`. Avoid conflicting tooling rules.

## Lint and type-check integration

The [template](templates/eslint.config.mjs) uses flat config and `@stylistic/eslint-plugin` style rules, avoiding new dependencies on deprecated core formatting rules. It is not an active repository configuration yet. No frontend workspace currently exists, so the requirement becomes active when the frontend scaffold is created.

When creating the frontend:

1. Choose compatible Node, Next.js, TypeScript, ESLint, `eslint-config-next`, and `@stylistic/eslint-plugin` versions. Install them in the frontend workspace and record the lockfile.
2. Copy/adapt the template to `eslint.config.mjs` at that workspace root, preserving Next, TypeScript, React Hooks, and accessibility presets. Do not replace framework presets with style rules alone.
3. Enable TypeScript `strict` and choose useful typed rules such as unhandled-promise checks. Configure parser/project support before enabling them. Type checking and linting are separate checks.
4. Define lint, lint:fix, and typecheck scripts using the direct CLI (`eslint . --max-warnings=0` and `tsc --noEmit`) appropriate to the scaffold. Do not assume nonexistent scripts work.
5. Reproduce CI locally and validate configuration against real files. Disable rules only in the narrowest scope, with a concrete justification and a plan for temporary exceptions. Do not merge frontend changes with lint/type checks failing or skipped.

The dot in `eslint .` names the CLI directory; it does not add punctuation to code. The initial token files follow the documented style; integrating them into a workspace still requires validating its actual lint configuration.

## Docker and Makefile workflow

- Docker is the only supported runtime for application development and services. Define development images and service composition with Docker; do not require developers to install project runtimes directly on the host.
- The root Makefile is the canonical command interface. Provide discoverable targets for setup, lint, typecheck, tests, migrations, and service lifecycle as those capabilities are added.
- Make targets should call the relevant Docker workflow, use explicit dependencies, and avoid hidden state or destructive defaults. Document environment variables, ports, and data effects.
- Run the same documented Make targets locally and in CI. Direct commands may be used inside container definitions or for repository metadata checks, but are not supported application workflows.

The repository currently has no Docker development configuration or Makefile. These are required parts of the application scaffold, not claims about existing tooling.

## Expected checks by area

| Changed area | Validation |
| --- | --- |
| Documentation | Local links and consistency with the handoff/ADRs |
| Frontend | Lint, types, relevant tests; build when composition/configuration changes |
| Backend | Django checks, migrations for model changes, import contracts, and relevant tests |
| Inventory/payments | PostgreSQL integration, concurrency/idempotency, and financial invariants |
| Kustomize | Local overlay rendering and inspection of generated resources |

Run only existing commands appropriate to the change in a safe test environment. Distinguish completed checks from future ones; do not invent tooling to fill a checklist.

## References

- [ESLint and Next.js](https://nextjs.org/docs/app/api-reference/config/eslint)
- [ESLint Stylistic: trailing commas](https://eslint.style/rules/comma-dangle)
- [ESLint Stylistic: semicolons](https://eslint.style/rules/semi)
