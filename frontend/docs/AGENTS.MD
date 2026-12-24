# Frontend orientation

The Next.js workspace owns the public site shell and registration UI, with server actions acting as the Django-facing boundary.

## Quick reference

- Stack: Next.js 16 App Router, React 19, strict TypeScript, Zod, Tailwind CSS 4.
- Entrypoints: [root layout](../src/app/layout.tsx), [homepage](../src/app/page.tsx), [registration](../src/app/registration/page.tsx).
- Patterns: server-first routes, route-local feature code, shared presentation primitives, server-side API calls.

## Structure

- `src/app/`: route composition, metadata, styles (`styles/`), fonts, and registration.
- `src/components/`: shared shell/navigation and homepage presentation.
- `src/lib/`: configuration and logging; adjacent `src/proxy.ts` adds request context.
- `src/app/api/live` and `src/app/api/health`: liveness and readiness routes.
- `src/instrumentation.ts`: optional server-side Sentry.
- `tests/`: Vitest unit tests and Chromium Playwright checks.

## Documentation

- [Architecture](architecture.md)
- [Setup](setup.md)
- [Testing](testing.md)
- [App routes](../src/app/docs/AGENTS.MD)
- [Shared libraries](../src/lib/docs/AGENTS.MD)
- [Components](../src/components/docs/AGENTS.MD)
- [Workspace README](../README.md)
- [Design system](../../guide/FRONTEND_DESIGN_SYSTEM.md), [component guide](../../guide/COMPONENT_GUIDE.md), and [page recipes](../../guide/RECIPES.md)

## Key concepts

- App Router is mandatory; keep feature components, logic, and types beside their routes.
- Client code must not call Django directly; use the Next.js BFF.
- The signed-in `/account` area edits profiles, organizations and account settings through server actions; see the [account notes](../src/app/account/docs/AGENTS.MD).
- Auth.js Credentials login, encrypted token storage, and server-side refresh are implemented in `src/auth.ts`; see the [login notes](../src/app/login/docs/implementation.md).
- Node 24 LTS (`.nvmrc`). Production config rules differ from development: see [setup](setup.md#configuration).
- Container healthchecks use `/api/live`; only the deploy smoke test uses `/api/health` ([why](architecture.md#health-routes)).
- `/stories`, `/quizzes`, `/events` and `/businesses` are placeholders that say nothing is published yet.
- The homepage intentionally has no populated listings or event directory.
