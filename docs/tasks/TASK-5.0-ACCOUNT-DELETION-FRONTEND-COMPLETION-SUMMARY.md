# TASK 5.0: Account Deletion Frontend: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md), FR-22 to FR-26 and FR-32, plus section 6
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 5
**Completed**: 2026-12-13 21:06:00 UTC+1

## What was implemented

- **Django client** (`frontend/src/lib/auth/django.ts`):
  - Adds `fetchAccountDeletionStatus`, `requestAccountDeletion`, `cancelAccountDeletion` and `deleteOrganization`.
  - Each returns `DjangoApiResult<T>`:
    - `ok` with data
    - `unauthorized` for a 401
    - `rejected` with the Problem Details body
    - `unavailable`, `configuration` or `rate_limited`
  - The old `postJson` now delegates to a shared `requestJson` that supports GET, POST and DELETE.
- **Access token helper** (`frontend/src/lib/auth/session-token.ts`):
  - `getDjangoAccessToken()` decodes the encrypted Auth.js cookie on the server.
  - When the token is near expiry, it reuses the proxy's cached refresh result.
- **`/settings/account`**:
  - A server page using the Auth Page recipe, with intro copy covering the grace days, the immediate sign-out and the cancel link.
  - When something blocks deletion, it lists the blockers. Each owned organization gets its own inline typed-name delete form.
  - Otherwise it shows the delete form (password plus `DELETE`).
  - Its Server Actions use `signOut` and `revalidatePath`.
- **`/account-deletion/cancel`**:
  - A public page with one "Keep my account" button.
  - It shows a generic message for an invalid or used link, and a "Log in" link after success.
- **Homepage**: shows a notice for `?notice=account-deletion-scheduled`, where the user lands after signing out.
- **Styles** (`globals.css`): `.account-*` classes, with a terracotta outline for destructive buttons (never gold) and a terracotta-tinted warning panel.

## Design decisions and deviations

- **Response schema location:** the Zod schema for Django's response lives in `django.ts` rather than in the route's `_lib/schemas.ts`. `lib/` should not import from a route, and the client validates its own responses, like the existing token calls. The input schemas stay in the route's `_lib`.
- **Constants moved out of action files:** `'use server'` files may only export async functions, so the constants are in `_lib/types.ts` and `cancel/_lib/messages.ts`.
- **No organization links (FR-23):** organization rows don't link anywhere, because the frontend has no organization pages yet. They show the name, the event counts and the delete control instead.
- **Fewer browser tests than planned:** the signed-in flows call Django from the Next.js server, which Playwright can't intercept. Browser tests cover the signed-out redirect, both cancel-page states and the homepage notice. Unit tests cover the actions, error mapping, Django client and form gating. The Phase 6 manual check covers the full flow.
- **The cancel page acts only on a button press,** so a mail scanner or link preview that opens the URL can't cancel the deletion.
- **The homepage is no longer prerendered,** because it reads `searchParams`.
- **No sub-agents:** the parallel groups were done inline, as in earlier phases.

## Key files

- `frontend/src/lib/auth/{django,session-token}.ts`
- `frontend/src/app/settings/account/`: `page.tsx`, `actions.ts`, `_lib/*`, `_components/*`, `docs/*`
- `frontend/src/app/account-deletion/cancel/`: `page.tsx`, `actions.ts`, `_lib/messages.ts`, `_components/cancel-deletion-form.tsx`
- `frontend/src/app/page.tsx`, `frontend/src/app/globals.css`
- Tests:
  - `tests/unit/settings/account-deletion.test.ts` (22)
  - `tests/unit/settings/delete-forms.test.tsx` (2)
  - `tests/unit/lib/auth/account-deletion-client.test.ts` (7)
  - `tests/e2e/account-deletion.spec.ts` (4)

## Testing

- `npm run lint` and `tsc --noEmit` are clean.
- Vitest: 142 passed.
- Playwright: 20 passed (the whole suite, including the 4 new tests).
- `next build` succeeded, listing `/settings/account` and `/account-deletion/cancel`.
