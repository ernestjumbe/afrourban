# Tasks: Frontend Registration Flow with Email Verification

**Input**: Design documents from `/specs/012-frontend-registration-flow/`
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Tests are REQUIRED by the constitution. Pytest tests for email template rendering; Vitest tests for Zod schemas, Server Actions, and UI components; Playwright E2E tests for full registration journey.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Include exact file paths in descriptions

## Path Conventions

- **Backend**: Django apps at repository root (`users/`, `profiles/`, etc.)
  - _Note (post-restructure)_: backend apps now live in `backend/apps/<app>/` and settings in `backend/config/settings/` (`dev.py`/`prd.py` → `development.py`/`production.py`). Paths below such as `users/...` map to `backend/apps/users/...`.
- **Frontend**: Next.js App Router at `frontend/src/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify project scaffolding and shared configuration are in place. No new project initialization — Next.js and Django apps already exist.

- [x] T001 [P] Verify `DJANGO_API_BASE_URL` environment variable is defined in `frontend/.env.local` and parsed by Zod in `frontend/src/lib/env.ts`
- [x] T002 [P] Verify `USERS_EMAIL_VERIFICATION_BASE_URL` is configured in Django settings (`afrourban/settings/dev.py` and `afrourban/settings/prd.py`) and readable via `users/conf.py`
- [x] T003 [P] Verify the `PageShell` component exists and is importable from `frontend/src/components/page-shell.tsx`
- [x] T004 Create route directory structure: `frontend/src/app/registration/`, `frontend/src/app/registration/_components/`, `frontend/src/app/registration/_lib/`, `frontend/src/app/registration/email-verification/_components/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared frontend infrastructure (types, schemas, error handling) that all user stories depend on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 [P] Create Zod registration input schema in `frontend/src/app/registration/_lib/schemas.ts` — validate username (3-30 chars, format), email, password (min 8), password_confirm, auth_method enum, accepted_terms
- [x] T006 [P] Create Zod API response schemas in `frontend/src/app/registration/_lib/schemas.ts` — `RegisterSuccessSchema` (id, email, profile, created_at), `RegisterErrorSchema` (record of field→messages), `VerifyEmailSuccessSchema` (status: "ok"), `VerifyEmailErrorSchema` (detail)
- [x] T007 [P] Create TypeScript types in `frontend/src/app/registration/_lib/types.ts` — `RegistrationFormState`, `RegisterResult`, `VerifyEmailResult`, `VerificationState`
- [x] T008 Create shared form error parsing utility in `frontend/src/app/registration/_lib/parse-errors.ts` — takes `Record<string, string[]>` from DRF responses and maps to form field names
- [x] T009 Verify TypeScript strict mode is enabled in `frontend/tsconfig.json` — ensure `strict: true`

**Checkpoint**: Shared schemas and types ready. User story implementation can now begin.

---

## Phase 3: User Story 1 - New Visitor Creates an Account (Priority: P1) 🎯 MVP

**Goal**: A visitor navigates to `/registration`, fills in the registration form (passkey default), submits, and sees a confirmation message. The backend creates the user, registers the passkey, and sends a verification email.

**Independent Test**: Open `http://localhost:3000/registration`, fill in username + email, complete passkey registration, verify success message is displayed, and confirm the backend created the user and sent email.

### Tests for User Story 1 (required) ⚠️

- [x] T010 [P] [US1] Vitest unit test for `RegistrationInputSchema` (valid data, invalid username, invalid email, short password, mismatched passwords, missing terms) in `frontend/tests/unit/registration/schemas.test.ts`
- [x] T011 [P] [US1] Vitest unit test for `registerUser` Server Action response parsing (success shape, field errors shape, network error) in `frontend/tests/unit/registration/actions.test.ts`
- [x] T012 [P] [US1] Vitest component test for `RegistrationForm` rendering (passkey tab active, all fields present, terms checkbox, submit button) in `frontend/tests/unit/registration/registration-form.test.tsx`

### Implementation for User Story 1

