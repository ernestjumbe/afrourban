# Password reset implementation

## Flow

1. "Forgot your password?" on the password tab of `/login` opens `/password-reset`.
2. The action checks the address with Zod and calls `POST /auth/password/reset/`. The page then always shows the same message, so it never says whether an account exists.
3. The emailed link opens `/password-reset/confirm`. Opening it changes nothing, so mail scanners cannot use it up.
4. Submitting the form calls `POST /auth/password/reset/confirm/`. The member then logs in with the new password.

## States on the confirm page

| Django's answer | Page |
| --- | --- |
| Success | "Your password is changed." and "Log in" |
| `password` or `password_confirm` error | The error under its field. The form stays |
| Any other refusal, or no token | "This link no longer works." and "Get a new link" |
| Unreachable, or too many requests | "Please try again." The form stays |

## Rules

- The token is a secret. Never log it. The page sets `referrer: no-referrer`, and [instrumentation.ts](../../../instrumentation.ts) removes query strings before reporting to Sentry.
- `/password-reset` skips the Terms gate in [terms-gate.ts](../../../lib/auth/terms-gate.ts).

Tests: `tests/unit/password-reset/`, `tests/unit/lib/auth/password-reset-client.test.ts` and `tests/e2e/password-reset.spec.ts`.
