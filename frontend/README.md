# Frontend

Next.js App Router, React, TypeScript (strict), and Tailwind CSS v3. Run everything through the root
[Makefile](../Makefile) and follow [.agents/frontend.md](../.agents/frontend.md).

```text
frontend/
  tailwind.config.ts       # Tailwind theme mapped to the design tokens
  eslint.config.mjs        # flat config adapted from .agents/templates
  src/
    app/                   # routes, layouts, and composition only
    features/<feature>/    # business capabilities: components/, hooks/, api/, model/
    shared/
      i18n/                # localization layer; messages/pt-BR.json holds all UI copy
      theme/               # tokens.css (visual source of truth) and theme.ts
      ui/                  # visual primitives without business rules
      lib/                 # genuinely shared infrastructure
```

The only implemented feature is `architecture`, the [architecture explorer](../docs/architecture-diagram.md)
at `/docs-diagram`. The catalog, cart, checkout, prescriptions, account, and orders folders are
placeholders, and there is no unit test framework yet. Create
`components/`, `hooks/`, `api/`, `model/`, and `index.ts` inside a feature only when it needs them.
Routes compose features; features depend on `shared`; `shared` imports neither features nor routes.

The browser reaches the backend only through the rewrites in `next.config.ts` (staff login and logout,
and the two explorer endpoints), which use `BACKEND_INTERNAL_URL`. Add a rewrite there when a feature
needs another endpoint, without the trailing slash in `source`, because Next.js redirects slashed paths.
