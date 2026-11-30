# Feature Specification: Frontend Registration Flow with Email Verification

**Feature Branch**: `012-frontend-registration-flow`  
**Created**: 2026-05-03  
**Status**: Draft  
**Input**: User description: "Create the user registration flow in the frontend based on the design at /design4/register, integrated with the Django backend. Create email templates in the users app in both text and HTML versions with dynamic variables and frontend-matching design. Registration page at /registration; confirmation page passes confirmation code as URL parameter. Base URL in confirmation email must be configurable for dev/production environments."

## Clarifications

### Session 2026-05-03

- Q: How should the registration flow prevent abuse (bots, spam registrations, email exhaustion)? → A: Backend-only — rely on existing Django REST Framework throttling and infrastructure-level rate limiting (e.g., reverse proxy). Frontend shows a generic error when the user is throttled; no client-side cooldown or CAPTCHA is required for the initial launch.
- Q: What password strength policy applies when the user switches to password mode? → A: Minimum 8 characters with no additional complexity rules (letters, numbers, symbols all optional). Length is the primary strength factor. Matches Django's default `AUTH_PASSWORD_VALIDATORS` behavior; frontend enforces the 8-character minimum client-side, and any additional backend validator errors are displayed as field-level messages.
- Q: Where is the passphrase generated — client-side or server-side? → A: Neither — the default authentication method is a FIDO passkey (WebAuthn credential), not a word-based passphrase. The "Passphrase" tab shown in the design reference is replaced with a "Passkey" tab that triggers browser WebAuthn registration. The word chips, "Show passphrase," and "Regenerate" controls from the design reference do not apply to this implementation.
- Q: How does the passkey registration integrate with the existing backend register endpoint (which requires a password field)? → A: Use passkey and email for registration. The frontend creates the user via the existing register endpoint with a server-generated random password (invisible to the user), then immediately registers the passkey credential via the existing WebAuthn endpoints. The user's experience is "I registered with email and passkey" — the bridging random password is an implementation detail never exposed to the user.
- Q: Is the "resend verification email" flow in scope for this feature, or does it rely on the existing flow on the login page? → A: Out of scope. The confirmation page's error state (invalid/expired token) includes a link to the login page where the existing "Resend verification" flow already lives. No new resend UI or page is built as part of this feature.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - New Visitor Creates an Account (Priority: P1)

A visitor arrives at the AfroUrban site, navigates to the registration page at `/registration`, and creates an account using their email, a chosen username, and a passkey (the default secure method via FIDO/WebAuthn). The registration creates the user account and immediately registers the passkey credential. After submitting, they receive a verification email and can confirm their email address to activate the account.

**Why this priority**: This is the primary onboarding path for all new users. Without it, no one can create an account or access authenticated features. Registration is the first touchpoint and must work end-to-end.

**Independent Test**: Can be fully tested by opening the `/registration` page in a browser, filling in username and email, completing the WebAuthn passkey prompt, and verifying that the backend creates the user, registers the passkey credential, and sends a verification email. Delivers the complete account creation flow independent of login or other features.

**Acceptance Scenarios**:

1. **Given** a visitor is on the registration page at `/registration` with the passkey tab active, **When** they fill in a valid username, email, accept the terms, and complete passkey registration via their browser's WebAuthn prompt, **Then** the account is created in the backend with the passkey registered as the primary credential, a verification email is sent, and the page displays a confirmation message instructing them to check their email.
2. **Given** a visitor submits the registration form, **When** the email is already associated with a verified account, **Then** the form displays an appropriate error message ("An account with this email already exists") and no duplicate account is created.
3. **Given** a visitor submits the registration form, **When** the username is already taken by another user, **Then** the form displays an error indicating the username is unavailable.
4. **Given** a visitor submits the registration form with invalid data (e.g., malformed email, username shorter than 3 characters), **When** the form is validated, **Then** inline validation errors are shown for each invalid field before submission reaches the backend.
5. **Given** a visitor with an existing unverified account for the same email registers again, **When** they submit, **Then** the old unverified account is superseded (replaced) and a new verification email is sent.

---

### User Story 2 - User Verifies Email via Confirmation Link (Priority: P1)

A new user receives the verification email, clicks the confirmation link, and is taken to a page at `/registration/email-verification` that completes the email verification process using the token embedded in the URL.

**Why this priority**: Email verification is the final step that activates the account. Without it, the registration loop is incomplete, and the user cannot log in or access any authenticated features.

