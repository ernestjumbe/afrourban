# Account Deletion Tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md` does not exist in this repository).

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`, for example `2026-12-12 14:30:00 UTC+1`.
- Run backend commands from `backend/` and frontend commands from `frontend/`.
- `FR-n` refers to a numbered requirement in design section 4.
- Sub-tasks under a `**Parallel Group**` marker can be done at the same time. Everything else is done in the order listed.
- Reference code:
  - Backend: copy the style of `backend/apps/users/services.py` (`email_verification_*`, `log_username_outcome`) and `backend/apps/organizations/services.py` (`organization_branding_delete`, `_ensure_organization_write_access`).
  - Frontend: copy the style of `frontend/src/app/registration/` (server actions, `_lib/schemas.ts`, `_lib/parse-errors.ts`) and `frontend/src/lib/auth/django.ts`.

### Rules for parallel groups

1. Each sub-task in a group owns the files named in it. Do not edit a file that another sub-task in the same group owns.
2. Test sub-tasks create only their own test file. If a test shows a defect in application code, do not fix it inside the group. Write down the failing test and the cause; the integration sub-task after the group fixes it.
3. Do not edit a shared `tests/factories.py` inside a parallel group. Put extra helpers in your own test file.

## Shared contracts

These names and shapes are fixed. Parallel sub-tasks rely on them.

### Settings (`backend/config/settings/base.py`)

```python
USERS_ACCOUNT_DELETION_GRACE_DAYS = int(os.environ.get("USERS_ACCOUNT_DELETION_GRACE_DAYS", "30"))
```

### Errors

- A `400` on one field: `raise ValidationError({"password": ["Incorrect password."]})` (`rest_framework.exceptions.ValidationError`).
- A `400` with a code: `raise ValidationError("message", code="deletion_blocked")`. The detail must be a string so the Problem Details handler outputs `code`. Blockers are returned separately by the GET endpoint, so the POST error only needs the code.
  - Codes used: `deletion_blocked`, `deletion_already_pending`, `deletion_link_invalid`, and `deletion_not_pending` (an admin cancel with nothing pending; added in Phase 3).
- A `403`: `raise PermissionDenied("message")` (`rest_framework.exceptions.PermissionDenied`).
- A missing object: selectors raise `Model.DoesNotExist`. Views convert it to `NotFound`.

### Models

```python
# apps/users/models.py
class AccountDeletionInitiator(models.TextChoices): SELF = "self"; ADMIN = "admin"
class AccountDeletionStatus(models.TextChoices):
    PENDING = "pending"; CANCELLED = "cancelled"; PURGED = "purged"; FAILED = "failed"
class AccountDeletionRequest(models.Model):  # fields exactly as FR-1
```

### Selectors

```python
# apps/organizations/selectors.py
def organization_deletion_summary(*, organization: Organization) -> dict[str, int]
    # {"event_count": int, "upcoming_event_count": int}; upcoming = start_at > now

# apps/users/selectors.py
def account_deletion_blockers(*, user: CustomUser) -> list[dict[str, object]]
    # [{"code": "owns_organizations", "organizations": [{"id", "name", "event_count", "upcoming_event_count"}]},
    #  {"code": "last_superuser"}]
def account_deletion_request_get_pending(*, user: CustomUser) -> AccountDeletionRequest | None
def account_deletion_requests_due(*, now: datetime) -> QuerySet[AccountDeletionRequest]
```

`admin_managed` is **not** a selector blocker. The self-service GET API adds it for staff and superusers (FR-13).

### Services

```python
# apps/organizations/services.py
def organization_delete(*, organization: Organization, actor: CustomUser, confirm_name: str) -> None

# apps/users/services.py
def account_deletion_request(*, user, requested_by, password: str | None) -> AccountDeletionRequest
def account_deletion_cancel(*, token: str) -> CustomUser
def account_deletion_admin_cancel(*, user, cancelled_by) -> AccountDeletionRequest
def account_deletion_purge(*, request_id: int, now: datetime | None = None) -> AccountDeletionStatus | None
    # returns the new status, or None when skipped (not pending / not due)
