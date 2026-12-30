# Design: Legal Pages (Wagtail) & Terms of Service Acceptance

_Last Updated: 2026-12-18_
## Context
AfroUrban has no terms of service (ToS), privacy policy or cookie policy, and it has no record of what a user agreed to. Non-developers need to be able to edit the legal text, and every ToS version a user accepts must be provable for compliance. Wagtail is added as a headless CMS for the legal pages, and a log stores each acceptance.

## 1. Overview
- A Wagtail CMS at `/cms/` lets staff edit three legal pages: Terms of Service, Privacy Policy and Cookie Policy.
- Next.js renders the content at `/legal/<slug>` through the BFF, in AfroUrban Design 4 style.
- Registration requires accepting the current ToS.
- When a new ToS version is published, users must accept it again before they continue.

## 2. Goals
1. Staff can edit, preview and publish legal pages without a deploy.
2. Every ToS acceptance is stored as an immutable audit record: user, version, time, IP and user agent.
3. No user can register without accepting the current ToS.
4. After a new ToS version goes live, every signed-in user is asked to accept it again on their next request or login.

## 3. User stories
- As a **content editor**, I edit and publish the privacy policy in Wagtail so the site updates without engineering work.
- As a **visitor**, I read `/legal/terms`, `/legal/privacy` and `/legal/cookies`, and each page shows its version and effective date.
- As a **new user**, I tick "I agree to the Terms of Service" during registration, and my acceptance is recorded.
- As an **existing user**, I see a re-accept screen after the ToS changes, and I can't continue until I accept.
- As **staff/compliance**, I look up in the Django admin which ToS version a user accepted and when.

## 4. Functional requirements
### Backend: Wagtail setup
1. Add `wagtail` (latest release that supports Django 5.1) to `backend/pyproject.toml`. Add `wagtail`, `wagtail.admin`, `wagtail.users`, `wagtail.documents`, `wagtail.images`, `wagtail.snippets`, `wagtail.sites`, `wagtail.contrib.forms`*(optional)*, `modelcluster` and `taggit` to `INSTALLED_APPS` in `config/settings/base.py`. Add `wagtail.contrib.redirects.middleware.RedirectMiddleware` only if needed; it is not required here. Set `WAGTAIL_SITE_NAME = "AfroUrban"` and `WAGTAILADMIN_BASE_URL`.
2. Mount the Wagtail admin at `/cms/` in `config/urls.py`. Do **not** mount `wagtail.urls` for public HTML serving, because delivery is headless only.
3. Only `is_staff` users with Wagtail permissions can open `/cms/`. Create a "Legal editors" group through a data migration.

### Backend: the `apps/legal` app (HackSoft layout)
4. `models.py`:
   - `LegalIndexPage(Page)` is the container under the site root. Its subpages are limited to `LegalPage` and `max_count=1`.
   - `LegalPage(Page)` has these fields: `document_type` (choices `terms`, `privacy` or `cookies`, unique among live pages), `version` (CharField, e.g. `"2026-12-01"` or `"1.2"`, required), `effective_date` (DateField), `summary_of_changes` (TextField, blank) and `body` (StreamField with heading, paragraph (RichText) and an anchored section block). `parent_page_types = ["legal.LegalIndexPage"]`.
   - Validation: when a `terms` page is published, its `version` must differ from every `TermsVersion.version` already recorded (see below).
   - `TermsVersion` (plain model, immutable) has these fields: `version` (unique), `page` (FK to LegalPage, PROTECT), `page_revision` (FK to `wagtailcore.Revision`, PROTECT), `effective_date` and `published_at`. A row is created by a `page_published` signal handler → service `terms_version_create_from_page(page=…, revision=…)` whenever a `terms` page is published with a new version. Republishing with the same version is treated as a typo fix: no new row is created and users are not asked to re-accept.
   - `TermsAcceptance` (append-only) has these fields: `user` (FK, CASCADE), `terms_version` (FK, PROTECT), `accepted_at` (auto), `ip_address` (GenericIPAddressField, null), `user_agent` (CharField 512, blank) and `source` (choices `registration` or `reaccept`). It has a unique constraint on (`user`, `terms_version`).