**Independent Test**: Can be tested by sending a verification email (or using a known test token) and navigating to the confirmation URL with the token as a query parameter. The page processes the token independently and displays the result.

**Acceptance Scenarios**:

1. **Given** a user has received a verification email with a valid token, **When** they click the link and the confirmation page loads with `?token=<valid_token>` as a URL parameter, **Then** the token is extracted and sent to the backend, the email is marked verified, and the user sees a success confirmation with an option to proceed to login.
2. **Given** a user navigates to the confirmation page with an expired or invalid token, **When** the page processes the token, **Then** the user sees a clear error message explaining the token is invalid or expired, with a link to the login page where they can request a new verification email.
3. **Given** a user navigates to the confirmation page without a token parameter, **When** the page loads, **Then** the user sees an instructional message explaining how email verification works and what to do if they need a new verification link.

---

### User Story 3 - User Receives a Branded Verification Email (Priority: P1)

A newly registered user receives a verification email that is visually consistent with the AfroUrban brand, clearly communicates the required action, and includes all necessary dynamic information (username, expiry period, verification link).

**Why this priority**: The email is the bridge between registration and activation. A well-designed, trustworthy email increases completion rates and reinforces the brand. The plain-text fallback ensures accessibility.

**Independent Test**: Can be tested by triggering the email send and inspecting both the HTML and plain-text versions in multiple email clients for correct content, dynamic values, and visual consistency with the AfroUrban brand.

**Acceptance Scenarios**:

1. **Given** a user has just registered, **When** the verification email is sent, **Then** the HTML email displays: the AfroUrban wordmark, the user's username, a clear gold call-to-action button with the verification link, the token expiry period (e.g., "This link expires in 7 days"), and the site name.
2. **Given** a user receives the verification email, **When** they view it in an email client that prefers plain text (or has images disabled), **Then** a readable plain-text version is available with the same information and a clearly visible verification URL.
3. **Given** the application is deployed in a development environment, **When** the verification email is sent, **Then** the base URL in the verification link reflects the development domain as configured in `USERS_EMAIL_VERIFICATION_BASE_URL`.
4. **Given** the application is deployed in production, **When** the verification email is sent, **Then** the base URL in the verification link reflects the production domain as configured in `USERS_EMAIL_VERIFICATION_BASE_URL`.

---

### User Story 4 - User Chooses Password Instead of Passkey (Priority: P2)

A visitor prefers to use a traditional password instead of a passkey. They toggle the registration form to password mode and complete registration with a password they choose.

**Why this priority**: The design reference includes both authentication modes, but passkey is the default and recommended experience. Password mode is a secondary option for users who prefer it or whose devices/browsers do not support WebAuthn.

**Independent Test**: Can be tested by toggling the authentication method tab on the registration form from "Passphrase" to "Password," filling in a custom password, and submitting successfully. The password flow is self-contained within the form.

**Acceptance Scenarios**:

1. **Given** a visitor is on the registration page with the passkey tab active (showing the passkey registration prompt), **When** they click the "Password" tab, **Then** the passkey UI is replaced with a password input field (with show/hide toggle), and all other form fields remain unchanged.
2. **Given** a visitor has switched to password mode and entered a password of at least 8 characters, **When** they submit the form, **Then** the account is created using their chosen password instead of a passkey. If the password is shorter than 8 characters, an inline validation error is shown and submission is blocked.

---

### Edge Cases

