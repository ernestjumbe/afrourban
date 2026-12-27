# API Verification Runbook

This runbook defines release checks for API routing, documentation visibility,
and deprecation governance.

## Prerequisites

- Python 3.11+
- Poetry environment installed (`task install:backend`)
- Run every command below from `backend/`
- Database migrated for the active settings module

## 1. Route Contract Verification

Run route contract and compatibility tests:

```bash
poetry run pytest \
  apps/users/tests/test_api_versioning.py \
  apps/profiles/tests/test_api_versioning.py \
  apps/users/tests/test_email_verification.py -q
```

Expected result:

- All tests pass.
- Legacy unversioned `/api/auth/*`, `/api/admin/users/*`, `/api/profiles/*` routes return `404`.
- Canonical `/api/v1/` endpoints resolve.

## 2. Documentation Visibility Verification

Run documentation contract tests:

```bash
poetry run pytest \
  apps/users/tests/test_api_docs.py \
  apps/profiles/tests/test_api_docs.py -q
```

Expected result:

- Public schema includes only public endpoints.
- Internal schema includes all active endpoints.
- Internal docs and internal schema require authentication.

## 3. Deprecation Policy Verification

Validate deprecation rules and registry:

```bash
poetry run pytest apps/users/tests/test_api_deprecations.py -q
poetry run python manage.py validate_api_deprecations --settings=config.settings.test
```

Expected result:

- 90-day minimum notice rule is enforced.
- Deprecated entries require `deprecation_date`, `removal_date`, and `migration_path`.
- Registry validation command exits successfully.

## 4. OpenAPI Generation and Validation

Validate generated schema:

```bash
poetry run python manage.py spectacular \
  --settings=config.settings.test \
  --validate \
  --file /tmp/openapi-validate.yaml
```

Regenerate checked-in artifacts:

```bash
poetry run python - <<'PY'
import os
from pathlib import Path
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.test')
import django
django.setup()
from rest_framework.test import APIRequestFactory, force_authenticate
from config.api_schema import InternalSchemaAPIView, PublicSchemaAPIView

out_dir = Path('docs/api')
out_dir.mkdir(parents=True, exist_ok=True)
factory = APIRequestFactory()

public_request = factory.get('/api/v1/docs/public/schema/')
public_response = PublicSchemaAPIView.as_view()(public_request)
public_response.render()

class _SchemaUser:
    is_authenticated = True
    is_active = True
    is_staff = True

internal_request = factory.get('/api/v1/docs/internal/schema/')
force_authenticate(internal_request, user=_SchemaUser())
internal_response = InternalSchemaAPIView.as_view()(internal_request)
internal_response.render()

(out_dir / 'openapi-public.yaml').write_bytes(public_response.content)
(out_dir / 'openapi-internal.yaml').write_bytes(internal_response.content)
PY
```

Expected result:

- `docs/api/openapi-public.yaml` excludes authenticated/staff routes.
- `docs/api/openapi-internal.yaml` includes all active routes and `x-deprecations`.
- Internal artifacts include `PATCH /api/v1/auth/username/`; public artifacts do not.

## 5. Quality Gates

Run repository quality gates:

```bash
poetry run ruff check .
poetry run mypy .
poetry run pytest -q
```

If any gate fails:

1. Record failing command and output.
2. Document whether failure is pre-existing or introduced by the current change.
3. Add remediation plan and owner before release.

## 6. Feature 006 Release Checks

Run the feature-specific contract coverage:

```bash
poetry run pytest \
  apps/users/tests/test_registration.py \
  apps/users/tests/test_username_change.py \
  apps/users/tests/test_api_email_visibility.py \
  apps/users/tests/test_migrations_username_backfill.py \
  apps/profiles/tests/test_api_email_visibility.py -q
```

Expected result:

- Registration requires `username` and preserves email/password login.
- Username changes obey validation, case-insensitive uniqueness, and cooldown rules.
- Backfill tests confirm only missing usernames are populated and no
  `username_changed_at` values are introduced by migration.
- Non-owned emails remain hidden for non-privileged users while authorized
  staff/admin flows retain allowed access.

Compatibility check for this release:

- `/api/v1/` remains the canonical namespace.
- `POST /api/v1/auth/token/` still authenticates with `email` and `password`.
- No version or endpoint deprecation entry is introduced by feature 006.

