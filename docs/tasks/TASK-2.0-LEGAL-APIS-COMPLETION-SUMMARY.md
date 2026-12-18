# TASK Terms versioning, acceptance & legal APIs — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- Selectors `terms_version_current`, `legal_page_get_live` and `user_terms_status`.
- Services `terms_version_create_from_page` and `terms_accept` (idempotent, logs `terms_accepted`).
- A `page_published` signal handler that records new Terms versions.
- Endpoints:
  - `GET /api/v1/legal/pages/{document_type}/` (public)
  - `GET /api/v1/legal/terms/status/`
  - `POST /api/v1/legal/terms/accept/`, which returns 409 `terms_version_outdated` for a stale version
- Read-only Django admin for versions and acceptances.
- A drf-spectacular hook that excludes Wagtail's `/cms/api/` views from the schema.

## Key files

- `backend/apps/legal/{selectors,services,signals,serializers,apis,urls,admin,exceptions,utils}.py`
- `backend/config/api_schema.py`

## Testing

- `apps/legal/tests/test_signals.py`, `test_services.py` and `test_apis.py`.
- `manage.py spectacular --validate` reports 0 errors.
