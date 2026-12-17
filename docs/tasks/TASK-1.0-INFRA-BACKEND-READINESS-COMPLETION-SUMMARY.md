# TASK-1.0: Infrastructure Phase 1 (backend production readiness): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 1 of 8 · **Branch:** `feature/infrastructure` (cut from `feature/account-deletion`)
- **Completed:** 2026-12-16 · **Status:** all 9 sub-tasks done

## What was implemented

| Area | Change | Files |
| --- | --- | --- |
| Runtime | Python 3.13 (`^3.13`); Django `~5.1.3` (locked 5.1.15); psycopg2-binary `^2.9.10` | `backend/pyproject.toml`, `backend/poetry.lock` |
| Lock file | `poetry.lock` committed (removed from `.gitignore`) | `.gitignore`, `backend/poetry.lock` |
| Dependencies | `whitenoise`, `django-storages[s3]`, `boto3`, `sentry-sdk[django,celery]`, `cryptography`, `pyjwt[crypto]` | same |
| Celery | `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` override `REDIS_URL`; connection URLs no longer logged | `backend/config/settings/base.py` |
| Production settings | hosts, proxy/cookies, HSTS, PostgreSQL over TLS, Valkey timeouts, WhiteNoise, Spaces media, Resend SMTP, admin access, optional Sentry | `backend/config/settings/production.py` |
| Secrets | `get_secret` strips `/run/secrets` file contents | `backend/config/settings/secrets.py` |
| Liveness | `GET /livez` answered by the WSGI wrapper before Django | `backend/config/wsgi.py` |
| Readiness | `GET /api/v1/health/ready/`: database `SELECT 1` + cache probe, 200/503 | `backend/apps/health/{selectors,serializers,services,apis,urls}.py` |
| Admin access | `AdminAccessMiddleware` verifies the Cloudflare Access JWT for `/admin/` | `backend/config/admin_access.py` |
| Schemas | regenerated committed OpenAPI artifacts | `backend/docs/api/openapi-{public,internal}.yaml` |

## Design decisions made during implementation

1. **Django and psycopg2 raised with Python.** Django 5.1.2 and psycopg2-binary
   2.9.9 predate Python 3.13 support, so the constraints became `~5.1.3` and
   `^2.9.10`. Django stays on 5.1; no application code changed.
2. **Sentry privacy in sentry-sdk 3.** `send_default_pii` no longer exists. The
   settings pass `data_collection={"user_info": False, "http_bodies": []}`: no
   user identity, and no request bodies, which carry passwords on register,
   login and password change.
3. **Admin check behaviour matches lostapp.** On `ADMIN_HOSTNAME`, `/admin/` needs a
   valid JWT (403 otherwise); loopback hosts pass for the SSH-tunnel fallback; any
   other host gets 404, so the public site does not reveal the admin. Start-up
   fails if the hostname is set without the team domain and audience.
4. **Readiness reports exception class names only.** Messages can contain hosts,
   users or passwords, so neither the response nor the log ever includes them.
5. **Production does not mutate `base`.** `CACHES` is rebuilt as a new dict, so
   adding socket timeouts cannot leak into other settings modules.
6. **Deliberate `check --deploy` warnings are silenced with reasons:** W008 (no
   Django HTTPS redirect; Cloudflare does it), W005 and W021 (HSTS starts small).
7. **Tests location.** The liveness, admin-access and production-settings tests
   live in the existing `backend/tests/` package (documented in
   `backend/tests/docs/AGENTS.MD`) instead of a new `config/tests/`.
8. **`poetry.lock` is now tracked.** It was git-ignored, which would have let
   every image build resolve dependencies afresh. The ignore rule is removed;
   Phase 3 images install with the lock (`poetry install --only=main,prd`).
9. **Parallel Group A ran in this session** one sub-task after another: each file
   was small and owned by one sub-task, so sub-agents would have added cost
   without saving time.

## Tests and gates

| Gate | Result |
| --- | --- |
| `poetry run pytest` | 1112 passed (1076 before; +36 new) |
| `poetry run ruff check .` | clean |
| `poetry run mypy .` | clean, 177 files |
| `manage.py check` / `makemigrations --check` | clean / no changes |
| `check --deploy` (production settings, dummy env) | only pre-existing drf-spectacular naming warnings |

New tests:
- `backend/apps/health/tests/test_readiness.py` (7)
- `backend/tests/test_liveness.py` (3)
- `backend/tests/test_admin_access.py` (14)
- `backend/tests/test_production_settings.py` (12)

## Documentation updated

- `backend/apps/health/docs/AGENTS.MD`: readiness, its response shape, liveness pointer.
- `backend/docs/api/endpoints.md`: readiness row and notes.
- `backend/config/docs/AGENTS.MD`: production settings table, liveness, admin access.
- `backend/docs/setup.md`: Python 3.13, dependencies, the expand/contract migration rule.
- `backend/docs/testing.md`, `backend/tests/docs/AGENTS.MD`: new tests.
- Root `AGENTS.md`: stack line (Python 3.13, Django 5.1); the rest is updated in Phase 8.

## Notes for later phases

- **Phase 3 (images):** build on `python:3.13-slim`. Run `collectstatic` at build
  time; `STATIC_ROOT` is `backend/staticfiles` (production star-imports `secrets`
  after `base`, and `secrets.BASE_DIR` is `backend/`; corrected in Phase 3).
  Container healthchecks must call `/livez`.
- **Phase 6 (`backend.keys`):** production reads exactly the keys listed in the
  config docs table, including `SQL_CONNECT_TIMEOUT` and `SENTRY_RELEASE` as optional.
- **Phase 6 (`deploy.sh`):** the smoke test calls `/api/v1/health/ready/` and
  expects HTTP 200.
- The regenerated OpenAPI files include account-deletion endpoints that the
  previous branch had not regenerated.
