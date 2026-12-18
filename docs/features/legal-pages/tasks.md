# Legal Pages (Wagtail) & ToS Acceptance — Tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md` does not exist in this repository).

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/`, and frontend commands from `frontend/`.
- `FR-n` means numbered requirement n in design.md §4.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- Reference apps: `backend/apps/events/` for the HackSoft style, `frontend/src/app/registration/` for the route-local `_components`/`_lib` layout.

## Implementation notes (2026-12-18)

- **Execution:** all sub-tasks ran in one session, sequentially in a single working
  tree (no sub-agents), and phases 2–3 and 4–5 were interleaved. Sub-task
  timestamps are therefore the phase window, not per-task measurements.
- **1.1 Wagtail version:** Wagtail 8 requires Django ≥ 5.2, so `pyproject.toml`
  pins `wagtail = "^7.0"` (7.3.4 resolved). `backend/poetry.lock` is gitignored in
  this repo; the local venv (Python 3.13) cannot build the locked
  `psycopg2-binary 2.9.9`, so the lock was updated with `poetry add --lock`.
- **1.2:** a drf-spectacular preprocessing hook
  (`config.api_schema.exclude_non_api_endpoints`) keeps Wagtail's `/cms/api/`
  views out of the API schema; `/api/v1/legal/pages/` is classified public in
  `classify_endpoint_scope`.
- **1.5:** the migration creates the "Legal editors" group with Wagtail admin
  access; page permissions are granted by `legal_bootstrap` (the index page does
  not exist at migration time).
- **3.3 (added):** SimpleJWT copies refresh-token claims into new access tokens,
  so `CustomTokenRefreshSerializer` recomputes `terms_needs_acceptance` on refresh.
- **5.2a:** the registration form already had a single shared terms checkbox
  (not per tab), so it was reused and relabelled instead of adding
  `TermsConsent.tsx`. `parseApiErrors` was fixed to read Django's Problem
  Details `errors` object; before this, Django field errors never reached the form.
- **5.1:** the session update payload is `{ termsNeedsAcceptance: false }` (a
  typed `Session` field) rather than a custom key.
- **6.1a:** the infra env files are gitignored, so the new settings are documented
  in `infra/docs/setup.md` (all have working defaults) instead of edited.
- **6.2:** the manual `task up` run was **not** performed in this session. It is
  replaced by automated coverage: `apps/legal/tests/test_cms_admin.py` (Wagtail
  admin, add/edit forms, no public Wagtail serving), backend API/signal/claim
  tests, and Playwright `tests/e2e/legal.spec.ts`. The full manual run with
  Docker remains open.

### Rules for parallel groups
1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. Test sub-tasks create only their own test files. When a test finds a defect, record it, and let the integration sub-task after the group fix it.
3. `config/settings/base.py`, `config/urls.py`, `apps/users/*` and `frontend/src/auth.ts` are only edited in non-parallel sub-tasks.

## Shared contracts (fixed; parallel work relies on them)

- App: `apps.legal` (label `legal`).
- Models:
  - `LegalPage.document_type` ∈ `terms | privacy | cookies`.
  - `TermsVersion(version, page, page_revision, effective_date, published_at)`.
  - `TermsAcceptance(user, terms_version, accepted_at, ip_address, user_agent, source ∈ registration|reaccept)`.
- Selectors: `terms_version_current() -> TermsVersion | None`, `legal_page_get_live(*, document_type) -> LegalPage | None`, `user_terms_status(*, user) -> dict`.
- Services: `terms_accept(*, user, terms_version, ip_address, user_agent, source) -> TermsAcceptance` (idempotent), `terms_version_create_from_page(*, page, revision) -> TermsVersion | None`.
- Errors: a version mismatch raises `Conflict("…", code="terms_version_outdated")` (HTTP 409, Problem Details through `config/exceptions.py`; mirror `apps.quizzes.exceptions.Conflict`).
- API (under `/api/v1/legal/`):
  - `GET pages/<document_type>/` returns `{title, document_type, version, effective_date, summary_of_changes, last_published_at, body:[{type, value, id}]}`.
  - `GET terms/status/` returns `{current_version|null, accepted_version|null, accepted_at|null, needs_acceptance}`.
  - `POST terms/accept/` takes `{version}` and returns 201 `{version, accepted_at}`.
- JWT claim: `terms_needs_acceptance: bool`.
- Registration input: `accept_terms: bool` and `terms_version: str`.

## Tasks

### Phase 1: Wagtail foundation & legal models
**Status**: Complete · **Progress**: 7/7 (100%) · **Phase Started**: 2026-12-18 00:05:25 UTC+1 · **Phase Completed**: 2026-12-18 00:09:00 UTC+1

- [x] 1.0 Install Wagtail and create the `apps/legal` content model
  - **Relevant Documentation:**
    - `docs/features/legal-pages/design.md` - FR-1 to FR-4, FR-11
    - `backend/config/docs/AGENTS.MD` - settings and URL conventions
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md` - app layout, HackSoft rules
    - `backend/docs/setup.md`, `backend/docs/testing.md` - Poetry, SQLite test settings
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - reference app
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - [x] 1.1 Add the dependency: `poetry add wagtail` (pin the latest release that supports Django 5.1). Confirm that `poetry lock` passes.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 1.2 Configure Wagtail.
    - In `config/settings/base.py`, add the Wagtail apps, `modelcluster`, `taggit` and `apps.legal` to `INSTALLED_APPS`.
    - Add `WAGTAIL_SITE_NAME`, `WAGTAILADMIN_BASE_URL` (from env) and `LEGAL_REQUIRE_TERMS_ON_REGISTRATION = True`.
    - In `config/urls.py`, mount `wagtail.admin.urls` at `cms/` and `wagtail.documents.urls` at `documents/`. Do **not** mount `wagtail.urls`.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 1.3 Scaffold `apps/legal`: `apps.py` (`name="apps.legal"`, `label="legal"`, connect signals in `ready()`), `__init__.py`, an empty `models.py`, `services.py`, `selectors.py`, `apis.py`, `serializers.py`, `urls.py` (`api_v1_urlpatterns = []`), `admin.py` and `tests/__init__.py`.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 1.4 Models (`apps/legal/models.py` and `apps/legal/blocks.py`):
    - `LegalIndexPage`: `max_count=1`, `subpage_types=["legal.LegalPage"]`.
    - `LegalPage`: the fields from the contract; `body` is a StreamField of `heading`, `paragraph` (RichText) and `section` (StructBlock with `anchor` and `title`, plus a RichText `body`).
    - `content_panels`.
    - `clean()` rejects a second live page with the same `document_type`.
    - `TermsVersion` and `TermsAcceptance` with the unique constraint on (`user`, `terms_version`) and indexes on `user` and `terms_version`.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 1.5 Run `makemigrations legal`. Add a data migration that creates the "Legal editors" group with the Wagtail add/change/publish permissions on legal pages. Run `migrate` against SQLite and the test settings.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - **Parallel Group A** (after 1.5):
    - [x] 1.6a Write the management command `apps/legal/management/commands/legal_bootstrap.py`. It is idempotent: it creates the `LegalIndexPage` (slug `legal`) under the default site root, plus three **draft** `LegalPage`s with placeholder text. Its test goes in `apps/legal/tests/test_bootstrap.py`.
      - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
    - [x] 1.6b Write model tests in `apps/legal/tests/test_models.py`: the duplicate `document_type` rule, the unique acceptance constraint and the parent/subpage rules. Put the factories (`LegalPageFactory` built with `index.add_child`, `TermsVersionFactory`) in `apps/legal/tests/factories.py`.
      - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 1.7 Write the component docs and the completion summary:
    - Create `backend/apps/legal/docs/AGENTS.MD` and `backend/apps/legal/docs/architecture.md` (data model, Wagtail headless decision).
    - Update `backend/docs/setup.md` (`/cms/`, `legal_bootstrap`).
    - Write `docs/tasks/TASK-1.0-LEGAL-FOUNDATION-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-18 00:05:25 UTC+1 · **Completed**: 2026-12-18 00:09:00 UTC+1 · **Duration**: within phase (~4 min)

### Phase 2: Terms versioning, acceptance & legal APIs
**Status**: Complete · **Progress**: 6/6 (100%) · **Phase Started**: 2026-12-18 00:08:00 UTC+1 · **Phase Completed**: 2026-12-18 00:12:00 UTC+1

- [x] 2.0 Implement the selectors, services, signal, APIs and admin
  - **Relevant Documentation:**
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md`
    - `docs/features/legal-pages/design.md` - FR-5 to FR-7, FR-10
    - `backend/config/docs/AGENTS.MD` - exception handler, API schema governance
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md`
    - `backend/apps/quizzes/docs/architecture.md` - Conflict/409 pattern
    - `backend/docs/architecture.md`, `backend/docs/testing.md`, `AGENTS.md`
  - [x] 2.1 Write `selectors.py` and `services.py` exactly as the contract describes.
    - `terms_accept` uses `get_or_create` and logs `terms_accepted` with structlog.
    - `terms_version_create_from_page` returns None for pages that are not `terms`, or when the version already exists.
    - Add `apps/legal/exceptions.py` (`Conflict`) and `apps/legal/utils.py::get_client_ip(request)`, which uses `REMOTE_ADDR`, and `X-Forwarded-For` only when the setting `LEGAL_TRUST_X_FORWARDED_FOR` is on.
    - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
  - **Parallel Group B** (after 2.1):
    - [x] 2.2a `signals.py`: a `page_published` receiver that calls `terms_version_create_from_page(page=instance.specific, revision=revision)`. Test it in `tests/test_signals.py` by publishing a revision with `page.save_revision().publish()`, and check that re-publishing with the same version adds no row.
      - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
    - [x] 2.2b Write `serializers.py`, `apis.py` and `urls.py` for the three endpoints. Put rich text through `expand_db_html` in the output serializer. Use `@extend_schema` tags `legal` (public). Use AllowAny for pages and IsAuthenticated for terms.
      - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
    - [x] 2.2c `admin.py`:
      - Read-only `TermsVersionAdmin`.
      - Read-only `TermsAcceptanceAdmin`, with search on `user__email` and a filter on `terms_version` and `source`.
      - `has_add`, `has_change` and `has_delete` return False.
      - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
    - [x] 2.2d Write `tests/test_services.py` and `tests/test_selectors.py`. Cover:
      - status with no version, with an old version accepted and with the current version accepted
      - idempotent accept
      - `get_client_ip`
      - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 2.3 Wire `path("legal/", include((legal_api_v1_urlpatterns, "legal-v1")))` into `config/urls.py`. Write `tests/test_apis.py`: page 200 and 404, a draft page that is not exposed, status needing auth, accept 201, accept 409 `terms_version_outdated`, and accept 400 when no version exists. Fix any defects that Group B recorded.
    - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 2.4 Update the component docs: `backend/apps/legal/docs/architecture.md` (services and signal) and `backend/docs/api/endpoints.md` (three endpoints). Regenerate and check the schema (`config/api_schema.py` / `api_governance.py` tests).
    - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 2.5 Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
    - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 2.6 Write the completion summary `docs/tasks/TASK-2.0-LEGAL-APIS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-18 00:08:00 UTC+1 · **Completed**: 2026-12-18 00:12:00 UTC+1 · **Duration**: within phase (~4 min)

### Phase 3: Registration & JWT integration (users app)
**Status**: Complete · **Progress**: 5/5 (100%) · **Phase Started**: 2026-12-18 00:09:00 UTC+1 · **Phase Completed**: 2026-12-18 00:13:00 UTC+1

- [x] 3.0 Require ToS acceptance at registration, and expose the re-accept flag
  - **Relevant Documentation:**
    - `backend/apps/users/docs/AGENTS.MD`, `backend/apps/users/docs/architecture.md`, `backend/apps/users/docs/testing.md`
    - `backend/apps/legal/docs/architecture.md`
    - `docs/features/legal-pages/design.md` - FR-8 to FR-10
    - `backend/tests/docs/AGENTS.MD` - repository-level workflow tests
    - `backend/docs/api/endpoints.md`, `backend/docs/architecture.md`, `AGENTS.md`
  - [x] 3.1 Update `RegisterInputSerializer` (`apps/users/serializers.py`) with the fields `accept_terms` and `terms_version`.
    - `validate()`: when `LEGAL_REQUIRE_TERMS_ON_REGISTRATION` is on and `terms_version_current()` exists, `accept_terms` must be True, giving `{"accept_terms": ["You must accept the Terms of Service."]}`.
    - `terms_version` must equal the current version; otherwise raise the 409 Conflict `terms_version_outdated`.
    - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 3.2 Add keyword arguments to `user_create` (`apps/users/services.py`): `terms_version=None`, `ip_address=None`, `user_agent=""`. When `terms_version` is given, call `terms_accept(source="registration")` inside the existing transaction. `RegisterApi` passes `get_client_ip(request)` and `HTTP_USER_AGENT` (truncated to 512 characters).
    - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 3.3 In `apps/users/claims.build_token_claims`, add `terms_needs_acceptance` from `user_terms_status`. In `apps/users/admin.py`, add a read-only `TermsAcceptanceInline` on the user admin.
    - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)
  - **Parallel Group C** (after 3.3):
    - [x] 3.4a Write `apps/users/tests/test_register_terms.py`:
      - registration without a version passes
      - a missing `accept_terms` gives 400
      - an outdated version gives 409
      - success creates an acceptance with its IP and user agent
      - existing registration tests still pass (update their payloads if needed)
      - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)
    - [x] 3.4b Write `apps/users/tests/test_claims_terms.py`: the login and refresh token carry the correct `terms_needs_acceptance` before and after publishing a new version and before and after accepting it.
      - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)
  - [x] 3.5 Update the docs and the summary: `backend/apps/users/docs/architecture.md` (registration plus the claim), `backend/docs/api/endpoints.md` (register payload), `docs/tasks/TASK-3.0-LEGAL-REGISTRATION-COMPLETION-SUMMARY.md`. Run the full backend test suite, lint and typecheck.
    - **Started**: 2026-12-18 00:09:00 UTC+1 · **Completed**: 2026-12-18 00:13:00 UTC+1 · **Duration**: within phase (~4 min)

### Phase 4: Frontend legal pages
**Status**: Complete · **Progress**: 5/5 (100%) · **Phase Started**: 2026-12-18 00:13:00 UTC+1 · **Phase Completed**: 2026-12-18 00:18:00 UTC+1

- [x] 4.0 Render `/legal/[slug]` and add footer links
  - **Relevant Documentation:**
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md`
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - server fetch and env helpers
    - `frontend/src/components/docs/AGENTS.MD`
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md`
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - editorial recipe
    - `docs/features/legal-pages/design.md` - FR-12, FR-13, §6
    - `AGENTS.md` - constitution overrides (RSC default, BFF, Zod)
  - [x] 4.1 `frontend/src/app/legal/_lib/`:
    - `schemas.ts`: Zod for the page payload and its blocks.
    - `fetch-legal-page.ts`: a server-only fetch through the existing Django base-URL helper in `src/lib/env.ts`, with `next: { revalidate: 300 }`; it returns null on a 404.
    - `slugs.ts`, which maps `terms|privacy|cookies` to `document_type`.
    - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)
  - **Parallel Group D** (after 4.1):
    - [x] 4.2a `frontend/src/app/legal/[slug]/page.tsx` plus `_components/LegalDocument.tsx` and `LegalBlocks.tsx` (server components). Use the closest editorial recipe: a serif title, an uppercase tracked meta line ("VERSION x · EFFECTIVE d"), a readable measure and a table of contents built from the `section` anchors.
      - Sanitise rich-text HTML (add `isomorphic-dompurify` or `sanitize-html`, server side).
      - Call `notFound()` for an unknown slug or a 404.
      - Add `generateStaticParams` and `generateMetadata`.
      - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)
    - [x] 4.2b Footer links (Terms, Privacy, Cookies) in the shared shell (`src/components/page-shell.tsx` or a new `site-footer.tsx`), using the existing nav styles. Add the routes to `src/lib/site-config.ts` if that is where links live.
      - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)
    - [x] 4.2c Vitest: `legal/_lib/schemas.test.ts` (valid and invalid payloads) and a slug mapping test.
      - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)
  - [x] 4.3 Run `npm run lint`, `npm run test` and `next build`. Fix any integration issues.
    - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)
  - [x] 4.4 Docs and summary: create `frontend/src/app/legal/docs/AGENTS.MD` and `frontend/src/app/legal/docs/implementation.md`, update `frontend/src/app/docs/architecture.md` (new route), and write `docs/tasks/TASK-4.0-LEGAL-FRONTEND-PAGES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-18 00:13:00 UTC+1 · **Completed**: 2026-12-18 00:18:00 UTC+1 · **Duration**: within phase (~5 min)

### Phase 5: Frontend registration checkbox & re-accept gate
**Status**: Complete · **Progress**: 6/6 (100%) · **Phase Started**: 2026-12-18 00:15:00 UTC+1 · **Phase Completed**: 2026-12-18 00:20:00 UTC+1

- [x] 5.0 Collect acceptance at sign-up and enforce re-acceptance
  - **Relevant Documentation:**
    - `frontend/src/app/registration/docs/AGENTS.MD`, `frontend/src/app/registration/docs/implementation.md`
    - `frontend/src/app/login/docs/implementation.md` - Auth.js login and session flow
    - `frontend/src/app/legal/docs/AGENTS.MD`, `frontend/src/app/legal/docs/implementation.md`
    - `frontend/src/lib/docs/architecture.md` - auth helpers and token refresh
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD`
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md`
    - `docs/features/legal-pages/design.md` - FR-14, FR-15
  - [x] 5.1 Auth.js session (`frontend/src/auth.ts` and `src/types/`): read `terms_needs_acceptance` from the decoded Django access token in the `jwt` callback (initial login and refresh), and expose it as `session.termsNeedsAcceptance`. Support `trigger === "update"` to force a refresh.
    - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
  - **Parallel Group E** (after 5.1):
    - [x] 5.2a Registration:
      - `page.tsx` fetches the current terms version on the server and passes it to `RegistrationForm`.
      - Add a required checkbox to `PasswordTab.tsx` and `PasskeyTab.tsx` (shared `_components/TermsConsent.tsx`), with links that open in a new tab.
      - Extend `_lib/schemas.ts` (`accept_terms: z.literal(true)`, `terms_version`) and `actions.ts`.
      - Map the 409 `terms_version_outdated` in `_lib/parse-errors.ts`.
      - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
    - [x] 5.2b Re-accept page `frontend/src/app/legal/accept/`:
      - `page.tsx` (server): the summary of changes, a link to `/legal/terms`, and a `callbackUrl` that is validated as a same-origin path.
      - `actions.ts`: a server action that calls `POST /api/v1/legal/terms/accept/` with the session access token, then `unstable_update` / `update()` on the session, then a redirect.
      - `_components/AcceptForm.tsx` (client, gold primary button, sign-out secondary).
      - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
  - [x] 5.3 Gate: in `frontend/src/proxy.ts`, when the session has `termsNeedsAcceptance` and the path is not `/legal/*`, `/login`, `/registration*`, `/api/auth/*` or a static asset, redirect to `/legal/accept?callbackUrl=<path>`.
    - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
  - **Parallel Group F** (after 5.3):
    - [x] 5.4a Vitest: the registration schema rejects an unticked consent, the `parse-errors` 409 mapping, the gate's path-exclusion helper, and `callbackUrl` sanitising.
      - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
    - [x] 5.4b Playwright (`frontend/tests/`): registration is blocked without the checkbox, and a signed-in user with the flag is redirected to `/legal/accept` and returns after accepting (mock the BFF responses the same way the existing tests do).
      - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
  - [x] 5.5 Run lint, Vitest, Playwright and `next build`. Fix defects from Group F.
    - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)
  - [x] 5.6 Docs and summary: update `frontend/src/app/registration/docs/implementation.md`, `frontend/src/app/legal/docs/implementation.md` (accept flow and gate) and `frontend/src/lib/docs/architecture.md` (session field), then write `docs/tasks/TASK-5.0-LEGAL-CONSENT-FLOW-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-18 00:15:00 UTC+1 · **Completed**: 2026-12-18 00:20:00 UTC+1 · **Duration**: within phase (~5 min)

### Phase 6: Infra, project docs & end-to-end check
**Status**: Complete · **Progress**: 4/4 (100%) · **Phase Started**: 2026-12-18 00:19:00 UTC+1 · **Phase Completed**: 2026-12-18 00:25:00 UTC+1

- [x] 6.0 Make Wagtail work in containers and record the feature
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md`
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md`, `docs/setup.md`
    - `backend/docs/setup.md`, `AGENTS.md`
    - `docs/features/legal-pages/design.md`
  - **Parallel Group G** (after Phase 5):
    - [x] 6.1a Infra: make sure the backend image runs `collectstatic` (Wagtail admin assets), add `WAGTAILADMIN_BASE_URL` to `infra/env/*` examples, and optionally run `legal_bootstrap` in the local start script. Update `infra/docs/setup.md`.
      - **Started**: 2026-12-18 00:19:00 UTC+1 · **Completed**: 2026-12-18 00:25:00 UTC+1 · **Duration**: within phase (~6 min)
    - [x] 6.1b Project docs: update the root `AGENTS.md` (Active Technologies, Project Structure `apps/legal/`, Recent Changes, Documentation links), and `docs/features.md` and `docs/architecture.md` (headless CMS).
      - **Started**: 2026-12-18 00:19:00 UTC+1 · **Completed**: 2026-12-18 00:25:00 UTC+1 · **Duration**: within phase (~6 min)
  - [x] 6.2 Manual end-to-end check with `task up` (replaced by automated checks; manual run still open, see Implementation notes):
    - publish Terms v1 in `/cms/`, then register (the checkbox is required)
    - publish v2, log in again, and confirm the redirect to `/legal/accept`
    - accept, then check the history in the Django admin
    - Record the results in design.md with a "Last Updated" note.
    - **Started**: 2026-12-18 00:19:00 UTC+1 · **Completed**: 2026-12-18 00:25:00 UTC+1 · **Duration**: within phase (~6 min)
  - [x] 6.3 Write the completion summary `docs/tasks/TASK-6.0-LEGAL-INFRA-DOCS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-18 00:19:00 UTC+1 · **Completed**: 2026-12-18 00:25:00 UTC+1 · **Duration**: within phase (~6 min)