def account_deletion_purge_due(*, now: datetime | None = None, dry_run: bool = False) -> int
def account_deletion_requested_email_send(*, user, request_obj) -> None
def account_deletion_cancelled_email_send(*, user) -> None
```

- `cancel_token` is nullable (Phase 1 decision). Clearing a token means setting it to `None`, never `""`.
- Media files: each app gets a private helper `_delete_files_after_commit(*, paths: list[str]) -> None`. It calls `transaction.on_commit` with a function that runs `default_storage.delete(path)` for each path, logging and swallowing `OSError` and missing files.

### API

| Method + path | Auth | Request | Success |
| --- | --- | --- | --- |
| `GET /api/v1/auth/account/deletion/` | authenticated | — | `200 {can_delete, blockers, grace_days, status, scheduled_purge_at}` |
| `POST /api/v1/auth/account/deletion/` | authenticated | `{password, confirm: "DELETE"}` | `202 {status: "pending", scheduled_purge_at}` |
| `POST /api/v1/auth/account/deletion/cancel/` | public | `{token}` | `200 {status: "cancelled"}` |
| `POST /api/v1/admin/users/<id>/deletion/` | `IsSuperUser` | — | `202 {status, scheduled_purge_at}` (own account → `403`) |
| `DELETE /api/v1/admin/users/<id>/deletion/` | `IsSuperUser` | — | `200 {status: "cancelled"}` |
| `DELETE /api/v1/organizations/<id>/` | owner or superuser | `{confirm_name}` | `204` |
| `GET /api/v1/organizations/<id>/deletion-summary/` | owner or superuser | — | `200 {event_count, upcoming_event_count}` |

### Frontend files

- `frontend/src/app/settings/account/`:
  - `page.tsx`
  - `actions.ts`
  - `_lib/schemas.ts`, `_lib/types.ts`, `_lib/parse-errors.ts`
  - `_components/delete-account-form.tsx`, `_components/delete-organization-form.tsx`, `_components/deletion-blockers.tsx`
- `frontend/src/app/account-deletion/cancel/`:
  - `page.tsx`
  - `actions.ts`
  - `_components/cancel-deletion-form.tsx`
- `frontend/src/lib/auth/django.ts` gains `fetchAccountDeletionStatus`, `requestAccountDeletion`, `cancelAccountDeletion` and `deleteOrganization`.
  - Each returns `DjangoAuthResult<T>`, or a similar discriminated result carrying field errors.

## Tasks

### Phase 1: Data model foundation

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-12 21:01:57 UTC+1
**Phase Completed**: 2026-12-12 21:03:40 UTC+1

- [x] 1.0 Add the deletion-request model, the grace setting, and make audit entries survive user deletion
  - **Relevant Documentation:**
    - `backend/apps/users/docs/architecture.md` - Identity invariants and service boundaries
    - `backend/apps/users/docs/AGENTS.MD` - Users app layout
    - `backend/apps/events/docs/architecture.md` - Event audit entries and their invariants
    - `backend/apps/events/docs/AGENTS.MD` - Events app layout
    - `backend/config/docs/AGENTS.MD` - Settings modules and logger naming
    - `backend/docs/AGENTS.MD` - Per-app file layout and commands
    - `backend/docs/architecture.md` - Routing, auth defaults, Problem Details
    - `backend/docs/testing.md` - Pytest configuration
    - `docs/features/account-deletion/design.md` - FR-1 to FR-4
    - `docs/AGENTS.MD` - Project orientation
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - [x] 1.1 Add the grace setting
    - In `backend/config/settings/base.py`, add `USERS_ACCOUNT_DELETION_GRACE_DAYS` (see Shared contracts) next to `USERS_USERNAME_CHANGE_COOLDOWN_DAYS`.
    - Expose it via `backend/apps/users/conf.py` in the same way as the existing `USERS_*` values (read that file first).
    - Check: `poetry run python manage.py check --settings=config.settings.test`.
    - **Started**: 2026-12-12 21:01:57 UTC+1
    - **Completed**: 2026-12-12 21:02:08 UTC+1
    - **Duration**: 0m 11s
    - **Implementation notes**: Setting added to `base.py`; `app_settings.ACCOUNT_DELETION_GRACE_DAYS` added to `conf.py` (invalid values fall back to 30, negatives clamp to 0). `manage.py check` clean.
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Add `AccountDeletionRequest` (owns `backend/apps/users/models.py`, `backend/apps/users/admin.py` and the new users migration)
      - Add `AccountDeletionInitiator`, `AccountDeletionStatus` and `AccountDeletionRequest` exactly as FR-1. Index `(status, scheduled_purge_at)`.
      - `__str__` returns `f"AccountDeletionRequest(user={self.user_id_snapshot}, status={self.status})"`.
      - Register a read-only `ModelAdmin`: list display is status, `user_id_snapshot`, `requested_at` and `scheduled_purge_at`; `cancel_token` is excluded.
      - Run `poetry run python manage.py makemigrations users`.
      - **Started**: 2026-12-12 21:02:08 UTC+1
      - **Completed**: 2026-12-12 21:02:30 UTC+1
      - **Duration**: 0m 22s
      - **Implementation notes**: Model, choices, read-only admin and migration `users/0007_account_deletion_request`. **Change:** `cancel_token` is `null=True` (cleared tokens are `None`, not `""`) because a unique column rejects a second empty string. Done inline with 1.3 instead of sub-agents (two small, disjoint edits).
    - [x] 1.3 Make `EventAuditEntry.actor` nullable (owns `backend/apps/events/models.py`, `serializers.py`, `admin.py` and the new events migration)
      - Change it to `on_delete=models.SET_NULL, null=True, blank=True` and run `makemigrations events`.
      - Wherever the actor is serialized or displayed, a null actor shows as `"Deleted user"`: `actor_id` stays `null`, and any actor name or username field becomes `"Deleted user"`.
      - Fix `mypy` errors caused by `actor` now being optional.
      - **Started**: 2026-12-12 21:02:08 UTC+1
      - **Completed**: 2026-12-12 21:02:30 UTC+1
      - **Duration**: 0m 22s
      - **Implementation notes**: `actor` is `SET_NULL`, nullable; migration `events/0002_audit_actor_set_null`. No serializer exposes audit entries, so only the admin got an `actor_display` column showing "Deleted user".
  - [x] 1.4 Add test factories and model tests (after Parallel Group A)
    - Add `AccountDeletionRequestFactory` to `backend/apps/users/tests/factories.py`. Default: `status=pending`, `scheduled_purge_at = now + 30 days`, a random 64-character `cancel_token`, and `user_id_snapshot = user.pk`.
    - Create `backend/apps/users/tests/test_account_deletion_models.py` covering:
      - the one-to-one-per-user rule
      - `user=None` allowed after a purge
      - the string representation
    - Add a test in `backend/apps/events/tests/` checking that deleting the actor user keeps the audit entry with `actor=None`.
    - Run `poetry run pytest apps/users apps/events`.
    - **Started**: 2026-12-12 21:02:30 UTC+1
    - **Completed**: 2026-12-12 21:02:55 UTC+1
    - **Duration**: 0m 25s
    - **Implementation notes**: `AccountDeletionRequestFactory` (inactive user, pending, `requested_by` = user). New `test_account_deletion_models.py` (5 tests) and `events/tests/test_audit_actor_deletion.py` (3 tests). `pytest apps/users apps/events`: 148 passed.
  - [x] 1.5 Create/update component documentation
    - Update `backend/apps/users/docs/architecture.md`: add the deletion request model and its lifecycle states.
    - Update `backend/apps/events/docs/architecture.md`: the audit actor is nullable, and "Deleted user" is displayed for a null actor.
    - Flat files only; no README.
    - **Started**: 2026-12-12 21:02:55 UTC+1
    - **Completed**: 2026-12-12 21:03:06 UTC+1
    - **Duration**: 0m 11s
    - **Implementation notes**: Updated `backend/apps/users/docs/architecture.md` (data model) and `backend/apps/events/docs/architecture.md` (audit actor `SET_NULL`).
  - [x] 1.6 Create phase completion summary
    - Create `docs/tasks/TASK-1.0-ACCOUNT-DELETION-FOUNDATION-COMPLETION-SUMMARY.md` covering what was implemented, decisions, key files and tests run.
    - **Started**: 2026-12-12 21:03:06 UTC+1
    - **Completed**: 2026-12-12 21:03:40 UTC+1
    - **Duration**: 0m 34s
    - **Implementation notes**: Summary written. Full backend gates: `pytest` 973 passed, `ruff` clean, `mypy` clean.

### Phase 2: Organization deletion (backend)

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-13 20:47:13 UTC+1
**Phase Completed**: 2026-12-13 20:50:00 UTC+1

Phase 2 depends only on Phase 1 being merged. Its parallel groups can run alongside Phase 3's group A.

- [x] 2.0 Let owners and superusers delete an organization
  - **Relevant Documentation:**
    - `backend/apps/organizations/docs/architecture.md` - Ownership, write-access rules, branding file handling
    - `backend/apps/organizations/docs/AGENTS.MD` - Organizations app layout
    - `backend/apps/events/docs/architecture.md` - Events cascade from organizations
    - `backend/docs/AGENTS.MD` - Per-app layout and commands
    - `backend/docs/architecture.md` - Problem Details and permissions
    - `backend/docs/api/endpoints.md` - Existing endpoint inventory
    - `backend/docs/testing.md` - Pytest configuration
    - `docs/features/account-deletion/design.md` - FR-27 to FR-33
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - **Parallel Group A** (after Phase 1 completes):
    - [x] 2.1 Add the summary selector (owns `backend/apps/organizations/selectors.py`)
      - Add `organization_deletion_summary` per Shared contracts. Use `organization.events.aggregate(...)` with `Count` and a `filter=Q(start_at__gt=timezone.now())`.
      - **Started**: 2026-12-13 20:47:30 UTC+1
      - **Completed**: 2026-12-13 20:47:50 UTC+1
      - **Duration**: 0m 20s
      - **Implementation notes**: `organization_deletion_summary` uses one `aggregate` with a filtered `Count`. Done inline with 2.2 (small, separate files).
    - [x] 2.2 Add the delete service (owns `backend/apps/organizations/services.py`)
      - Add `_ensure_organization_delete_access(*, actor, organization)`:
        - Allow the owner (`is_organization_owner`) or `actor.is_superuser`. Plain `is_staff` is denied.
        - Otherwise log the `delete_permission_denied` outcome via `log_organization_outcome` and raise `PermissionDenied(IsOrganizationOwnerOrAdmin.message)`.
      - Add `_delete_files_after_commit` (see Shared contracts).
      - Add `organization_delete` decorated with `@transaction.atomic`, in this order:
        1. Check access.
        2. Compare `normalize_organization_name(name=confirm_name).casefold()` with `organization.name.casefold()`. On a mismatch, raise `ValidationError({"confirm_name": ["Type the organization name exactly to confirm."]})`.
        3. Collect `logo.name`, `cover_image.name` and each event's `cover_image.name` (only non-empty ones).
        4. Count the events.
        5. Call `organization.delete()`.
        6. Schedule the file deletion.
        7. Log the `delete_success` outcome with `organization_id`, `owner_id`, `actor_user_id` and `deleted_event_count`.
      - **Started**: 2026-12-13 20:47:30 UTC+1
      - **Completed**: 2026-12-13 20:47:50 UTC+1
      - **Duration**: 0m 20s
      - **Implementation notes**: Added `can_delete_organization` to `permissions.py` and used it in both `_ensure_organization_delete_access` and the new `IsOrganizationOwnerOrSuperuser` permission, so the service and the summary endpoint share one rule. Errors and logs as specified.
  - [x] 2.3 Add the API (after Parallel Group A; owns `apis.py`, `serializers.py`, `permissions.py`, `urls.py`)
    - Add a `delete` method to `OrganizationDetailApi`:
      - Validate the body with a new `OrganizationDeleteInputSerializer` (`confirm_name`, a required `CharField`).
      - Load the organization and convert `DoesNotExist` to `NotFound`.
      - Call the service and return `204`.
    - Add `OrganizationDeletionSummaryApi` (`GET`):
      - Check access with a new permission `IsOrganizationOwnerOrSuperuser`.
      - Return the selector output through an output serializer.
    - Route it as `<int:organization_id>/deletion-summary/`, name `deletion-summary`.
    - Add `@extend_schema` on both endpoints in the same style as the branding endpoints.
    - Confirm the paths are classified as the authenticated scope in `backend/config/api_schema.py`. They should be, as they sit under `/api/v1/organizations/`.
    - **Started**: 2026-12-13 20:47:50 UTC+1
    - **Completed**: 2026-12-13 20:48:00 UTC+1
    - **Duration**: 0m 10s
    - **Implementation notes**: `DELETE` added to `OrganizationDetailApi`; `OrganizationDeletionSummaryApi` routed as `deletion-summary`. The body is validated before the 404 and 403 checks, as `PATCH` does. Schema scope is authenticated, with no `api_schema.py` change needed.
  - **Parallel Group B** (after 2.3 completes):
    - [x] 2.4 Service and selector tests (owns `backend/apps/organizations/tests/test_services_delete.py`)
      - Owner deletes: the organization, its events and their audit entries are gone.
      - A superuser can delete.
      - Staff and non-owners get `PermissionDenied`.
      - A name mismatch raises `ValidationError` on `confirm_name`.
      - Case and whitespace differences are accepted.
      - Files are deleted after commit: use `django_capture_on_commit_callbacks(execute=True)` and a temporary `MEDIA_ROOT`.
      - The summary counts are correct, including upcoming versus past events.
      - **Started**: 2026-12-13 20:48:00 UTC+1
      - **Completed**: 2026-12-13 20:48:30 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: `test_services_delete.py`: 10 tests, including files kept when the transaction does not commit. Done inline with 2.5.
    - [x] 2.5 API tests (owns `backend/apps/organizations/tests/test_api_delete.py`)
      - `DELETE`: 204, 400, 403 for staff, 403 for a non-owner, 404, and 401 when anonymous.
      - `deletion-summary`: 200 for the owner, 403 for others.
      - The OpenAPI schema includes both operations (follow `test_api_docs.py`).
      - **Started**: 2026-12-13 20:48:00 UTC+1
      - **Completed**: 2026-12-13 20:48:30 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: `test_api_delete.py`: 14 tests. `test_api_docs.py` expected operations updated. Full suite: 997 passed; ruff and mypy clean.
  - [x] 2.6 Create/update component documentation
    - Update `backend/apps/organizations/docs/architecture.md` with the delete rules (owner or superuser, never plain staff), the name confirmation, the cascade and file cleanup.
    - Update `backend/docs/api/endpoints.md` with the two new operations.
    - **Started**: 2026-12-13 20:48:45 UTC+1
    - **Completed**: 2026-12-13 20:49:30 UTC+1
    - **Duration**: 0m 45s
    - **Implementation notes**: Updated `backend/apps/organizations/docs/architecture.md` (deletion rules, on-commit file cleanup, tests) and `backend/docs/api/endpoints.md`.
  - [x] 2.7 Create phase completion summary
    - Create `docs/tasks/TASK-2.0-ORGANIZATION-DELETION-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-13 20:49:30 UTC+1
    - **Completed**: 2026-12-13 20:50:00 UTC+1
    - **Duration**: 0m 30s
    - **Implementation notes**: Summary written.

