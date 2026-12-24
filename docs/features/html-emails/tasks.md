# Branded HTML emails and password reset: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md` and `.github/copilot/task-workflow.md` do not exist in this repository.)

## Context

AfroUrban's emails still use the old "Design 4" look, staff emails from the CMS are plain text, and the member password reset sends nothing while returning its token. This list builds the approved design: one shared "Two looms" email layout, an HTML and a text version of every email, and a complete password reset.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means numbered requirement n in design.md section 4.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phase 1 comes first. Phases 2, 3 and 4 can then run at the same time, because they touch different files. Phase 5 comes last.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. Test sub-tasks edit only test files. If a test finds a defect, record it, and fix it in the integration sub-task after the group.
3. Shared files have one owner phase: `config/settings/base.py` in 1.1 and 3.1, `config/settings/test.py` in 2.1, `apps/users/services.py` in 1.6 and Phase 2.
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 5.

## How it was built

- One agent did all phases in one run, without sub-agents, so the parallel groups were done together. The run lasted from 2026-12-24 23:34:32 UTC+1 to 2026-12-24 23:48:04 UTC+1. Times for each sub-task were not measured.
- 5.4 used a separate temporary stack (own ports, database, queue and Mailpit), because the maintainer's local stack was running.

## Found while planning

These details are not in the design. The tasks below include them.

1. **CMS emails need a default heading.** Wagtail's notification templates never fill `title_content`, so our base must supply a heading (3.2).
2. **Sentry would receive reset tokens.** `frontend/src/instrumentation.ts` passes the full request path, including `?token=…`, to `captureRequestError` (4.5).
3. **The production sender name is misspelled.** `infra/terraform/github.tf` sets it to "Afrourban". The code is fixed in 1.8, and the maintainer applies it with Terraform.
4. **A stopped queue must not break the reset API.** An error while queueing would happen only for real accounts, and so reveal that they exist (2.2).

## Shared contracts (fixed; parallel work relies on them)

**Backend**
- App: `apps.emails` (label `emails`), listed before every `wagtail.*` app.
- `apps.emails.services.email_send(*, to: str, subject: str, template: str, context: dict[str, Any]) -> None`. `template` has no extension. It adds `site_name` and `base_url`, and appends ` – {site_name}` to the subject.
- Partials: `emails/_base.html`, `emails/_button.html` (needs `url`, `label`, optional `width`), `emails/_fallback_link.html` (needs `url`).
- Base blocks: `title`, `preheader`, `heading`, `greeting`, `content`, `cta`, `notice_section` (divider and paragraph, wraps `notice`), `fallback`, `footer`. An email without a notice empties `notice_section`.
- Night-mode classes: `em-page`, `em-panel`, `em-text`, `em-muted`, `em-line`, `em-link`, `em-logo-day`, `em-logo-night`. Phone class: `em-heading`.
- Template tag library `email_tags`: `{% email_logo_url "ink" %}` and `{% email_logo_url "white" %}` return `{base_url}/brand/email-logo-<variant>.png`.
- `apps.emails.samples.SAMPLE_EMAILS`: one entry per member email with `template`, `subject` and `context`. Tests and the preview command both use it.
- Service `password_reset_request(*, email: str) -> None` finds an active account and queues the task.
- Service `password_reset_email_send(*, user) -> None` creates the token and sends the email.
- Service `password_reset_email_deliver(*, user_id: int) -> bool` applies the 60-second limit and calls the sender. Returns whether an email was sent.
- Task `users.send_password_reset_email(user_id: int)` calls `password_reset_email_deliver`.
- Cache key: `password_reset_email:<user_id>`, 60 seconds.

**API**
- `POST /api/v1/auth/password/reset/` takes `{email}` and always returns 200 `{detail}` for a valid address. No other keys.
- `POST /api/v1/auth/password/reset/confirm/` takes `{token, password, password_confirm}`. A bad link returns 400 with a `token` field error. A weak or mismatched password returns 400 with `password` or `password_confirm` errors.

**Frontend**
- Routes: `/password-reset`, and `/password-reset/confirm?token=<uid>:<token>` with the token URL-encoded.
- `src/lib/auth/django.ts`: `requestPasswordReset(email)` and `confirmPasswordReset({ token, password, passwordConfirm })`. The second maps to `password_confirm` for Django.

