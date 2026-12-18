# TASK 1.0: Account Deletion Foundation: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md)
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 1
**Completed**: 2026-12-12 21:03:30 UTC+1

## What was implemented

- **Grace setting.** `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30, read from the environment) is in `backend/config/settings/base.py`. It is exposed as `app_settings.ACCOUNT_DELETION_GRACE_DAYS` in `backend/apps/users/conf.py`, and negative or invalid values fall back safely.
- **`AccountDeletionRequest` model** (`backend/apps/users/models.py`, migration `0007_account_deletion_request`):
  - It comes with the `AccountDeletionInitiator` and `AccountDeletionStatus` choice classes.
  - It has a one-to-one `user` (`SET_NULL`), `requested_by` (`SET_NULL`), the status and date fields, `failure_reason` and `user_id_snapshot`.
  - It is indexed on `(status, scheduled_purge_at)` for the purge query.
- **Read-only admin** for deletion requests (`backend/apps/users/admin.py`). Add, change and delete are disabled, and the cancel token is never shown.
- **Audit actor survives user deletion.** `EventAuditEntry.actor` is now `SET_NULL` and nullable (migration `events/0002_audit_actor_set_null`). The audit admin list shows "Deleted user" for a null actor.

## Design decisions

- **`cancel_token` is nullable** instead of being cleared to an empty string. A unique `CharField` would reject a second `""`, so used or purged tokens are stored as `NULL`. Phases 3 and 4 in tasks.md and FR-1 in the design were updated to match.
- **Audit entries are not exposed by any API serializer**, so the "Deleted user" label is only needed in the Django admin.
- **Parallel Group A (1.2 and 1.3) was done inline** rather than by sub-agents. The two edits were small and touched separate files, so starting agents would have cost more than it saved.

## Key files

- `backend/config/settings/base.py`, `backend/apps/users/conf.py`
- `backend/apps/users/models.py`, `backend/apps/users/admin.py`, `backend/apps/users/migrations/0007_account_deletion_request.py`
- `backend/apps/events/models.py`, `backend/apps/events/admin.py`, `backend/apps/events/migrations/0002_audit_actor_set_null.py`
- `backend/apps/users/tests/factories.py` (`AccountDeletionRequestFactory`)
- `backend/apps/users/tests/test_account_deletion_models.py`, `backend/apps/events/tests/test_audit_actor_deletion.py`
- Docs: `backend/apps/users/docs/architecture.md`, `backend/apps/events/docs/architecture.md`

## Testing

- `poetry run pytest apps/users apps/events`: 148 passed, including 8 new tests covering:
  - the factory defaults
  - the one-request-per-user rule
  - the request row surviving user deletion
  - several cleared tokens coexisting
  - the string representation
  - the audit row kept with a null actor
  - the admin "Deleted user" label
- `ruff check` and `mypy` are clean for the users, events and config modules.
- The full backend suite was run at phase close (see tasks.md 1.6 notes).
