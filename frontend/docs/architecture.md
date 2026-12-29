# Frontend architecture

## Overview

[Next.js configuration](../next.config.ts) selects standalone output. The workspace currently provides `/`, the signed-in lists `/quizzes`, `/events` and `/brand-spaces` with a page for each item, quiz playing at `/quizzes/attempts/[attemptId]`, `/registration`, `/registration/email-verification`, `/login`, `/settings/account` and `/account-deletion/cancel`; it has no frontend database or populated content directory.

## Key design decisions

- Use App Router and React Server Components by default, as required by the [constitution](../../.specify/memory/constitution.md). Interactive shell and form modules establish explicit client boundaries.
- Keep Django access in [registration server actions](../src/app/registration/actions.ts) and [verification server actions](../src/app/registration/email-verification/actions.ts), using server-side `API_URL`. The only Route Handlers are Auth.js (`/api/auth/*`) and the two health routes below.
- Keep runtime validation in [env.ts](../src/lib/env.ts), and content/navigation defaults in [site-config.ts](../src/lib/site-config.ts).
- Follow the canonical [design system](../../guide/FRONTEND_DESIGN_SYSTEM.md), [component patterns](../../guide/COMPONENT_GUIDE.md), and [recipes](../../guide/RECIPES.md), not a parallel design system.

## Component relationships

The [root layout](../src/app/layout.tsx) validates configuration and passes route children through the client [PageShell](../src/components/page-shell.tsx). Server-rendered children remain composed by their routes; the shell owns navigation and footer. The theme is `data-theme` on `<html>`, read and changed through [useTheme](../src/components/use-theme.ts) and restored from `localStorage` by a small [head script](../src/lib/theme.ts) before the first paint. `useTheme` restores it again on mount, because a `notFound()` in a dynamic route makes React rebuild `<html>` in the browser without running that script.

The [homepage](../src/app/page.tsx) loads the first quizzes and events for signed-in visitors and the public question of the day for everyone else, falls back to the four topics when there is nothing to play or Django is unreachable, and shows a notice for `?notice=account-deletion-scheduled`. [Account settings](../src/app/settings/account/docs/implementation.md) lets a signed-in user delete owned organizations and schedule account deletion; `/account-deletion/cancel` is the public page behind the emailed cancel link. Registration owns its form state and calls Next.js server actions, which validate inputs and Django responses with Zod. See [route architecture](../src/app/docs/architecture.md) and [registration implementation](../src/app/registration/docs/implementation.md).

## Data model

There is no persistent client-side account model. Registration uses route-local input/result types and a validated account summary from Django; see [schemas](../src/app/registration/_lib/schemas.ts) and [types](../src/app/registration/_lib/types.ts). Registration and email verification do not sign the user in; [login](../src/app/login/docs/implementation.md) creates the session. The session is an encrypted Auth.js cookie holding the Django access and refresh tokens; the browser only ever sees `id`, `email`, and `isStaff`.

## Health routes

Two routes, kept separate on purpose:

| Route | Answers | Used by | Depends on |
| --- | --- | --- | --- |
| [`/api/live`](../src/app/api/live/route.ts) | always `200 {"status":"ok"}` while the server responds | container healthchecks | nothing: no config read, no Django call |
| [`/api/health`](../src/app/api/health/route.ts) | `200 {"status":"ok"}` only if Django's `/api/v1/health/ready/` answers 200 within 3 s; otherwise `503 {"status":"unavailable"}` | the deploy smoke test before traffic switches | Django, database and cache |

Why separate: if container healthchecks used readiness, a database or backend
outage would make Docker restart healthy frontend containers in a loop, turning one
failure into two. Readiness never forwards Django's body (which names the failing
dependency). Both routes are excluded from the [proxy](../src/proxy.ts) matcher, so
probes never run Auth.js.

## Observability

[instrumentation.ts](../src/instrumentation.ts) starts Sentry on the Node.js server
only when `SENTRY_FRONTEND_DSN` is set, with no user identity, cookies or request
bodies. The site's code has no browser Sentry: a
[tag in Google Tag Manager](../../docs/features/google-tag-manager/sentry.md) loads it after
consent and reads the release from `data-release` on `<html>`. Visits go to
[Google Analytics](../../docs/features/google-tag-manager/analytics.md) and
[PostHog](../../docs/features/google-tag-manager/posthog.md) from tags in the same way. The root layout passes `RELEASE_ID` to the
footer (`Release sha-…`), so the running version is visible on every page.

## Patterns in use

- [Proxy](../src/proxy.ts) forwards pathname context, runs Auth.js so rotated refresh tokens are written back to the session cookie, and redirects signed-out visitors on `/account`, `/saved`, and `/settings` to `/login?callbackUrl=...`. Without `AUTH_SECRET` it only annotates requests.
- [Auth.js v5](../src/auth.ts) provides Credentials login (email + password, and passkey assertion) against Django through [the server-only auth client](../src/lib/auth/django.ts), with refresh rotation in the `jwt` callback and Django logout on sign-out.
- Shared configuration supplies category links, including destinations without pages. The header search opens [`/search`](../src/app/search/docs/AGENTS.MD).
- Passkey *registration* is still not a working WebAuthn flow; the [registration implementation notes](../src/app/registration/docs/implementation.md) describe the gap. Passkey *login* is implemented but has no accounts to work with until that gap is closed.
