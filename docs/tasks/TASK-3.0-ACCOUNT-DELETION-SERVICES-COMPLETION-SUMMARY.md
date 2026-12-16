# TASK 3.0: Account Deletion Services: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md), FR-5 to FR-12 and FR-21
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 3
**Completed**: 2026-12-13 20:56:00 UTC+1

## What was implemented

- **Selectors** (`backend/apps/users/selectors.py`):
  - `account_deletion_blockers` returns `owns_organizations` (with each organization's event counts) and `last_superuser`.
  - `account_deletion_request_get_pending` and `account_deletion_requests_due` support the services.
- **Email templates** (`backend/apps/users/templates/users/emails/`): `account_deletion_requested` and `account_deletion_cancelled`, each as `.txt` and `.html`, in the same Design 4 dark editorial layout as the verification email.
- **Services** (`backend/apps/users/services.py`):
  - `account_deletion_request` runs its checks in this order: permission, password, already pending, blockers. It then deactivates the user, blacklists all outstanding refresh tokens, resets or creates the request row with a new cancel token, and sends the email after commit.
  - `account_deletion_cancel` (by token) and `account_deletion_admin_cancel` (superuser only) set the request to cancelled, reactivate the user, clear the token, and send the "cancelled" email after commit.
  - `account_deletion_purge` locks the row, skips anything not pending or not due, re-checks blockers (marking the request `failed` if any appear), deletes the user, removes the avatar and personal event cover files after commit, and keeps the request row with `user=None`.
  - `account_deletion_purge_due` runs each purge in its own transaction, keeps going past failures, and supports `dry_run`.
  - `log_account_deletion_outcome` writes structured logs that contain ids only.
- **Registration guard:** `user_create` rejects the email of any account with a pending deletion request, including unverified accounts it would otherwise replace.
- **Login:** no code change was needed. SimpleJWT already rejects inactive accounts with its generic "No active account found" message (401). This is covered by a test.

## Design decisions

- **Emails are sent with `transaction.on_commit(..., robust=True)`.** A failing mail server is logged but cannot turn a request that already succeeded into a 500.
- **New error code `deletion_not_pending`** for an admin cancel when nothing is pending. It is not in the original contracts and was added to tasks.md.
- **The "cancelled" email gets a `login_url`** in its context for the Sign In button.
- **Purge saves only `user`, `status`, `purged_at` and `cancel_token`.** For self-service, `requested_by` pointed at the deleted user, so saving the whole row would write back a deleted foreign key.
- **Purge returns `str(request_obj.status)`.** mypy, without the Django plugin, types `TextChoices` members as tuples, so returning the enum member failed type-checking.
- **Last-superuser check:** a requester must themself be an active superuser, so in normal use this blocker only fires when the requester is deactivated at the same time. It is still enforced at request time. At purge time the target is already inactive, so this check never blocks a purge.
- **Tests and the factory:** `UserFactory` does not save the password it sets after create. The tests save the user explicitly, and this is documented in `testing.md`.
- **No sub-agents:** the parallel groups were done directly, as in Phases 1 and 2.

## Key files

- `backend/apps/users/{selectors,services}.py`
- `backend/apps/users/templates/users/emails/account_deletion_{requested,cancelled}.{txt,html}`
- Tests:
  - `test_account_deletion_request.py` (26)
  - `test_account_deletion_purge.py` (14)
  - `test_account_deletion_guards.py` (6)
- Docs: users `architecture.md`, `testing.md`, `AGENTS.MD`

## Testing

- The new Phase 3 tests: 46 passed.
- Full backend suite: 1,043 passed. `ruff` and `mypy` are clean.