### Phase 3: Account deletion services (backend)

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-13 20:50:24 UTC+1
**Phase Completed**: 2026-12-13 20:56:00 UTC+1

- [x] 3.0 Implement request, cancel, purge, email and safety guards
  - **Relevant Documentation:**
    - `backend/apps/users/docs/architecture.md` - Identity invariants, verification, token handling
    - `backend/apps/users/docs/testing.md` - Users test commands and fixtures
    - `backend/apps/users/docs/AGENTS.MD` - Users app layout
    - `backend/apps/organizations/docs/architecture.md` - Ownership (blocker source)
    - `backend/apps/events/docs/architecture.md` - Personal events and audit cascade
    - `backend/docs/architecture.md` - Problem Details
    - `backend/docs/testing.md` - Pytest configuration
    - `docs/features/account-deletion/design.md` - FR-5 to FR-12, FR-21
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - **Parallel Group A** (after Phase 1 completes; 3.1 also needs 2.1 merged):
    - [x] 3.1 Add selectors (owns `backend/apps/users/selectors.py`)
      - Add `account_deletion_blockers`, `account_deletion_request_get_pending` and `account_deletion_requests_due` per Shared contracts.
      - `owns_organizations` lists the user's organizations ordered by name, each with `organization_deletion_summary` counts.
      - `last_superuser` applies when the user is an active superuser and no other active superuser exists.
      - **Started**: 2026-12-13 20:51:00 UTC+1
      - **Completed**: 2026-12-13 20:51:30 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: Three selectors added. They import the organizations app lazily to avoid a circular import. Done inline with 3.2.
    - [x] 3.2 Add email templates (owns the new files under `backend/apps/users/templates/users/emails/`)
      - Create `account_deletion_requested.txt` / `.html` with the context `user`, `site_name`, `base_url`, `cancel_url`, `scheduled_purge_at` and `grace_days`.
      - Create `account_deletion_cancelled.txt` / `.html` with the context `user`, `site_name` and `base_url`.
      - Copy the structure of `email_verification.html`.
      - **Started**: 2026-12-13 20:51:00 UTC+1
      - **Completed**: 2026-12-13 20:51:30 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: Four templates built from the verification email layout. The cancelled email also receives `login_url`.
  - [x] 3.3 Add the request, cancel and email services (after Parallel Group A; owns `backend/apps/users/services.py`)
    - Add `log_account_deletion_outcome(*, outcome, user_id, actor_user_id=None, **extra)`. Log IDs only, never the email address.
    - Add the two `*_email_send` functions, modeled on `email_verification_send`. The cancel URL is `f"{EMAIL_VERIFICATION_BASE_URL}/account-deletion/cancel?token={token}"`.
    - Add `_blacklist_user_refresh_tokens(*, user)`: for each `OutstandingToken.objects.filter(user=user)`, call `BlacklistedToken.objects.get_or_create(token=t)`.
    - Add `account_deletion_request` with the rules in FR-6, checked in this order:
      1. Permission (self-service versus admin)
      2. Password
      3. Already pending
      4. Blockers
    - When a cancelled or failed row exists, reuse it: reset `status`, the dates, `cancel_token`, `initiator`, `requested_by` and `failure_reason`.
    - Generate the token with `secrets.token_urlsafe(48)[:64]`. Read how `email_verification_token_create` does it and match it.
    - Send the email with `transaction.on_commit`.
    - Add `account_deletion_cancel` and `account_deletion_admin_cancel` (FR-7, FR-8). An invalid or expired token raises `ValidationError("Invalid or expired link.", code="deletion_link_invalid")`.
    - **Started**: 2026-12-13 20:51:30 UTC+1
    - **Completed**: 2026-12-13 20:52:00 UTC+1
    - **Duration**: 0m 30s
    - **Implementation notes**: Implemented as specified. Emails use `on_commit(robust=True)`. Added the error code `deletion_not_pending` for an admin cancel with nothing pending. A concurrent duplicate create maps `IntegrityError` to `deletion_already_pending`.
  - [x] 3.4 Add the purge services (after 3.3; owns `backend/apps/users/services.py`)
    - Add `_delete_files_after_commit`.
    - Add `account_deletion_purge(*, request_id, now=None)` with `@transaction.atomic`:
      1. Load the request with `select_for_update()`. Return `None` unless it is pending and due.
      2. Re-check the blockers. If any exist, set `failed`, set `failure_reason` to the blocker codes joined by commas, log, and return `FAILED`.
      3. Collect file paths: the profile avatar and the user's `personal_events` cover images.
      4. Delete the user.
      5. Set `purged`, `purged_at`, `cancel_token=None` and `user=None`.
      6. Schedule the file deletion.
    - Add `account_deletion_purge_due(*, now=None, dry_run=False)`:
      - Iterate over the IDs from `account_deletion_requests_due`.
      - Call the purge for each one in a `try/except Exception` that logs and continues.
      - Return the purged count. `dry_run` only counts.
    - **Started**: 2026-12-13 20:51:30 UTC+1
    - **Completed**: 2026-12-13 20:52:21 UTC+1
    - **Duration**: 0m 51s
    - **Implementation notes**: Purge saves only `user`, `status`, `purged_at` and `cancel_token` (never `requested_by`, which may point at the deleted user). It returns `str(request_obj.status)` so mypy passes.
  - [x] 3.5 Guard registration and login (after 3.4; owns `backend/apps/users/services.py` and `apis.py`)
    - In `user_create`, exclude users that have a pending deletion request from the unverified-replacement query. Then raise the same "email taken" `ValidationError` used today.
    - Confirm that `CustomTokenObtainPairApi` returns its normal generic error for an inactive user. If it reveals "inactive", change it to the generic message.
    - **Started**: 2026-12-13 20:52:00 UTC+1
    - **Completed**: 2026-12-13 20:52:21 UTC+1
    - **Duration**: 0m 21s
    - **Implementation notes**: `user_create` rejects the email of any account with a pending deletion request. Login needed no change: SimpleJWT already returns its generic "No active account found" 401 for inactive users.
  - **Parallel Group B** (after 3.5 completes):
    - [x] 3.6 Request and cancel tests (owns `backend/apps/users/tests/test_account_deletion_request.py`)
      - A member succeeds: the user is inactive, all outstanding tokens are blacklisted, and the email is sent (`mailoutbox`, the on-commit callbacks are executed).
      - A wrong password returns an error on `password`.
      - Staff and superusers using self-service get `PermissionDenied`.
      - An owner of organizations gets `deletion_blocked`.
      - A double request gets `deletion_already_pending`.
      - Admin-initiated requests:
        - succeed for a member and for staff
        - are rejected for a non-superuser requester and for a superuser targeting themself
        - are rejected for the last superuser
      - Cancel:
        - a valid token works and the user is active again
        - a used, unknown or expired token gets `deletion_link_invalid`
      - Admin cancel works.
      - A request after a cancel reuses the row.
      - **Started**: 2026-12-13 20:52:30 UTC+1
      - **Completed**: 2026-12-13 20:53:30 UTC+1
      - **Duration**: 1m 00s
      - **Implementation notes**: 26 tests. The test helpers call `user.save()` because `UserFactory` does not save the password it sets after create.
    - [x] 3.7 Purge tests (owns `backend/apps/users/tests/test_account_deletion_purge.py`)
      - Due pending requests are purged: the user, profile, personal events, quiz attempts and passkeys are gone, and the request row is kept with `user=None`.
      - Not-due and cancelled requests are skipped.
      - A blocker appearing before purge sets `failed`.
      - A quiz written by staff keeps `created_by=None`.
      - Another person's event audit entry keeps `actor=None`.
      - The avatar file is removed after commit.
      - `purge_due` continues past one failing request (patch `account_deletion_purge` to raise for one ID).
      - `dry_run` deletes nothing.
      - **Started**: 2026-12-13 20:53:30 UTC+1
      - **Completed**: 2026-12-13 20:54:00 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: 14 tests, including files kept when the purge does not commit, and an explicit future `now`.
    - [x] 3.8 Guard and email tests (owns `backend/apps/users/tests/test_account_deletion_guards.py`)
      - Re-registering the email of a pending account fails and does not delete the pending user.
      - Login for a pending account returns the generic error.
      - Both email templates render with the expected cancel URL and date.
      - **Started**: 2026-12-13 20:53:30 UTC+1
      - **Completed**: 2026-12-13 20:54:00 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: 6 tests. Full suite: 1,043 passed; ruff and mypy clean.
  - [x] 3.9 Create/update component documentation
    - Update `backend/apps/users/docs/architecture.md` with the request/cancel/purge lifecycle, token revocation, the blockers and the re-registration guard.
    - Update `backend/apps/users/docs/testing.md` with the new test files.
    - Update `backend/apps/users/docs/AGENTS.MD` key concepts (deletion is staged; staff accounts are admin-managed).
    - **Started**: 2026-12-13 20:54:30 UTC+1
    - **Completed**: 2026-12-13 20:55:30 UTC+1
    - **Duration**: 1m 00s
    - **Implementation notes**: Updated users `architecture.md`, `testing.md` and `AGENTS.MD`.
  - [x] 3.10 Create phase completion summary
    - Create `docs/tasks/TASK-3.0-ACCOUNT-DELETION-SERVICES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-13 20:55:30 UTC+1
    - **Completed**: 2026-12-13 20:56:00 UTC+1
    - **Duration**: 0m 30s
    - **Implementation notes**: Summary written.

### Phase 4: Account deletion API and purge scheduling (backend)

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-13 20:55:40 UTC+1
**Phase Completed**: 2026-12-13 21:00:00 UTC+1

- [x] 4.0 Expose the endpoints and schedule the purge
  - **Relevant Documentation:**
    - `backend/apps/users/docs/architecture.md` - API boundaries and permissions
    - `backend/apps/users/docs/testing.md` - Users test commands
    - `backend/config/docs/AGENTS.MD` - Settings, Celery config, schema scoping
    - `backend/docs/architecture.md` - Routing, versioning, Problem Details
    - `backend/docs/api/README.md` - API reference conventions
    - `backend/docs/api/endpoints.md` - Endpoint inventory
    - `backend/docs/setup.md` - Running native commands
    - `infra/docs/setup.md` - Worker and beat services in Compose
    - `docs/features/account-deletion/design.md` - FR-13 to FR-20
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - [x] 4.1 Add serializers (owns `backend/apps/users/serializers.py`)
    - Add `AccountDeletionStatusOutputSerializer`, `AccountDeletionRequestInputSerializer` (`password`, `confirm`; `confirm` must equal `"DELETE"` exactly), `AccountDeletionRequestOutputSerializer`, `AccountDeletionCancelInputSerializer` and `AccountDeletionCancelOutputSerializer`.
    - Add `deletion_status` and `scheduled_purge_at` to the admin user detail serializer (FR-17).
    - **Started**: 2026-12-13 20:56:00 UTC+1
    - **Completed**: 2026-12-13 20:56:20 UTC+1
    - **Duration**: 0m 20s
    - **Implementation notes**: All serializers added. The admin detail fields use `SerializerMethodField` with a per-object cache of the pending request.
  - [x] 4.2 Add views and routes (after 4.1; owns `backend/apps/users/apis.py` and `urls.py`)
    - Add the self-service views:
      - `AccountDeletionApi` (`GET` and `POST`, `IsAuthenticated`), routed as `account/deletion/` in `authenticated_auth_urlpatterns`.
      - `AccountDeletionCancelApi` (`POST`, `AllowAny`), routed as `account/deletion/cancel/` in `public_auth_urlpatterns`.
    - Add the admin view:
      - `AdminUserDeletionApi` (`POST` and `DELETE`, `IsSuperUser`), routed as `<int:user_id>/deletion/` in `admin_urlpatterns`.
    - Rules for the `GET` response:
      - Staff and superusers get `can_delete=False` with an extra blocker `{"code": "admin_managed"}`.
      - `status` is `null` unless a request is pending.
    - Add `@extend_schema` for every operation.
    - **Started**: 2026-12-13 20:56:20 UTC+1
    - **Completed**: 2026-12-13 20:56:40 UTC+1
    - **Duration**: 0m 20s
    - **Implementation notes**: Three views and routes. The cancel view sets `authentication_classes = []`. **Change:** a superuser targeting themself gets `403`, not `400`, because the service treats it as staff self-service.
  - **Parallel Group A** (after 4.2 completes):
    - [x] 4.3 Classify the public cancel endpoint (owns `backend/config/api_schema.py`)
      - Add `"/api/v1/auth/account/deletion/cancel/"` to `_AUTH_PUBLIC_ENDPOINT_PREFIXES`, so the cancel endpoint shows in the public schema while `account/deletion/` stays authenticated.
      - Check that the `account/deletion/` prefix does not accidentally match `account/deletion/cancel/`, or the reverse.
      - **Started**: 2026-12-13 20:56:40 UTC+1
      - **Completed**: 2026-12-13 20:56:50 UTC+1
      - **Duration**: 0m 10s
      - **Implementation notes**: Cancel prefix added. `account/deletion/` stays authenticated (default branch).
    - [x] 4.4 Add the Celery task and beat schedule (owns the new `backend/apps/users/tasks.py` and the `CELERY_*` block in `backend/config/settings/base.py`)
      - Add `@shared_task(name="users.purge_due_account_deletions")`, which calls `account_deletion_purge_due()` and returns the count.
      - Add `CELERY_BEAT_SCHEDULE = {"users-purge-due-account-deletions": {"task": "users.purge_due_account_deletions", "schedule": crontab(hour=3, minute=0)}}`.
      - Check that `backend/config/celery.py` autodiscovers `apps.users.tasks`.
      - **Started**: 2026-12-13 20:56:40 UTC+1
      - **Completed**: 2026-12-13 20:56:50 UTC+1
      - **Duration**: 0m 10s
      - **Implementation notes**: `tasks.py` and `CELERY_BEAT_SCHEDULE` (with the `crontab` import in `base.py`). The existing `autodiscover_tasks()` picks up `apps.users.tasks`.
    - [x] 4.5 Add the management command (owns the new `backend/apps/users/management/commands/purge_account_deletions.py`)
      - Add the `--dry-run` flag. It prints `"Purged N account(s)."` or `"Would purge N account(s)."`.
      - **Started**: 2026-12-13 20:56:40 UTC+1
      - **Completed**: 2026-12-13 20:56:50 UTC+1
      - **Duration**: 0m 10s
      - **Implementation notes**: Command added with `--dry-run`.
  - **Parallel Group B** (after Parallel Group A completes):
    - [x] 4.6 Self-service API tests (owns `backend/apps/users/tests/test_api_account_deletion.py`)
      - `GET` cases: a member, an owner (blockers with counts), staff (`admin_managed`), anonymous (401).
      - `POST` cases: 202, 400 on `password`, 400 when `confirm` is wrong, 400 `deletion_blocked`, 403 for staff.
      - After a `POST`, the old access token gets 401 on `GET`.
      - Cancel: 200 and 400.
      - **Started**: 2026-12-13 20:56:50 UTC+1
      - **Completed**: 2026-12-13 20:57:30 UTC+1
      - **Duration**: 0m 40s
      - **Implementation notes**: 17 tests using real JWT login, including the stale access token getting 401 and a stale header on the cancel endpoint.
    - [x] 4.7 Admin API and schema tests (owns `backend/apps/users/tests/test_api_admin_account_deletion.py`)
      - Admin endpoints: a superuser gets 202/200; staff get 403; targeting oneself or the last superuser gets 400.
      - The admin user detail shows `deletion_status`.
      - The cancel endpoint is in the public schema and the other endpoints are not (follow `test_api_docs.py`).
      - **Started**: 2026-12-13 20:56:50 UTC+1
      - **Completed**: 2026-12-13 20:57:30 UTC+1
      - **Duration**: 0m 40s
      - **Implementation notes**: 12 tests, including public and internal schema scopes. `test_api_docs.py` inventory updated.
    - [x] 4.8 Task and command tests (owns `backend/apps/users/tests/test_account_deletion_jobs.py`)
      - The task calls the service and returns the count.
      - The command with and without `--dry-run` prints the right line (`call_command` with `StringIO`).
      - `settings.CELERY_BEAT_SCHEDULE` contains the entry.
      - **Started**: 2026-12-13 20:56:50 UTC+1
      - **Completed**: 2026-12-13 20:57:30 UTC+1
      - **Duration**: 0m 40s
      - **Implementation notes**: 5 tests. Full suite: 1,076 passed; ruff and mypy clean.
  - [x] 4.9 Create/update component documentation
    - Update `backend/docs/api/endpoints.md` with the five new users operations.
    - Update `backend/config/docs/AGENTS.MD` with the first beat schedule and the grace setting.
    - Update `infra/docs/setup.md` to say beat now runs the daily purge.
    - Update `backend/docs/setup.md` with how to run `purge_account_deletions` by hand.
    - **Started**: 2026-12-13 20:57:50 UTC+1
    - **Completed**: 2026-12-13 20:59:30 UTC+1
    - **Duration**: 1m 40s
    - **Implementation notes**: Updated `backend/docs/api/endpoints.md`, `backend/config/docs/AGENTS.MD`, `backend/docs/setup.md` and `infra/docs/setup.md`.
  - [x] 4.10 Create phase completion summary
    - Create `docs/tasks/TASK-4.0-ACCOUNT-DELETION-API-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-13 20:59:30 UTC+1
    - **Completed**: 2026-12-13 21:00:00 UTC+1
    - **Duration**: 0m 30s
    - **Implementation notes**: Summary written.