- **Superseded unverified account**: When a user with an unverified account (same email) registers again, the existing unverified account and its tokens are deleted and replaced. The user receives a fresh verification email. This is already handled by the backend `user_create` service.
- **Email delivery failure (SMTP error)**: The user account is still created but remains unverified. The backend logs the error. The user sees a generic success message ("Check your email") since the system cannot distinguish delivery failures at the frontend layer. The user can use the existing "Resend verification" flow accessible from the login page (out of scope for this feature).
- **Already-used verification token**: The token is deleted upon successful verification. If re-used, the confirmation page shows "token invalid" with an option to request a new one.
- **Network loss during form submission**: The form remains in its current state with the user's data preserved. An error message is shown ("Something went wrong. Please try again.") and the submit button is re-enabled.
- **Bookmarked confirmation page without token**: The page renders instructional content explaining the verification process rather than showing an error state.
- **Concurrent registration with same email**: The backend handles this atomically within a database transaction. The second request either supersedes the first (if unverified) or fails with a duplicate email error (if verified).
- **Passkey registration failure after user creation**: When the user account is created successfully but the subsequent passkey registration fails (e.g., browser cancels WebAuthn prompt, device timeout), the user account still exists with a server-generated random password as a fallback. The user is prompted to retry passkey registration or switch to password mode. The account is not left in an unrecoverable state.
- **Very long email addresses or usernames**: Client-side validation enforces maximum lengths (email: 255 characters per the user model; username: 30 characters per `USERNAME_INPUT_MAX_LENGTH`) before the request reaches the backend.
- **Abuse / rate limiting**: The backend relies on existing Django REST Framework throttling and infrastructure-level rate limiting (reverse proxy) to prevent registration abuse. When a user is throttled, the frontend displays a generic error message ("Too many attempts. Please try again later.") returned by the backend. No client-side cooldown or CAPTCHA is required for the initial launch.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The frontend MUST provide a publicly accessible registration page at the URL path `/registration` that renders the registration form within the AfroUrban page shell (gold trim, sticky nav, dark canvas).
- **FR-002**: The registration form MUST include the following fields: username (with format hint: "3–24 characters, letters, numbers, and dashes"), email, and an authentication method. The authentication method MUST default to passkey (FIDO2/WebAuthn) with a tab toggle to switch to password mode.
- **FR-003**: The registration form MUST include a required checkbox for agreeing to community guidelines and privacy policy before submission is allowed.
- **FR-004**: The registration form MUST include a link to the login page for visitors who already have an account.
- **FR-005**: The registration form MUST perform client-side validation on all fields (required, format, length) and display inline error messages before allowing submission.
- **FR-005a**: When in password mode, the form MUST enforce a minimum password length of 8 characters client-side. No additional complexity requirements (character class diversity) are enforced client-side; the backend may apply additional validators configured in Django's `AUTH_PASSWORD_VALIDATORS` and their errors are surfaced as field-level messages.
- **FR-006**: The frontend MUST submit registration data to the backend via Next.js Server Actions — never directly from the browser. For password mode: the Server Action calls `POST /api/v1/auth/register/`. For passkey mode: the Server Action first creates the user via `POST /api/v1/auth/register/` with a server-generated random password, then immediately registers the passkey credential via the existing WebAuthn endpoints. The random password is never returned to or seen by the user.
- **FR-007**: The Server Action MUST validate the Django API response and return structured success or field-level error information to the form.
- **FR-008**: After successful registration, the frontend MUST display a confirmation message informing the user to check their email for a verification link. The user MUST NOT be automatically logged in.
- **FR-009**: The backend MUST send a verification email containing: the AfroUrban site name, the recipient's username, a clickable verification link (with token as URL parameter pointing to `/registration/email-verification?token=<value>`), the token expiry period in days, and a plain-text fallback including the full verification URL.
- **FR-010**: The base URL embedded in the verification email's confirmation link MUST be read from the existing Django setting `USERS_EMAIL_VERIFICATION_BASE_URL`, allowing different values per environment without code changes.
- **FR-011**: Email templates MUST be provided in both HTML (`users/templates/emails/email_verification.html`) and plain-text (`users/templates/emails/email_verification.txt`) versions, accepting the dynamic context variables: `user`, `verification_url`, `base_url`, `site_name`, `expiry_days`.
- **FR-012**: The HTML email template MUST follow the AfroUrban Design 4 visual language: dark background (`#1a1a1a`), gold (`#d4a017`) primary CTA button, serif heading for the email title, the AfroUrban wordmark, and a clean single-column layout matching the site's editorial aesthetic.
- **FR-013**: The plain-text email template MUST include all the same information as the HTML version in a readable, structured format with the full verification URL clearly visible.
- **FR-014**: The frontend MUST provide a confirmation page at `/registration/email-verification` that extracts the `token` URL search parameter and sends it to the backend endpoint `POST /api/v1/auth/email-verification/verify/` via a Server Action or Route Handler.
- **FR-015**: The confirmation page MUST handle and display distinct UI for three states: (a) valid token → success with link to login, (b) invalid or expired token → error with link to the login page (where the existing resend verification flow lives), (c) missing token → instructional content explaining the verification process.
- **FR-016**: The passkey tab MUST trigger the browser's WebAuthn credential creation flow and display appropriate status (prompting, creating, success, or error). The password tab MUST display a single password input with a show/hide visibility toggle and an 8-character minimum length hint.

