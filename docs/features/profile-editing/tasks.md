# Profile Editing Pages Tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md` does not exist in this repository).

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Run backend commands from `backend/`, frontend commands from `frontend/`.
- `FR-n` refers to a numbered requirement in the design document.
- Sub-tasks under a `**Parallel Group**` marker can be done at the same time.
  Everything else is done in the order listed.
- Reference code to copy the style of: `frontend/src/app/login/` (route folder,
  `actions.ts`, `_lib/schemas.ts`, `_components/`, `useActionState`) and
  `frontend/src/app/registration/_lib/parse-errors.ts` (Django error mapping).

### Rules for parallel groups

1. Each sub-task owns the files and folders named in it. Do not edit a file
   another sub-task in the same group owns.
2. Shared files (`lib/api/*`, `auth.ts`, `site-navigation.tsx`,
   `app/account/layout.tsx`) are only edited in Phase 1 or in integration
   sub-tasks, never inside a parallel group.
3. If a test in a group reveals a bug in shared code, record it; the
   integration sub-task after the group fixes it.

## Shared contracts

Fixed in Phase 1; Phase 2 relies on them.

### Session (`frontend/src/auth.ts`, `frontend/src/types/next-auth.d.ts`)

- `session.user` gains `username: string` (from the new `username` claim).
- The access token is **never** put on `session` sent to the browser. Server code
  reads it with `getAccessToken()` (below).
- The `jwt` callback handles `trigger === 'update'` with `{ username }` so a
  server action can call `unstable_update({ user: { username } })` after a
  username change.

### Django API client (`frontend/src/lib/api/django-client.ts`, server-only)

`getAccessToken()` (redirects to /login if no session) lives in `frontend/src/lib/api/access-token.ts`. `server-only` is not installed; files rely on `next/headers` imports and a header comment instead.

```ts
type ApiResult<T> =
  | { ok: true; status: number; data: T }
  | { ok: false; status: number; fieldErrors: Record<string, string[]>; message: string; code?: string };

djangoGet<T>(path: string, schema: z.ZodType<T>): Promise<ApiResult<T>>
djangoSend<T>(method: 'POST'|'PATCH'|'DELETE', path: string,
              body: Record<string, unknown> | FormData | null,
              schema?: z.ZodType<T>): Promise<ApiResult<T>>
```

- `401` → `redirect('/login?callbackUrl=…')`.
- `400` → parsed into `fieldErrors` (DRF dict or RFC 9457 problem with `errors`).
- `FormData` bodies are sent without a JSON `Content-Type`.

### Shared form helpers (`frontend/src/lib/forms/`)

- `image-file.ts`: `ImageFileSchema` (Zod: JPEG/PNG/WebP, ≤ 5 MB), `MAX_IMAGE_BYTES`.
- `form-state.ts`: `type FormState = { status: 'idle'|'success'|'error'; message?: string; fieldErrors?: Record<string,string[]> }`.

### Shared UI (`frontend/src/components/account/`)

- `FieldError`, `FormMessage`, `SubmitButton` (gold primary, pending state),
  `ImageUploadField` (preview + remove; props: `name`, `currentUrl`, `shape: 'circle'|'banner'|'square'`,
  `uploadAction`, `removeAction`), `IdentityHeader` (RECIPES.md §5: cover + overlapping avatar/logo + title).

---

## Tasks

### Phase 1: Foundation

**Status**: Complete
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-17 12:59:39 UTC+1
**Phase Completed**: 2026-12-17 13:08:00 UTC+1

- [x] 1.0 Backend username claim and design-doc updates
  - **Relevant Documentation:**
    - `backend/apps/users/docs/AGENTS.MD` - Users domain overview, token claims
    - `backend/apps/users/docs/architecture.md` - Auth and claims design (if present)
    - `backend/docs/AGENTS.MD` - Backend layout and conventions
    - `backend/docs/testing.md` - pytest runner
    - `docs/features/profile-editing/design.md` - Feature requirements
    - `docs/AGENTS.MD` - Project orientation
  - [x] 1.1 Update `docs/features/profile-editing/design.md`: replace "Open Questions" with these answers (password change keeps the user signed in; username is PATCH with `cooldown_active` errors; add a `username` JWT claim; `/account` redirects to `/account/profile`); change FR-21 to "show success, user stays signed in"; note the one backend change; set PATCH for username; add "Last Updated".
    - **Started**: 2026-12-17 12:59:39 UTC+1
    - **Completed**: 2026-12-17 13:00:30 UTC+1
    - **Duration**: ~1 min
    - **Notes**: Open Questions replaced by Resolved Questions; FR-21, goals and non-goals updated.
  - [x] 1.2 Add `"username": user.username` to `build_token_claims` in `backend/apps/users/claims.py`. Add a test in `backend/apps/users/tests/` asserting the access token from `POST /api/v1/auth/token/` contains `username`. Run `poetry run pytest apps/users`, `ruff check .`, `mypy .`.
    - **Started**: 2026-12-17 12:59:39 UTC+1
    - **Completed**: 2026-12-17 13:00:10 UTC+1
    - **Duration**: ~1 min
    - **Notes**: Claim added; new `apps/users/tests/test_token_claims.py`; 102 users tests pass, ruff and mypy clean.
  - [x] 1.3 Update `backend/apps/users/docs/` (claims list) and `backend/docs/api/` token docs if they enumerate claims.
    - **Started**: 2026-12-17 13:00:10 UTC+1
    - **Completed**: 2026-12-17 13:00:30 UTC+1
    - **Duration**: <1 min
    - **Notes**: Updated `backend/apps/users/docs/architecture.md`; `backend/docs/api/` does not list claims.