- [x] T013 [US1] Implement `registerUser` Server Action in `frontend/src/app/registration/actions.ts` — accepts `{ username, email, password, passwordConfirm, authMethod, acceptedTerms }`, validates input with Zod, calls `POST /api/v1/auth/register/` via `fetch`, parses response with Zod schemas. For passkey flow: generates 32-byte random password server-side, sends as password/confirm, returns success without password in result.
- [x] T014 [US1] Create `RegistrationIntro` component (RSC) in `frontend/src/app/registration/_components/RegistrationIntro.tsx` — left-panel editorial content: "Join AfroUrban" label, "Create your account." serif heading, three value-prop bullets, "Already have an account? Log in" link
- [x] T015 [US1] Create `PasskeyTab` component (`'use client'`) in `frontend/src/app/registration/_components/PasskeyTab.tsx` — renders passkey registration prompt UI, detects WebAuthn support, on submit orchestrates passkey credential creation (options→navigator.credentials.create→complete), displays status (prompting/creating/success/error), handles cancellation gracefully
- [x] T016 [US1] Create `AuthMethodTabs` component (`'use client'`) in `frontend/src/app/registration/_components/AuthMethodTabs.tsx` — renders "Passkey" and "Password" tabs, tracks active tab, emits onChange
- [x] T017 [US1] Create `RegistrationForm` component (`'use client'`) in `frontend/src/app/registration/_components/RegistrationForm.tsx` — orchestrates form state, renders AuthMethodTabs, PasskeyTab, password fields, username/email inputs, terms checkbox, submit button. Validates client-side with Zod before submitting. Displays field errors and form-level errors from Server Action.
- [x] T018 [US1] Create `RegistrationSuccess` component (RSC) in `frontend/src/app/registration/_components/RegistrationSuccess.tsx` — displays post-submit confirmation: gold-trimmed success message, "Check your email" instruction, link to login
- [x] T019 [US1] Create registration page route in `frontend/src/app/registration/page.tsx` — RSC shell with split-panel layout: left `RegistrationIntro`, right `RegistrationForm`. Follows Auth Page recipe from `guide/RECIPES.md` Section 3: gold trim, sticky nav, split-panel layout, serif heading, gold primary CTA.
- [x] T020 [US1] Add loading state UI for form submission — disable submit button, show spinner text "Creating your account…" while Server Action is pending

**Checkpoint**: Registration page functional. User can create account with passkey, see success message, and backend creates user + sends email.

---

## Phase 4: User Story 2 - User Verifies Email via Confirmation Link (Priority: P1)

**Goal**: User clicks verification link in email, lands on `/registration/email-verification?token=...`, the token is extracted and verified via the backend, and the appropriate result (success/error/instructions) is displayed.

**Independent Test**: Send a verification email, copy the token from the URL, navigate to `/registration/email-verification?token=<token>`, verify success state. Test with invalid token → error state. Test without token → instructional state.

### Tests for User Story 2 (required) ⚠️

- [x] T021 [P] [US2] Vitest unit test for `verifyEmail` Server Action response parsing (success, invalid token, expired token, network error) in `frontend/tests/unit/registration/verify-actions.test.ts`
- [x] T022 [P] [US2] Vitest component test for confirmation page state rendering (loading, success, error with link, missing-token instructional) in `frontend/tests/unit/registration/email-verification-page.test.tsx`

### Implementation for User Story 2

- [x] T023 [US2] Implement `verifyEmail` Server Action in `frontend/src/app/registration/email-verification/actions.ts` — accepts `{ token }`, validates with Zod `VerifyEmailInputSchema`, calls `POST /api/v1/auth/email-verification/verify/` via `fetch`, parses response with Zod, returns `VerifyEmailResult`
- [x] T024 [P] [US2] Create `VerificationSuccess` component (RSC) in `frontend/src/app/registration/email-verification/_components/VerificationSuccess.tsx` — gold-trimmed success card: serif heading "Email verified.", body text confirming the account is active, gold "Log in" button linking to `/login`
- [x] T025 [P] [US2] Create `VerificationError` component (RSC) in `frontend/src/app/registration/email-verification/_components/VerificationError.tsx` — error card with message explaining the token is invalid/expired, link to login page ("Go to login to request a new verification email")
- [x] T026 [P] [US2] Create `VerificationInstructions` component (RSC) in `frontend/src/app/registration/email-verification/_components/VerificationInstructions.tsx` — instructional content for missing-token state: explains the verification process, directs user to check their email or visit login
- [x] T027 [US2] Create confirmation page route in `frontend/src/app/registration/email-verification/page.tsx` — RSC shell wrapping a `'use client'` child that extracts `token` from `useSearchParams()`, calls `verifyEmail` Server Action on mount, and renders `VerificationSuccess`, `VerificationError`, or `VerificationInstructions` based on result. Wraps in `PageShell` for consistent branding.
- [x] T028 [US2] Add loading state for verification — show "Verifying your email…" with a subtle animated indicator while the Server Action is pending

**Checkpoint**: Confirmation page functional. All three states (success, error, missing token) render correctly.

---

## Phase 5: User Story 3 - User Receives a Branded Verification Email (Priority: P1)

**Goal**: Verification emails match the AfroUrban Design 4 visual language: dark background, gold CTA, serif heading, AfroUrban wordmark. Plain-text version updated to match.

**Independent Test**: Trigger email send (via registration), inspect HTML and plain-text output in console/mailhog, verify Design 4 branding elements and dynamic variable substitution.

### Tests for User Story 3 (required) ⚠️

