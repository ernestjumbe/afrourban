# Implementation Plan: Frontend Registration Flow with Email Verification

**Branch**: `012-frontend-registration-flow` | **Date**: 2026-05-03 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/012-frontend-registration-flow/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

Build the public registration page at `/registration` and the email-verification confirmation page at `/registration/email-verification` in the Next.js App Router frontend. The registration form defaults to FIDO2/WebAuthn passkey registration (with a password-mode toggle), communicates with the existing Django REST API exclusively through Next.js Server Actions, and triggers the backend's email-verification flow. Existing Django email templates in `users/templates/emails/` are updated to match the AfroUrban Design 4 visual language. No new backend endpoints or database migrations are required.

## Technical Context

**Language/Version**: Python 3.11 (backend), TypeScript 5.x (frontend, Next.js 16)
**Primary Dependencies**: Django 5.1.2, Django REST Framework 3.17.1, SimpleJWT 5.5.1, drf-spectacular, structlog (backend); Next.js 16, React 19, Auth.js v5, Zod, Tailwind CSS (frontend)
**Storage**: PostgreSQL (production) / SQLite (dev+test); no new tables or migrations required
**Testing**: pytest (backend), Vitest (frontend unit/component), Playwright (frontend E2E)
**Target Platform**: Linux server (Docker Compose); modern browsers with WebAuthn support for passkey registration
**Project Type**: Web application — Django REST API backend + Next.js App Router frontend (BFF pattern)
**Performance Goals**: Registration form submission < 5s p95 from submit click to confirmation display (SC-002)
**Constraints**: WebAuthn browser support required for default passkey flow; email delivery is best-effort (SMTP); password-mode fallback for non-WebAuthn devices
**Scale/Scope**: 2 new frontend routes, 2 Server Actions, ~4-6 new client components, 2 updated email templates; 0 new backend endpoints, 0 new database migrations

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [x] **Styleguide gate**: No new backend services/selectors — this feature consumes existing `user_create`, `email_verification_send`, `email_verification_verify` services. Template updates are presentation-layer only. Frontend follows App Router colocation rules per Principle VIII.
- [x] **API contract gate**: No new API endpoints. Existing `POST /api/v1/auth/register/` and `POST /api/v1/auth/email-verification/verify/` are consumed as-is. No schema changes.
- [x] **Deprecation gate**: N/A — no endpoints deprecated.
- [x] **Frontend architecture gate**: Routes at `frontend/src/app/registration/page.tsx` and `frontend/src/app/registration/email-verification/page.tsx`. Components, actions, and types colocated per route segment. Pages Router is not used.
- [x] **BFF gate**: Server Actions (`registerUser`, `verifyEmail`) broker all Django API calls. Client code never calls the Django API directly. RSC default with `'use client'` boundaries only on interactive form components.
- [x] **Auth gate**: Registration does not create a session — only creates the user account and triggers verification. Post-verification login uses the existing Auth.js v5 Credentials flow (out of scope). Server Actions attach `Authorization` header via the Auth.js session when required.
- [x] **Testing gate**: Vitest unit tests planned for Zod validation schemas, Server Action response parsing, and form component rendering. Playwright E2E tests planned for full registration → email verification journey. pytest tests for email template rendering (happy path + missing context).
- [x] **Quality gate**: Backend: `poetry run ruff check .` and `poetry run mypy .` (templates are HTML/text, no Python changes). Frontend: TypeScript strict mode, ESLint `next/core-web-vitals`, Zod validation boundaries, `next build` with `output: 'standalone'`.
- [x] **Frontend quality gate**: TypeScript strict mode enabled. Zod schemas for form input, API responses, and environment variables. ESLint `next/core-web-vitals`. Vitest for unit/component tests. Playwright for E2E registration flow. `next build` with `output: 'standalone'`.
- [x] **Design system gate**: Auth Page recipe (Section 3 of `guide/RECIPES.md`): gold trim, sticky nav, split-panel layout (editorial intro left, form right), gold primary CTA. `PageShell` component reused. Intentional deviation documented: passkey tab replaces design reference's word-based passphrase tab (clarification session 2026-05-03).
- [x] **Observability gate**: Backend: existing structlog instrumentation in `user_create`, `email_verification_send`, `email_verification_verify` covers this flow. Frontend: Server Action errors logged via `console.error`; client-side form errors surfaced to the user inline — no additional observability infrastructure required for this feature.
- [x] **Toolchain gate**: Backend commands via `poetry run`. Frontend commands via `npm run` (Next.js, Vitest, Playwright, ESLint). Both toolchains are already established in the project.

## Project Structure

### Documentation (this feature)

```text
specs/012-frontend-registration-flow/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (API contract docs)
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
frontend/
├── src/
│   ├── app/
│   │   └── registration/
│   │       ├── page.tsx                  # Registration form page (RSC shell)
│   │       ├── layout.tsx                # Optional route-group layout
│   │       ├── actions.ts               # registerUser Server Action
│   │       ├── _components/
│   │       │   ├── RegistrationForm.tsx  # 'use client' — form state, tabs, submit
│   │       │   ├── PasskeyTab.tsx        # 'use client' — WebAuthn credential create
│   │       │   ├── PasswordTab.tsx       # 'use client' — password input + toggle
│   │       │   ├── AuthMethodTabs.tsx    # 'use client' — passkey/password tab switcher
│   │       │   ├── RegistrationSuccess.tsx  # Post-submit confirmation message
│   │       │   └── RegistrationIntro.tsx    # Left-panel editorial content
│   │       ├── _lib/
│   │       │   ├── schemas.ts           # Zod schemas for form + API responses
│   │       │   └── types.ts             # Route-local TypeScript types
│   │       └── email-verification/
│   │           ├── page.tsx              # Confirmation page (RSC → client token extraction)
│   │           ├── actions.ts            # verifyEmail Server Action
│   │           └── _components/
│   │               ├── VerificationSuccess.tsx  # Valid token → success UI
│   │               ├── VerificationError.tsx    # Invalid/expired token → error UI
│   │               └── VerificationInstructions.tsx  # Missing token → instructional UI
│   ├── components/
│   │   ├── page-shell.tsx               # Reused: Design 4 page frame
│   │   └── ...                           # Reused: Button, TextInput, Checkbox primitives
│   └── lib/
│       └── env.ts                        # Reused: Zod env validation (DJANGO_API_BASE_URL)

users/
└── templates/
    └── emails/
        ├── email_verification.html       # Updated: Design 4 branded HTML template
        └── email_verification.txt        # Updated: Plain-text template
```

**Structure Decision**: Web application structure (Option 2) with existing `frontend/` (Next.js App Router) and Django apps. New code confined to `frontend/src/app/registration/` route group and `users/templates/emails/`. No new Django apps, models, or endpoints.

**Implementation note — shared shell navigation**: The Design 4 shell (UI-002) renders the seven editorial categories (Businesses, Music, Fashion, Art, Stories, Events, Podcasts) and Login as real `next/link` links on desktop and in the mobile drawer. This intentionally deviates from spec 011 FR-008 (no links to unfinished routes): those routes return 404 until their features ship. Search opens the shared `SearchModal`; the theme toggle floats bottom-right; the gold trim is pinned inside the fixed header.

## Complexity Tracking

> No constitution violations. All gates pass. No complexity justifications required.
