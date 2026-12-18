# TASK 4.0: Profile editing end-to-end tests and docs - completion summary

**Feature**: Profile editing pages - [design](../features/profile-editing/design.md), [tasks](../features/profile-editing/tasks.md)
**Phase**: 3 - End-to-end tests and project docs

## What was implemented

- `backend/apps/users/management/commands/create_test_user.py`: DEBUG-only command that creates an email-verified user with a profile, reading the password from stdin (tests in `apps/users/tests/test_create_test_user_command.py`).
- `frontend/tests/e2e/support/django.ts`: creates fresh users through `E2E_DJANGO_MANAGE`, signs in through the real login form, waits for hydration, tracks cross-origin requests, and opens secondary contexts with the project's settings.
- Specs:
  - `account-profile.spec.ts`: signed-out redirect; profile edit, avatar upload and remove; no browser request leaves the site's origin.
  - `account-organizations.spec.ts`: address-required error (values kept), create, online-only toggle, logo upload served via `/media/`, and a 404 for a second user opening the owner's edit page.
  - `account-settings.spec.ts`: username change then cooldown error; wrong current password, password change, sign-in with the new password.
- `playwright.config.ts` accepts self-signed certificates for `https://localhost`.
- Docs: `docs/features.md`, root `AGENTS.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD`, `backend/apps/users/docs/AGENTS.MD`, design decisions in `design.md`.

## Design decisions

- Fresh users per test (the username cooldown makes shared users unrepeatable); email verification cannot be automated in the local stack because mail delivery fails there.
- Account specs skip without `E2E_DJANGO_MANAGE`, so existing Django-free runs are unchanged.

## Environment finding (not fixed here)

The local HTTPS gateway (nginx, config not in this branch) returns 502 "upstream sent too big header" for server actions that update the session, because the response carries two Auth.js session cookies. Raise `proxy_buffer_size` / `proxy_buffers` (16k+) in any nginx in front of Next.js.

## Testing

- Playwright: 21/21 pass against a managed dev server on port 3031 with Django at `http://localhost:8010`.
- Vitest: 261 pass. Backend: 970 pytest pass; ruff and mypy clean.