- [x] 2.0 Frontend server plumbing and shared UI
  - **Relevant Documentation:**
    - `frontend/src/lib/docs/AGENTS.MD` - lib module overview
    - `frontend/src/lib/docs/architecture.md` - Auth/Django integration design
    - `frontend/src/components/docs/AGENTS.MD` - Shared components
    - `frontend/docs/AGENTS.MD` - Frontend overview
    - `frontend/docs/architecture.md` - BFF, Auth.js, RSC rules
    - `frontend/docs/testing.md` - Vitest/Playwright
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` (§5) - Design 4 rules
    - `docs/features/profile-editing/design.md` - Feature requirements
  - [x] 2.1 Session: add `username` to the claims schema in `frontend/src/lib/auth/django.ts` (`decodeAccessClaims`, optional for old tokens → default `''`), carry it through `auth.ts` `jwt`/`session` callbacks and `types/next-auth.d.ts`; handle `trigger === 'update'`. Add `getAccessToken()` reading the token server-side only. Update existing unit tests in `tests/unit/lib/`.
    - **Started**: 2026-12-17 13:00:40 UTC+1
    - **Completed**: 2026-12-17 13:02:30 UTC+1
    - **Duration**: ~2 min
    - **Notes**: Username flows Django claim → `DjangoTokens` → Auth.js token → `session.user.username`; `trigger === 'update'` handled; refresh keeps the session username because SimpleJWT refresh copies stale claims. `getAccessToken()`/`readAccessToken()` live in `frontend/src/lib/api/access-token.ts` (reads the encrypted cookie with `getToken`, never exposes it). Found and fixed: the proxy wrote refreshed session cookies only to the response, so server code in the same request saw the expired token; `forwardRefreshedSessionCookie` in `src/proxy.ts` now forwards them. Tests: `tests/unit/lib/proxy-session-cookie.test.ts`, `tests/unit/lib/api/access-token.test.ts`.
  - **Parallel Group A** (after 2.1 completes):
    - [x] 2.2 Create `frontend/src/lib/api/django-client.ts` per the contract, plus `tests/unit/lib/django-client.test.ts` (mock `fetch`; cover 200, 400 DRF dict, 400 problem+json, 401 redirect, 404, FormData body, network error).
      - **Started**: 2026-12-17 13:03:00 UTC+1
      - **Completed**: 2026-12-17 13:05:00 UTC+1
      - **Duration**: ~2 min
      - **Notes**: Paths are relative to `API_URL` (`/profiles/me/`). `fieldErrors` keeps Django keys incl. `non_field_errors`; 5xx/network → 503; schema mismatch → 502.
    - [x] 2.3 Create `frontend/src/lib/forms/image-file.ts` and `form-state.ts` with tests in `tests/unit/lib/forms/`.
      - **Started**: 2026-12-17 13:03:00 UTC+1
      - **Completed**: 2026-12-17 13:04:00 UTC+1
      - **Duration**: ~1 min
      - **Notes**: Also exports `IMAGE_ACCEPT`, message constants, `formDataToStrings`, `zodFieldErrors`.
    - [x] 2.4 Create shared UI in `frontend/src/components/account/` (`FieldError`, `FormMessage`, `SubmitButton`, `ImageUploadField` as `'use client'`, `IdentityHeader` as server component) following Design 4; tests in `tests/unit/components/account/`.
      - **Started**: 2026-12-17 13:03:00 UTC+1
      - **Completed**: 2026-12-17 13:06:00 UTC+1
      - **Duration**: ~3 min
      - **Notes**: Files are kebab-case; import from `@/components/account`. Added `styles.ts` (`buttonClassName`). Plain `<img>`.
  - [x] 2.5 Account shell (after Group A): `app/account/layout.tsx` (calls `auth()`, redirects if no session, renders section nav Profile · Organizations · Settings with active state), `app/account/page.tsx` (`redirect('/account/profile')`); add "Account" link for signed-in users in `components/site-navigation.tsx` (FR-22). Add Django media host to `images.remotePatterns` in `next.config.ts` (or use `<img>` consistently — record choice in design.md).
    - **Started**: 2026-12-17 13:03:30 UTC+1
    - **Completed**: 2026-12-17 13:06:30 UTC+1
    - **Duration**: ~3 min
    - **Notes**: `app/account/{layout,page}.tsx`, `_components/AccountNav.tsx`, `_lib/sections.ts`; Account link in `site-navigation.tsx` (desktop + mobile). Chose plain `<img>`; recorded in design.md.
  - [x] 2.6 Update component docs: `frontend/src/lib/docs/architecture.md` (API client, session username), `frontend/src/components/docs/AGENTS.MD` (account components). Run `npm run lint && npm run typecheck && npm test`.
    - **Started**: 2026-12-17 13:06:30 UTC+1
    - **Completed**: 2026-12-17 13:07:30 UTC+1
    - **Duration**: ~1 min
    - **Notes**: Updated `frontend/src/lib/docs/architecture.md`, `frontend/src/components/docs/AGENTS.MD`. 173 tests, lint, typecheck pass.
  - [x] 2.7 Create `docs/tasks/TASK-1.0-PROFILE-EDITING-FOUNDATION-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-17 13:07:30 UTC+1
    - **Completed**: 2026-12-17 13:08:00 UTC+1
    - **Duration**: <1 min
    - **Notes**: `docs/tasks/TASK-1.0-PROFILE-EDITING-FOUNDATION-COMPLETION-SUMMARY.md`.