## 7. Feature 007 Release Checks

Run the feature-specific contract coverage:

```bash
poetry run pytest \
  apps/health/tests/test_services.py \
  apps/health/tests/test_api_health.py \
  apps/health/tests/test_api_docs.py -q
```

Expected result:

- anonymous callers can use `GET /api/v1/health/` without sign-in
- authenticated callers receive the same healthy response semantics as
  anonymous callers
- public and internal schema output both include `/api/v1/health/`
- the schema entry documents the `200` and `503` status-only response contract
- dependency failures do not flip the endpoint unhealthy while the application
  process can still serve requests
- health responses never expose dependency diagnostics or extra metadata

Compatibility check for this release:

- `/api/v1/health/` remains public and documented in both schema views
- health responses stay machine-readable and status-only
- dependency failures remain outside the health evaluation scope
- health evaluations emit one structured `health_check_evaluated` event per
  request

## 8. Organization Profiles

Feature 009 adds authenticated organization browsing alongside the owner-only
create, patch, and branding mutation flows. The organizations surface is
separate from person profiles and uses `/api/v1/organizations/` for collection,
detail, and logo/cover endpoints.

Current phase-specific test targets:

```bash
poetry run pytest \
  apps/organizations/tests/test_services.py \
  apps/organizations/tests/test_selectors.py \
  apps/organizations/tests/test_api_collection.py \
  apps/organizations/tests/test_api_detail.py \
  apps/organizations/tests/test_api_branding.py \
  apps/organizations/tests/test_api_versioning.py \
  apps/organizations/tests/test_api_docs.py -q
```

Current verification focus:

- organization create flow and owner assignment
- owner-only update and branding mutation enforcement
- authenticated collection/detail browsing with filtering and pagination
- `/api/v1/organizations/` route registration and internal schema-only coverage

## 9. Events App

Feature 010 adds authenticated event management for both personal events and
organization-owned events under `/api/v1/events/`.

Current phase-specific test targets:

```bash
poetry run pytest \
  apps/events/tests/test_selectors.py \
  apps/events/tests/test_services.py \
  apps/events/tests/test_api_create.py \
  apps/events/tests/test_api_detail.py \
  apps/events/tests/test_api_cover.py \
  apps/events/tests/test_api_bookmarks.py \
  apps/events/tests/test_api_versioning.py \
  apps/events/tests/test_api_docs.py -q
```

Current verification focus:

- authenticated personal-event creation and organization-owned creation
- owner-only metadata and cover-image mutation enforcement
- immutable audit retention for `title`, `start_at`, `end_at`, and `location`
- organizer-context immutability after creation
- bookmarks that only their owner can see, in every response
- `/api/v1/events/` route registration and internal schema-only coverage

## 10. Quiz App

The quiz app adds staff quiz authoring under `/api/v1/admin/quizzes/` (23
operations) and authenticated quiz taking under `/api/v1/quizzes/` (9
operations), 32 operations in total.

Current phase-specific test targets:

```bash
poetry run pytest \
  apps/quizzes/tests/test_services_authoring.py \
  apps/quizzes/tests/test_services_attempts.py \
  apps/quizzes/tests/test_selectors_authoring.py \
  apps/quizzes/tests/test_selectors_attempts.py \
  apps/quizzes/tests/test_admin_site.py \
  apps/quizzes/tests/test_api_admin_tags.py \
  apps/quizzes/tests/test_api_admin_questions.py \
  apps/quizzes/tests/test_api_admin_quizzes.py \
  apps/quizzes/tests/test_api_admin_permissions.py \
  apps/quizzes/tests/test_api_browse.py \
  apps/quizzes/tests/test_api_attempt_flow.py \
  apps/quizzes/tests/test_api_attempt_rules.py \
  apps/quizzes/tests/test_api_versioning.py \
  apps/quizzes/tests/test_api_docs.py -q
```

Current verification focus:

- staff-only authoring, with `is_staff` plus the Django model permission for each method
- authenticated-only quiz browsing and taking; users only reach their own attempts
- correct answers and results hidden until the attempt is completed
- server-enforced question timing with the `QUIZZES_ANSWER_GRACE_SECONDS` grace period
- restart after abandon reuses the question set in a different order; restart after completion draws a fresh set
- `/api/v1/quizzes/` and `/api/v1/admin/quizzes/` route registration and internal schema-only coverage
