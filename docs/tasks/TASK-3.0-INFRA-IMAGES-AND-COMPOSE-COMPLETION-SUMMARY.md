# TASK-3.0: Infrastructure Phase 3 (container images and local Compose): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 3 of 8 · **Branch:** `feature/infrastructure`
- **Completed:** 2026-12-16 · **Status:** all 9 sub-tasks done

## What was implemented

| Area | Change | Files |
| --- | --- | --- |
| Backend image | `dev` and `prod` targets on `python:3.13-slim`; prod runs gunicorn as uid 1000 with static files baked in | `backend/Dockerfile`, `backend/.dockerignore` |
| Start scripts | `entrypoint` (Postgres wait with a limit), `start` (no `makemigrations`, superuser bug fixed), `start-celerybeat`, `start-flower` | `backend/docker/*` |
| Frontend image | `dev` and `prod` targets on `node:24-alpine`; prod runs the standalone server as `node` | `frontend/Dockerfile`, `frontend/.dockerignore` (removed `Dockerfile.local`) |
| Compose | base + `local` / `production` overrides; Postgres 17, Valkey 8.1, Mailpit bundled | `infra/docker-compose{,.local,.production}.yml` |
| Env templates | reference list, working local values, prod-smoke values | `infra/env/.env{,.local,.production}.example` |
| Ignore rules | `infra/env` (except templates), Terraform, Ansible, Packer outputs | `.gitignore` |
| Taskfile | base + override + env file; `exec backend`; `test:infra`, `infra:validate` | `Taskfile.yml` |
| Removed | `infra/docker/` (all environments), root `.dockerignore` | |
| Backend settings | local mail host/port and verification URL from env; production `SQL_SSLMODE` | `backend/config/settings/{local,production}.py` |

## Design decisions made during implementation

1. **Env file chosen per override**, not `env/.env.${ENV}` in the base: Compose
   cannot interpolate `ENV` (the Taskfile variable) inside the files.
2. **Anonymous frontend volumes plus `--renew-anon-volumes`.** During verification
   a named `node_modules` volume kept old dependencies and the dev server failed on
   `@sentry/nextjs`. Anonymous volumes refreshed by `task up` cannot go stale.
3. **`SQL_SSLMODE` setting** (production default `require`). The local Postgres has
   no TLS, so the prod-image smoke test sets `disable`. Added to the backend key
   contract as optional.
4. **`STATIC_ROOT` is `backend/staticfiles`.** Production star-imports `secrets`
   after `base`, and `secrets.BASE_DIR` is `backend/`. The Phase 1 docs said
   `config/staticfiles`; corrected.
5. **Prod images set `DJANGO_SETTINGS_MODULE=config.settings.production`.** Celery
   and `manage.py` default to local settings otherwise.
6. **Poetry stays out of the prod image** (installed in its own venv in `builder`).
7. **Compose project name `afrourban`**, so containers and volumes never mix with
   other local stacks (the lostapp stack was running during verification).
8. **`.gitignore` had to re-include `infra/env/`**: an older `env/` rule ignored the
   whole folder, including the templates.

## Verification

Run on alternate host ports (`BACKEND_HOST_PORT=8010 VALKEY_HOST_PORT=6380
MAILPIT_SMTP_PORT=1026`) because the lostapp stack held 8000, 6379 and 1025; it was
left running.

| Check | Local (`dev`) | Production override (`prod`) |
| --- | --- | --- |
| All services healthy/running | yes (8) | yes (7) |
| `/livez` | 200 | 200 |
| `/api/v1/health/ready/` | 200, database + cache ok | 200, database + cache ok |
| Frontend `/api/live`, `/api/health` | 200, 200 | 200, 200 |
| Migrations | applied by `start` | separate `run --rm backend migrate` |
| Celery beat / worker | started / running | started / `ready` |
| Registration email in Mailpit | delivered (via `POST /api/v1/auth/register/`) | not exercised (Resend) |
| Footer release | `Release dev` | `Release sha-smoketest` |
| Admin static via WhiteNoise | — | 200 |

Images: backend prod 302 MB (uid 1000; no gcc, curl, wget or Poetry), frontend
prod 223 MB (user `node`, Node 24.24.0). Backend gates rerun after the settings
changes: 1112 passed, Ruff and mypy clean; shellcheck clean on `backend/docker/*`.

## Documentation updated

- Rewritten: `infra/docs/setup.md`, `infra/docs/AGENTS.MD`.
- Updated: `docs/setup.md`, `backend/docs/setup.md`, `frontend/docs/setup.md`,
  `README.md`, `.github/agents/copilot-instructions.md`, `backend/config/docs/AGENTS.MD`
  (`STATIC_ROOT`), the Phase 1 summary (`STATIC_ROOT`).

## For the maintainer

- `infra/env/.env.local` was created from the template (all placeholder values).
- Your older private files `infra/env/.local`, `.dev` and `.env.docker` were not
  opened and are no longer used. Copy any values you still need into
  `infra/env/.env.local`, then delete them yourself.

## Notes for later phases

- **Phase 6 (`app.stack.yml`):** reuse the healthchecks from `infra/docker-compose.yml`
  (`/livez` with Python `urllib`; `/api/live` with `node -e fetch`). Run beat with
  `start-celerybeat` (pid and schedule in `/tmp`, so the image's `/app` can stay
  read-only).
- **Phase 7 (CI):** build with `--build-arg RELEASE_ID=sha-${GITHUB_SHA}` for both
  images.
