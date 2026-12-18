# Profile Editing Pages — Design Document

Last Updated: 2026-12-17


## Context

Django already exposes the APIs for editing every profile-like entity, but the
Next.js frontend has only `/login` and `/registration`. Users have no way to
edit their person profile, manage their organizations, or change their username
or password outside Django admin. This feature adds the signed-in `/account`
area that covers all of these, built only from existing APIs.

## 1. Introduction / Overview

Add authenticated editing pages under `/account` (a prefix already reserved and
protected in `frontend/src/lib/site-config.ts` and `frontend/src/proxy.ts`):

| Route | Purpose | Django API used |
|---|---|---|
| `/account` | Redirects to `/account/profile` | — |
| `/account/profile` | Edit person profile + avatar | `GET/PATCH /api/v1/profiles/me/`, `POST/DELETE /api/v1/profiles/me/avatar/` |
| `/account/organizations` | List organizations the user owns | `GET /api/v1/organizations/?owner_scope=mine` |
| `/account/organizations/new` | Create an organization | `POST /api/v1/organizations/` |
| `/account/organizations/[id]/edit` | Edit org metadata, logo, cover | `GET/PATCH /organizations/{id}/`, `POST/DELETE …/logo/`, `…/cover/` |
| `/account/settings` | Change username and password | `PATCH /api/v1/auth/username/`, `POST /api/v1/auth/password/change/` |

Methods verified against `backend/apps/users/apis.py`: username change is
`PATCH`, password change is `POST`.

## 2. Goals

1. A signed-in user can edit every field of their person profile that the API accepts.
2. A signed-in user can create, list, and edit the organizations they own, including logo and cover.
3. A signed-in user can change their username and password.
4. No browser code calls Django directly; all calls run on the Next.js server.
5. Backend changes are limited to a `username` claim on issued JWTs and a DEBUG-only `create_test_user` command for browser tests (see Technical Considerations).

## 3. User Stories

- As a member, I want to set my display name, bio and avatar so other members recognise me.
- As a member, I want to give my date of birth so my age shows as self-declared.
- As a business owner, I want to create an organization profile for my salon so it appears in the directory.
- As an organization owner, I want to update the address, type, logo and cover when my business changes.
- As a member, I want to change my username and password without contacting support.

## 4. Functional Requirements

### Shared
1. All `/account/**` routes must require a session; signed-out visitors are redirected to `/login?callbackUrl=…` (existing proxy behaviour).
2. Pages must be React Server Components that load data on the server; forms are small `'use client'` components that submit to **server actions**.
3. Server actions must validate input with Zod before calling Django, and map Django `400` field errors back to per-field messages.
4. A new server-only helper (e.g. `frontend/src/lib/api/django-client.ts`) must make authenticated requests using the access token from the Auth.js session (`auth()`); it must never be imported into client components (`import 'server-only'`).
5. On `401` the helper must treat the session as expired and redirect to `/login`; on `403`/`404` the page must show `notFound()`.
6. After a successful save, the action must call `revalidatePath` for the page and show a success message.
7. Image uploads must enforce JPEG/PNG/WebP and ≤ 5 MB on the client (for a quick message) and on the server action (authoritative), then forward as `multipart/form-data`.

### Person profile (`/account/profile`)
8. Editable: `display_name` (≤100), `bio` (≤500, live character counter), `phone_number` (≤20), `date_of_birth` (not future, not >120 years ago; can be cleared).
9. Show read-only: email, age, age verification status ("Self-declared" wording — never "Verified").
10. Avatar: upload/replace with preview, and remove.
11. `preferences` is **not** edited in this feature.
12. If the user has no profile (`404` from `/me/`), show a clear message rather than a crash.

### Organizations
13. `/account/organizations` lists the user's orgs (logo, name, type) with "Edit" links and a "New organization" action; paginate using API `next`/`previous`.
14. Create and edit share one form: `name`, `description`, `organization_type` (select of the 10 choices), `is_online_only` toggle, `physical_address`.
15. When `is_online_only` is on, the address field is hidden and sent as `null`; when off, address is required (mirror the backend rule).
16. A duplicate name for the same owner must show the backend's error on the `name` field.
17. Logo and cover upload/remove live on the edit page only (create first, then add images). After create, redirect to the edit page.
18. Owners only: if the org's `owner` is not the current user, the edit page must return `notFound()` even for staff (staff use Django admin).