### API Contract & Versioning *(mandatory when APIs are added or changed)*

- **API-001**: No new API endpoints are introduced. The existing registration endpoint `POST /api/v1/auth/register/` and verification endpoint `POST /api/v1/auth/email-verification/verify/` are consumed by the frontend as-is.
- **API-002**: The API version is v1; both endpoints are already registered under the `/api/v1/auth/` namespace.
- **API-003**: API documentation via drf-spectacular already covers both endpoints. No schema changes are required as part of this feature.
- **API-004**: N/A — no API deprecations are introduced by this feature.

### Frontend Architecture & BFF Constraints *(mandatory when frontend is added or changed)*

- **FE-001**: Frontend routes MUST use `frontend/src/app`. The registration page resides at `frontend/src/app/registration/page.tsx`. The confirmation page resides at `frontend/src/app/registration/email-verification/page.tsx`.
- **FE-002**: Route-local components, logic, and types MUST be colocated under their respective route segments:
  - `frontend/src/app/registration/` owns: `page.tsx` (registration form page), `actions.ts` (registerUser Server Action), `_components/` (RegistrationForm, PassphraseDisplay, PasswordInput, AuthMethodTabs), `_lib/` (form validation schemas, types).
  - `frontend/src/app/registration/email-verification/` owns: `page.tsx` (confirmation page), `actions.ts` (verifyEmail Server Action), `_components/` (VerificationSuccess, VerificationError, VerificationInstructions).
  - Shared form primitives (Button, TextInput, Checkbox) already exist in `frontend/src/components/` and are reused.
- **FE-003**: The registration and confirmation pages default to React Server Components. `'use client'` is applied only to the interactive form components: `RegistrationForm` (form state, tab toggling, client-side validation, passphrase display) and individual input components with show/hide toggles. The confirmation page's client boundary is limited to the token extraction and API call orchestration.
- **FE-004**: Client code MUST NOT call the Django API directly. The `registerUser` Server Action in `frontend/src/app/registration/actions.ts` handles the registration API call. The `verifyEmail` Server Action in `frontend/src/app/registration/email-verification/actions.ts` handles the email verification API call. Both run on the server.
- **FE-005**: Authentication flows MUST use Auth.js v5 Credentials against the Django API. After email verification, the user authenticates via the existing login flow (out of scope for this feature). The registration flow does not create a session — it only creates the account and triggers verification.
- **FE-006**: Frontend validation MUST use Zod: environment variables parsed via `@/lib/env`, form field schemas for registration input, and API response shapes (success/error responses from Django) validated with Zod schemas before rendering.
- **FE-007**: Frontend quality gates MUST cover: TypeScript strict mode (no `any` without justification), ESLint `next/core-web-vitals`, Vitest unit tests for form validation and Server Action response handling, Playwright E2E tests for the full registration → verification flow, and `next build` with `output: 'standalone'` passing without errors.
- **FE-008**: N/A — this feature has full frontend impact.

### UI & Styling Constraints *(mandatory when frontend is added or changed)*

