# TASK 2.0: Organization Deletion: Completion Summary

**Feature**: [Account deletion](../features/account-deletion/design.md), §4.8
**Task list**: [tasks.md](../features/account-deletion/tasks.md), Phase 2
**Completed**: 2026-12-13 20:50:00 UTC+1

## What was implemented

- **`organization_deletion_summary` selector** (`backend/apps/organizations/selectors.py`): returns `{"event_count", "upcoming_event_count"}`, where upcoming means `start_at` is in the future.
- **`can_delete_organization` helper and `IsOrganizationOwnerOrSuperuser` permission** (`backend/apps/organizations/permissions.py`). Only the owner or a superuser passes; plain staff are refused.
- **`organization_delete` service** (`backend/apps/organizations/services.py`, atomic):
  - Checks delete access.
  - Compares the typed name case-insensitively after trimming.
  - Collects logo, cover and event cover paths, deletes the organization (the cascade removes its events and their audit entries), and removes the files in a `transaction.on_commit` callback.
  - Logs a `delete_success` outcome with `deleted_event_count`; refusals log `delete_permission_denied` or `delete_validation_failed`.
- **API** (`backend/apps/organizations/apis.py`, `urls.py`, `serializers.py`):
  - `DELETE /api/v1/organizations/{id}/`: body `{confirm_name}`, returns `204`.
  - `GET /api/v1/organizations/{id}/deletion-summary/`: owner or superuser only.
  - Both have drf-spectacular schemas and appear only in the authenticated internal schema.

## Design decisions

- The service and the summary endpoint share one access rule (`can_delete_organization`), so they cannot drift apart.
- The `DELETE` view validates the request body before loading the organization, as `PATCH` already does. A non-owner who sends no body gets `400`, not `403`.
- The media-cleanup helper is private to the organizations app (`_delete_files_after_commit`), as tasks.md planned. Phase 3 adds an equivalent helper in the users app.
- Parallel groups A and B were done inline rather than by sub-agents, because the edits were small and touched separate files.

## Key files

- `backend/apps/organizations/{selectors,permissions,services,serializers,apis,urls}.py`
- Tests:
  - `backend/apps/organizations/tests/test_services_delete.py` (10 tests)
  - `backend/apps/organizations/tests/test_api_delete.py` (14 tests)
  - `test_api_docs.py`, updated with the new operations
- Docs: `backend/apps/organizations/docs/architecture.md`, `backend/docs/api/endpoints.md`

## Testing

- `pytest apps/organizations`: 63 passed.
- Full backend suite: 997 passed. `ruff` and `mypy` are clean.
- The tests cover:
  - deletion by the owner and by a superuser
  - `403` for staff and non-owners
  - a name mismatch, a missing body, `404` and `401`
  - case and whitespace being ignored in the typed name
  - files deleted after commit, and kept when the transaction does not commit
  - summary counts, and summary access rules
