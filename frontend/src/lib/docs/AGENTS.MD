# Shared library orientation

Shared configuration and logging live here. The adjacent Next.js proxy is documented here because it consumes the same route-prefix configuration.

## Quick reference

- Stack: TypeScript, Zod, structured console logging, Next.js request proxy.
- Entrypoints: [env.ts](../env.ts), [site-config.ts](../site-config.ts), [logging.ts](../logging.ts), [auth/django.ts](../auth/django.ts), [auth.ts](../../auth.ts), [proxy.ts](../../proxy.ts).
- Patterns: cached runtime parsing, explicit public UI configuration, request-context annotation.

## Structure

- `env.ts`: validation, cached access, reserved server settings, and test reset.
- `logging.ts`: JSON runtime-load and validation-failure events.
- `site-config.ts`: shell defaults, tagline, navigation, and reserved prefixes.
- `tag-manager.ts`: Google Tag Manager container ID, refused consent and the token check. `cookie-consent.ts`: texts and settings of the cookie banner. Both started by `components/tag-manager.tsx` ([launch steps](../../../../docs/features/google-tag-manager/launch.md)).
- `date-of-birth.ts`: date of birth rules shared by registration and the profile form, mirroring `backend/apps/profiles/age.py`.
- `members/`: the answers of the members API (server only; clients import types) and `memberPath()` for links to a member.
- `auth/django.ts`: server-only Django token, passkey, refresh, and logout calls, plus the account deletion, cancel and organization delete calls (`DjangoApiResult`).
- `auth/session-token.ts`: `getDjangoAccessToken()` reads the Django access token from the encrypted session cookie for Server Components and Actions. `peekDjangoAccessToken()` returns it only while it is valid and never refreshes.
- `auth/session-writes.ts`: keeps session reads from writing the old session cookie back over a newer one.
- `../auth.ts`: Auth.js v5 configuration (providers, token refresh, session shape).
- `../proxy.ts`: pathname and query string headers, session refresh, and the login redirect for reserved prefixes.

## Documentation

- [Architecture](architecture.md)
- [Frontend setup](../../../docs/setup.md)
- [Frontend testing](../../../docs/testing.md)

## Key concepts

- Server settings and client-safe site configuration have distinct consumers.
- The cached runtime object changes only after reset or process restart.
- Login needs `AUTH_SECRET` and `API_URL`; without the secret the proxy and `/api/auth` degrade to a signed-out public site.
- Reserved path detection matches whole path segments (`/settings`, `/settings/...`); it checks for a session, not for permissions.
- Django refresh tokens are single-use. `refreshTokens` shares one in-flight result per token within a process; multiple frontend instances can still race.
- Category navigation and reserved destination lists do not guarantee route availability.
