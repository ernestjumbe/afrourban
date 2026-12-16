# Frontend architecture

## Overview

[Next.js configuration](../next.config.ts) selects standalone output. The workspace currently provides `/`, `/registration`, `/registration/email-verification`, `/login`, `/settings/account` and `/account-deletion/cancel`; it has no frontend database or populated content directory.

## Key design decisions

- Use App Router and React Server Components by default, as required by the [constitution](../../.specify/memory/constitution.md). Interactive shell and form modules establish explicit client boundaries.
- Keep Django access in [registration server actions](../src/app/registration/actions.ts) and [verification server actions](../src/app/registration/email-verification/actions.ts), using server-side `API_URL`. There is no general `/api` Route Handler implementation yet.
- Keep runtime validation in [env.ts](../src/lib/env.ts), and content/navigation defaults in [site-config.ts](../src/lib/site-config.ts).
- Follow canonical [Design 4 guidance](../../guide/FRONTEND_DESIGN_SYSTEM.md), [component patterns](../../guide/COMPONENT_GUIDE.md), and [recipes](../../guide/RECIPES.md), not a parallel design system.

## Component relationships

The [root layout](../src/app/layout.tsx) validates configuration and passes route children through the client [PageShell](../src/components/page-shell.tsx). Server-rendered children remain composed by their routes; the shell owns theme state, navigation, and footer.

The [homepage](../src/app/page.tsx) supplies copy to presentation modules without fetching backend content, and shows a notice for `?notice=account-deletion-scheduled`. [Account settings](../src/app/settings/account/docs/implementation.md) lets a signed-in user delete owned organizations and schedule account deletion; `/account-deletion/cancel` is the public page behind the emailed cancel link. Registration owns its form state and calls Next.js server actions, which validate inputs and Django responses with Zod. See [route architecture](../src/app/docs/architecture.md) and [registration implementation](../src/app/registration/docs/implementation.md).

## Data model

There is no persistent client-side account model. Registration uses route-local input/result types and a validated account summary from Django; see [schemas](../src/app/registration/_lib/schemas.ts) and [types](../src/app/registration/_lib/types.ts). Registration and email verification do not sign the user in; [login](../src/app/login/docs/implementation.md) creates the session. The session is an encrypted Auth.js cookie holding the Django access and refresh tokens; the browser only ever sees `id`, `email`, and `isStaff`.

## Patterns in use

- [Proxy](../src/proxy.ts) forwards pathname context, runs Auth.js so rotated refresh tokens are written back to the session cookie, and redirects signed-out visitors on `/account`, `/saved`, and `/settings` to `/login?callbackUrl=...`. Without `AUTH_SECRET` it only annotates requests.
- [Auth.js v5](../src/auth.ts) provides Credentials login (email + password, and passkey assertion) against Django through [the server-only auth client](../src/lib/auth/django.ts), with refresh rotation in the `jwt` callback and Django logout on sign-out.
- Shared configuration supplies category links, including destinations without pages. Search and newsletter controls are presentation only.
- Passkey *registration* is still not a working WebAuthn flow; the [registration implementation notes](../src/app/registration/docs/implementation.md) describe the gap. Passkey *login* is implemented but has no accounts to work with until that gap is closed.