### Account settings (`/account/settings`)
19. Username form: shows current username; surfaces the backend's validation and rate-limit (cool-down) errors.
20. Password form: current password, new password, confirmation (Zod checks the two match); show Django password-validator messages.
21. After a password change, show a success message; the user stays signed in (Django does not revoke tokens on password change).

### Navigation
22. Add an "Account" link to `site-navigation.tsx` for signed-in users; the account area has a section nav (Profile · Organizations · Settings).

## 5. Non-Goals

- Public/read-only profile or organization detail pages.
- Staff editing other users' organizations from the frontend.
- Deleting organizations or accounts; transferring org ownership.
- Editing `preferences`, policies, passkeys, or email address.
- Document-based age verification.
- Any backend/API change other than the `username` JWT claim.

## 6. Design Considerations

- Follow `guide/RECIPES.md` §5 "Profile or Organization Detail": cover/banner, overlapping avatar or logo, then title. The edit pages use this header with an inline "change image" control.
- Dark-first editorial style: serif section headings, uppercase tracked sans labels, gold primary "Save" button, terracotta accent for org type chip. No dashboard/SaaS styling.
- Use theme tokens from `getThemeTokens` (`input`, `border`, `cardBg`).
- One save button per form section; show field errors under inputs and a summary message at the top.
- Use `useActionState` for pending/disabled state, matching `login/_components/LoginForm.tsx`.

## 7. Technical Considerations

- **Folder layout** (colocated, matching `app/login/`):
  ```
  app/account/
    layout.tsx               section nav + auth check
    page.tsx                 hub
    profile/{page.tsx, actions.ts, _components/, _lib/schemas.ts}
    organizations/{page.tsx, new/page.tsx, [id]/edit/page.tsx, actions.ts, _components/OrganizationForm.tsx, _lib/}
    settings/{page.tsx, actions.ts, _components/, _lib/}
  ```
- **Reuse:** `auth()` from `frontend/src/auth.ts`; `getApiUrl`/fetch patterns from `frontend/src/lib/auth/django.ts`; error-parsing style from `app/registration/_lib/parse-errors.ts`; logging from `lib/logging.ts`.
- The access token must be readable server-side. Today `session()` in `auth.ts` exposes only id/email/isStaff; the helper should read the token in the server (e.g. extend the JWT→session callback server-only, or use `getToken`) without exposing it to the browser.
- Media URLs from Django are absolute. **Decision (2026-12-17):** use plain `<img>` (with an eslint exception comment) rather than `next/image`, so no `remotePatterns` config is needed and `blob:` previews work.
- **Decision (2026-12-17):** Django media URLs name the internal API host, so pages rewrite them with `publicMediaUrl` and Next.js serves them through a same-origin `/media/[...path]` proxy route. Media on other origins (e.g. object storage) is used as is.
- **Decision (2026-12-17):** the proxy forwards refreshed session cookies to the request (`forwardRefreshedSessionCookie` in `src/proxy.ts`), because server code otherwise reads the expired access token during the request that triggers a refresh.
- **Decision (2026-12-17):** Django-backed browser tests create fresh verified users with a DEBUG-only `create_test_user` management command (password on stdin), run through `E2E_DJANGO_MANAGE`. This is a second small backend addition beyond the `username` claim, test tooling only.
- Tests: Vitest for Zod schemas, error mapping and the API helper; Playwright for sign-in → edit profile → upload avatar, create → edit org, username change.
- Docs: add `frontend/src/app/account/docs/AGENTS.MD` and update `frontend/docs/AGENTS.MD`.

## 8. Success Metrics

- 100% of API-editable fields for profile, organization and account are editable from the frontend.
- Zero direct browser→Django requests (checked in Playwright network log).
- All new Vitest/Playwright tests pass and `next build` succeeds.

## 9. Resolved Questions

_Last Updated: 2026-12-17_

1. **Does password change revoke tokens?** No. `password_change` in
   `backend/apps/users/services.py` only sets the password, so the user stays
   signed in (FR-21).
2. **`/account` hub?** It redirects to `/account/profile`.
3. **Where does the current username come from?** A new `username` claim in
   `build_token_claims` (`backend/apps/users/claims.py`). SimpleJWT refresh
   copies claims from the refresh token, so the claim does not change after a
   username change. The frontend therefore keeps `username` in its own Auth.js
   token: it sets it at login, updates it with `unstable_update` after a change,
   and keeps it when tokens refresh.

## Verification

- `cd frontend && npm run lint && npm run typecheck && npm test && npm run build`
- `task up`, sign in, then exercise each page in the browser pane; confirm changes in Django admin.
- Playwright e2e for the three flows above.