- [x] T029 [P] [US3] Pytest test for HTML email template rendering — verify Design 4 elements present (dark background `#1a1a1a`, gold button `#d4a017`, wordmark, serif heading, username in greeting) in `users/tests/test_email_templates.py`
- [x] T030 [P] [US3] Pytest test for plain-text email template rendering — verify all dynamic variables substituted and URL present in `users/tests/test_email_templates.py`
- [x] T031 [P] [US3] Pytest test for `email_verification_send` service — verify context variables passed correctly to template render in `users/tests/test_email_templates.py`

### Implementation for User Story 3

- [x] T032 [US3] Redesign HTML email template in `users/templates/users/emails/email_verification.html` — replace current generic SaaS styling (white card, purple button) with Design 4 dark theme:
  - Background: `#1a1a1a`
  - Container: `#2a2a2a` elevated surface
  - Heading: serif (`Georgia, 'Times New Roman', serif`), color `#ffffff`
  - Greeting: "Hi {{ user.username }}" (changed from email)
  - CTA button: gold background `#d4a017`, dark text `#1a1a1a`, border-radius 8px
  - Body text: sans-serif, `#cccccc`
  - Wordmark: "AfroUrban" in uppercase tracked sans at top
  - Footer: subdued `#757575` text with site name
  - Expiry notice: "This link expires in {{ expiry_days }} days."
  - Fallback URL: full `{{ verification_url }}` displayed below button
  - Keep inline styles; use `<style>` block in `<head>` for base styles
- [x] T033 [US3] Redesign plain-text email template in `users/templates/users/emails/email_verification.txt` — update greeting to use username, include wordmark header, keep all dynamic variables, ensure clear URL display
- [x] T034 [US3] Verify `email_verification_send` service in `users/services.py` passes correct context — confirm `user` object is accessible for `.username`, `base_url` comes from `USERS_EMAIL_VERIFICATION_BASE_URL`, `verification_url` points to `/registration/email-verification?token=...`
- [ ] T035 [US3] Manual visual QA: send test email, verify rendering in Gmail (web), Apple Mail (desktop), and Outlook (web) — fix any rendering issues
  - _Automated pre-check done_: template hardened for email clients (table layout, inline styles, `bgcolor` fallbacks, VML button for Outlook desktop, dark `color-scheme` meta) and rendered in Chromium + WebKit at 800px/375px with no issues. Real-client checks in Gmail/Apple Mail/Outlook are still pending.

**Checkpoint**: Verification emails branded with Design 4. Both HTML and plain-text versions render correctly.

---

## Phase 6: User Story 4 - User Chooses Password Instead of Passkey (Priority: P2)

**Goal**: User toggles from passkey to password tab, enters a custom password (min 8 chars), confirms it, and submits. Account created with password instead of passkey.

**Independent Test**: Toggle to password tab, fill password + confirm, submit, verify success. Test with short password → validation error. Test with mismatched passwords → validation error.

### Tests for User Story 4 (required) ⚠️

- [x] T036 [P] [US4] Vitest unit test for password validation in Zod schema (min 8 chars, mismatch with confirm) in `frontend/tests/registration/schemas.test.ts` (extend T010)
- [x] T037 [P] [US4] Vitest component test for `PasswordTab` rendering and show/hide toggle in `frontend/tests/registration/password-tab.test.tsx`

### Implementation for User Story 4

- [x] T038 [US4] Create `PasswordTab` component (`'use client'`) in `frontend/src/app/registration/_components/PasswordTab.tsx` — password input with show/hide visibility toggle icon, password confirm input with show/hide toggle, min 8 chars helper text, client-side validation for match and min length
- [x] T039 [US4] Integrate `PasswordTab` into `RegistrationForm` in `frontend/src/app/registration/_components/RegistrationForm.tsx` — when authMethod is "password", render PasswordTab instead of PasskeyTab, pass user-entered password and confirm to Server Action, display field-level errors from backend (e.g., password too common)
- [x] T040 [US4] Update `registerUser` Server Action in `frontend/src/app/registration/actions.ts` — when `authMethod === "password"`, use the user-provided password/confirm directly (no server-generated random password). Ensure password is never logged.

**Checkpoint**: Password mode functional. Users can toggle between passkey and password and complete registration with either method.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end testing, visual QA, and production readiness.

