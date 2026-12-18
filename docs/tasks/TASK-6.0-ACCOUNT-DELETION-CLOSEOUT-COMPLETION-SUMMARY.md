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

## Compose worker and beat check (2026-12-13)

**Setup.** The Compose services ran from `infra/docker-compose.local.yml` in a separate project (`afrourban-purgecheck`):
- `django`, `celery_worker` and `celery_beat`, plus a throwaway PostgreSQL 16 and Valkey 8, so the developer's own database and Valkey were not touched.
- A scratch settings module imported `config.settings.local` and changed only the media root and the email backend (file-based), so seed files and mail went to a shared volume.
- `USERS_ACCOUNT_DELETION_GRACE_DAYS=0`.

**Seed.** Four requests:
- a due member with an avatar, a personal event with a cover image, and an audit entry on another user's event
- a request that is not due yet
- a cancelled request
- a due user who gained an organization after requesting

**Results:**
- **Worker:** `celery call users.purge_due_account_deletions` from the django container went through Valkey to the worker, which returned `1`.
  - The member was purged: the request row was kept with no user and its token cleared, the personal event was deleted, the audit actor became null, and both media files were removed.
  - The other requests: the one not yet due stayed pending, the cancelled one was untouched, and the late owner was marked `failed` with reason `owns_organizations`.
  - Logs carried ids only.
- **Beat:** beat loaded the real entry (`crontab 0 3 * * *`). A beat container run with that entry set to every minute sent `users-purge-due-account-deletions`, and the worker produced the same result. The next tick returned `0`.
- **Bug found and fixed:** on PostgreSQL, cancelling by token (and admin cancel) failed with "FOR UPDATE cannot be applied to the nullable side of an outer join".
  - Cause: both queries used `select_for_update().select_related("user")`, and `user` is now nullable.
  - Fix: both now lock only the request row, with `select_for_update(of=("self",))`.
  - SQLite ignores `FOR UPDATE`, so the SQLite test suite could not catch this.
- **Backend suite on PostgreSQL:** 1,068 passed. The 8 failures were `tests/test_pre_commit_config.py`, which reads repo-root files that the container does not mount.

## Not covered

- **The 03:00 UTC firing itself:** the purge check ran beat on an every-minute schedule. The real crontab entry is covered by a test and was confirmed loaded.
- **CI on PostgreSQL:** the test settings use SQLite, so locking bugs that only appear on PostgreSQL can return unnoticed.
