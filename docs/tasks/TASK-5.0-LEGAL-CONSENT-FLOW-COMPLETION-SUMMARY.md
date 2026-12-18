# TASK Frontend registration checkbox & re-accept gate — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- The Auth.js session carries `termsNeedsAcceptance`, read from the Django claim on login and refresh. A session update clears it.
- The proxy redirects flagged users to `/legal/accept?callbackUrl=…`. Legal, login, registration and API paths are exempt.
- `/legal/accept`: a page, a server action and an `AcceptForm` with a gold accept button and a sign-out button.
- `acceptTerms()` in the Django client, with one retry after a token refresh.
- Registration sends `accept_terms` and the current `terms_version`. The checkbox now links to the Terms and Privacy pages.
- `parseApiErrors` reads Problem Details `errors` and maps 409 `terms_version_outdated` to a refresh message.

## Design decisions

- The existing single consent checkbox was reused instead of adding a per-tab component.
- The session update payload is `{ termsNeedsAcceptance: false }`.

## Key files

- `frontend/src/auth.ts`, `src/proxy.ts`, `src/lib/auth/{django,terms-gate,session-token}.ts`
- `src/app/legal/accept/`
- `src/app/registration/{page.tsx,actions.ts,_lib/parse-errors.ts,_components/RegistrationForm.tsx}`

## Testing

- Unit: `tests/unit/lib/auth/terms.test.ts` and `tests/unit/registration/parse-errors.test.ts`.
- E2E: `tests/e2e/legal.spec.ts`.
- 144 unit and 22 Playwright tests pass. Lint, typecheck and build pass.