### Phase 2: Editing Pages

**Status**: Complete
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-17 13:08:30 UTC+1
**Phase Completed**: 2026-12-17 14:08:00 UTC+1

All three pages are independent and run in parallel. Each owns only its own
route folder and its own test folder.

- [x] 3.0 Build the three editing sections
  - **Relevant Documentation:**
    - `frontend/src/app/login/docs/implementation.md` - Route folder + server action pattern to copy
    - `frontend/src/app/registration/docs/implementation.md` - Django error mapping pattern
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - App Router conventions
    - `frontend/docs/architecture.md` - BFF and RSC rules
    - `backend/apps/profiles/docs/AGENTS.MD`, `backend/apps/profiles/docs/architecture.md` - Profile fields, age semantics
    - `backend/apps/organizations/docs/AGENTS.MD`, `backend/apps/organizations/docs/architecture.md` - Org invariants, branding
    - `backend/apps/users/docs/AGENTS.MD` - Username/password rules
    - `backend/docs/api/README.md` - API contracts
    - `guide/RECIPES.md` (§5), `guide/COMPONENT_GUIDE.md` - UI recipe
    - `docs/features/profile-editing/design.md` - FR-8 to FR-21
  - **Parallel Group B** (after Phase 1 completes):
    - [x] 3.1 **Profile** — owns `app/account/profile/**`, `tests/unit/account/profile/`.
      - `_lib/schemas.ts`: Zod for display_name ≤100, bio ≤500, phone ≤20, date_of_birth (`YYYY-MM-DD` or empty → `null`, not future, not >120 years); `_lib/types.ts` response schema for `GET /profiles/me/`.
      - `page.tsx` (RSC): `djangoGet('/api/v1/profiles/me/')`; on 404 show "Profile not set up" message (FR-12); render `IdentityHeader` with avatar, read-only email/age/"Self-declared" status (FR-9).
      - `actions.ts`: `updateProfile` (PATCH, only changed fields), `uploadAvatar` (validate with `ImageFileSchema`, POST FormData to `/me/avatar/`), `removeAvatar` (DELETE); each `revalidatePath('/account/profile')`.
      - `_components/ProfileForm.tsx` (`'use client'`, `useActionState`, bio character counter).
      - Unit tests for schemas and actions (mock `django-client`).
      - **Started**: 2026-12-17 13:08:30 UTC+1
      - **Completed**: 2026-12-17 13:11:00 UTC+1
      - **Duration**: ~3 min
      - **Notes**: Response schema lives in `_lib/schemas.ts`; PATCH sends all four editable fields; controlled inputs keep values after errors; 404 shows a 'not set up' message (FR-12).
    - [x] 3.2 **Organizations** — owns `app/account/organizations/**`, `tests/unit/account/organizations/`.
      - `_lib/schemas.ts`: `OrganizationInputSchema` with `.superRefine` requiring `physical_address` when `is_online_only` is false and forcing `null` when true (FR-15); `ORGANIZATION_TYPES` list mirroring `OrganizationType` in `backend/apps/organizations/models.py` (10 values + labels); response schemas for summary/detail/list.
      - `page.tsx`: list via `GET /api/v1/organizations/?owner_scope=mine&page=N` with logo, name, type chip (terracotta), Edit links, "New organization" button, prev/next pagination (FR-13).
      - `new/page.tsx` + `createOrganization` action: POST, then `redirect('/account/organizations/{id}/edit')` (FR-17).
      - `[id]/edit/page.tsx`: GET detail; if `owner_id` (verify field name in `OrganizationSummarySerializer`) ≠ `session.user.id` → `notFound()` even for staff (FR-18); 404 → `notFound()`. Logo (square) and cover (banner) `ImageUploadField`s.
      - `actions.ts`: `createOrganization`, `updateOrganization` (PATCH), `upload/removeLogo`, `upload/removeCover`; duplicate-name 400 shown on `name` (FR-16).
      - `_components/OrganizationForm.tsx` shared by create and edit; address field hidden when online-only.
      - Unit tests for schemas (address rule) and actions.
      - **Started**: 2026-12-17 13:08:30 UTC+1
      - **Completed**: 2026-12-17 13:13:00 UTC+1
      - **Duration**: ~5 min
      - **Notes**: Owner field is `owner_id`; uploads use `logo` / `cover_image`; added `OrganizationImages.tsx` client wrapper; actions echo `values`; 403 on edit → `notFound()`.
    - [x] 3.3 **Settings** — owns `app/account/settings/**`, `tests/unit/account/settings/`.
      - `_lib/schemas.ts`: username (3–30, ≥1 letter, no leading `.`, `[A-Za-z0-9_.]`), password (`old_password`, `new_password` ≥8, `new_password_confirm` must match).
      - `page.tsx`: shows `session.user.username`.
      - `actions.ts`: `changeUsername` → `PATCH /api/v1/auth/username/`; on success `unstable_update({ user: { username } })` and show next allowed change date from `next_allowed_at`; on `cooldown_active` show the backend message (FR-19). `changePassword` → `POST /api/v1/auth/password/change/`; show success, user stays signed in; reset form fields (FR-20/21).
      - `_components/UsernameForm.tsx`, `_components/PasswordForm.tsx`.
      - Unit tests for schemas and actions.
      - **Started**: 2026-12-17 13:08:30 UTC+1
      - **Completed**: 2026-12-17 13:11:30 UTC+1
      - **Duration**: ~3 min
      - **Notes**: Cooldown is a problem+json `code: cooldown_active` with an ISO date in `detail`; rewritten to a readable UTC date on `username`. Added `SettingsField.tsx`, `_lib/format.ts`.
  - [x] 3.4 Integration (after Group B): run `npm run lint && npm run typecheck && npm test && npm run build`; fix any issues recorded by Group B in shared code; check all three pages in the browser against Design 4 (dark-first, gold save buttons, serif headings).
    - **Started**: 2026-12-17 13:13:30 UTC+1
    - **Completed**: 2026-12-17 14:05:00 UTC+1
    - **Duration**: ~50 min (incl. stack start-up and browser checks)
    - **Notes**: Checked against the running local stack in the browser (sign-in redirect, profile save, org create with address error, logo upload, username change). Fixed: (1) profile page passed `validateImageFile` from a Server Component to a client component — `ImageUploadField` now defaults to it; (2) two `<h1>`s — `IdentityHeader` now renders `<h2>`; (3) org type `<select>` reset to empty after a failed submit — keyed remount; (4) media URLs pointed at the internal `backend:8000` host — added `publicMediaUrl` + `/media/[...path]` proxy route; (5) 'Current username' stale right after a change — `UsernameForm` shows the saved name. 261 unit tests, lint, typecheck and `next build` pass.
  - [x] 3.5 Create `frontend/src/app/account/docs/AGENTS.MD` and `frontend/src/app/account/docs/implementation.md` (routes, actions, API endpoints used, ownership rule); update `frontend/docs/AGENTS.MD` and `frontend/src/app/docs/AGENTS.MD` to point at them.
    - **Started**: 2026-12-17 13:20:00 UTC+1
    - **Completed**: 2026-12-17 14:07:00 UTC+1
    - **Duration**: ~5 min
    - **Notes**: Created `frontend/src/app/account/docs/{AGENTS.MD,implementation.md}`; linked from `frontend/docs/AGENTS.MD` and `frontend/src/app/docs/AGENTS.MD`; media notes in `frontend/src/lib/docs/architecture.md`.
  - [x] 3.6 Create `docs/tasks/TASK-3.0-PROFILE-EDITING-PAGES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-17 14:07:00 UTC+1
    - **Completed**: 2026-12-17 14:08:00 UTC+1
    - **Duration**: <1 min
    - **Notes**: `docs/tasks/TASK-3.0-PROFILE-EDITING-PAGES-COMPLETION-SUMMARY.md`.

### Phase 3: End-to-End Tests and Project Docs

**Status**: Complete
**Progress**: 5/5 tasks complete (100%)
**Phase Started**: 2026-12-17 14:10:00 UTC+1
**Phase Completed**: 2026-12-17 14:52:00 UTC+1

- [x] 4.0 Playwright coverage and project documentation
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD` - Test layout and helpers
    - `frontend/docs/testing.md` - Playwright setup, running against local stack
    - `frontend/docs/setup.md` - Local environment
    - `infra/docs/AGENTS.MD` - Compose stack
    - `docs/AGENTS.MD`, `docs/features.md`, `docs/architecture.md` - Project docs to update
    - `docs/features/profile-editing/design.md` - Success metrics
  - **Parallel Group C** (after Phase 2 completes; each owns one spec file):
    - [x] 4.1 `tests/e2e/account-profile.spec.ts`: signed-out redirect from `/account/profile` to `/login`; sign in, edit display name + bio, upload and remove avatar; assert no browser request goes to the Django origin (FR-4 / success metric).
      - **Started**: 2026-12-17 14:10:00 UTC+1
      - **Completed**: 2026-12-17 14:40:00 UTC+1
      - **Duration**: ~30 min (shared with 4.2/4.3)
      - **Notes**: Written directly rather than by sub-agents: the three specs share `tests/e2e/support/django.ts` (written first) and are short. Passes.
    - [x] 4.2 `tests/e2e/account-organizations.spec.ts`: create org (physical, address required error first), land on edit page, toggle online-only, upload logo; another user's org id returns 404.
      - **Started**: 2026-12-17 14:10:00 UTC+1
      - **Completed**: 2026-12-17 14:40:00 UTC+1
      - **Duration**: ~30 min (shared)
      - **Notes**: Passes; covers values kept after the address error and the owner-only 404.
    - [x] 4.3 `tests/e2e/account-settings.spec.ts`: change username (shown in page after save), second change shows cooldown error; change password then sign out and sign in with the new password.
      - **Started**: 2026-12-17 14:10:00 UTC+1
      - **Completed**: 2026-12-17 14:40:00 UTC+1
      - **Duration**: ~30 min (shared)
      - **Notes**: Passes. Also covers the wrong-current-password error.
  - [x] 4.4 Run `npm run test:e2e` against `task up`; update `docs/features.md` (profile editing shipped), `docs/AGENTS.MD`, root `AGENTS.md` "Recent Changes", and `frontend/tests/docs/AGENTS.MD` (new specs). Mark design.md "Last Updated".
    - **Started**: 2026-12-17 14:40:00 UTC+1
    - **Completed**: 2026-12-17 14:50:00 UTC+1
    - **Duration**: ~10 min
    - **Notes**: Ran against a managed dev server (port 3031) and Django on 8010: 21/21 pass. Added DEBUG-only `create_test_user` command for fresh verified users (`E2E_DJANGO_MANAGE`). Found: the local nginx gateway returns 502 for session-updating server actions (header buffer too small) — documented, not fixed (config not in this branch). Docs updated: features.md, AGENTS.md, frontend testing docs, tests AGENTS.MD, users AGENTS.MD, design.md.
  - [x] 4.5 Create `docs/tasks/TASK-4.0-PROFILE-EDITING-E2E-AND-DOCS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-17 14:50:00 UTC+1
    - **Completed**: 2026-12-17 14:52:00 UTC+1
    - **Duration**: ~2 min
    - **Notes**: `docs/tasks/TASK-4.0-PROFILE-EDITING-E2E-AND-DOCS-COMPLETION-SUMMARY.md`.

## Verification

- Backend: `cd backend && poetry run pytest && poetry run ruff check . && poetry run mypy .`
- Frontend: `cd frontend && npm run lint && npm run typecheck && npm test && npm run build`
- E2E: `task up`, then `cd frontend && npm run test:e2e`
- Manual: sign in via the browser pane, exercise each `/account` page; confirm changes in Django admin.
