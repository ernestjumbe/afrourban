# Shared library architecture

## Overview

[env.ts](../env.ts) provides runtime configuration to server routes and actions. [site-config.ts](../site-config.ts) provides client-safe presentation defaults and route prefixes. [logging.ts](../logging.ts) reports configuration lifecycle events. [api/](../api/) is the server-only client for signed-in Django calls, and [forms/](../forms/) holds client-and-server-safe form helpers. The adjacent [proxy.ts](../../proxy.ts) adds request context.

## Key design decisions

- Parse the environment with Zod once per process; `getRuntimeConfig()` caches the result, while `parseRuntimeConfig()` remains independently callable.
- Return only API/auth fields from `getReservedServerConfig()`. Despite its reserved name, registration actions already use its `apiUrl`.
- Keep shell/navigation/theme data free of environment secrets because client components import it directly.
- Log JSON events with timestamp, level, event name, and service; runtime-load logging includes mode, port, and site URL, not auth secret values.

## Component relationships

- [Root layout](../../app/layout.tsx) consumes runtime configuration.
- [Registration](../../app/registration/actions.ts) and [verification](../../app/registration/email-verification/actions.ts) actions consume the server API base URL.
- [Account settings](../../app/settings/account/actions.ts) and the [cancel action](../../app/account-deletion/cancel/actions.ts) call the deletion functions in `auth/django.ts`. Those return `DjangoApiResult<T>`: data, `unauthorized` (a `401`), `rejected` with the Problem Details body, or `unavailable` / `configuration` / `rate_limited`. Callers that need the signed-in user's token get it from `getDjangoAccessToken()` in `auth/session-token.ts`. When the token is near expiry, it reuses the proxy's cached refresh result.
- [PageShell](../../components/page-shell.tsx) obtains the menu items and passes them to the navigation. [theme.ts](../theme.ts) holds the theme names and the script that restores the saved theme.
- [auth/terms-gate.ts](../auth/terms-gate.ts) lists the paths that are exempt while `session.termsNeedsAcceptance` is true. The proxy redirects every other path to `/legal/accept?callbackUrl=<path>`.
- [instrumentation.ts](../../instrumentation.ts) removes the query string and referrer before reporting an error to Sentry, because emailed links carry one-time tokens.
- [auth/django.ts](../auth/django.ts) `acceptTerms()` posts a Terms acceptance and returns a `DjangoApiResult`. A stale version is `rejected` with status 409 and code `TERMS_VERSION_OUTDATED`.
- `legalNavigation` in [site-config.ts](../site-config.ts) feeds the footer legal links, and `socialLinks` the links to our social media profiles.
- [topics.ts](../topics.ts) decides every topic colour. `quizTopic()` takes a quiz's tags and uses the colour that staff gave its first topic. The list of tag names in it is only for a backend one release behind: remove it one release after the tag kinds are live. [quiz-tag.ts](../quiz-tag.ts) is the schema of such a tag.
- [bookmarks.ts](../bookmarks.ts) has what Django answers about a bookmark and what a bookmark action tells its button, for events and quizzes.
- [display-font.ts](../display-font.ts) `displayFontClass()` sets a heading in the text font when it has letters the headline font lacks.
- The proxy reads reserved prefixes and sets `x-afrourban-pathname` and `x-afrourban-search` (the query string), overwriting anything the browser sent. For `/account`, `/notifications`, `/saved`, or `/settings` (and their sub-paths), it sets `x-afrourban-auth-mode: reserved` on the forwarded request and, when there is no session, redirects to `/login?callbackUrl=<path>`.

## Data model

`session.user.isAdult` comes from the `age_verification` claim, which Django also recomputes on refresh. It is false without a date of birth. `session.user.mayChooseAnalytics` works the same way with 15 years: below that, the cookie banner offers no analytics. The session carries `termsNeedsAcceptance`, copied from Django's `terms_needs_acceptance` access-token claim on login and refresh. `updateSession({ termsNeedsAcceptance: false })` clears it after a successful acceptance.

Runtime configuration consists of validated mode, port, site URL, optional API URL/auth secret, and host-trust flag. Site types describe navigation links and CSS theme classes, not backend entities. See [setup](../../../docs/setup.md) for variable rules instead of copying deployment settings here.

## Patterns in use

