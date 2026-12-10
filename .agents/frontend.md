# React, Next.js, and feature-based architecture

## Organization

Target structure for the future frontend; adapt the root to the scaffold:

```text
src/
  app/                       # routes, layouts, and composition
  features/
    checkout/
      components/
      hooks/
      api/
      model/                 # feature types, schemas, and pure logic
      index.ts               # public API only when needed
    catalog/
    prescriptions/
  shared/
    ui/                      # visual primitives without business rules
    lib/                     # genuinely shared infrastructure
```

- Organize by business capability, not global component/hook/service trees spanning all features.
- Routes compose features; features depend on shared; shared must not import features or app. Avoid dependency cycles and imports into another feature's internals.
- Integrate features through small public contracts or composition at the route layer. Do not create barrels mixing server-only and client exports.
- Colocate tests and styles. Keep abstractions local until real reuse justifies moving them into shared.
- Use feature-based architecture consistently: routes compose feature APIs, feature internals remain private, and shared code has no dependency on features or app routes.

## No god components or god hooks

- Give each component a cohesive visual or behavioral responsibility. Do not combine the entire checkout, uploads, payments, search, and inventory rules in one component.
- Extract presentation, forms, integration, and orchestration by responsibility. Avoid meaningless wrapper fragmentation as well.
- Hooks encapsulate specific, named React behavior, not the entire domain. Keep pure rules in ordinary functions and HTTP communication in api.
- Review components accumulating independent states, many effects, multiple workflow steps, or handlers from different domains. Line count is a review signal, not a universal quality threshold.
- Prefer explicit props and children/slot composition to many booleans that permit invalid combinations. Use discriminated unions for mutually exclusive states.

## State and effects

- Call hooks at the top level of components/hooks and enforce official hooks and dependency rules. Do not disable exhaustive-deps to hide modeling problems.
- Use functional React components and hooks only. Class components are prohibited.
- Use modern ES modules and ES2015+ JavaScript/TypeScript: prefer `const`, use `let` only for reassignment, never use `var`, and keep promises/errors explicit. Use language features where they improve clarity; avoid cleverness and unnecessary abstraction.
- Calculate derived data during rendering. Do not duplicate props or totals in state unnecessarily. Prefer local state; lift it only to the ancestor that needs it.
- Reserve effects for synchronizing external systems, with cleanup, cancellation, and race handling. User events should trigger handlers rather than indirect effects.
- Do not mutate props/state. Use stable domain keys and do not define components inside renders. Avoid index keys in reorderable lists.
- Do not add memo/useMemo/useCallback indiscriminately. Measure bottlenecks and keep rendering pure, without effects or global-state mutations.

## Next.js and communication

- Prefer Server Components for composition and server reads. Restrict `use client` to interactive islands and separate server-only modules from browser code.
- Never pass secrets, tokens, or complete models through props. Use minimal DTOs; each Server Action/Route Handler validates identity, authorization, and input.
- The backend owns business rules. Next.js may adapt the experience and transport requests without reimplementing financial confirmation or definitive authorization.
- Distinguish remote state from local UI state. If a remote-cache library is adopted, use a consistent strategy per feature with invalidation after mutations.
- Do not share private-data caches across users. Make authentication context and caching policy explicit; do not assume a Next version's defaults.
- Client validation improves UX, but prices, state eligibility, shipping, prescriptions, availability, and totals must be recalculated/validated by the backend. Handle stock conflicts and expiration in the UI.

## Typing, UX, and tests

- Enable TypeScript strict mode. Treat external data as `unknown` and validate at boundaries. Never use `any`, non-null assertions, or casts that conceal invalid data.
- Keep source code, identifiers, comments, and technical copy in English. Put all user-facing text in the localization layer; do not hardcode user-facing strings in components or feature logic.
- Use the shared internationalization layer for translations and locale selection. Use `Intl` APIs such as `Intl.NumberFormat`, `Intl.DateTimeFormat`, and `Intl.PluralRules` for locale-aware number, currency, date, time, and plural formatting. Do not hand-format these values or hardcode locale-specific separators/currency placement.
- Keep locale configuration centralized and make the user's locale explicit at formatting boundaries. Test locale-sensitive behavior with representative locales and time zones.
- Use semantic HTML, labels, keyboard support, and visible focus. Preserve WCAG AA, existing tokens, and 44px touch targets. Never communicate errors through color alone.
- Implement loading, empty, error, and success states and prevent duplicate submission. Preserve recoverable user input and announce errors accessibly.
- Test user behavior through roles/labels and critical workflows. Avoid large snapshots and assertions on internal state. Cover repeat submission, access denial, and recoverable errors where relevant.

## Practices adapted from BaseTCG

- Inspect and reuse existing BemFarma components and tokens before creating primitives. Delegate complex table cells to named feature components; keep business rules out of column callbacks.
- Design mobile first and verify widths starting at 320px. If mobile and desktop require different structures, share state/commands and separate cohesive presentations without duplicating rules or operations. Preserve SSR/hydration consistency.
- When tests need providers, create a common `src/test/test-utils` harness with isolated instances per test, cleanup, and deterministic retry/cache policies. Do not share state between cases or create divergent wrappers. The harness is not implemented yet.
- Synchronize HTTP contracts with backend OpenAPI. Once type generation is adopted, do not edit generated files or maintain competing manual DTOs. The generator has not been selected.

## References

- [React state structure](https://react.dev/learn/choosing-the-state-structure)
- [Effects and external systems](https://react.dev/learn/escape-hatches)
- [Server/Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
- [Next.js data security](https://nextjs.org/docs/app/guides/data-security)