- [x] T041 [P] Playwright E2E test: full registration flow (form elements, passkey tab, validation) — in `frontend/tests/e2e/registration.spec.ts`
- [x] T042 [P] Playwright E2E test: email verification flow — page loads without JS errors — in `frontend/tests/e2e/registration.spec.ts`
- [x] T043 [P] Playwright E2E test: form validation errors — submit empty form, verify page stays on form — in `frontend/tests/e2e/registration.spec.ts`
- [x] T044 [P] Visual QA: compare registration page against design reference at `http://localhost:4000/design4/register` — verify gold trim, sticky nav, split-panel layout, typography, spacing, CTA styling. Note any deviations and verify they are justified by spec clarifications.
- [x] T045 [P] Visual QA: verify Design 4 tokens used correctly — gold `#d4a017` only for primary actions, serif for narrative headings, uppercase tracked sans for labels/tabs/buttons
- [x] T046 Accessibility check: verify form labels are associated with inputs, tab order is logical, error messages are announced to screen readers, color contrast meets WCAG AA on dark background
- [x] T047 Run `npm run build` in `frontend/` — verify standalone output compiles without errors, all routes are prerendered or dynamic as expected
- [x] T048 Run `npm run lint` in `frontend/` — verify ESLint `next/core-web-vitals` passes with zero warnings
- [x] T049 Run `poetry run ruff check .` — verify zero new Ruff warnings from email template changes
- [x] T050 Run `poetry run mypy .` — verify zero new mypy errors
- [x] T051 Run quickstart.md validation — execute each step in `specs/012-frontend-registration-flow/quickstart.md` and verify expected results
- [x] T052 [P] Update `specs/012-frontend-registration-flow/data-model.md` if any implementation diverged from design

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — verify existing infrastructure
- **Foundational (Phase 2)**: Depends on Phase 1 directory structure — BLOCKS all user stories
- **User Story 1 (Phase 3)**: Depends on Phase 2 (schemas, types) — registration page + Server Action
- **User Story 2 (Phase 4)**: Depends on Phase 2 (schemas, types) — confirmation page, can start in parallel with US1
- **User Story 3 (Phase 5)**: Depends on Phase 2 (no frontend dependencies) — email templates, can start in parallel with US1/US2
- **User Story 4 (Phase 6)**: Depends on US1 (RegistrationForm, Server Action) — adds password mode to existing form
- **Polish (Phase 7)**: Depends on US1, US2, US3, US4 all complete

### User Story Completion Order

```
Phase 1 (Setup)
    ↓
Phase 2 (Foundational)
    ↓
┌───────┬───────────┬───────────┐
│  US1  │   US2     │   US3     │  ← All P1, can be parallel
│ (P1)  │   (P1)    │   (P1)    │
└───┬───┴─────┬─────┴─────┬─────┘
    ↓         ↓           ↓
    └─────────┴───────────┘
              ↓
           US4 (P2)  ← Depends on US1 form structure
              ↓
       Phase 7 (Polish)
```

### Parallel Opportunities

- **Phase 1**: T001, T002, T003 can run simultaneously
- **Phase 2**: T005, T006, T007 can run simultaneously (all in same file or related files)
- **Phase 3 tests**: T010, T011, T012 can run simultaneously
- **Phase 4 tests**: T021, T022 can run simultaneously
- **Phase 5 tests**: T029, T030, T031 can run simultaneously
- **Phase 5 implementation**: T032 and T033 can be done in parallel (different template files)
- **US1, US2, US3**: All three P1 user stories can start in parallel after Phase 2
- **Phase 7**: T041, T042, T043, T044, T045 can all run simultaneously

### MVP Scope (Phase 1 + 2 + 3 only)

The MVP delivers User Story 1: a visitor can register at `/registration` (passkey only), the backend creates the account and sends the existing (pre-redesign) verification email. US2 (confirmation page) and US3 (branded emails) can follow incrementally.

---

## Implementation Strategy

### Incremental Delivery

1. **MVP (US1 only)**: Registration page with passkey → backend creates user → existing email sent. Deployable independently.
2. **+US2**: Add confirmation page → users can verify email. Full registration loop closed.
3. **+US3**: Redesign email templates → branded experience end-to-end.
4. **+US4**: Add password toggle → broader device/browser support.
5. **Polish**: E2E tests, visual QA, accessibility, production build verification.

### Files by Phase

| Phase | Files Created/Modified |
|-------|----------------------|
| 1 | `.env.local` (verify), settings files (verify) |
| 2 | `_lib/schemas.ts`, `_lib/types.ts`, `_lib/parse-errors.ts` |
| 3 (US1) | `actions.ts`, `_components/RegistrationIntro.tsx`, `_components/PasskeyTab.tsx`, `_components/AuthMethodTabs.tsx`, `_components/RegistrationForm.tsx`, `_components/RegistrationSuccess.tsx`, `page.tsx` |
| 4 (US2) | `email-verification/actions.ts`, `email-verification/_components/VerificationSuccess.tsx`, `_components/VerificationError.tsx`, `_components/VerificationInstructions.tsx`, `email-verification/page.tsx` |
| 5 (US3) | `users/templates/users/emails/email_verification.html`, `users/templates/users/emails/email_verification.txt` |
| 6 (US4) | `_components/PasswordTab.tsx`, update `RegistrationForm.tsx`, update `actions.ts` |
| 7 | `tests/e2e/registration.spec.ts`, various test files |
