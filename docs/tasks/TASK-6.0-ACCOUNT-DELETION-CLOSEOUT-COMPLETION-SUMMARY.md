# TASK 6.0: Account Deletion Close-out: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md): implemented
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 6
**Completed**: 2026-12-13 21:10:00 UTC+1

## What was done

- **Project docs:**
  - `docs/features.md` now describes staged account deletion, admin-managed staff accounts, immediate organization deletion, the two frontend pages, and the daily beat purge. Before this, it said beat had no scheduled workload.
  - `AGENTS.md` has a new Recent Changes line.
  - The design status is now "Implemented".
- **Backend gates:**
  - `task test:backend`: 1,076 passed.
  - `task lint:backend`: clean.
  - `task typecheck:backend`: clean (172 files).
- **Frontend gates (from Phase 5):** lint and tsc clean, Vitest 142, Playwright 20 (whole suite), `next build` OK.

## Manual end-to-end check

**Why it ran natively, not with `task up`:** the local Compose stack has no mail service, so cancel emails could not be delivered there. Instead Django and `next dev` ran natively against a scratch settings module outside the repo. It used:

- a throwaway SQLite database
- the file-based email backend
- a local-memory cache
- a scratch media folder

The test accounts were seeded with the project factories, and the flow was driven in the browser.

| Step | Result |
| --- | --- |
| Owner opens `/settings/account` | "You still own organizations." Alpha Kitchen shows "2 events · 1 upcoming". |
| Owner deletes the organization by typing `alpha kitchen` | The button unlocked; the page re-rendered with the account form. Organizations 0, events 0, logo file removed. |
| Wrong password | "Incorrect password." shown on the field. |
| Correct password + `DELETE` | Signed out to `/?notice=account-deletion-scheduled`, which shows the notice. Login returns 401, and `/settings/account` redirects to login. |
| Email | Sent to the owner with the subject "Your account is scheduled for deletion – Afrourban" and a `/account-deletion/cancel?token=…` link. |
| Cancel link, then "Keep my account" | "Your account is safe." Login returns 200 again, and a cancellation email was sent. |
| Same link again | The generic "This link is invalid or has expired" message. |
| Member requests deletion (API) | 202, with purge scheduled 30 days ahead. |
| Staff self-service | GET returns the `admin_managed` blocker; POST returns 403. |
| Superuser schedules staff | 202, and staff login then returns 401. Superuser targeting themself returns 403. |
| Purge (both requests made due) | `--dry-run`: "Would purge 2 account(s)." Then "Purged 2 account(s)." The users and profiles are gone, the avatar file is removed, and the request rows remain with `user=None`, `status=purged` and `cancel_token=None`. The logs carry ids only. |

## Not covered

- **The Compose stack itself:** the Celery worker and beat running the purge on schedule. The task, the beat entry and the command each have tests, and the command ran by hand.
- **PostgreSQL:** the manual check used SQLite.