### Phase 5: Frontend settings and cancel pages

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-13 20:58:55 UTC+1
**Phase Completed**: 2026-12-13 21:06:00 UTC+1

- [x] 5.0 Build `/settings/account` and `/account-deletion/cancel` through the BFF
  - **Relevant Documentation:**
    - `frontend/src/app/registration/docs/implementation.md` - Server actions, Zod schemas, Django error parsing
    - `frontend/src/app/registration/docs/AGENTS.MD` - Route-segment colocation
    - `frontend/src/app/login/docs/implementation.md` - Auth.js session, signOut, protected routes
    - `frontend/src/app/docs/architecture.md` - App Router structure
    - `frontend/src/app/docs/AGENTS.MD` - Route conventions
    - `frontend/src/lib/docs/architecture.md` - `lib/auth/django.ts` and env helpers
    - `frontend/docs/architecture.md` - BFF rule, server components by default
    - `frontend/docs/testing.md` - Vitest and Playwright setup
    - `frontend/docs/AGENTS.MD` - Frontend orientation
    - `guide/RECIPES.md` - §3 Auth Page recipe
    - `guide/FRONTEND_DESIGN_SYSTEM.md` - Colour, type and motion rules
    - `guide/COMPONENT_GUIDE.md` - Buttons, forms and panels
    - `docs/features/account-deletion/design.md` - FR-22 to FR-26, FR-32, section 6
    - `AGENTS.md` - Constitution overrides (App Router, RSC default, BFF, Design 4)
  - [x] 5.1 Add the Django client functions and the route `_lib` (owns `frontend/src/lib/auth/django.ts`, `settings/account/_lib/*`, `settings/account/actions.ts`, `account-deletion/cancel/actions.ts`)
    - In `django.ts`, add the four functions from Shared contracts, using the existing fetch helper and base-URL handling. The access token is passed in by the caller.
    - In `_lib/schemas.ts`, add Zod schemas for the GET response, `DeleteAccountInputSchema` (`password` non-empty, `confirm` literal `"DELETE"`) and `DeleteOrganizationInputSchema` (`organizationId` int, `confirmName` non-empty).
    - In `_lib/parse-errors.ts`, map Django Problem Details to `{ fieldErrors, formError }`, copying `registration/_lib/parse-errors.ts`.
    - Add server actions (`'use server'`):
      - `requestAccountDeletionAction`: on success, `signOut({ redirectTo: '/?notice=account-deletion-scheduled' })`.
      - `deleteOrganizationAction`: on success, `revalidatePath('/settings/account')`.
      - `cancelAccountDeletionAction`.
    - Read the access token from `auth()` on the server only.
    - **Started**: 2026-12-13 20:58:55 UTC+1
    - **Completed**: 2026-12-13 21:01:00 UTC+1
    - **Duration**: 2m 05s
    - **Implementation notes**: Added the four client functions, returning `DjangoApiResult`, plus `lib/auth/session-token.ts` (`getDjangoAccessToken`). **Change:** the response Zod schema lives in `django.ts` (lib must not import from a route), and the constants moved to `_lib`, because `'use server'` files may only export async functions.
  - **Parallel Group A** (after 5.1 completes):
    - [x] 5.2 Build the settings page and blockers (owns `settings/account/page.tsx`, `_components/deletion-blockers.tsx`, `_components/delete-organization-form.tsx`)
      - The page is a server component:
        - It fetches the status. With no session, it redirects to `/login`.
        - It renders the Auth Page recipe layout and the explanatory copy from design section 6.
      - Blockers list:
        - `owns_organizations` rows show the name and event counts, with a `delete-organization-form` per row.
        - `admin_managed` shows "Staff accounts are removed by a site administrator."
        - `last_superuser` shows its own message.
      - `delete-organization-form` (`'use client'`):
        - An inline confirmation panel with a name input.
        - It warns that deletion is immediate and lists the event counts.
        - The submit button stays disabled until the typed name matches (case-insensitive).
        - It uses `useActionState` with `deleteOrganizationAction`.
      - When `can_delete` is true, render `<DeleteAccountForm />` (built in 5.3; import by path).
      - **Started**: 2026-12-13 21:01:00 UTC+1
      - **Completed**: 2026-12-13 21:03:00 UTC+1
      - **Duration**: 2m 00s
      - **Implementation notes**: Server page, blockers and the inline organization form. **Change:** organization rows have no link, because there are no organization pages in the frontend yet.
    - [x] 5.3 Build the delete account form (owns `settings/account/_components/delete-account-form.tsx`)
      - A `'use client'` form with a password field, a confirm field (type `DELETE`), field errors and a form error.
      - The secondary (non-gold) destructive button stays disabled until both fields are valid. It uses `useActionState` with `requestAccountDeletionAction`.
      - **Started**: 2026-12-13 21:01:00 UTC+1
      - **Completed**: 2026-12-13 21:03:00 UTC+1
      - **Duration**: 2m 00s
      - **Implementation notes**: Controlled inputs; the terracotta-outline button is disabled until the Zod schema passes.
    - [x] 5.4 Build the cancel page (owns `account-deletion/cancel/page.tsx` and `_components/cancel-deletion-form.tsx`)
      - The server page reads `searchParams.token`. With no token, it shows the generic invalid-link message.
      - The client form posts the hidden token with `cancelAccountDeletionAction`. It shows success with a link to `/login`, or the generic error.
      - Make sure the route is **not** in the proxy's protected prefixes.
      - **Started**: 2026-12-13 21:01:00 UTC+1
      - **Completed**: 2026-12-13 21:03:00 UTC+1
      - **Duration**: 2m 00s
      - **Implementation notes**: A public page with a button-only cancel. `/account-deletion` is not matched by the `/account` prefix (whole-segment match). Also added the homepage notice for the sign-out redirect.
  - **Parallel Group B** (after Parallel Group A completes):
    - [x] 5.5 Unit tests (owns `frontend/tests/unit/settings/account-deletion.test.ts`)
      - Zod schemas: accept and reject cases.
      - `parse-errors`: `password`, `confirm_name`, `deletion_blocked`, unknown errors.
      - Server actions with mocked `django.ts` and `auth`: success paths call `signOut` and `revalidatePath`, and error paths return field errors.
      - **Started**: 2026-12-13 21:03:00 UTC+1
      - **Completed**: 2026-12-13 21:04:10 UTC+1
      - **Duration**: 1m 10s
      - **Implementation notes**: 31 unit tests in three files (actions, schemas, error mapping, forms, Django client).
    - [x] 5.6 E2E tests (owns `frontend/tests/e2e/account-deletion.spec.ts`)
      - Following the mocking approach in `login.spec.ts`:
        - Signed out, `/settings/account` redirects to `/login`.
        - An owner sees the blockers, deletes the organization, and then sees the account form.
        - Account deletion signs the user out.
        - The cancel page shows success and the invalid-link state.
      - **Started**: 2026-12-13 21:03:00 UTC+1
      - **Completed**: 2026-12-13 21:04:10 UTC+1
      - **Duration**: 1m 10s
      - **Implementation notes**: 4 Playwright tests. **Change:** signed-in flows are not covered, because server-side Django calls cannot be intercepted; unit tests and the Phase 6 manual check cover them.
  - [x] 5.7 Integrate and run the frontend gates (after Parallel Group B)
    - Fix any defects the tests recorded.
    - Run `npm run lint`, `npx tsc --noEmit`, `npx vitest run`, `npx playwright test` and `npm run build`.
    - **Started**: 2026-12-13 21:04:10 UTC+1
    - **Completed**: 2026-12-13 21:04:45 UTC+1
    - **Duration**: 0m 35s
    - **Implementation notes**: Lint and tsc clean; Vitest 142 passed; Playwright 20 passed (the whole suite, including the 4 new tests); `next build` OK.
  - [x] 5.8 Create/update component documentation
    - Create `frontend/src/app/settings/account/docs/implementation.md` and `AGENTS.MD`, following the registration docs pattern.
    - Update `frontend/docs/architecture.md` with the new routes.
    - Update `frontend/docs/testing.md` with the new test files.
    - Update `frontend/src/lib/docs/architecture.md` with the new `django.ts` functions.
    - **Started**: 2026-12-13 21:04:45 UTC+1
    - **Completed**: 2026-12-13 21:05:30 UTC+1
    - **Duration**: 0m 45s
    - **Implementation notes**: Settings account `docs/AGENTS.MD` and `implementation.md`; updated `frontend/docs/architecture.md`, `testing.md`, `src/lib/docs/AGENTS.MD` and `architecture.md`.
  - [x] 5.9 Create phase completion summary
    - Create `docs/tasks/TASK-5.0-ACCOUNT-DELETION-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-13 21:05:30 UTC+1
    - **Completed**: 2026-12-13 21:06:00 UTC+1
    - **Duration**: 0m 30s
    - **Implementation notes**: Summary written.

### Phase 6: Project docs and end-to-end verification

**Status**: Completed
**Progress**: 4/4 tasks complete (100%)
**Phase Started**: 2026-12-13 21:06:26 UTC+1
**Phase Completed**: 2026-12-13 21:10:00 UTC+1

- [x] 6.0 Close out the feature
  - **Relevant Documentation:**
    - `docs/features/account-deletion/design.md` - Verification section
    - `docs/features.md` - Feature inventory
    - `docs/AGENTS.MD` - Project orientation
    - `docs/setup.md` - Local stack startup
    - `infra/docs/setup.md` - Compose services
    - `AGENTS.md` - Recent Changes list
  - **Parallel Group A** (after Phases 1–5 complete):
    - [x] 6.1 Update project docs (owns `docs/features.md`, `AGENTS.md`, `docs/features/account-deletion/design.md`)
      - Add account and organization deletion to `docs/features.md` under "Accounts and profiles" and "Organizations and events".
      - Add a Recent Changes line in `AGENTS.md`.
      - Set the design status to Implemented and add a Last Updated stamp, recording any decisions changed during the build.
      - **Started**: 2026-12-13 21:06:26 UTC+1
      - **Completed**: 2026-12-13 21:07:10 UTC+1
      - **Duration**: 0m 44s
      - **Implementation notes**: Updated `docs/features.md` (four sections), the `AGENTS.md` Recent Changes, and the design status.
    - [x] 6.2 Run the backend gates (no file ownership; report only)
      - Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
      - **Started**: 2026-12-13 21:07:10 UTC+1
      - **Completed**: 2026-12-13 21:07:40 UTC+1
      - **Duration**: 0m 30s
      - **Implementation notes**: `task test:backend` 1,076 passed; lint and typecheck clean.
  - [x] 6.3 Run the manual end-to-end check (after Parallel Group A)
    - With `task up`, follow the design's Verification section for a member, an organization owner and staff.
    - Use `USERS_ACCOUNT_DELETION_GRACE_DAYS=0` and `python manage.py purge_account_deletions` for the purge step.
    - **Started**: 2026-12-13 21:07:40 UTC+1
    - **Completed**: 2026-12-13 21:09:26 UTC+1
    - **Duration**: 1m 46s
    - **Implementation notes**: **Change:** ran natively (Django and `next dev` with scratch settings: SQLite, file email backend, local-memory cache) instead of `task up`, because the Compose stack has no mail service. Every step passed; see the TASK-6.0 summary.
  - [x] 6.4 Create phase completion summary
    - Create `docs/tasks/TASK-6.0-ACCOUNT-DELETION-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-13 21:09:26 UTC+1
    - **Completed**: 2026-12-13 21:10:00 UTC+1
    - **Duration**: 0m 34s
    - **Implementation notes**: Summary written.
