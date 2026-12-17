# TASK 4.0: Account Deletion API and Purge Scheduling: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md), FR-13 to FR-20
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 4
**Completed**: 2026-12-13 21:00:00 UTC+1

## What was implemented

- **Serializers** (`backend/apps/users/serializers.py`):
  - New serializers for the status payload, blockers, request input and output, and cancel input and output.
  - `confirm` must be exactly `DELETE`, with no trimming and no change of case.
  - The admin user detail gains `deletion_status` and `scheduled_purge_at`.
- **Views and routes** (`backend/apps/users/apis.py`, `urls.py`):
  - `GET`/`POST /api/v1/auth/account/deletion/` (`AccountDeletionApi`).
  - `POST /api/v1/auth/account/deletion/cancel/` (`AccountDeletionCancelApi`). It is public and has authentication turned off, so a stale `Authorization` header can't turn a cancel into a 401.
  - `POST`/`DELETE /api/v1/admin/users/{id}/deletion/` (`AdminUserDeletionApi`, `IsSuperUser`).
- **Schema scope:** the cancel path is added to `_AUTH_PUBLIC_ENDPOINT_PREFIXES` in `config/api_schema.py`, so it appears in the public schema and nothing else changes scope.
- **Scheduling:**
  - Celery task `users.purge_due_account_deletions` in `backend/apps/users/tasks.py`.
  - The first `CELERY_BEAT_SCHEDULE` entry, which runs it daily at 03:00 UTC.
  - Management command `purge_account_deletions [--dry-run]`.

## Design decisions

- **Superuser targeting their own account gets 403, not 400.** The planned 400 doesn't match the service: a superuser targeting themself goes down the self-service path, which raises `PermissionDenied` for staff. The 403 is documented.
- **Staff and superusers see `admin_managed` first** in the GET blocker list, followed by any real blockers.
- **`can_delete` is also false while a request is pending.** In practice a pending account can't authenticate, so it never sees this.
- **The admin endpoints sit under `/api/v1/admin/users/`** and so are classified as the `staff` scope in the schema. They are still enforced as superuser-only (`IsSuperUser`).
- **No sub-agents:** parallel groups A and B were done directly, as in earlier phases.

## Key files

- `backend/apps/users/{serializers,apis,urls,tasks}.py`
- `backend/apps/users/management/commands/purge_account_deletions.py`
- `backend/config/api_schema.py`, `backend/config/settings/base.py`
- Tests:
  - `test_api_account_deletion.py` (17)
  - `test_api_admin_account_deletion.py` (12)
  - `test_account_deletion_jobs.py` (5)
  - `test_api_docs.py`, with the new routes added to its inventory
- Docs:
  - `backend/docs/api/endpoints.md` (routes table and an "Account Deletion Notes" section)
  - `backend/config/docs/AGENTS.MD`
  - `backend/docs/setup.md`
  - `infra/docs/setup.md`

## Testing

- The self-service API tests log in with a real JWT, so they show that the old access token gets 401 straight after a deletion request.
- Full backend suite: 1,076 passed. `ruff` and `mypy` are clean.
