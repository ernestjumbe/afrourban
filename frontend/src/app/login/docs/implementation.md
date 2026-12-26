# Login implementation

## Overview

`/login` signs a visitor in with email and password, or with a passkey, and stores the resulting Django tokens in an encrypted Auth.js session cookie. The browser never talks to Django and never receives the tokens.

## Flow

1. [LoginForm](../_components/LoginForm.tsx) validates input with [LoginInputSchema](../_lib/schemas.ts) and calls a [server action](../actions.ts).
2. The action calls Auth.js `signIn` with `redirect: false`. The provider in [auth.ts](../../../auth.ts) exchanges credentials through [lib/auth/django.ts](../../../lib/auth/django.ts).
3. On success the action returns a same-site path from [getSafeRedirectPath](../_lib/redirect.ts); the form does a full navigation so the shell's session state reloads.
4. On failure Django's problem `code` is mapped to a message in [messages.ts](../_lib/messages.ts).

Passkey login adds a browser step: `getPasskeyLoginOptions` fetches a challenge, [webauthn.ts](../_lib/webauthn.ts) runs `navigator.credentials.get()`, and `loginWithPasskey` sends the assertion to the `passkey` provider.

## Error hints

`loginFailureHint` in `_lib/messages.ts` can add a second line under an error. For `invalid_credentials` it says "Asked to delete your account? The link in your deletion email restores it."

Django returns the same error for a wrong password and for an account switched off while its deletion is pending. So the hint is shown for every invalid-credentials failure, and it must never depend on knowing which one it was.

## Django endpoints used

| Step | Endpoint |
| --- | --- |
| Password login | `POST /auth/token/` |
| Passkey challenge | `POST /auth/passkey/authenticate/options/` |
| Passkey login | `POST /auth/passkey/authenticate/complete/` |
| Refresh (in the `jwt` callback) | `POST /auth/token/refresh/` |
| Logout (in the `signOut` event) | `POST /auth/logout/` |

## Session behaviour

- User identity and access-token expiry come from the claims Django embeds in the access token.
- The access token is refreshed 30 seconds before expiry. Django rotates and blacklists refresh tokens, so a rejected refresh ends the session; an unreachable Django keeps it for a later retry.
- The session cookie lasts 24 hours, matching Django's refresh-token lifetime. Only sign-in, a token refresh, a session update and sign-out write it; plain reads do not (see [session cookie writes](../../../lib/docs/architecture.md)).
- A signed-in visitor opening `/login` is redirected to the `callbackUrl` or `/`.

## Known gaps

- No account can use passkey login yet: the registration form's passkey mode never creates a WebAuthn credential (see [registration notes](../../registration/docs/implementation.md)), and local Django settings expect the WebAuthn origin `http://localhost:8000` rather than the frontend origin. Password is therefore the default tab.
- There is no page to resend a verification email, although Django exposes the endpoint. A forgotten password is handled by [/password-reset](../../password-reset/docs/implementation.md).
- Nothing in the frontend calls authenticated Django endpoints yet, so there is no helper for reading the access token from the session.
