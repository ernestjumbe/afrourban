# Quickstart: Frontend Registration Flow

**Feature**: 012-frontend-registration-flow  
**Date**: 2026-05-03

## Prerequisites

- Backend Django server running (dev: `task up`, which uses `infra/docker-compose.local.yml`)
- Frontend Next.js dev server running (dev: `cd frontend && npm run dev -- --port 3030`)
- Database migrated: `task migrate`
- Email backend configured (dev: console backend is fine for testing)

## Dev Environment Setup

### 1. Backend: Email Verification Base URL

Already set in `backend/config/settings/local.py` and `development.py`; override with the `USERS_EMAIL_VERIFICATION_BASE_URL` environment variable:
```python
# backend/config/settings/local.py
USERS_EMAIL_VERIFICATION_BASE_URL = "http://localhost:3030"
```

This ensures verification links in emails point to the frontend dev server.

### 2. Frontend: API Base URL

Set in `frontend/.env.local` (see `frontend/.env.example`):
```env
FRONTEND_PORT=3030
SITE_URL=http://localhost:3030
API_URL=http://localhost:8000/api/v1
```

### 3. Verify WebAuthn Support

Passkey registration requires a secure context (HTTPS or localhost). The frontend dev server on `localhost:3030` qualifies. If testing on a network IP, use HTTPS.

## Testing the Flow

### Manual E2E Test

1. Navigate to `http://localhost:3030/registration`
2. Verify the page renders with:
   - Gold trim at top
   - Sticky nav with AfroUrban wordmark
   - Left panel: editorial intro ("Create your account.")
   - Right panel: registration form with Passkey/Password tabs
3. Test password mode:
   - Click "Password" tab
   - Fill in username, email, password (≥8 chars), confirm password
   - Check "I agree..." checkbox
   - Click "Create account"
   - Verify success message: "Check your email"
4. Check backend console for verification email output
5. Copy the `token` from the verification URL in the email
6. Navigate to `http://localhost:3030/registration/email-verification?token=<copied-token>`
7. Verify success state with link to login

### Test Error States

| Test | Expected |
|------|----------|
| Submit with empty fields | Inline validation errors on each required field |
| Submit with short password (<8 chars) | "Password must be at least 8 characters" |
| Submit with mismatched passwords | "Passwords do not match" |
| Submit without checking terms | Terms checkbox error |
| Submit duplicate verified email | "This email is already in use." |
| Submit taken username | "This username is already in use." |
| Navigate to `/registration/email-verification` without `?token=` | Instructional content |
| Navigate with invalid token | Error with link to login |
| Navigate with expired token | Error with link to login |

### Backend: Email Template Testing

```bash
# Render the email template with test context
cd backend
poetry run python manage.py shell
>>> from django.template.loader import render_to_string
>>> html = render_to_string("users/emails/email_verification.html", {
...     "user": type("User", (), {"username": "kwame-test", "email": "test@example.com"})(),
...     "verification_url": "http://localhost:3030/registration/email-verification?token=test123",
...     "base_url": "http://localhost:3030",
...     "site_name": "AfroUrban",
...     "expiry_days": 7,
... })
>>> print(html)
```

## Running Automated Tests

```bash
# Backend email tests
cd backend
poetry run pytest apps/users/tests/test_email_templates.py

# Frontend unit/component tests
cd frontend
npx vitest run

# Frontend E2E tests
cd frontend
npx playwright test registration.spec.ts
```

## Key Files

| File | Purpose |
|------|---------|
| `frontend/src/app/registration/page.tsx` | Registration page (RSC shell) |
| `frontend/src/app/registration/actions.ts` | `registerUser` Server Action |
| `frontend/src/app/registration/email-verification/page.tsx` | Confirmation page |
| `frontend/src/app/registration/email-verification/actions.ts` | `verifyEmail` Server Action |
| `backend/apps/users/templates/users/emails/email_verification.html` | HTML email template |
| `backend/apps/users/templates/users/emails/email_verification.txt` | Plain-text email template |
| `backend/apps/users/conf.py` | `EMAIL_VERIFICATION_BASE_URL` setting (existing) |