5. `selectors.py`: `terms_version_current()` returns the latest `TermsVersion` by `published_at`, or None. `legal_page_get_live(*, document_type)`. `user_terms_status(*, user)` returns `{current_version, accepted_version, accepted_at, needs_acceptance}`.
6. `services.py`: `terms_accept(*, user, terms_version, ip, user_agent, source)` is idempotent and logs the structlog event `terms_accepted`. Also `terms_version_create_from_page`.
7. APIs (`apis.py`, `urls.py`, registered in `config/urls.py` under `legal/`):
   - `GET /api/v1/legal/pages/<document_type>/` (public, AllowAny) returns `{title, document_type, version, effective_date, summary_of_changes, last_published_at, body: [blocks]}`. RichText is rendered to HTML with `wagtail.rich_text.expand_db_html`. It returns 404 when no live page exists.
   - `GET /api/v1/legal/terms/status/` (authenticated) returns the output of `user_terms_status`.
   - `POST /api/v1/legal/terms/accept/` (authenticated) takes `{version}`. It must equal the current version; otherwise it returns 409 `terms_version_outdated`. It returns 201 with the acceptance.
   - All endpoints are tagged in the public schema and use the existing `config/exceptions.py` error format.
8. Registration: add `accept_terms: bool` (required, must be true) and `terms_version: str` (must match the current version) to `RegisterInputSerializer` (`apps/users/serializers.py:158`). `RegisterApi` passes the request IP and user agent along. `user_create` (`apps/users/services.py:245`) calls `terms_accept(..., source="registration")` inside the same transaction. If no `TermsVersion` exists yet, for example on a fresh dev database, registration is allowed and `accept_terms` is ignored. This behaviour is behind the setting `LEGAL_REQUIRE_TERMS_ON_REGISTRATION` (default True; when no version exists the check is skipped).
9. Re-acceptance signal: add the claim `terms_needs_acceptance: bool` in `apps/users/claims.build_token_claims`, so the frontend knows at login and on refresh. The backend does **not** block other API calls in this version (the frontend gate enforces re-acceptance; see Non-goals).
10. Django admin: read-only `TermsAcceptance` (searchable by user email, filterable by version), and read-only `TermsVersion`. Add an inline on the user admin that shows the acceptance history.
11. Data migration or management command `legal_bootstrap` creates `LegalIndexPage` and three draft `LegalPage`s with placeholder text so editors have a starting point.

### Frontend (Next.js App Router, BFF)
12. `frontend/src/app/legal/[slug]/page.tsx` (server component): `slug ∈ {terms, privacy, cookies}` maps to `document_type`. It fetches server-side from Django and validates with a Zod schema (colocated `schema.ts`). It renders the content with the closest editorial recipe in `guide/RECIPES.md` (serif headings, gold trim, version and effective-date meta line). It returns `notFound()` on a 404. It uses `revalidate` of 300 s, and the rich-text HTML is sanitised before rendering.
13. Footer links to the three pages in the root layout.
14. Registration (`frontend/src/app/registration`): add a required checkbox, "I agree to the [Terms of Service] and acknowledge the [Privacy Policy]", with links that open in a new tab. The current version comes from the server (the page fetches `/legal/pages/terms/`) and is sent as `terms_version`. Zod requires `accept_terms === true`. Show the 409 outdated-version message with a refresh prompt.
15. Re-accept gate: the Auth.js session exposes `termsNeedsAcceptance` from the JWT claim. A server-side check in the authenticated layout (or middleware) redirects to `/legal/accept` when it is true. `/legal/accept` shows the summary of changes, a link to the full terms and an "Accept" button that calls a server action → BFF → `POST /legal/terms/accept/`. After a 201 it triggers a session update or refresh so the claim clears, then redirects back to `callbackUrl`. A "Sign out" option is also available.

## 5. Non-goals
- A cookie consent banner or consent-category management. Only the cookie *policy* page is in scope.
- Tracking acceptance of the privacy or cookie policies.
- Server-side enforcement that blocks every API call for users who have not re-accepted (frontend gate only in this version).
- Multi-language or localized legal pages.
- Using Wagtail for any non-legal content, or serving Wagtail HTML pages.
- Emailing users when the ToS changes.

## 6. Design considerations
- Follow `guide/FRONTEND_DESIGN_SYSTEM.md`: dark-first editorial style, serif narrative headings, uppercase tracked meta ("VERSION 1.2 · EFFECTIVE 1 DEC 2026") and a gold primary "Accept" button. Readable measure for long text, and an optional table of contents built from anchored sections.
- The accept page is calm and has no dark patterns. The user can still sign out.