## Tasks

### Phase 1: Shared email layout and member emails
**Status**: Completed · **Progress**: 11/11 (100%) · **Phase Completed**: 2026-12-24

- [x] 1.0 Create `apps/emails` and move the three member emails to the new design
  - **Relevant Documentation:**
    - `backend/apps/users/docs/AGENTS.MD`, `backend/apps/users/docs/architecture.md`, `backend/apps/users/docs/testing.md` - current email flow and tests
    - `backend/config/docs/AGENTS.MD` - settings conventions and email settings
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - app layout and test commands
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/RECIPES.md` - visual rules
    - `docs/features/html-emails/design.md` - FR-1 to FR-12, FR-32 to FR-35, section 6
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - [x] 1.1 Create the app skeleton (FR-1, FR-2).
    - Add `backend/apps/emails/` with `__init__.py`, `apps.py` (copy the shape of `apps/health/apps.py`), `services.py`, `templatetags/__init__.py` and `tests/__init__.py`.
    - In `config/settings/base.py`, add `"apps.emails"` to `INSTALLED_APPS` above `"wagtail.users"`, with a comment that the order lets our templates replace Wagtail's.
    - Check: `poetry run python manage.py check` passes.
    - **Completed**: 2026-12-24 (see the note on times)
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Write `email_send` and the template tag (FR-3).
      - `services.py`: follow the contract. Render both files before sending. Read the base URL, site name and sender from `apps.users.conf.app_settings`.
      - `templatetags/email_tags.py`: add `email_logo_url`. Raise `ValueError` for a variant other than `ink` or `white`. Strip a trailing slash from the base URL.
      - In `apps/users/conf.py`, change the default **site name** to "AfroUrban" (FR-5). Leave `WEBAUTHN_RP_NAME` alone.
      - `tests/test_services.py`: both parts are sent, the subject has the site name, and a missing `.html` or `.txt` raises `TemplateDoesNotExist` and sends nothing.
      - `tests/test_email_tags.py`: both URLs, the trailing slash, and a bad variant.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 1.3 Build the shared templates in `apps/emails/templates/emails/` (FR-6 to FR-10, design section 6).
      - Write `_base.html`, `_button.html` and `_fallback_link.html`. Use the old files in `apps/users/templates/users/emails/` for the Outlook-safe table structure, but do not delete them yet.
      - Put day colours inline, and night colours in `@media (prefers-color-scheme: dark)` using the contract's class names and `!important`.
      - Square corners, 32px heading (28px at 600px and below), 18px text, nothing under 16px, left-aligned, at most 600px wide.
      - Use both logos at 124×34 with `alt="AfroUrban"`. Hide the night logo by default and from Outlook. Hidden preview text goes first in the body.
      - Button: at least 48px high, with `v:rect` for Outlook.
      - Default greeting: "Hi {{ user.username }},". Default footer: the site name and "You are getting this email because of your AfroUrban account."
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 1.4 Make the email logos (FR-32, FR-33).
      - Add `sharp` to `devDependencies` with `npm install --save-dev sharp`.
      - Write `frontend/scripts/build-email-logos.mjs`. It reads `public/brand/lockup-ink.svg` and `lockup-white.svg`, and writes 372×102 transparent PNGs named `email-logo-ink.png` and `email-logo-white.png` in the same folder.
      - Add the npm script `build:email-logos`, run it, and open both PNGs to check that they are sharp and not cropped.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 1.5 Rebuild the three member emails (FR-11, FR-12; after Parallel Group A).
    - Restyle `email_verification.html`, `account_deletion_requested.html` and `account_deletion_cancelled.html` on `emails/_base.html`, with the headings, buttons and preview text from the design's copy table.
    - Update each `.txt` file so that it says the same thing.
    - Delete the old `_base.html`, `_button.html` and `_fallback_link.html` from `apps/users/templates/users/emails/`.
    - Create `apps/emails/samples.py` with a sample for each of the three. Use an unsaved user and made-up tokens.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 1.6 Send them through `email_send`. In `apps/users/services.py`, change `email_verification_send`, `account_deletion_requested_email_send` and `account_deletion_cancelled_email_send`. Keep their names, arguments and `transaction.on_commit` calls, and remove unused imports. This must follow 1.5, because it relies on the new templates.
    - **Completed**: 2026-12-24 (see the note on times)
  - **Parallel Group B** (after 1.6 completes):
    - [x] 1.7 Write the template tests (design section 8).
      - `apps/emails/tests/test_templates.py`:
        - Every template in a folder named `emails` has both `.html` and `.txt`, skipping files that start with `_`. Compare whole file names, and search all of `apps/*/templates/`.
        - Every one of those templates has an entry in `SAMPLE_EMAILS`.
        - For each sample: the link is in both parts, the username is present, the email address is in neither part, the new colours and logo are present, and none of `Georgia`, `border-radius`, `text-transform` or `v:roundrect` appears.
        - No Python file outside `apps/emails` imports `send_mail` or `EmailMultiAlternatives` from Django. Skip tests and migrations.
      - `apps/users/tests/test_email_templates.py`: remove the Design 4 checks and what the new file covers. Keep the service test, expect "AfroUrban", and require the HTML part instead of checking it with `if mail.alternatives`.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 1.8 Correct the production sender name. In `infra/terraform/github.tf`, change `Afrourban <noreply@…>` to `AfroUrban <noreply@…>`, and update the assertion in `infra/terraform/tests/plan.tftest.hcl`. Run `task infra:validate`. Do **not** run `terraform apply`: tell the maintainer that it is needed.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 1.9 Run the checks and fix what they find: `task test:backend`, `task lint:backend`, `task typecheck:backend`.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 1.10 Write the component docs.
    - Create `backend/apps/emails/docs/AGENTS.MD` (overview and pointers), `architecture.md` (app order, base blocks, colours, logo hosting) and `implementation.md` (how to add an email, step by step).
    - Update the email parts of `backend/apps/users/docs/AGENTS.MD`, `architecture.md` and `testing.md`, and the app list in `backend/docs/AGENTS.MD`.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 1.11 Write `docs/tasks/TASK-1.0-HTML-EMAILS-FOUNDATION-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-24 (see the note on times)

### Phase 2: Password reset backend
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Completed**: 2026-12-24

- [x] 2.0 Send the reset email and stop returning the token
  - **Relevant Documentation:**
    - `backend/apps/emails/docs/AGENTS.MD`, `backend/apps/emails/docs/implementation.md` - how to add an email (written in 1.10)
    - `backend/apps/users/docs/AGENTS.MD`, `backend/apps/users/docs/architecture.md`, `backend/apps/users/docs/testing.md` - reset flow today
    - `backend/config/docs/AGENTS.MD` - Celery and cache settings, error format
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - API contracts
    - `backend/docs/architecture.md`, `backend/docs/testing.md`
    - `docs/features/html-emails/design.md` - FR-13 to FR-20
    - `AGENTS.md`, `docs/architecture.md`
  - **Parallel Group C** (after Phase 1 completes):
    - [x] 2.1 Let tests run Celery tasks without a broker. In `config/settings/test.py`, add `CELERY_TASK_ALWAYS_EAGER = True` and `CELERY_TASK_EAGER_PROPAGATES = True`. Run the existing `apps/users/tests/test_account_deletion_jobs.py`.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 2.2 Write the services, task and API change.
      - `password_reset_request`: find the active account, log without the email address, and queue the task with `transaction.on_commit`. Return None in every case.
      - Catch errors from queueing, log only the error's class name, and still return normally, so that the API responds the same way for every address.
      - `password_reset_email_send`: build the token and link from the contract, URL-encode the token, and work out the days from `settings.PASSWORD_RESET_TIMEOUT`.
      - `password_reset_email_deliver`: load the active user, use `cache.add` for the 60-second limit, then send. If sending fails, delete the cache key and log only the error's class name. Do not log the traceback or raise again, because the error details hold the link.
      - `password_reset_confirm`: refuse inactive accounts with the same message as a bad token. After saving the password, call `_blacklist_user_refresh_tokens`. Remove the email address from its logs.
      - `apps/users/tasks.py`: add the task. Import it inside the service function, because `tasks.py` already imports `services.py`.
      - `apps/users/apis.py`: remove `_debug` and its comments from `PasswordResetRequestApi`.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 2.3 Write `password_reset.html` and `password_reset.txt` in `apps/users/templates/users/emails/`, and add their entry to `apps/emails/samples.py`. Use the copy table. The notice says how long the link works, and that people who did not ask for it can ignore the email because their password has not changed.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 2.4 Write `apps/users/tests/test_password_reset.py` (after Parallel Group C). Clear the cache before each test, and use `django_capture_on_commit_callbacks(execute=True)`.
    - The response is identical for a known, unknown and inactive address, and has only `detail`.
    - A known address gets one email with both parts. Unknown and inactive addresses get none.
    - A second request within 60 seconds sends nothing. After a failed send, a new request works.
    - The API still returns 200 when queueing fails.
    - The emailed token sets a new password once, then fails. An account that is made inactive after the email was sent is refused.
    - An old refresh token is rejected after a reset.
    - No log event has the token or email address.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 2.5 Run the backend tests, lint and type check, and fix what they find. Regenerate the schema and compare it with `backend/docs/api/openapi-*.yaml`. Update those files only if they differ.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 2.6 Update the component docs: the password reset sections of `backend/apps/users/docs/architecture.md` and `testing.md` (remove the "not production email delivery" warning), and `backend/docs/api/endpoints.md` if its notes changed.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 2.7 Write `docs/tasks/TASK-2.0-HTML-EMAILS-PASSWORD-RESET-API-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-24 (see the note on times)

### Phase 3: CMS emails
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Completed**: 2026-12-24

- [x] 3.0 Send Wagtail's emails as branded HTML
  - **Relevant Documentation:**
    - `backend/apps/emails/docs/AGENTS.MD`, `backend/apps/emails/docs/architecture.md` - base layout and app order (written in 1.10)
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - how the CMS is used
    - `backend/config/docs/AGENTS.MD` - Wagtail settings
    - `backend/docs/architecture.md`, `backend/docs/testing.md`
    - `docs/features/html-emails/design.md` - FR-27 to FR-31
    - `AGENTS.md`, `docs/architecture.md`
  - [x] 3.1 Turn on HTML in `config/settings/base.py`: set `WAGTAILADMIN_NOTIFICATION_USE_HTML = True` and `WAGTAILADMIN_USER_PASSWORD_RESET_FORM = "apps.emails.forms.CmsPasswordResetForm"`.
    - **Completed**: 2026-12-24 (see the note on times)
  - **Parallel Group D** (after 3.1 completes):
    - [x] 3.2 Write `apps/emails/templates/wagtailadmin/notifications/base.html` (FR-28, FR-29).
      - Extend `emails/_base.html`. Keep the Wagtail blocks `title`, `title_content`, `greeting`, `content` and `preferences`.
      - Our base also has a block called `title`, for the page title. Make sure that the two uses do not print the heading twice.
      - Default heading: "An update from the CMS". Child templates do not set one.
      - Style plain `p`, `ul`, `li`, `h3` and `a` tags from the surrounding cell and the `<style>` block, and let long links wrap.
      - Put the "notification preferences" link in the footer area. Empty the button, notice and fallback blocks.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 3.3 Write the CMS password reset (FR-30).
      - `apps/emails/forms.py`: `CmsPasswordResetForm` extends Wagtail's `PasswordResetForm`. It overrides `send_mail` to use our HTML template when none is given.
      - `apps/emails/templates/wagtailadmin/account/password_reset/email.html`: extend our base. Build the link as Wagtail's `email.txt` does, with `base_url_setting` and the `wagtailadmin_password_reset_confirm` URL.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 3.4 Write `apps/emails/tests/test_wagtail_emails.py` (after Parallel Group D).
    - Loading `wagtailadmin/notifications/base.html` returns our file, not Wagtail's.
    - Every Wagtail notification `.html` template loads and extends our base. Find them by listing Wagtail's folder, so that new ones are included after an upgrade.
    - Submitting a draft legal page for moderation, then approving it and rejecting another, sends emails with both parts, one heading and absolute links. Use `make_legal_page(publish=False)` from `apps/legal/tests/factories.py`, and set up a workflow in the test if none exists.
    - A comment notification renders with sample comments.
    - The CMS password reset form sends both parts, and the link works.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 3.5 Run the backend tests, lint and type check, and fix what they find.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 3.6 Update the component docs: a "CMS emails" section in `backend/apps/emails/docs/architecture.md`, the new settings in `backend/config/docs/AGENTS.MD`, and `backend/apps/legal/docs/architecture.md` (staff notifications, and replace its "Design 4" mention).
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 3.7 Write `docs/tasks/TASK-3.0-HTML-EMAILS-CMS-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-24 (see the note on times)

### Phase 4: Password reset pages
**Status**: Completed · **Progress**: 9/9 (100%) · **Phase Completed**: 2026-12-24

- [x] 4.0 Build the request and new-password pages
  - **Relevant Documentation:**
    - `frontend/src/app/login/docs/implementation.md` - login form and actions
    - `frontend/src/app/registration/docs/AGENTS.MD`, `frontend/src/app/registration/docs/implementation.md` - shared form styles
    - `frontend/src/app/settings/account/docs/implementation.md` - pages opened from an email
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client, Terms gate
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md`
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD`
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md`
    - `docs/features/html-emails/design.md` - FR-21 to FR-26
    - `AGENTS.md`, `docs/architecture.md`
  - [x] 4.1 Add `requestPasswordReset` and `confirmPasswordReset` to `src/lib/auth/django.ts`, next to `cancelAccountDeletion` and using the same `requestJson` and `apiResult` helpers. Django's field errors must reach the caller. Add tests in `tests/unit/lib/auth/password-reset-client.test.ts`.
    - **Completed**: 2026-12-24 (see the note on times)
  - **Parallel Group E** (after 4.1 completes):
    - [x] 4.2 Build `/password-reset` (FR-22).
      - In `src/app/password-reset/`: `page.tsx`, `actions.ts`, `_components/RequestResetForm.tsx` and `_lib/schemas.ts`.
      - Use the `registration-page` layout: the intro on the left, one panel with the form on the right.
      - After a successful request, replace the form with the "Check your email" message from the design. Show an error only for an invalid address, or when the server is unavailable.
      - Tests in `tests/unit/password-reset/`: `request-actions.test.ts` and `request-form.test.tsx`.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 4.3 Build `/password-reset/confirm` (FR-23, FR-25).
      - In `src/app/password-reset/confirm/`: `page.tsx`, `actions.ts`, `_components/ConfirmResetForm.tsx`, `_lib/schemas.ts` and `_lib/messages.ts`.
      - Follow `src/app/account-deletion/cancel/`: read the token on the server, pass it in a hidden field, and call Django only when the form is submitted.
      - Set `robots: { index: false }` and `referrer: 'no-referrer'` in `metadata`.
      - A `token` error from Django shows the "link no longer works" state. `password` and `password_confirm` errors show under their fields, and the form stays.
      - Use `autoComplete="new-password"`, and the hint "At least 8 characters. Avoid common or all-number passwords."
      - Tests in `tests/unit/password-reset/`: `confirm-actions.test.ts` and `confirm-form.test.tsx`. Cover every state in FR-23.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 4.4 Connect the pages to the site (FR-21, FR-26).
      - `src/app/login/_components/LoginForm.tsx`: add a "Forgot your password?" link below the password field, on the password tab only. Use `text-link` and make it at least 44px high. Put it outside the field's `<label>`.
      - `src/lib/auth/terms-gate.ts`: add `/password-reset` to `TERMS_GATE_EXEMPT_PREFIXES`, and update its comment.
      - Update `tests/unit/login/login-form.test.tsx` and `tests/unit/lib/auth/terms.test.ts`.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 4.5 Keep emailed tokens out of Sentry. In `src/instrumentation.ts`, remove the query string from the request path before calling `captureRequestError`, and drop the `referer` header if present. This also protects the verification and account deletion links. Update `tests/unit/instrumentation.test.ts`.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 4.6 Write `tests/e2e/password-reset.spec.ts` (after Parallel Group E). These tests need no Django backend: the login link opens `/password-reset`, an invalid address shows an error, `/password-reset/confirm` without a token shows the invalid state with "Get a new link", and the page with a token shows the form.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 4.7 Run the checks and fix what they find: `npm run lint`, `npm run typecheck`, `npm run test`, `npm run test:e2e` and `npm run build`. Then look at both pages in the browser, in night and day themes, at 375px and desktop width.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 4.8 Write the component docs. Create `frontend/src/app/password-reset/docs/AGENTS.MD` and `implementation.md`. Update `frontend/src/app/login/docs/implementation.md`, `frontend/src/app/docs/architecture.md` (routes) and `frontend/src/lib/docs/architecture.md` (Terms gate, Sentry).
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 4.9 Write `docs/tasks/TASK-4.0-HTML-EMAILS-PASSWORD-RESET-PAGES-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-24 (see the note on times)

### Phase 5: Preview, full check and closeout
**Status**: In Progress (5.5 waits for the maintainer) · **Progress**: 5/6 (83%) · **Phase Completed**: TBD

- [>] 5.0 Check every email end to end and update the shared docs
  - **Relevant Documentation:**
    - `backend/apps/emails/docs/AGENTS.MD`, `backend/apps/emails/docs/architecture.md`, `backend/apps/emails/docs/implementation.md`
    - `backend/docs/AGENTS.MD`, `backend/docs/setup.md`, `backend/docs/testing.md`
    - `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD`
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md` - local stack and Mailpit
    - `guide/README.md`, `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/RECIPES.md`
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md`, `docs/features/html-emails/design.md` - FR-36, section 8
    - `AGENTS.md`
  - **Parallel Group F** (after Phases 2, 3 and 4 complete):
    - [x] 5.1 Write `apps/emails/management/commands/send_sample_emails.py` (FR-36). It takes a required `--to`, refuses to run without `DEBUG`, sends every entry in `SAMPLE_EMAILS`, and prints each subject. Test it in `apps/emails/tests/test_send_sample_emails.py`, including the refusal.
      - **Completed**: 2026-12-24 (see the note on times)
    - [x] 5.2 Update the shared docs.
      - `guide/FRONTEND_DESIGN_SYSTEM.md`: an "Emails" section with the colours, fonts and the one exception to the "no hex colours" rule.
      - `guide/RECIPES.md`: an "Email" recipe, and the password reset pages under "Sign-up and login".
      - `docs/features.md` and `docs/architecture.md`: password reset and email.
      - Root `AGENTS.md`: `apps/emails` in the project structure and documentation list, and a "Recent Changes" entry.
      - **Completed**: 2026-12-24 (see the note on times)
  - [x] 5.3 Run everything (after Parallel Group F): `task test`, `task lint`, `task typecheck`, `task test:e2e`, and `npm run build` in `frontend/`.
    - **Completed**: 2026-12-24 (see the note on times)
  - [x] 5.4 Check by hand with the local stack.
    - Run `task up`. If someone else's stack is already running, ask before restarting it.
    - Run `send_sample_emails --to test@example.com` in the backend container. Look at each email in Mailpit in day and night colours, at 375px and desktop width, with images blocked, and as plain text.
    - Register, then follow the verification link. Request account deletion, then follow the cancel link.
    - Reset a password from the login page, log in with the new one, and check that the used link now fails.
    - Submit a legal page for moderation, and request a CMS password reset.
    - Fix what you find, and add a test for each defect.
    - **Completed**: 2026-12-24 (see the note on times)
  - [ ] 5.5 Check real email apps before release. Ask the maintainer for approval and an address first. Then check Gmail (web and phone), Apple Mail and Outlook. If this is not possible, leave the task open and say so.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [x] 5.6 Close out. Update `design.md` with any decision that changed, dated. Remind the maintainer about the Terraform change from 1.8 and the support address in the design's to-do list. Write `docs/tasks/TASK-5.0-HTML-EMAILS-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-24 (see the note on times)

## Verification

The feature is done when:
- `task test`, `task lint`, `task typecheck`, `task test:e2e` and the frontend build pass (5.3).
- All six email types have been seen in Mailpit with an HTML and a text version (5.4).
- A member can go from "Forgot your password?" to logged in with only the email (5.4).
- No API response, log or Sentry event contains a reset token (2.4, 4.5).
