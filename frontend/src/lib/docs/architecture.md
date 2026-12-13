# Shared library architecture

## Overview

[env.ts](../env.ts) provides runtime configuration to server routes and actions. [site-config.ts](../site-config.ts) provides client-safe presentation defaults and route prefixes. [logging.ts](../logging.ts) reports configuration lifecycle events. The adjacent [proxy.ts](../../proxy.ts) adds request context.

## Key design decisions

- Parse the environment with Zod once per process; `getRuntimeConfig()` caches the result, while `parseRuntimeConfig()` remains independently callable.
- Return only API/auth fields from `getReservedServerConfig()`. Despite its reserved name, registration actions already use its `apiUrl`.
- Keep shell/navigation/theme data free of environment secrets because client components import it directly.
- Log JSON events with timestamp, level, event name, and service; runtime-load logging includes mode, port, and site URL, not auth secret values.

## Component relationships

- [Root layout](../../app/layout.tsx) and [homepage](../../app/page.tsx) consume runtime configuration.
- [Registration](../../app/registration/actions.ts) and [verification](../../app/registration/email-verification/actions.ts) actions consume the server API base URL.
- [Account settings](../../app/settings/account/actions.ts) and the [cancel action](../../app/account-deletion/cancel/actions.ts) call the deletion functions in `auth/django.ts`. Those return `DjangoApiResult<T>`: data, `unauthorized` (a `401`), `rejected` with the Problem Details body, or `unavailable` / `configuration` / `rate_limited`. Callers that need the signed-in user's token get it from `getDjangoAccessToken()` in `auth/session-token.ts`. When the token is near expiry, it reuses the proxy's cached refresh result.
- [PageShell](../../components/page-shell.tsx) obtains navigation and theme tokens; navigation receives those values as props.
- The proxy reads reserved prefixes and sets `x-afrourban-pathname`. For `/account`, `/saved`, or `/settings` (and their sub-paths), it sets `x-afrourban-auth-mode: reserved` on the forwarded request and, when there is no session, redirects to `/login?callbackUrl=<path>`.

## Data model

Runtime configuration consists of validated mode, port, site URL, optional API URL/auth secret, and host-trust flag. Site types describe navigation links and CSS theme classes, not backend entities. See [setup](../../../docs/setup.md) for variable rules instead of copying deployment settings here.

## Patterns in use

- `resetRuntimeConfigForTests()` clears module state for [configuration tests](../../../tests/unit/lib/env.test.ts).
- Visible navigation is a category-link list; the separate reserved list overlaps Stories and Events. Neither list verifies routes.
- `pathname.startsWith(prefix)` also matches longer names sharing a prefix. It is only an extension marker, not a route-security boundary.
- The proxy excludes `/api/auth`, Next.js static/image paths, and favicon. It wraps Auth.js so a refreshed session cookie is persisted on the response; server components cannot write cookies, which is why refresh must happen here. With no `AUTH_SECRET` it skips Auth.js and always continues.
- [The constitution](../../../../.specify/memory/constitution.md) requires Auth.js v5 Credentials, encrypted session tokens, and server-side refresh rotation. [The manifest](../../../package.json) has no Auth.js dependency, and no integration currently implements those requirements.
