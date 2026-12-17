# TASK 1.0–2.0: Profile editing foundation - completion summary

**Feature**: Profile editing pages - [design](../features/profile-editing/design.md), [tasks](../features/profile-editing/tasks.md)
**Phase**: 1 - Foundation

## What was implemented

- Backend: `username` claim added to issued JWTs (`backend/apps/users/claims.py`), with `apps/users/tests/test_token_claims.py`.
- Session: `session.user.username` from the claim; `jwt` callback handles `trigger === 'update'` and keeps the session username when tokens refresh.
- `frontend/src/lib/api/access-token.ts`: server-only reader for the Django access token in the encrypted session cookie.
- `frontend/src/lib/api/django-client.ts`: `djangoGet` / `djangoSend` returning `ApiResult<T>`, normalising DRF and RFC 9457 errors, redirecting on 401.
- `frontend/src/lib/forms/`: `ImageFileSchema`, `validateImageFile`, `FormState` helpers.
- `frontend/src/components/account/`: `IdentityHeader`, `AccountSection`, `ImageUploadField`, `SubmitButton`, `FormMessage`, `FieldError`.
- `/account` layout with section nav (`AccountNav`), `/account` redirecting to `/account/profile`, and an Account link in the site navigation.

## Design decisions

- **Refresh-cookie forwarding (bug found during 2.1):** Auth.js in the proxy wrote refreshed cookies only to the response, so pages and actions in the same request saw the expired token. `forwardRefreshedSessionCookie` in `src/proxy.ts` now forwards them via Next's request-header override.
- The access token is read with `getToken` on the server and is never placed on the browser-visible session.
- `server-only` is not installed; server modules rely on `next/headers` imports and header comments.
- Plain `<img>` for Django media and `blob:` previews.

## Testing

- Backend: 102 users tests pass; ruff and mypy clean.
- Frontend: 173 unit tests in 25 files pass; ESLint (`--max-warnings=0`) and `tsc --noEmit` clean.