## 7. Technical considerations
- Wagtail tables and migrations share the existing database. The test settings (SQLite) must run Wagtail migrations, and `pytest` stays fast.
- Wagtail has its own image and document models. Use the existing `MEDIA_ROOT`, and no image blocks are needed at first.
- `/cms/` needs static files: run `collectstatic` in the production image (`infra/`) and check the Dockerfile.
- Signal handler: `wagtail.signals.page_published`. Keep the logic in the service so it can be tested.
- The IP comes from `REMOTE_ADDR`, or `X-Forwarded-For` only if a trusted proxy is configured. Reuse any existing helper if present, otherwise add `apps/legal/utils.get_client_ip`.
- The JWT claim is stale until the next refresh. The re-accept flow forces a refresh after acceptance, and the status endpoint is the source of truth.
- mypy/ruff: Wagtail is untyped, and `import-untyped` is already disabled.
- Docs: add `backend/apps/legal/docs/AGENTS.MD` and update the root `AGENTS.md` and `backend/docs/api/`.

## 8. Success metrics
- 100 % of users registered after launch have a `TermsAcceptance` row.
- Within 30 days of a new ToS version, at least 95 % of active users have accepted it.
- Editors publish legal updates with zero engineering deploys.
- No production legal page returns a 404.

## 9. Open questions
- What should the version label format be: a date (`2026-12-01`) or semver? The default is a free text label that is unique.
- Should existing users (registered before launch) be asked to accept at their next login? The default is yes, because the first published version triggers `needs_acceptance` for everyone.
- Is legal or counsel review of the placeholder text needed before launch?

## Verification
- `task test:backend`: unit tests for the selectors and services (status, idempotent accept, 409 outdated version, version created only on a new label), API tests for registration with and without `accept_terms`, and a signal test that publishes a page revision.
- `task lint:backend` and `task typecheck:backend`.
- Manual: `task up`, open `/cms/`, publish Terms v1, register in the frontend (the checkbox is required), publish v2, log in again (redirect to `/legal/accept`), accept, then check the history in the Django admin.
- Frontend: Vitest for the Zod schemas, Playwright for registration with the checkbox and the re-accept redirect, and `next build`.

## 10. Implementation decisions

_Last Updated: 2026-12-18_

- **Wagtail 7, not the latest.** Wagtail 8 requires Django ≥ 5.2, and the project pins
  Django 5.1.2. `pyproject.toml` pins `wagtail = "^7.0"`. Upgrading Django will
  unlock Wagtail 8.
- **Wagtail stays out of the API schema.** A drf-spectacular preprocessing hook
  drops Wagtail's internal `/cms/api/` views. `/api/v1/legal/pages/` is
  classified as public in `config/api_schema.py`.
- **Refresh recomputes the claim (FR-9).** SimpleJWT copies refresh-token claims
  into new access tokens, so `CustomTokenRefreshSerializer` recomputes
  `terms_needs_acceptance` on every refresh. Without it, the re-accept flow could
  not clear the flag until the next full login.
- **Session update after acceptance (FR-15).** The accept server action calls
  `updateSession({ termsNeedsAcceptance: false })` (`frontend/src/auth.ts`) after
  Django returns 201, instead of spending the refresh token on a forced refresh.
  A payload the browser posts to `/api/auth/session` is ignored, because it could
  otherwise clear the flag without an acceptance.
- **Registration checkbox (FR-14).** The registration form already had one shared
  consent checkbox. It was relabelled with links to the Terms and Privacy pages
  and now sends `accept_terms` and `terms_version`. The frontend error parser was
  fixed to read Django's Problem Details `errors` object, so `accept_terms`
  errors and the 409 `terms_version_outdated` reach the user.
- **Version label reuse.** Publishing a Terms page with an *older* recorded label
  is rejected in `LegalPage.clean()`. Keeping the current label is allowed and
  asks no one to re-accept.
- **Editor permissions.** Migration `0002` creates the "Legal editors" group with
  Wagtail admin access. `legal_bootstrap` grants it add, change and publish on
  the legal index page, because that page does not exist when migrations run.
- **Legal pages on request.** `/legal/[slug]` is rendered on every request, with
  the text cached for five minutes. It was prerendered at first, but the image is
  built without Django, so every release started with 404s.