- **UI-001**: The registration page MUST follow the Auth Page recipe from `guide/RECIPES.md` (Section 3): gold trim, sticky nav, centered or offset auth panel split layout (editorial intro on left, form on right), form fields with concise helper text, and a strong gold primary CTA button.
- **UI-002**: The page MUST reuse the `PageShell` component (documented in `guide/COMPONENT_GUIDE.md`) as the outer frame, providing the gold trim strip, sticky category navigation, dark geometric background, floating theme toggle, and newsletter/social footer visible in the `/design4/register` reference.
- **UI-003**: The UI MUST preserve the Design 4 visual language: dark-first editorial framing (`--color-dark-bg: #1a1a1a`), gold primary action (`--color-gold: #d4a017`), serif narrative heading ("Create your account."), uppercase tracked sans for labels, tabs, and buttons (`font-bold uppercase tracking-[2px]`), and restrained motion (short fades and slide-ins, no bounce or overshoot).
- **UI-004**: The passkey-first approach (replacing the design reference's word-based passphrase with FIDO2/WebAuthn) is an intentional deviation from the `/design4/register` visual reference. The design reference shows five-word passphrase chips with "Show passphrase" and "Regenerate" controls. This implementation replaces that with a passkey registration flow that invokes the browser's native WebAuthn prompt. The tab label changes from "Passphrase" to "Passkey." The shell header, background treatment, footer, page layout, editorial copy, and split-panel structure remain consistent with the design reference. The form panel includes the "Sign up" gold label and "Pick how you want to sign in." serif heading matching the reference's visual hierarchy. The "Already have an account? Log in" CTA uses a bordered pill button matching the reference's secondary action style.
- **UI-005**: The feature MUST avoid dashboard density, generic SaaS styling, bright blue accents, heavy shadows, neon gradients, loud pattern placement behind body copy, and decorative elements inside readable text areas.

### Key Entities *(include if feature involves data)*

- **Registration Form Data**: Transient structured data representing the user's input: `username` (3–30 chars, validated format), `email` (valid email, max 255 chars), `auth_method` (either "passkey" or "password"), `password` (only when auth_method is "password", min 8 chars), and `accepted_terms` (boolean). Validated client-side with Zod, then transformed and sent to the backend via Server Action. For passkey registration, the WebAuthn credential is created via the existing passkey registration flow.
- **Verification Token**: A cryptographically secure, time-limited token (32 bytes, URL-safe) generated by the backend and stored in the `EmailVerificationToken` model. Embedded in the confirmation email URL as a query parameter. Expires after a configurable number of days (default 7). Deleted upon successful verification or expiry.
- **User Account**: The `CustomUser` Django model entity. Created with `is_email_verified=False` during registration. Transitioned to `is_email_verified=True` upon successful token verification. Fields relevant to this flow: `email`, `username`, `is_email_verified`, `is_active`.
- **Email Template Context**: Dynamic key-value data injected into both the HTML and plain-text email templates at render time: `user` (object with `.username` and `.email`), `verification_url` (fully qualified URL including token), `base_url` (environment-specific base domain), `site_name` (string, "AfroUrban"), `expiry_days` (integer, token lifetime in days).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new visitor can complete the registration form (from page load to submission confirmation) in under 2 minutes.
- **SC-002**: 95% of valid registration form submissions result in a backend account creation and verification email dispatch within 5 seconds of form submission.
- **SC-003**: The confirmation page at `/registration/email-verification` correctly identifies and renders the appropriate UI for all three token states (valid, invalid/expired, missing) without JavaScript errors.
- **SC-004**: The HTML verification email renders correctly with the gold CTA button, wordmark, and all dynamic content visible in Gmail (web and mobile), Apple Mail (desktop and iOS), and Outlook (desktop web).
- **SC-005**: The plain-text verification email renders as readable, well-structured text with a visible verification URL in all major email clients.
- **SC-006**: Zero user-visible errors occur during the full registration flow: page load → form interaction (tab toggle, passkey registration prompt) → validation → submission → confirmation display.
- **SC-007**: When the application's environment changes from development to production, the verification link in emails automatically uses the correct domain without requiring any code or template changes — only the environment configuration value differs.

## Assumptions

- The existing Django backend registration endpoint (`POST /api/v1/auth/register/`) and email verification endpoint (`POST /api/v1/auth/email-verification/verify/`) are functional, tested, and require no changes beyond updating the email template files.
- The existing `USERS_EMAIL_VERIFICATION_BASE_URL` Django setting (in `users/conf.py`, read from Django settings) already provides the configurable base URL mechanism and will be used as-is for the verification link in emails.
- The Next.js App Router project structure (`frontend/src/app`) is already established with the `PageShell` component, design tokens (`globals.css` with CSS custom properties), and site configuration in place per the previous frontend initialization work.
- Auth.js v5 is already configured for the login flow (credential-based authentication against the Django token endpoint). This feature focuses exclusively on registration and email verification and does not modify the login, session management, or token refresh flows.
- The design reference at `http://localhost:4000/design4/register` provides the authoritative visual specification for the registration page layout, field ordering, editorial copy, and split-panel structure. The passkey tab replaces the design reference's word-based passphrase tab, but all other visual elements follow the reference.
- Mobile responsiveness is required and uses the same composed editorial layout principles from the design guide — content stacks naturally without requiring a separate mobile-only design.
- The existing `users/templates/emails/` directory is the canonical location for email templates. Existing templates there (if any) will be updated in-place rather than duplicated to a new location.
- The backend Django application URL is accessible from the Next.js server at an internal network address (e.g., `http://django:8000` in Docker Compose, or `http://localhost:8000` in local dev). The `DJANGO_API_BASE_URL` environment variable in the frontend provides this value.