- `resetRuntimeConfigForTests()` clears module state for [configuration tests](../../../tests/unit/lib/env.test.ts).
- Visible navigation is a category-link list; the separate reserved list overlaps Events. Neither list verifies routes.
- `pathname.startsWith(prefix)` also matches longer names sharing a prefix. It is only an extension marker, not a route-security boundary.
- **Background requests must not refresh the login.** Refresh tokens work once and two frontend copies do not share the new one, so a refresh in the background and one for a page could end the session. `/api/notifications/count` is therefore outside the proxy and uses `peekDjangoAccessToken()`; it answers `204` when the token has expired.
- The proxy excludes `/api/auth`, `/api/notifications/count`, `/api/uploads/` (Next.js keeps at most 10 MB of a body that passes the proxy, so a 10 MB image would arrive cut off), Next.js static/image paths, and favicon. It wraps Auth.js so a refreshed session cookie is persisted on the response; server components cannot write cookies, which is why refresh must happen here. `forwardRefreshedSessionCookie` also copies a refreshed session cookie into the forwarded request, so server components and actions in the same request read the new access token rather than the expired one. With no `AUTH_SECRET` it skips Auth.js and always continues.
- **Session cookie writes:** Auth.js answers every session read with a `Set-Cookie` holding the session the request carried. A prefetch answered just after a server action updated the session would put the old one back. [session-writes.ts](../auth/session-writes.ts) `withoutUnchangedSessionCookie` therefore drops that cookie in the proxy and in `GET /api/auth/*`, unless the `jwt` callback called `markSessionChanged()` (sign-in, token refresh) or the session ended. Any new code that runs Auth.js on a request and returns its cookies must use it too.
  - The cookie is no longer extended on each read. It lasts as long as the refresh token inside it, and a token refresh renews both.
  - A session update (`updateSession`) refreshes a near-expiry token first, through the shared cache, so it never writes back a refresh token another request has spent.
  - **Remaining gap:** a response that itself refreshed the tokens still writes the cookie. If it started before an update or sign-out and arrives after it, it wins. This needs a refresh (about every 30 minutes) to overlap the update.
- **Signed-in Django calls:** [access-token.ts](../api/access-token.ts) wraps `getDjangoAccessToken` from [session-token.ts](../auth/session-token.ts) and redirects to `/login?callbackUrl=<path and query>` when there is no usable session, so a search survives login. The token is never added to the session sent to the browser. [django-client.ts](../api/django-client.ts) exposes `djangoGet` and `djangoSend`, which return `ApiResult<T>` (`ok` with data, or a failure with `fieldErrors`, `message`, `code`) and redirect on 401. Paths are relative to `API_URL`, which already ends in `/api/v1` (pass `/profiles/me/`). `fieldErrors` keeps Django's field names, including `non_field_errors`.
- **Session updates:** only `updateSession` in [auth.ts](../../auth.ts), called from a server action after Django confirms the change, may edit the session. A signed-in browser can send any payload to `POST /api/auth/session` (what the client `update()` does), and Auth.js passes it to the `jwt` callback exactly as it passes one from `unstable_update`. The callback therefore ignores its `session` and `trigger` arguments; `updateSession` hands it the change through an `AsyncLocalStorage`. Do not export `unstable_update` or read that payload: Django does not enforce Terms acceptance, so the session flag is the gate.
- **Session cookie size:** the cookie holds both Django tokens, so it grows about three times as fast as one token. Node refuses requests with more than 16 KB of headers (`431`, before any of our code runs). Django therefore leaves permissions out of its tokens ([users architecture](../../../../backend/apps/users/docs/architecture.md)); a signed-in cookie is about 2.4 KB. Keep large lists out of the token and the session.
- **Session username:** `session.user.username` comes from the Django `username` claim at login. SimpleJWT refresh copies claims from the refresh token, so the refresh path keeps the session's own username, and server actions call `updateSession({ username })` after a change.
- **Media:** [media.ts](../api/media.ts) `publicMediaUrl` rewrites Django-hosted media URLs (which name the internal API host) to same-origin `/media/…`, proxied by `app/media/[...path]/route.ts` (GET only, rejects `.`/`..` segments, forwards content headers, adds `nosniff`).
- **Image uploads:** [images/](../images/) has the three steps and their messages.
  - [actions.ts](../images/actions.ts) `startImageUpload` gets the address to send to. Only an `https` address or our own `/api/uploads/images/{id}` is accepted.
  - [send.ts](../images/send.ts) `sendImage` runs in the browser. It uses `XMLHttpRequest`, because `fetch` reports no progress, and adds no headers or cookies, because the storage's CORS check would fail. It gives up after 2 minutes without progress.
  - [ready.ts](../images/ready.ts) `waitForImage` is server only. It asks every 500 ms, for up to 20 seconds.
  - [sources.ts](../images/sources.ts) `imageSources` makes `src`, `srcSet` and `sizes` for covers and quiz pictures (not for question images, which must know their real size). The widths are those of `backend/apps/images/kinds.py`, so change them together.
- **Form helpers:** [image-file.ts](../forms/image-file.ts) holds the rules for every image field (JPEG, PNG or WebP, up to 10 MB) and the hint that says so; [form-state.ts](../forms/form-state.ts) defines `FormState` and Zod/FormData helpers shared by account actions; [fields.ts](../forms/fields.ts) has the Zod fields for optional text and web links.
- [The constitution](../../../../.specify/memory/constitution.md) requires Auth.js v5 Credentials, encrypted session tokens, and server-side refresh rotation. [The manifest](../../../package.json) has no Auth.js dependency, and no integration currently implements those requirements.
