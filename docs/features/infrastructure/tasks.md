# Infrastructure Tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF.
`.github/copilot/project-config.md` does not exist in this repository.

## How to use this list

- **Status markers:** `[ ]` not started, `[>]` in progress, `[x]` completed.
- **Timestamp format:** `YYYY-MM-DD HH:MM:SS UTC+-X`, for example `2026-12-16 09:30:00 UTC+1`.
- **Where to run commands:**
  - Backend commands run from `backend/`.
  - Frontend commands run from `frontend/`.
  - Infra commands run from the repository root unless a step says otherwise.
- **`FR-n`** means numbered requirement *n* in design section 4. "Decision *n*" means row *n* of design §9 (Resolved decisions).
- **Parallel groups:** sub-tasks under a `**Parallel Group**` marker can be done at the same time. Everything else is done in the order listed.
- **Who does what:** steps marked **(user)** need the maintainer's own accounts, tokens or approval. An agent prepares the commands and does not run them.

### Reference code (templates only)

lostapp lives at `/Users/ernestjumbe/Documents/Projects/lostapp/infra`. Its files are **templates**: copy the structure, rename `veyndra`/`VEYNDRA_`/`com.veyndra` to `afrourban`/`AFROURBAN_`/`co.afrourban`, and drop what AfroUrban does not use. That means OpenSearch, Channels, Wagtail, Stripe, Mailgun, Zoho, PostHog and the media volume.

**Never copy account-specific values from lostapp.** That covers Cloudflare account, zone, team domain or IdP IDs, Access app IDs, Resend DKIM keys, Sentry DSNs, and any value from its `*.tfvars`, `secrets.tfvars`, `.env.*` or inventory files. Do not open lostapp's real secret files at all; read only its `*.example` files (see design "Account boundaries").

### Rules for parallel groups

1. Each sub-task in a group owns the files named in it. Do not edit a file that another sub-task in the same group owns.
2. Test sub-tasks create only their own test files. If a test shows a defect in application code, do not fix it inside the group. Write down the failing test and its cause; the integration sub-task after the group fixes it.
3. Do not edit shared files inside a parallel group: `pyproject.toml`, `package.json`, `Taskfile.yml`, `.gitignore`, `variables.tf`, `locals.tf`. The setup sub-task before the group adds whatever the group needs.

### Secrets and personal data (every phase)

- Never print, commit or paste real values from `infra/env/.env.*`, `*.tfvars`, `backend.hcl`, Terraform state or inventories.
- `*.example` files contain placeholders only. Personal email addresses (the admin and tester allow-lists) go only in the git-ignored `production.tfvars`.

## Shared contracts

These names are fixed. Parallel sub-tasks, Terraform, `deploy.sh` and the workflows all rely on them.

### Names

| Thing | Value |
| --- | --- |
| Terraform `project` / `environment` / `region` | `afrourban` / `production` / `ams3` |
| VPC range | `10.120.32.0/20` (lostapp uses `10.110.32.0/20` and `10.110.48.0/20`) |
| DigitalOcean Project | `afrourban-production` |
| Droplet tag / snapshot prefix | `afrourban-production-app` / `afrourban-hardened-` |
| Admin user / deploy user | `afrourban` / `deploy` |
| Terraform state bucket | `afrourban-terraform-state` (created by hand, private, versioned) |
| Hostnames | `PRIMARY_HOSTNAME=afrourban.co`, `REDIRECT_HOSTNAMES=www.afrourban.co`, `ADMIN_HOSTNAME=admin.afrourban.co` |
| Images | `ghcr.io/ernestjumbe/afrourban-backend:sha-<sha>`, `ghcr.io/ernestjumbe/afrourban-frontend:sha-<sha>` |
| Swarm stacks | `afrourban-blue`, `afrourban-green`, `afrourban-edge`, `afrourban-data` |
| Overlay networks | `afrourban-blue`, `afrourban-green` (attachable), plus the edge stack's own `edge` network |
| Volume | `afrourban_valkey` |
| Service aliases | `backend`, `backend-<colour>`, `frontend`, `frontend-<colour>`, `valkey` |
| Labels / response header | `co.afrourban.color`, `co.afrourban.release` / `X-Afrourban-Color` |
| Ports | backend 8000, frontend 3000, gateway health 8080 |

### Health routes

| Route | Served by | Checks | Used by |
| --- | --- | --- | --- |
| `GET /livez` | backend WSGI wrapper, before Django | nothing (process is serving) | Swarm healthcheck |
| `GET /api/v1/health/` | backend (existing, unchanged) | process only | monitoring |
| `GET /api/v1/health/ready/` | backend (new) | PostgreSQL `SELECT 1`, cache `PING` | `deploy.sh` smoke test |
| `GET /api/live` | frontend (new) | nothing | Swarm healthcheck |
| `GET /api/health` | frontend (new) | calls backend `/api/v1/health/ready/` | `deploy.sh` smoke test |
| `GET /healthz` on :8080 | gateway | nginx is up | Swarm healthcheck |

Readiness response (200 when every check is ok, otherwise 503):

```json
{"status": "ok", "checks": {"database": {"ok": true}, "cache": {"ok": true}}}
```

On a failure, `status` is `"unavailable"` and the failing check has `"ok": false` plus a short `"error"` class name. It never includes connection strings.

### Valkey URLs

- Cache: `REDIS_URL=redis://:<password>@valkey:6379/0`
- Celery: `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` = `redis://:<password>@valkey:6379/5`

### Backend env keys (`infra/swarm/env/backend.keys`)

`NAME` means required; `NAME?` means optional.

```text
DJANGO_ENV                  # always "production" (selects config.settings.production; SECRET_KEY is base64)
SECRET_KEY                  # base64-encoded
DJANGO_ALLOWED_HOSTS        # comma-separated; includes backend, backend-blue, backend-green, admin.afrourban.co
DJANGO_CSRF_TRUSTED_ORIGINS # https://admin.afrourban.co
ADMIN_HOSTNAME
CF_ACCESS_TEAM_DOMAIN       # <team>.cloudflareaccess.com (AfroUrban's Zero Trust org)
CF_ACCESS_ADMIN_AUD
SQL_HOST
SQL_PORT
SQL_DATABASE
SQL_USER
SQL_PASSWORD
SQL_CONNECT_TIMEOUT?
SQL_SSLMODE?                # default require; "disable" only for the local prod-image smoke test
REDIS_URL
CELERY_BROKER_URL
CELERY_RESULT_BACKEND
MEDIA_S3_BUCKET
MEDIA_S3_REGION
MEDIA_S3_ENDPOINT_URL
MEDIA_S3_CUSTOM_DOMAIN?
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
RESEND_API_KEY
DEFAULT_FROM_EMAIL          # noreply@mail.afrourban.co
USERS_EMAIL_VERIFICATION_BASE_URL   # https://afrourban.co
USERS_USERNAME_CHANGE_COOLDOWN_DAYS?
USERS_ACCOUNT_DELETION_GRACE_DAYS?
QUIZZES_ANSWER_GRACE_SECONDS?
GUNICORN_WORKERS?
SENTRY_DSN?
SENTRY_ENVIRONMENT?
SENTRY_TRACES_SAMPLE_RATE?
```

### Frontend env keys (`infra/swarm/env/frontend.keys`)

```text
SITE_URL           # https://afrourban.co
AUTH_SECRET
AUTH_URL           # https://afrourban.co
AUTH_TRUST_HOST    # true
SENTRY_FRONTEND_DSN?
SENTRY_ENVIRONMENT?
```

`app.stack.yml` sets these itself: `NODE_ENV=production`, `FRONTEND_PORT=3000`, `API_URL=http://backend:8000/api/v1` and `RELEASE_ID`.

### GitHub `production` environment

Terraform writes it in Phase 5. `deploy.sh` and the workflows read it.

- **Deployment policy:** custom, tags only, pattern `v*`. **No required reviewers.**
- **Secrets:**
  - every secret-valued key above: `SECRET_KEY`, `SQL_PASSWORD`, `REDIS_URL`, `CELERY_*`, `AWS_*`, `RESEND_API_KEY`, `AUTH_SECRET`, `CF_ACCESS_ADMIN_AUD`, `SENTRY_*DSN`
  - `VALKEY_PASSWORD`, `DEPLOY_SSH_KEY`, `CLOUDFLARE_TUNNEL_TOKEN`, `CF_ACCESS_CLIENT_ID`, `CF_ACCESS_CLIENT_SECRET`, `DEPLOY_FIREWALL_TOKEN`
- **Variables:**
  - `DROPLET_IP`, `DEPLOY_FIREWALL_ID`, `SSH_KNOWN_HOSTS`
  - `PRIMARY_HOSTNAME`, `APP_HOSTNAMES`, `REDIRECT_HOSTNAMES`, `ADMIN_HOSTNAME`, `PUBLIC_URL`
  - every non-secret key above
  - `BACKEND_REPLICAS=2`, `FRONTEND_REPLICAS=2`, `WORKER_REPLICAS=1`, `STANDBY=running`

## Phase overview and dependencies

```text
Phase 1 backend ─┐
Phase 2 frontend ┼─► Phase 3 images + local Compose ─┐
                 │                                    ├─► Phase 7 GitHub Actions ─► Phase 8 provision + first deploy
Phase 4 Packer/Ansible ───────────────────────────────┤
Phase 5 Terraform ────────────────────────────────────┤
Phase 6 Swarm + deploy.sh ────────────────────────────┘
```

**Parallel Group P** (phase level, after this file's Shared contracts are agreed): Phases 1, 2, 4, 5 and 6 own separate directories and can run at the same time. Phase 3 needs Phases 1 and 2. Phase 7 needs Phases 1–3 and 6. Phase 8 needs everything.

| Phase | Owns |
| --- | --- |
| 1 | `backend/` (except the Dockerfile) |
| 2 | `frontend/` (except the Dockerfile) |
| 3 | Dockerfiles, Compose, `infra/env/`, `Taskfile.yml`, `.gitignore` |
| 4 | `infra/packer/`, `infra/ansible/` |
| 5 | `infra/terraform/` |
| 6 | `infra/swarm/`, `infra/tests/` |
| 7 | `.github/workflows/` |

---

## Tasks

### Phase 1: Runtime upgrade and backend production readiness

**Status**: Complete
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-16 11:28:10 UTC+1
**Phase Completed**: 2026-12-16 11:37:30 UTC+1

- [x] 1.0 Upgrade the backend to Python 3.13 and add production settings, liveness, readiness and the admin-access check
  - **Relevant Documentation:**
    - `backend/apps/health/docs/AGENTS.MD` - Health app layout and the process-only contract
    - `backend/config/docs/AGENTS.MD` - Settings modules, secrets loading, logger naming
    - `backend/docs/AGENTS.MD` - HackSoft layout (`apis.py`, `selectors.py`, `services.py`) and commands
    - `backend/docs/architecture.md` - Routing, auth defaults, Problem Details errors
    - `backend/docs/setup.md` - Environment variables and settings selection
    - `backend/docs/testing.md` - Pytest configuration and runners
    - `backend/docs/api/README.md` - API reference conventions
    - `backend/docs/api/endpoints.md` - Endpoint list to extend with readiness
    - `docs/features/infrastructure/design.md` - FR-6 to FR-12, decision 8
    - `docs/AGENTS.MD` - Project orientation
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
    - `backend/tests/docs/AGENTS.MD` - Project-level tests (liveness, admin access, production settings)
    - `docs/tasks/TASK-1.0-INFRA-BACKEND-READINESS-COMPLETION-SUMMARY.md` - What Phase 1 built
  - [x] 1.1 Upgrade Python and add the production dependencies (owns `backend/pyproject.toml`, `backend/poetry.lock`)
    - Install Python 3.13 locally (for example `pyenv install 3.13`) and run `poetry env use 3.13`.
    - In `pyproject.toml`, change `python = "^3.11"` to `python = "^3.13"`.
    - Add the main dependencies: `poetry add whitenoise "django-storages[s3]" boto3 "sentry-sdk[django,celery]" cryptography`.
    - Keep `gunicorn` in the `prd` group.
    - Run `poetry lock`, then `poetry install --with=main,dev,prd`.
    - Check that `poetry run pytest`, `poetry run ruff check .` and `poetry run mypy .` all pass on 3.13. Write down any test that fails only on 3.13 and fix it here.
    - **Started**: 2026-12-16 11:28:10 UTC+1
    - **Completed**: 2026-12-16 11:29:40 UTC+1
    - **Duration**: 1m 30s
    - **Implementation notes**: Python 3.13.18 venv. Also raised `Django` to `~5.1.3` (locked 5.1.15, the first 5.1 releases supporting 3.13) and `psycopg2-binary` to `^2.9.10` (2.9.9 has no 3.13 wheels). Added `pyjwt[crypto]` explicitly in 1.6 because `admin_access.py` imports it. 1076 tests, Ruff and mypy passed on 3.13 with no code changes. `backend/poetry.lock` was git-ignored; the ignore rule was removed so the lock is committed and images install pinned versions.
  - **Parallel Group A** (after 1.1 completes; run in this session one after another, because each file is small and owned by one sub-task):
    - [x] 1.2 Split the Celery URLs from the cache URL (owns `backend/config/settings/base.py`)
      - Keep `redis_url = get_secret("REDIS_URL", "redis://redis:6379/0")` for `CACHES`.
      - Add `CELERY_BROKER_URL = get_secret("CELERY_BROKER_URL", redis_url)` and `CELERY_RESULT_BACKEND = get_secret("CELERY_RESULT_BACKEND", redis_url)`.
      - Delete the two `logger.info(f"... {redis_url}")` lines. In production the URL contains the Valkey password.
      - Local behaviour must not change: with only `REDIS_URL` set, all three values are equal.
      - **Started**: 2026-12-16 11:29:45 UTC+1
      - **Completed**: 2026-12-16 11:30:30 UTC+1
      - **Duration**: 45s
      - **Implementation notes**: Also removed the now-unused settings `logger` and `import logging`.
    - [x] 1.3 Write `backend/config/settings/production.py` (owns that file)
      - Start with `from .base import *  # noqa: F401,F403` and `from .secrets import get_secret`.
      - Write a small helper `_csv(name)` that splits a comma-separated env var and drops blank items.
      - **Basics:** `DEBUG = False`, `ALLOWED_HOSTS = _csv("DJANGO_ALLOWED_HOSTS")`, `CSRF_TRUSTED_ORIGINS = _csv("DJANGO_CSRF_TRUSTED_ORIGINS")`.
      - **Proxy:** `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` and `USE_X_FORWARDED_HOST = False`.
      - **Cookies:** `SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True`.
      - **HSTS:** `SECURE_HSTS_SECONDS = 3600`, no `includeSubDomains` yet.
      - **No HTTPS redirect:** `SECURE_SSL_REDIRECT = False`, because Cloudflare terminates TLS and in-network health checks use plain HTTP.
      - **Database:** `DATABASES["default"]` = PostgreSQL from `SQL_DATABASE`, `SQL_USER`, `SQL_PASSWORD`, `SQL_HOST` and `SQL_PORT` (already read in `secrets.py`; import them). Add `"CONN_MAX_AGE": 60` and `"OPTIONS": {"sslmode": "require", "connect_timeout": int(get_secret("SQL_CONNECT_TIMEOUT", "5"))}`.
      - **Static:** insert `"whitenoise.middleware.WhiteNoiseMiddleware"` right after `SecurityMiddleware`. Set `STATIC_ROOT = BASE_DIR / "staticfiles"`.
      - **Media:** `STORAGES = {"default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {...}}, "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"}}`. The S3 options are:
        - `bucket_name`, `region_name` and `endpoint_url` from `MEDIA_S3_*`
        - `custom_domain` from `MEDIA_S3_CUSTOM_DOMAIN` (or `None`)
        - `default_acl="public-read"`, `querystring_auth=False`, `file_overwrite=False`, `location="media"`
        - `object_parameters={"CacheControl": "public, max-age=86400"}`
        - The keys come from `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in the environment, which boto3 reads itself.
      - **Email:** `EMAIL_BACKEND` = SMTP, `EMAIL_HOST="smtp.resend.com"`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER="resend"`, `EMAIL_HOST_PASSWORD=get_secret("RESEND_API_KEY")`, `DEFAULT_FROM_EMAIL=get_secret("DEFAULT_FROM_EMAIL")`, `SERVER_EMAIL=DEFAULT_FROM_EMAIL`.
      - **Links:** `USERS_EMAIL_VERIFICATION_BASE_URL` is already read from the environment in `base.py`; leave it there.
      - **Sentry:** if `get_secret("SENTRY_DSN")` is non-empty, call `sentry_sdk.init(dsn=..., environment=get_secret("SENTRY_ENVIRONMENT", "production"), release=os.environ.get("SENTRY_RELEASE") or None, traces_sample_rate=float(get_secret("SENTRY_TRACES_SAMPLE_RATE", "0")), send_default_pii=False)`.
      - Do **not** add the admin-access middleware here yet; 1.7 does it.
      - **Started**: 2026-12-16 11:29:45 UTC+1
      - **Completed**: 2026-12-16 11:31:00 UTC+1
      - **Duration**: 1m 15s
      - **Implementation notes**: sentry-sdk 3.x removed `send_default_pii`; uses `data_collection={"user_info": False, "http_bodies": []}` instead (request bodies carry passwords). Added 2 s Valkey socket timeouts (a new `CACHES` dict, so `base.CACHES` is not mutated) and `SILENCED_SYSTEM_CHECKS` for the three deliberate `check --deploy` warnings (W005, W008, W021).
    - [x] 1.4 Add `/livez` in front of Django (owns `backend/config/wsgi.py`, `backend/config/tests/__init__.py`, `backend/config/tests/test_liveness.py`)
      - Keep the existing `DJANGO_SETTINGS_MODULE` logic (`config.settings.{DJANGO_ENV}`).
      - Wrap the Django app: `def application(environ, start_response):`. If `environ["PATH_INFO"] == "/livez"`, return `200`, `Content-Type: text/plain`, body `b"ok"`. Otherwise delegate to `_django_application`.
      - The wrapper must not import models or touch the database.
      - Tests: call the wrapper with a fake `environ` for `/livez` (expect 200, `ok`) and for `/api/v1/health/` (expect a delegated call; use a stub).
      - **Started**: 2026-12-16 11:29:45 UTC+1
      - **Completed**: 2026-12-16 11:31:20 UTC+1
      - **Duration**: 1m 35s
      - **Implementation notes**: Tests live in `backend/tests/test_liveness.py` (the existing project-level test package) rather than a new `config/tests/`. Also tests that `/livez/extra` is not treated as liveness.
    - [x] 1.5 Add the readiness endpoint (owns `backend/apps/health/selectors.py`, `serializers.py`, `apis.py`, `urls.py`, `backend/apps/health/tests/test_readiness.py`)
      - **Selector:** `health_dependency_report() -> dict` in `selectors.py`.
        - `database`: open `connection.cursor()` and run `SELECT 1`. Catch `Exception`, set `ok=False` and `error=type(exc).__name__`.
        - `cache`: `django_redis.get_redis_connection("default").ping()`. Fall back to a `cache.set`/`cache.get` round trip if the backend is not django-redis (tests use locmem).
        - Return the shape in Shared contracts.
      - **Serializer:** `HealthReadySerializer` with `status` and `checks`.
      - **API:** `HealthReadyApi` (copy `HealthApi`'s permission, auth and throttle settings). Return 200 if every check is ok, otherwise 503. Log through the existing `log_health_check_evaluated` style without connection details. Add the `extend_schema` docs.
      - **URL:** add `path("health/ready/", HealthReadyApi.as_view(), name="health-ready")` to `api_v1_urlpatterns`.
      - **Tests:** 200 with both checks ok; 503 when the DB check raises (patch the selector's cursor); 503 when the cache check raises; the response never contains `password` or `redis://`; no authentication needed.
      - **Started**: 2026-12-16 11:29:45 UTC+1
      - **Completed**: 2026-12-16 11:32:10 UTC+1
      - **Duration**: 2m 25s
      - **Implementation notes**: Readiness logs its own `health_readiness_evaluated` event (outcome + failed check names). Schema governance needed no change: `/api/v1/health/ready/` is under the public health prefix. Regenerated `backend/docs/api/openapi-{public,internal}.yaml`; this also picked up account-deletion endpoints that were not regenerated before.
    - [x] 1.6 Add the Cloudflare Access check for the admin hostname (owns `backend/config/admin_access.py`, `backend/config/tests/test_admin_access.py`)
      - Write a middleware class `AdminAccessMiddleware`. Copy the logic of lostapp's `apps.core.middleware.AdminAccessMiddleware` (read it in the lostapp backend); do not copy its settings values.
      - It does nothing unless `request.get_host()` equals `settings.ADMIN_HOSTNAME`.
      - Requests from loopback (`REMOTE_ADDR` `127.0.0.1`/`::1`) with host `localhost` are allowed, for the SSH fallback.
      - Otherwise it reads the `Cf-Access-Jwt-Assertion` header and verifies the JWT with PyJWT:
        - `RS256`
        - keys from `https://{CF_ACCESS_TEAM_DOMAIN}/cdn-cgi/access/certs`, fetched with `jwt.PyJWKClient`, cached for 1 hour
        - `audience=CF_ACCESS_ADMIN_AUD`, `issuer=https://{CF_ACCESS_TEAM_DOMAIN}`
      - Missing or invalid token → `HttpResponseForbidden`.
      - Read the settings `ADMIN_HOSTNAME`, `CF_ACCESS_TEAM_DOMAIN` and `CF_ACCESS_ADMIN_AUD` with `getattr(settings, ..., "")`.
      - **Tests** (generate an RSA key pair in the test and patch the JWK client): another host passes; a valid token passes; a missing token gives 403; the wrong audience gives 403; an expired token gives 403; loopback with host `localhost` passes.
      - **Started**: 2026-12-16 11:29:45 UTC+1
      - **Completed**: 2026-12-16 11:33:00 UTC+1
      - **Duration**: 3m 15s
      - **Implementation notes**: Ported lostapp's behaviour exactly: only `/admin/` paths are checked; on `ADMIN_HOSTNAME` a valid JWT is required (403 otherwise), loopback hosts (`localhost`, `127.0.0.1`, `[::1]`) pass, and any other host gets 404. Includes `validate_admin_access_settings`. Tests in `backend/tests/test_admin_access.py` (14 cases).
  - [x] 1.7 Integrate and run the backend gates (after Parallel Group A)
    - In `production.py`:
      - add `"config.admin_access.AdminAccessMiddleware"` to `MIDDLEWARE` right after `AuthenticationMiddleware`
      - add `ADMIN_HOSTNAME`, `CF_ACCESS_TEAM_DOMAIN` and `CF_ACCESS_ADMIN_AUD` from `get_secret`
    - Create `backend/tests/test_production_settings.py`. It sets a fake environment with `monkeypatch` (every required backend key, with dummy values), imports `config.settings.production` with `importlib`, and asserts:
      - `DEBUG is False`
      - the hosts list is parsed
      - `sslmode == "require"`
      - the default storage is S3 with `querystring_auth` False
      - the email host is Resend
      - Sentry is not initialised without a DSN
    - Also assert that `config.settings.local` and `config.settings.test` still import.
    - Run `poetry run pytest`, `poetry run ruff check .` and `poetry run mypy .`. Fix anything reported by the group's tests.
    - **Started**: 2026-12-16 11:33:05 UTC+1
    - **Completed**: 2026-12-16 11:34:40 UTC+1
    - **Duration**: 1m 35s
    - **Implementation notes**: Middleware goes after `AuthenticationMiddleware`; start-up fails if `ADMIN_HOSTNAME` is set without team domain and audience. `get_secret` now strips `/run/secrets` file contents. The settings test re-imports `base`, `secrets` and `production` and restores the originals. Gates: 1112 passed, Ruff clean, mypy clean (177 files), `check` and `makemigrations --check` clean, `check --deploy` with a dummy env shows only pre-existing drf-spectacular warnings.
  - [x] 1.8 Create/update component documentation
    - `backend/apps/health/docs/AGENTS.MD`: describe the readiness endpoint, its response shape, and that `/api/v1/health/` is still process-only.
    - `backend/docs/api/endpoints.md`: add `GET /api/v1/health/ready/`.
    - `backend/config/docs/AGENTS.MD`:
      - `production.py` (each setting group and its env keys)
      - the `/livez` wrapper
      - `admin_access.py`
      - the base64 `SECRET_KEY` rule when `DJANGO_ENV=production`
    - `backend/docs/setup.md`:
      - Python 3.13
      - the new dependencies
      - the full production env key list (point to `infra/swarm/env/backend.keys`)
      - the **expand/contract migration rule**: both colours share one database, so add columns nullable or with defaults, rename in two releases, and drop only after no running release reads the column
    - Flat files only; no README.
    - **Started**: 2026-12-16 11:34:45 UTC+1
    - **Completed**: 2026-12-16 11:35:55 UTC+1
    - **Duration**: 1m 10s
    - **Implementation notes**: Updated health AGENTS, `endpoints.md`, config AGENTS (production settings table, liveness, admin access), `backend/docs/setup.md` (Python 3.13, dependencies, expand/contract rule), `backend/docs/testing.md`, `backend/tests/docs/AGENTS.MD`, and the root `AGENTS.md` stack line.
  - [x] 1.9 Create phase completion summary
    - Create `docs/tasks/TASK-1.0-INFRA-BACKEND-READINESS-COMPLETION-SUMMARY.md`: what was implemented, decisions, key files, test counts and gate results.
    - **Started**: 2026-12-16 11:36:00 UTC+1
    - **Completed**: 2026-12-16 11:37:30 UTC+1
    - **Duration**: 1m 30s
    - **Implementation notes**: `docs/tasks/TASK-1.0-INFRA-BACKEND-READINESS-COMPLETION-SUMMARY.md`.

### Phase 2: Runtime upgrade and frontend production readiness

**Status**: Complete
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-16 11:39:30 UTC+1
**Phase Completed**: 2026-12-16 11:47:00 UTC+1

- [x] 2.0 Upgrade the frontend to Node 24 and add production configuration, liveness and readiness routes
  - **Relevant Documentation:**
    - `frontend/docs/AGENTS.MD` - Frontend layout and constraints
    - `frontend/docs/architecture.md` - App Router, BFF, runtime config
    - `frontend/docs/setup.md` - Env variables and commands
    - `frontend/docs/testing.md` - Vitest and Playwright setup
    - `guide/FRONTEND_DESIGN_SYSTEM.md` - Only if the footer release ID is added
    - `docs/features/infrastructure/design.md` - FR-10, FR-11, FR-13, FR-14, decision 8
    - `docs/AGENTS.MD` - Project orientation
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Constitution overrides (App Router, BFF, server components by default)
    - `docs/tasks/TASK-2.0-INFRA-FRONTEND-READINESS-COMPLETION-SUMMARY.md` - What Phase 2 built
  - [x] 2.1 Upgrade Node (owns `frontend/package.json`, `frontend/package-lock.json`, `frontend/.nvmrc`)
    - Install Node 24 LTS (`nvm install 24`). Add `frontend/.nvmrc` containing `24`.
    - In `package.json`, set `"engines": {"node": ">=24"}`. If 2.5 will be done, add `@sentry/nextjs` now with `npm install @sentry/nextjs`.
    - Run `npm ci`, `npm run lint`, `npm run typecheck`, `npm run test` and `npx next build`. Fix anything that only breaks on Node 24.
    - **Started**: 2026-12-16 11:39:30 UTC+1
    - **Completed**: 2026-12-16 11:41:10 UTC+1
    - **Duration**: 1m 40s
    - **Implementation notes**: Installed Homebrew `node@24` (24.24.0, keg-only, so the machine default stays Node 22). Also raised `@types/node` to `^24` and added `@sentry/nextjs` 11.27. npm 11 blocks install scripts by default; `esbuild`, `sharp` and `unrs-resolver` were left blocked (their scripts only check prebuilt binaries) and the build is unaffected. Lint, typecheck, 146 tests and `next build` passed with no code changes.
  - **Parallel Group A** (after 2.1 completes; run in this session one after another, because each file is small and owned by one sub-task):
    - [x] 2.2 Make the runtime config work behind the gateway (owns `frontend/src/lib/env.ts` and its test file)
      - Read the existing tests for `env.ts` first and extend them; do not rewrite them.
      - **Development and test:** keep today's rules (port 3030–4000, `SITE_URL` port must equal `FRONTEND_PORT`).
      - **Production** (`NODE_ENV=production`): the port may be any of 1–65535 (the container uses 3000), and the `SITE_URL` port rule does not apply.
      - Add Vitest cases:
        - production with `FRONTEND_PORT=3000` and `SITE_URL=https://afrourban.co` passes
        - development with the same values fails
        - development with 3030 still passes
      - **Started**: 2026-12-16 11:41:15 UTC+1
      - **Completed**: 2026-12-16 11:42:15 UTC+1
      - **Duration**: 1m 0s
      - **Implementation notes**: Port parses as 1–65535; the 3030–4000 range and the `SITE_URL` port match are enforced only outside production. Added 4 Vitest cases (production 3000 + `https://afrourban.co` passes, same values fail in development, dev port mismatch still fails, port 70000 fails in production).
    - [x] 2.3 Add the liveness route (owns `frontend/src/app/api/live/route.ts` and its test)
      - `export const dynamic = 'force-dynamic'`. `GET` returns `Response.json({status: 'ok'})` with status 200. No imports from `lib/env` or the Django client.
      - Vitest: calling `GET()` returns 200.
      - **Started**: 2026-12-16 11:41:15 UTC+1
      - **Completed**: 2026-12-16 11:42:15 UTC+1
      - **Duration**: 1m 0s
      - **Implementation notes**: Also sends `Cache-Control: no-store`. Test runs in the Vitest `node` environment.
    - [x] 2.4 Add the readiness route (owns `frontend/src/app/api/health/route.ts` and its test)
      - `GET` reads `apiUrl` from `getReservedServerConfig()` and fetches `${apiUrl}/health/ready/` with `cache: 'no-store'` and `signal: AbortSignal.timeout(3000)`.
      - Return 200 `{status: 'ok'}` only when Django answers 200. Return 503 `{status: 'unavailable'}` on any other status, a timeout or an error. Do not forward Django's body.
      - Vitest with a mocked `fetch`: Django 200 → 200; Django 503 → 503; a thrown error → 503; an abort → 503.
      - **Started**: 2026-12-16 11:41:15 UTC+1
      - **Completed**: 2026-12-16 11:42:25 UTC+1
      - **Duration**: 1m 10s
      - **Implementation notes**: `getReservedServerConfig()` is called inside the `try`, so invalid config also gives 503. 5 tests: 200, 503 (body not forwarded), thrown error, timeout, missing or invalid config.
    - [x] 2.5 Add optional Sentry and the release ID (owns `frontend/src/instrumentation.ts`, `frontend/sentry.*.config.ts`, the footer component if one exists)
      - Initialise `@sentry/nextjs` on the server only when `SENTRY_FRONTEND_DSN` is set. `environment` comes from `SENTRY_ENVIRONMENT`, and `release` from `RELEASE_ID`. Do not add a client-side DSN (no `NEXT_PUBLIC_*`).
      - If the root layout has a footer, show `RELEASE_ID` (default `dev`) in small tracked uppercase text, following `guide/FRONTEND_DESIGN_SYSTEM.md`. If there is no footer, skip this part and note it.
      - Test: with no DSN, init is not called.
      - **Started**: 2026-12-16 11:41:15 UTC+1
      - **Completed**: 2026-12-16 11:43:00 UTC+1
      - **Duration**: 1m 45s
      - **Implementation notes**: Only `src/instrumentation.ts` (no `sentry.*.config.ts` files are needed without `withSentryConfig`): `register()` and `onRequestError` load `@sentry/nextjs` only on the Node.js runtime with a DSN. `dataCollection` turns off user info, cookies and request bodies. The footer exists, so `RELEASE_ID` is passed from the root layout to `PageShell` and shown as `Release <id>` (10px, uppercase, 0.18em tracking, subtle text token). 3 instrumentation tests and 1 shell test.
  - [x] 2.6 Run the frontend gates (after Parallel Group A)
    - `npm run lint`, `npm run typecheck`, `npm run test`, `npx next build`. Confirm `.next/standalone/server.js` exists. Fix anything reported by the group's tests.
    - **Started**: 2026-12-16 11:43:05 UTC+1
    - **Completed**: 2026-12-16 11:44:30 UTC+1
    - **Duration**: 1m 25s
    - **Implementation notes**: Also excluded `/api/live` and `/api/health` from the `src/proxy.ts` matcher so probes never run Auth.js. Gates: lint clean, typecheck clean, 160 tests passed, `next build` ok, `.next/standalone/server.js` present. Smoke test of the standalone server (production env, port 3000 config, no backend): `/api/live` 200, `/api/health` 503, footer shows `Release sha-test`.
  - [x] 2.7 Create/update component documentation
    - `frontend/docs/setup.md`: Node 24, production env keys (point to `infra/swarm/env/frontend.keys`), the port rules per mode.
    - `frontend/docs/architecture.md`: `/api/live` vs `/api/health`, and the reason they are kept separate.
    - `frontend/docs/AGENTS.MD`: pointers.
    - **Started**: 2026-12-16 11:44:35 UTC+1
    - **Completed**: 2026-12-16 11:46:00 UTC+1
    - **Duration**: 1m 25s
    - **Implementation notes**: Updated `frontend/docs/setup.md` (Node 24, npm 11 install scripts, new variables, port rules table), `architecture.md` (health routes, observability), `AGENTS.MD`, `testing.md`, and the root `AGENTS.md` stack line.
  - [x] 2.8 Create phase completion summary
    - Create `docs/tasks/TASK-2.0-INFRA-FRONTEND-READINESS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 11:46:05 UTC+1
    - **Completed**: 2026-12-16 11:47:00 UTC+1
    - **Duration**: 55s
    - **Implementation notes**: `docs/tasks/TASK-2.0-INFRA-FRONTEND-READINESS-COMPLETION-SUMMARY.md`.

### Phase 3: Container images and local Compose

**Status**: Complete
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-16 11:49:49 UTC+1
**Phase Completed**: 2026-12-16 12:02:30 UTC+1

Needs Phases 1 and 2.

- [x] 3.0 Build dev/prod images for both apps and rebuild the local stack as base plus overrides, with Postgres, Valkey and Mailpit
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD` - Current infra orientation (to be rewritten)
    - `infra/docs/setup.md` - Current local container workflow and known startup bugs
    - `backend/docs/setup.md` - Backend env and settings
    - `frontend/docs/setup.md` - Frontend env and commands
    - `docs/setup.md` - Native vs container workflow
    - `docs/features/infrastructure/design.md` - FR-1 to FR-5, FR-36 to FR-40
    - `docs/AGENTS.MD` - Project orientation
    - `AGENTS.md` - Commands and Taskfile entry points
    - `docs/tasks/TASK-3.0-INFRA-IMAGES-AND-COMPOSE-COMPLETION-SUMMARY.md` - What Phase 3 built
  - **Parallel Group A** (after Phases 1 and 2 complete; run in this session one after another, because each image is small and the second build reused the first's checks):
    - [x] 3.1 Backend image (owns `backend/Dockerfile`, `backend/docker/*`, `backend/.dockerignore`)
      - The build context is `backend/`.
      - **Stages:** `base` (`python:3.13-slim`, env as in today's local Dockerfile, non-root `afrourban` user uid 1000), `builder` (`build-essential`, `libpq-dev`, Poetry 2.2.1, `poetry install --no-root --with=main,prd` into the system site-packages), `dev` (adds `--with=dev` plus git, curl and vim; copies the scripts; `ENTRYPOINT ["/entrypoint"]`, `CMD ["/start"]`), and `prod`.
      - **The `prod` stage:**
        - copies site-packages and bin from the builder
        - installs `libpq5` and `gettext` only, with no compiler, curl or wget
        - copies the app
        - runs `collectstatic --noinput` with dummy build-only env (`DJANGO_ENV=production`, a base64 dummy `SECRET_KEY`, dummy required keys). Check `production.py` imports without real secrets; if it cannot, run collectstatic with `--settings=config.settings.test` and the WhiteNoise storage set explicitly.
        - `USER afrourban`, `EXPOSE 8000`
        - `CMD ["sh","-c","exec gunicorn config.wsgi:application -b 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --timeout 30 --access-logfile -"]`
      - The GDAL packages are not needed (no PostGIS). Drop them.
      - **`backend/docker/` scripts** (moved from `infra/docker/local/...`):
        - `entrypoint`: waits for Postgres
        - `start`: dev only; runs `migrate`, then the optional superuser, then `runserver_plus`; **remove `makemigrations`** and fix the `EXIT_CODE` bug from `infra/docs/setup.md`
        - `start-celerybeat`, `start-flower`
      - `.dockerignore`: `.env*`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `media/`, `static/`, `db.sqlite3`.
      - Check: `docker build --target prod -t afrourban-backend:test backend` succeeds, and `docker run --rm afrourban-backend:test python -c "import django"` runs.
      - **Started**: 2026-12-16 11:50:00 UTC+1
      - **Completed**: 2026-12-16 11:53:00 UTC+1
      - **Duration**: 3m 0s
      - **Implementation notes**: Stages `base`, `builder`, `dev` (built on `builder`, adds the dev group), `prod`. Poetry runs from its own venv in `builder` and is not in `prod`. Scripts live in `/usr/local/bin` (`entrypoint`, `start`, `start-celerybeat`, `start-flower`) and pass shellcheck. `collectstatic` runs with production settings and a build-only base64 dummy key; `STATIC_ROOT` is `/app/staticfiles` (not `config/staticfiles` as Phase 1 docs said; corrected). The prod image sets `DJANGO_SETTINGS_MODULE=config.settings.production` (Celery and `manage.py` default to local otherwise) and takes `RELEASE_ID` as a build arg (also `SENTRY_RELEASE`). Checked: runs as uid 1000, no gcc/curl/wget/poetry, 302 MB.
    - [x] 3.2 Frontend image (owns `frontend/Dockerfile`, `frontend/.dockerignore`; deletes `frontend/Dockerfile.local`)
      - **Stages:** `deps` (`node:24-alpine`, `npm ci`), `dev` (copies the source, `CMD npm run dev -- --hostname 0.0.0.0 --port ${FRONTEND_PORT:-3030}`), `build` (`npx next build`), and `prod`.
      - **The `prod` stage** (`node:24-alpine`):
        - `ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 FRONTEND_PORT=3000`
        - copies `.next/standalone` to `./`, `.next/static` to `./.next/static`, and `public` to `./public`
        - `USER node`, `EXPOSE 3000`, `CMD ["node","server.js"]`
      - `.dockerignore`: `node_modules`, `.next`, `test-results`, `playwright-report`, `.env*`.
      - Check: `docker build --target prod -t afrourban-frontend:test frontend` succeeds.
      - **Started**: 2026-12-16 11:53:00 UTC+1
      - **Completed**: 2026-12-16 11:54:00 UTC+1
      - **Duration**: 1m 0s
      - **Implementation notes**: `build` stage gets `RELEASE_ID` as a build arg because static pages are prerendered there. Removed `frontend/Dockerfile.local`. Checked: runs as `node`, Node 24.24.0, 223 MB.
  - [x] 3.3 Write the Compose files (after Parallel Group A; owns `infra/docker-compose.yml`, `infra/docker-compose.local.yml`, `infra/docker-compose.production.yml`)
    - **Base file `infra/docker-compose.yml`:**
      - `db`: `postgres:17-alpine`, `POSTGRES_DB`/`POSTGRES_USER`/`POSTGRES_PASSWORD` from the env file, a named volume, healthcheck `pg_isready -U $$POSTGRES_USER`.
      - `valkey`: `valkey/valkey:8.1-alpine`, healthcheck `valkey-cli ping`.
      - `mailpit`: `axllent/mailpit`.
      - `backend`, `celery-worker`, `celery-beat`, `frontend`: services built from `../backend` and `../frontend`, with `env_file: env/.env.${ENV:-local}`.
    - **Dependencies:**
      - backend waits for `db` and `valkey`, both `service_healthy`
      - workers wait for `db` and `valkey`
      - frontend waits for backend `service_healthy`
    - **Healthchecks:** backend uses a Python `urllib` call to `/livez` (the prod image has no curl); frontend uses `node -e "fetch('http://127.0.0.1:'+(process.env.FRONTEND_PORT||3000)+'/api/live').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"`.
    - **Local override:**
      - `target: dev`
      - bind mounts `../backend:/app` and `../frontend:/app` (plus the `node_modules` volume)
      - `DJANGO_ENV=local`
      - frontend `FRONTEND_PORT=${FRONTEND_PORT:-3030}`, `API_URL=http://backend:8000/api/v1`
      - published ports `${BACKEND_HOST_PORT:-8000}`, `${FRONTEND_HOST_PORT:-3030}`, `${DB_HOST_PORT:-5432}`, `${VALKEY_HOST_PORT:-6379}`, `${MAILPIT_UI_PORT:-8025}`
      - `flower` (local only, port `${FLOWER_HOST_PORT:-5557}`)
    - **Production override:** `target: prod`, no bind mounts, `DJANGO_ENV=production`, frontend `FRONTEND_PORT=3000`. It is for smoke-testing images only, against the local db and Mailpit. Document that media upload to Spaces is not exercised here.
    - **Started**: 2026-12-16 11:54:05 UTC+1
    - **Completed**: 2026-12-16 11:55:30 UTC+1
    - **Duration**: 1m 25s
    - **Implementation notes**: Compose project is named `afrourban`. Env files are set per override (`env/.env.local`, `env/.env.production`) instead of `env/.env.${ENV}` in the base, because `ENV` is not available for interpolation. Frontend `node_modules` and `.next` are anonymous volumes and `task up` passes `--renew-anon-volumes`: a named volume kept stale dependencies (`@sentry/nextjs` missing) during verification. Mailpit pinned to `v1.27`. Valkey runs with `--appendonly yes --maxmemory-policy noeviction`.
  - [x] 3.4 Env templates and ignore rules (owns `infra/env/*.example`, `.gitignore`)
    - Create `infra/env/.env.example`, the canonical list: every backend and frontend key from Shared contracts, plus local-only keys (`POSTGRES_*` for the db container, `SQL_*` pointing at `db`, `REDIS_URL=redis://valkey:6379/0`, `EMAIL_HOST=mailpit`, `EMAIL_PORT=1025`). Each key gets a one-line comment.
    - Create `infra/env/.env.local.example` (working local placeholders) and `infra/env/.env.production.example` (production placeholders, for the production override only).
    - `.gitignore`: add
      - `infra/env/.env.*` with `!infra/env/*.example`
      - `infra/env/.local`, `infra/env/.dev`
      - `infra/terraform/*.tfvars` with `!infra/terraform/*.tfvars.example`
      - `infra/terraform/backend.hcl`, `infra/terraform/tfplan`, `*.tfstate*`
      - `infra/ansible/inventory/*.ini` with `!infra/ansible/inventory/*.example`
      - `infra/ansible/reports/`, `infra/packer/manifest.json`
    - Run `git check-ignore -v infra/env/.env.docker infra/env/.local infra/env/.dev` to confirm the existing private files are ignored. **Do not open them.**
    - Tell the user to copy their own values into `infra/env/.env.local`, then delete the old `.local`, `.dev` and `.env.docker` files themselves.
    - **Started**: 2026-12-16 11:55:30 UTC+1
    - **Completed**: 2026-12-16 11:56:30 UTC+1
    - **Duration**: 1m 0s
    - **Implementation notes**: The existing `env/` rule ignored the whole `infra/env/` folder, so the new rules re-include it and then ignore everything except `*.example`. Verified with `git check-ignore`: `.env.docker`, `.local`, `.dev`, `.env.local`, `.env.production` and `production.tfvars` are ignored; the templates are not. The private files were not opened. Also added `SQL_SSLMODE` (production default `require`) so the prod-image smoke test can use the TLS-less local Postgres; added to the Shared contracts key list and the settings test.
  - [x] 3.5 Update the Taskfile (owns `Taskfile.yml`)
    - Set `COMPOSE: 'docker compose -f infra/docker-compose.yml -f infra/docker-compose.{{.ENV}}.yml --env-file infra/env/.env.{{.ENV}}'`.
    - Rename `exec django` to `exec backend` in `migrate`, `makemigrations` and `shell:backend`.
    - Add `infra:validate`:
      - `terraform -chdir=infra/terraform fmt -check -recursive`
      - `terraform -chdir=infra/terraform init -backend=false -input=false`
      - `terraform -chdir=infra/terraform validate`
      - `shellcheck infra/swarm/*.sh infra/terraform/scripts/*.sh`
      - the infra pytest run
    - Add `test:infra`: just the pytest run.
    - **Started**: 2026-12-16 11:56:30 UTC+1
    - **Completed**: 2026-12-16 11:57:00 UTC+1
    - **Duration**: 30s
    - **Implementation notes**: `infra:validate` also shellchecks `backend/docker/*`. `test:infra` runs `poetry -C backend run pytest infra/tests`.
  - [x] 3.6 Remove the old image folders
    - Delete `infra/docker/` entirely: development, staging, production and local.
    - Run `grep -rn "infra/docker/" --exclude-dir=node_modules --exclude-dir=.git .` and fix every reference. Expect references in docs and the root `.dockerignore`. Delete the root `.dockerignore` if nothing builds from the root any more.
    - **Started**: 2026-12-16 11:57:00 UTC+1
    - **Completed**: 2026-12-16 11:57:15 UTC+1
    - **Duration**: 15s
    - **Implementation notes**: Deleted `infra/docker/` and the root `.dockerignore`. Fixed references in `README.md` and `.github/agents/copilot-instructions.md` (the docs were rewritten in 3.8).
  - [x] 3.7 Verify the local and production stacks
    - `cp infra/env/.env.local.example infra/env/.env.local` (if the user has not made one), then `task up`.
    - `docker compose -f infra/docker-compose.yml -f infra/docker-compose.local.yml --env-file infra/env/.env.local ps`: every service must show `healthy` or `running`.
    - `curl -s localhost:8000/api/v1/health/ready/` returns 200.
    - Register a user at `http://localhost:3030/registration` and confirm the email shows in Mailpit at `http://localhost:8025`.
    - Confirm that Celery beat logs the purge schedule.
    - `task down`.
    - Run the production override with `.env.production.example` copied to a scratch env file and filled with local values: `/livez`, `/api/live` and `/api/health` all return 200.
    - **Started**: 2026-12-16 11:57:15 UTC+1
    - **Completed**: 2026-12-16 11:59:30 UTC+1
    - **Duration**: 2m 15s
    - **Implementation notes**: A lostapp stack held host ports 8000, 6379 and 1025, so verification used `BACKEND_HOST_PORT=8010 VALKEY_HOST_PORT=6380 MAILPIT_SMTP_PORT=1026` (lostapp left running). Local: all 8 services healthy/running; readiness 200 with database and cache ok; `/livez` 200; frontend `/api/live` and `/api/health` 200; migrations applied on start; beat started. Registering through `POST /api/v1/auth/register/` delivered the verification email to Mailpit. Production override (`RELEASE_ID=sha-smoketest`): `migrate` as a separate run; `/livez`, readiness, `/api/live`, `/api/health` all 200; footer `Release sha-smoketest`; admin static served by WhiteNoise; worker `ready`, beat started. Also: `local.py` now reads `EMAIL_HOST`/`EMAIL_PORT` (default `mailpit`/1025) and `USERS_EMAIL_VERIFICATION_BASE_URL`. Backend gates rerun: 1112 passed, Ruff and mypy clean.
  - [x] 3.8 Create/update component documentation
    - Rewrite `infra/docs/setup.md`: prerequisites, `task up`, services and ports, env files, the production smoke test, and troubleshooting.
    - Update `infra/docs/AGENTS.MD`: the new structure, and pointers to the docs that Phases 4–7 will add.
    - Update `docs/setup.md`: the container workflow now includes the database, cache and mail services.
    - Update `backend/docs/setup.md` and `frontend/docs/setup.md`: the Dockerfile locations.
    - **Started**: 2026-12-16 11:59:35 UTC+1
    - **Completed**: 2026-12-16 12:01:30 UTC+1
    - **Duration**: 1m 55s
    - **Implementation notes**: Rewrote `infra/docs/setup.md` and `infra/docs/AGENTS.MD`; updated `docs/setup.md`, `backend/docs/setup.md` (container image, mail and link settings), `frontend/docs/setup.md` (container image) and `README.md`.
  - [x] 3.9 Create phase completion summary
    - Create `docs/tasks/TASK-3.0-INFRA-IMAGES-AND-COMPOSE-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 12:01:35 UTC+1
    - **Completed**: 2026-12-16 12:02:30 UTC+1
    - **Duration**: 55s
    - **Implementation notes**: `docs/tasks/TASK-3.0-INFRA-IMAGES-AND-COMPOSE-COMPLETION-SUMMARY.md`.

### Phase 4: Hardened host image (Packer and Ansible)

**Status**: Complete
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-16 12:04:57 UTC+1
**Phase Completed**: 2026-12-16 12:07:30 UTC+1

Can run at the same time as Phases 1–3, 5 and 6.

- [x] 4.0 Port the Packer template and Ansible roles and playbooks from lostapp
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD` - Infra orientation
    - `docs/features/infrastructure/design.md` - FR-32 to FR-35, "Account boundaries"
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/digitalocean.md` - Template: how the image is built and re-applied
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/deployment.md` - Template: step 6 (Swarm preparation)
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
    - `infra/docs/digitalocean.md` - Host image and hardening guide (created here)
    - `docs/tasks/TASK-4.0-INFRA-HOST-IMAGE-COMPLETION-SUMMARY.md` - What Phase 4 built
  - **Parallel Group A** (run in this session one after another: they are file copies plus one rename pass):
    - [x] 4.1 Copy the hardening role unchanged (owns `infra/ansible/roles/hardening/`)
      - `cp -R <lostapp>/infra/ansible/roles/hardening infra/ansible/roles/`. Do **not** edit it; it is shared with other projects. Project values go in `group_vars` (4.4).
      - Confirm with `diff -r` that the copy is identical.
      - **Started**: 2026-12-16 12:05:10 UTC+1
      - **Completed**: 2026-12-16 12:05:30 UTC+1
      - **Duration**: 20s
      - **Implementation notes**: `diff -r` against lostapp prints nothing. Its only mention of the other project is `author: veyndra` in `meta/main.yml`, left as is (the role is shared).
    - [x] 4.2 Copy and rename the other roles (owns `infra/ansible/roles/{docker,do_agent,swarm_host}/`)
      - Copy all three. Replace `veyndra` with `afrourban` (and `VEYNDRA` with `AFROURBAN`) in names, paths and descriptions.
      - Review each `defaults/main.yml` for project values.
      - **Started**: 2026-12-16 12:05:10 UTC+1
      - **Completed**: 2026-12-16 12:05:40 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: Renamed case-sensitively (`veyndra`, `Veyndra`, `VEYNDRA`). Defaults reviewed: no account values. Updated two comments that described the other project (its VPC range in `swarm_host`, its staging doc in `docker`). The Swarm overlay pool stays `10.200.0.0/16`, outside the AfroUrban VPC `10.120.32.0/20`.
    - [x] 4.3 Packer template (owns `infra/packer/droplet.pkr.hcl`)
      - Copy it from lostapp. Set `project = "afrourban"`, the snapshot name `afrourban-hardened-{{timestamp}}`, and the public key path from `AFROURBAN_ADMIN_SSH_PUBLIC_KEY` (default `~/.ssh/afrourban_admin.pub`). The region defaults to `ams3`.
      - Do not copy lostapp's `manifest.json`.
      - **Started**: 2026-12-16 12:05:10 UTC+1
      - **Completed**: 2026-12-16 12:05:40 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: `project` defaults to `afrourban`, region `ams3`, size `s-2vcpu-4gb`; the snapshot name is `afrourban-hardened-<YYYYMMDD-hhmm>`. The admin public key comes from `AFROURBAN_ADMIN_SSH_PUBLIC_KEY` (default `~/.ssh/afrourban_admin.pub`) through `group_vars/all.yml`, not the Packer file. lostapp's `manifest.json` and real `production.ini` were not copied or opened.
  - [x] 4.4 Playbooks and shared files (after Parallel Group A; owns `infra/ansible/*.yml`, `ansible.cfg`, `group_vars/`, `inventory/production.ini.example`, `templates/`)
    - Copy `site.yml`, `hardening.yml`, `swarm.yml`, `security_audit.yml`, `ansible.cfg`, `requirements.yml` and `templates/*.j2`, renaming as in 4.2.
    - `group_vars/all.yml`: set `hardening_admin_user: afrourban`. Keep every other value as in lostapp unless it names Veyndra.
    - Write `inventory/production.ini.example` with placeholders: `<droplet_ip>`, `ansible_user=afrourban`, the key path, and `<trusted cidrs>`.
    - **Started**: 2026-12-16 12:05:40 UTC+1
    - **Completed**: 2026-12-16 12:05:55 UTC+1
    - **Duration**: 15s
    - **Implementation notes**: `group_vars/all.yml` sets `hardening_admin_user: afrourban` and reads `afrourban_trusted_ssh_cidrs` for fail2ban; its comment now says production instead of staging. Playbook usage comments point at `inventory/production.ini`. `.gitignore` (Phase 3) already covers `inventory/*.ini`, `reports/` and `packer/manifest.json`; verified with `git check-ignore`.
  - [x] 4.5 Validate
    - `ansible-galaxy collection install -r infra/ansible/requirements.yml`.
    - `ansible-playbook --syntax-check -i infra/ansible/inventory/production.ini.example infra/ansible/<each>.yml`.
    - `cd infra/packer && packer init droplet.pkr.hcl && packer validate -syntax-only droplet.pkr.hcl`.
    - Run `grep -rni veyndra infra/` and expect no output, apart from the unchanged hardening role if it mentions the reference project.
    - **Started**: 2026-12-16 12:05:55 UTC+1
    - **Completed**: 2026-12-16 12:06:10 UTC+1
    - **Duration**: 15s
    - **Implementation notes**: Collections already installed. `--syntax-check` passes for `site.yml`, `hardening.yml`, `swarm.yml` and `security_audit.yml` with the raw example inventory; `ansible-inventory --graph --vars` shows the `afrourban` group with the admin user, key and trusted CIDRs. `packer init`, `packer validate -syntax-only` and `packer fmt -check` pass. `grep -rni 'veyndra\|lostapp' infra/` finds only the hardening role's `author` line.
  - [x] 4.6 Create/update component documentation
    - Create `infra/docs/digitalocean.md` (part 1): the tool table, prerequisites (the AfroUrban DigitalOcean token and admin key), "Build the hardened image", and "Re-apply hardening". Phase 5 adds the Terraform part.
    - **Started**: 2026-12-16 12:06:10 UTC+1
    - **Completed**: 2026-12-16 12:06:35 UTC+1
    - **Duration**: 25s
    - **Implementation notes**: Created `infra/docs/digitalocean.md` (tools, prerequisites, build the image, re-apply hardening, prepare Swarm, checks); updated `infra/docs/AGENTS.MD`.
  - [x] 4.7 Create phase completion summary
    - Create `docs/tasks/TASK-4.0-INFRA-HOST-IMAGE-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 12:06:40 UTC+1
    - **Completed**: 2026-12-16 12:07:30 UTC+1
    - **Duration**: 50s
    - **Implementation notes**: `docs/tasks/TASK-4.0-INFRA-HOST-IMAGE-COMPLETION-SUMMARY.md`.

### Phase 5: Terraform

**Status**: Complete
**Progress**: 11/11 tasks complete (100%)
**Phase Started**: 2026-12-16 12:08:29 UTC+1
**Phase Completed**: 2026-12-16 12:16:30 UTC+1

Can run at the same time as Phases 1–4 and 6.

- [x] 5.0 Write the Terraform configuration for DigitalOcean, Cloudflare, GitHub and Resend DNS
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD` - Infra orientation
    - `docs/features/infrastructure/design.md` - FR-27 to FR-31, "Account boundaries", decisions 1–7
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/digitalocean.md` - Template: Terraform section, remote state
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/deployment.md` - Template: Cloudflare, Access, GitHub environment, adopting DNS records
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
    - `infra/docs/digitalocean.md` - Terraform guide (part 2 written here)
    - `docs/tasks/TASK-5.0-INFRA-TERRAFORM-COMPLETION-SUMMARY.md` - What Phase 5 built
  - [x] 5.1 Foundation files (owns `versions.tf`, `providers.tf`, `variables.tf`, `locals.tf`, `backend.hcl.example`)
    - **Providers:** `digitalocean/digitalocean`, `cloudflare/cloudflare` (the same major version as lostapp), `integrations/github`, `hashicorp/random`, `hashicorp/tls`. Terraform `>= 1.17` (the maintainer's machine runs 1.17.3; CI pins the same minor version so both write the same `.terraform.lock.hcl`). Commit `.terraform.lock.hcl`. Keep `backend "s3" {}` commented out, as in lostapp.
    - **Credentials:**
      - DigitalOcean reads `DIGITALOCEAN_TOKEN`, `SPACES_ACCESS_KEY_ID` and `SPACES_SECRET_ACCESS_KEY` from the environment
      - Cloudflare uses `var.cloudflare_api_token`
      - GitHub uses `owner = var.github_owner` and reads `GITHUB_TOKEN`
    - **Variables:** copy lostapp's, minus OpenSearch, Mailgun, Stripe, PostHog and Zoho. `project` defaults to `"afrourban"`, `region` to `"ams3"`, `environment` is validated to `"production"`, and `vpc_ip_range` has no default. Add:
      - `site_access_enabled` (bool, default `true`)
      - `site_access_emails` (list, default `[]`)
      - `resend` (object: `domain`, `dkim_public_key`, `region`; nullable)
      - `email_dns_record_ids` (map)
      - `app_secrets` (map, sensitive: `RESEND_API_KEY`, optional `SENTRY_DSN`, `SENTRY_FRONTEND_DSN`)
      - `deploy_firewall_token` (sensitive)
    - **Locals:** name prefix `"${var.project}-${var.environment}"`, the droplet tag, hostnames, and `app_url = "https://${var.app_hostnames[0]}"`.
    - **Started**: 2026-12-16 12:08:30 UTC+1
    - **Completed**: 2026-12-16 12:10:30 UTC+1
    - **Duration**: 2m 0s
    - **Implementation notes**: Providers pinned as in lostapp (digitalocean ~> 2.60, cloudflare ~> 5.13, github ~> 6.6, random, tls); lock file written for darwin_arm64 and linux_amd64 (cloudflare resolved to 5.30.0). `environment` is validated to `production` and defaults to it; hostnames, zone and GitHub owner/repo default to AfroUrban's. `admin_hostname` is required (the backend refuses to start without it), so the admin Access app has no `count`. Mailgun, Stripe, OpenSearch, PostHog, Zoho and `http_source_cidrs` dropped. `app_secrets` must contain `RESEND_API_KEY`; validations use `nonsensitive(keys(...))`.
  - **Parallel Group A** (run in this session one after another, since one rename/port pass touched them all; after 5.1 completes; each sub-task owns only the files named; new variables needed later go in a note for 5.8, not in `variables.tf`):
    - [x] 5.2 Network, droplet and deploy access (owns `network.tf`, `droplet.tf`, `deploy.tf`)
      - `digitalocean_project` `afrourban-production`, plus `digitalocean_project_resources` for the droplet, databases, bucket and reserved IP.
      - **VPC:** `ip_range = var.vpc_ip_range`.
      - **Main firewall** (targets the droplet tag): inbound SSH from `trusted_ssh_cidrs` only, **no 80/443**. Outbound TCP 80/443, UDP 53/TCP 53, UDP 123, TCP and UDP 7844 (tunnel), and TCP 25060 to the VPC range.
      - **Droplet:** `data "digitalocean_droplet_snapshot"` with `name_regex = "^afrourban-hardened-"`, `region`, `most_recent = true`. Tag, VPC, monitoring, `backups = var.droplet_backups`, `lifecycle { ignore_changes = [image] }`. A reserved IP is assigned to it.
      - **Deploy firewall:** a separate firewall on the same tag with no rules (the deploy workflow adds and removes its own runner rule).
      - **Deploy key:** `tls_private_key` ed25519, used for the `deploy` user.
      - **Started**: 2026-12-16 12:10:30 UTC+1
      - **Completed**: 2026-12-16 12:11:00 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: As specified, plus an outbound rule for TCP 587: production sends through Resend SMTP (`config/settings/production.py`), which lostapp did not use. `ignore_changes = [image, ssh_keys, user_data]` as in lostapp.
    - [x] 5.3 Managed PostgreSQL (owns `databases.tf`, `scripts/init-database.sh`)
      - **Cluster:** `digitalocean_database_cluster` `pg` version 17, `db-s-1vcpu-1gb`, 1 node, `private_network_uuid` set to the VPC.
      - **Database and user:** `digitalocean_database_db` and `digitalocean_database_user`, both `afrourban`.
      - **Firewall:** `digitalocean_database_firewall` with rules for the droplet tag plus `trusted_database_cidrs`.
      - **Script `init-database.sh`:** copy lostapp's, remove the PostGIS step, keep `GRANT USAGE, CREATE ON SCHEMA public TO afrourban`. It runs `psql` in a container on the droplet over SSH, reading values from `terraform output`.
      - **Started**: 2026-12-16 12:10:30 UTC+1
      - **Completed**: 2026-12-16 12:11:00 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: One cluster, so the firewall is a single resource (`digitalocean_database_firewall.postgres`). `init-database.sh` keeps lostapp's SSH-and-container approach; PostGIS removed; env names `AFROURBAN_SSH_USER`/`AFROURBAN_SSH_KEY`.
    - [x] 5.4 Spaces media bucket (owns `spaces.tf`)
      - **Bucket:** `digitalocean_spaces_bucket` `afrourban-production-media`, `acl = "private"` (no listing). Objects are made public per object by Django (`default_acl="public-read"`, decision 3).
      - **CORS:** GET and HEAD from `https://afrourban.co`.
      - **Lifecycle:** prefix `tmp/` expires after `spaces_tmp_expiration_days` (2).
      - **Key:** `digitalocean_spaces_key` with access to this bucket only (`readwrite`).
      - **Started**: 2026-12-16 12:10:30 UTC+1
      - **Completed**: 2026-12-16 12:11:00 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: Bucket `afrourban-production-media`, versioning on, `prevent_destroy`. CORS origins default to the canonical URL (`spaces_cors_origins` overrides).
    - [x] 5.5 Cloudflare: tunnel, DNS and Access (owns `cloudflare.tf`, `access.tf`, `admin_access.tf`, `site_access.tf`, `scripts/list-dns-records.sh`)
      - **`cloudflare.tf`:**
        - `random_bytes` tunnel secret and a `cloudflare_zero_trust_tunnel_cloudflared` (`config_src = "cloudflare"`)
        - tunnel config with ingress for `afrourban.co`, `www.afrourban.co` and `admin.afrourban.co` → `http://gateway:80`, then `http_status:404`
        - proxied CNAME records to `<tunnel_id>.cfargotunnel.com`
        - `dns_records` (map with optional `id`) plus `import` blocks for entries that have an `id` (decision 5)
        - zone settings (SSL Full, Always Use HTTPS, minimum TLS 1.2) when `cloudflare_manage_zone_settings`
      - **`access.tf`:** service token `afrourban-production-deploy`, plus a reusable policy "afrourban-production deploy check" (decision `non_identity`, include that service token).
      - **`admin_access.tf`:** Access application `admin.afrourban.co` (self-hosted, session 24h) with an allow policy of emails from `admin_access_emails` through the One-time PIN IdP (`cloudflare_access_otp_idp_id`). Outputs the app's `aud`.
      - **`site_access.tf` (new, decision 7):** `count = var.site_access_enabled ? 1 : 0`. An Access application for `afrourban.co` and `www.afrourban.co` with two policies: allow `site_access_emails` (OTP), and the deploy-check policy from `access.tf`.
      - **`scripts/list-dns-records.sh`:** copy lostapp's. It reads `AFROURBAN_CLOUDFLARE_API_TOKEN`.
      - **Started**: 2026-12-16 12:11:00 UTC+1
      - **Completed**: 2026-12-16 12:11:40 UTC+1
      - **Duration**: 40s
      - **Implementation notes**: Tunnel ingress, CNAMEs and the adopt-by-id `import` block as in lostapp. Zone settings add `ssl = full`; `cloudflare_manage_zone_settings` defaults to true (one environment). New `site_access.tf`: self-hosted app with `destinations` for the apex and www, deploy-check policy first, tester policy second, session 168h. `list-dns-records.sh` defaults to afrourban.co and explains which records go where.
    - [x] 5.6 Resend email DNS (owns `email_dns.tf`)
      - When `var.resend != null`, create the records Resend asks for on `mail.afrourban.co`:
        - TXT `resend._domainkey.mail` = `dkim_public_key`
        - MX `send.mail` → `feedback-smtp.<region>.amazonses.com` (priority 10)
        - TXT `send.mail` = `v=spf1 include:amazonses.com ~all`
      - Confirm the exact names and values against AfroUrban's Resend dashboard before applying.
      - Every record supports adoption: `email_dns_record_ids[<key>]` produces an `import` block (decision 5). Existing apex mail records (MX, SPF, DMARC) are **not** managed here; they are adopted through `dns_records` in 5.5.
      - **Started**: 2026-12-16 12:11:00 UTC+1
      - **Completed**: 2026-12-16 12:11:40 UTC+1
      - **Duration**: 40s
      - **Implementation notes**: Keys `resend_dkim` (TXT `p=<key>`), `resend_spf`, `resend_mx`, as lostapp writes them from Resend's dashboard. The `rsend` CNAME is optional (`resend.return_path`, default false) because it could not be checked against AfroUrban's Resend account. **Changed 2026-12-30:** Resend's page lists CNAMEs for `send.mail` and `rsend.mail` instead of the TXT and MX, so the keys are now `resend_dkim`, `resend_send` and `resend_rsend`, and `region` and `return_path` are gone.
    - [x] 5.7 GitHub environment and generated secrets (owns `github.tf`)
      - **Generated values:** `random_password` for `secret_key` (64 characters; written as `base64encode(...)` to `SECRET_KEY`), `auth_secret` (48 characters) and `valkey_password` (48, alphanumeric).
      - **Environment:** `github_repository_environment` `production`, with `deployment_branch_policy { protected_branches = false, custom_branch_policies = true }` plus a `github_repository_environment_deployment_policy` with `tag_pattern = "v*"`. **No reviewers** (decision 2).
      - **Repository variable:** `PRODUCTION_ENABLED = "true"`.
      - **Secrets and variables:** one `github_actions_environment_secret` or `github_actions_environment_variable` per key in Shared contracts. The values come from resources (databases, Spaces, tunnel token, Access token, deploy key), the generated passwords, `var.app_secrets` and `var.deploy_firewall_token`. Build `REDIS_URL` and `CELERY_*` from the Valkey password and the database numbers in Shared contracts.
      - `SSH_KNOWN_HOSTS` comes from `var.ssh_known_hosts` (empty until the host key is pinned).
      - **Started**: 2026-12-16 12:11:40 UTC+1
      - **Completed**: 2026-12-16 12:12:20 UTC+1
      - **Duration**: 40s
      - **Implementation notes**: Tags only: `github_deployment_tags = ["v*"]`, `github_deployment_branches = []` (maintainer's choice on 2026-12-16, after the question of how Rollback reaches the environment; a run from `main` cannot enter it, so Rollback runs from a `v*` tag, see 7.4). Both lists are variables. Blank Sentry DSNs are not written. `CF_ACCESS_ADMIN_AUD` is a secret (Shared contracts). Added variables `DJANGO_ENV`, `SITE_URL`, `MEDIA_S3_CUSTOM_DOMAIN` (bucket hostname), `SENTRY_ENVIRONMENT`.
  - [x] 5.8 Outputs and examples (after Parallel Group A; owns `outputs.tf`, `variables.tf` additions, `production.tfvars.example`, `secrets.tfvars.example`)
    - **Outputs:** `droplet_ip`, `reserved_ip`, `deploy_firewall_id`, `deploy_ssh_public_key`, `ansible_inventory` (an INI string with `ansible_user=afrourban` and the trusted CIDRs), `database_private_host`, `spaces_bucket`, `spaces_endpoint`, `tunnel_id`. Mark sensitive outputs `sensitive = true`.
    - Add any variables the group noted.
    - **`production.tfvars.example`:** placeholders only.
      - `cloudflare_account_id = "<afrourban cloudflare account id>"`
      - `cloudflare_access_team_domain = "<team>.cloudflareaccess.com"`
      - `admin_access_emails = ["<staff email>"]`, `site_access_emails = ["<tester email>"]`
      - `vpc_ip_range = "10.120.32.0/20"`
      - `resend = { domain = "mail.afrourban.co", dkim_public_key = "<from Resend>", region = "eu-west-1" }`
      - `dns_records = {}`, `email_dns_record_ids = {}`
    - **`secrets.tfvars.example`:** `app_secrets = { RESEND_API_KEY = "<re_...>", SENTRY_DSN = "", SENTRY_FRONTEND_DSN = "" }`, `deploy_firewall_token = "<do firewall-scoped token>"`.
    - **Started**: 2026-12-16 12:12:20 UTC+1
    - **Completed**: 2026-12-16 12:12:50 UTC+1
    - **Duration**: 30s
    - **Implementation notes**: Outputs as listed plus `postgres_*` (used by `init-database.sh`), `media_base_url`, `admin_access_aud`, `site_access_enabled`. Examples hold placeholders only; `git check-ignore` confirms the real tfvars, `backend.hcl`, `tfplan`, `.terraform/` and state are ignored and the examples and lock file are not.
  - [x] 5.9 Validate
    - `terraform -chdir=infra/terraform fmt -check -recursive`, `init -backend=false`, `validate`.
    - `shellcheck infra/terraform/scripts/*.sh`.
    - Run `grep -rniE "veyndra|10\.110\." infra/terraform` and expect no output.
    - **Started**: 2026-12-16 12:12:50 UTC+1
    - **Completed**: 2026-12-16 12:14:20 UTC+1
    - **Duration**: 1m 30s
    - **Implementation notes**: `fmt -check`, `init -backend=false`, `validate` pass; `shellcheck` clean; the grep finds nothing. Added `tests/plan.tftest.hcl`: `terraform test` with mocked DigitalOcean, Cloudflare and GitHub providers, 6 runs pass (names, firewall, tunnel hosts, secret names vs Shared contracts, Valkey db numbers, SECRET_KEY base64, launch switch, Sentry filtering, 3 validation failures). Added `terraform test` to `task infra:validate`.
  - [x] 5.10 Create/update component documentation
    - `infra/docs/digitalocean.md` (part 2): "What gets created", Provision with Terraform, Remote state (`afrourban-terraform-state`), adopting existing DNS records with `list-dns-records.sh`, the site Access switch for launch, and wiring outputs into the app.
    - **Started**: 2026-12-16 12:14:20 UTC+1
    - **Completed**: 2026-12-16 12:15:20 UTC+1
    - **Duration**: 1m 0s
    - **Implementation notes**: `infra/docs/digitalocean.md`: What gets created, credentials and token scopes, remote state, variables, adopting DNS records, plan/apply, after the first apply, launch switch, how outputs reach the app, checks. `infra/docs/AGENTS.MD` updated.
  - [x] 5.11 Create phase completion summary
    - Create `docs/tasks/TASK-5.0-INFRA-TERRAFORM-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 12:15:25 UTC+1
    - **Completed**: 2026-12-16 12:16:30 UTC+1
    - **Duration**: 1m 5s
    - **Implementation notes**: `docs/tasks/TASK-5.0-INFRA-TERRAFORM-COMPLETION-SUMMARY.md`.

### Phase 6: Docker Swarm runtime and deploy script

**Status**: Complete
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-16 12:22:58 UTC+1
**Phase Completed**: 2026-12-16 12:30:50 UTC+1

Can run at the same time as Phases 1–5. It relies only on Shared contracts.

- [x] 6.0 Port the Swarm stacks, gateway, allow-lists, `deploy.sh` and infra tests
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD` - Infra orientation
    - `docs/features/infrastructure/design.md` - FR-16 to FR-22, §7 capacity
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/deployment.md` - Template: how a deploy works, liveness vs readiness, blue/green limits, rollback
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/architecture.md` - Template: admin hostname behind Access
    - `docs/architecture.md` - System-wide architecture (BFF boundary)
    - `AGENTS.md` - Constitution overrides (BFF)
  - **Parallel Group A**:
    - [x] 6.1 App stack (owns `infra/swarm/app.stack.yml`)
      - Copy lostapp's, then make these changes:
        - backend `command` is the image's default gunicorn
        - remove the media and upload volumes
        - `DJANGO_ENV: production`, `SENTRY_RELEASE: ${RELEASE_ID}`
        - healthcheck uses Python `urllib` on `/livez`, `start_period: 60s`
        - memory limits: backend 512M, worker 512M, beat 256M, frontend 512M
      - Celery commands: worker `celery -A config.celery:app worker -l INFO`; beat `celery -A config.celery:app beat -l INFO --schedule /tmp/celerybeat-schedule`.
      - Frontend: `command: ["node","server.js"]`, env `NODE_ENV=production`, `FRONTEND_PORT=3000`, `API_URL=http://backend:8000/api/v1`, `RELEASE_ID`. Healthcheck `/api/live`.
      - Network `afrourban-${COLOR}`; labels `co.afrourban.*`.
      - **Started**: 2026-12-16 12:23:40 UTC+1
      - **Completed**: 2026-12-16 12:25:02 UTC+1
      - **Duration**: 1m 22s (Parallel Group A, written together)
      - **Implementation notes**: Setting `entrypoint` in a stack drops the image's CMD, so the backend `command` repeats the prod image's gunicorn line explicitly (`$${GUNICORN_WORKERS:-3}` leaves the variable to the container shell). Entrypoint chain: `load-env.sh` → the image's `entrypoint` (waits for PostgreSQL) → command. `DJANGO_ENV: production` is pinned under `environment:`; the network name also requires `COLOR`.
    - [x] 6.2 Edge stack and gateway (owns `infra/swarm/edge.stack.yml`, `infra/swarm/nginx/gateway.conf.template`)
      - **Edge stack:** copy lostapp's. Remove the media volume. Networks `afrourban-blue` and `afrourban-green`. `cloudflared` keeps the same image tag as lostapp, or the latest available.
      - **Gateway template** (rewrite; do not copy lostapp's media or chat locations):
        - `map $http_cf_access_jwt_assertion $admin_ok` (empty → 0)
        - `server :80 default_server` returns 444
        - `server_name ${APP_HOSTNAMES}` (the primary host): `location /` proxies to `http://frontend-${ACTIVE_COLOR}:3000` with `Host`, `X-Forwarded-For` and `X-Forwarded-Proto https`
        - `server_name ${REDIRECT_HOSTNAMES}` returns `301 https://${PRIMARY_HOSTNAME}$request_uri`
        - `server_name ${ADMIN_HOSTNAME}`: no assertion header → 403; `location /admin/` and `location /static/` proxy to `http://backend-${ACTIVE_COLOR}:8000`; anything else → 404
        - `server :8080` `location = /healthz` returns 200
        - `add_header X-Afrourban-Color ${ACTIVE_COLOR} always` on every proxied server
        - use `resolver 127.0.0.11 valid=10s` and variables in `proxy_pass` so nginx starts even if one colour does not exist yet
      - **Started**: 2026-12-16 12:23:40 UTC+1
      - **Completed**: 2026-12-16 12:25:02 UTC+1
      - **Duration**: 1m 22s (Parallel Group A, written together)
      - **Implementation notes**: `cloudflared` stays on `2026.12.0` like lostapp. A separate `default_server` returns 444 (lostapp made the app server the default). The admin server sends `/` to `/admin/` with a 302, as in lostapp. No media, chat or webhook locations; the public server has no `$backend` at all.
    - [x] 6.3 Data stack (owns `infra/swarm/data.stack.yml`)
      - Copy lostapp's Valkey service. Networks `afrourban-blue` and `afrourban-green` with alias `valkey`. Volume `afrourban_valkey`. `--maxmemory 256mb --maxmemory-policy noeviction`, memory limit 384M.
      - **Started**: 2026-12-16 12:23:40 UTC+1
      - **Completed**: 2026-12-16 12:25:02 UTC+1
      - **Duration**: 1m 22s (Parallel Group A, written together)
      - **Implementation notes**: Lostapp's Valkey service with `maxmemory 256mb` and a 384M limit; otherwise unchanged.
    - [x] 6.4 Settings allow-lists and loader (owns `infra/swarm/env/backend.keys`, `infra/swarm/env/frontend.keys`, `infra/swarm/load-env.sh`)
      - Write both keys files exactly as in Shared contracts, with comments in lostapp's style.
      - Copy `load-env.sh` unchanged apart from names. It exports `KEY=VALUE` lines from `$APP_ENV_FILE` without `eval`, then `exec "$@"`.
      - **Started**: 2026-12-16 12:23:40 UTC+1
      - **Completed**: 2026-12-16 12:25:02 UTC+1
      - **Duration**: 1m 22s (Parallel Group A, written together)
      - **Implementation notes**: Keys files match Shared contracts exactly, grouped with comments. `load-env.sh` is byte-identical to lostapp's (it names no project).
  - [x] 6.5 Deploy script (after Parallel Group A; owns `infra/swarm/deploy.sh`)
    - Copy lostapp's `deploy.sh` and rename. Keep the subcommands `deploy`, `switch`, `swap`, `status` and `render-env`, and the env inputs (`BACKEND_IMAGE`, `FRONTEND_IMAGE`, `RELEASE_ID`, `STANDBY`, replicas, hostnames, `TUNNEL_TOKEN`, `PUBLIC_URL`, `CF_ACCESS_CLIENT_ID`/`SECRET`).
    - **Changes from lostapp:**
      - **Release job:** `python manage.py migrate --noinput` only (no search indexes).
      - **Smoke test** inside the idle colour's network: backend `/api/v1/health/ready/` must be 200; frontend `/api/health` and `/` must be 200.
      - **Public check:** `curl` `PUBLIC_URL/api/live` with the Access service-token headers (needed while the site Access app is on). `X-Afrourban-Color` must equal the new colour; if not, switch back and exit non-zero.
      - **No media or upload volumes** to create.
      - **Celery hand-over:** after the switch, scale the old colour's worker and beat to 0, then the new colour's to `WORKER_REPLICAS` and 1.
      - **Standby:** `STANDBY=running` keeps the old colour's web services; `stopped` scales them to 0.
    - `shellcheck infra/swarm/deploy.sh infra/swarm/load-env.sh` must be clean.
    - **Started**: 2026-12-16 12:25:02 UTC+1
    - **Completed**: 2026-12-16 12:26:22 UTC+1
    - **Duration**: 1m 20s
    - **Implementation notes**: Removed the volume-ownership job and the media/upload volumes. The release job runs `python manage.py migrate --noinput` through `load-env.sh` and the image's `entrypoint`. The smoke test checks backend readiness, frontend `/api/health`, and `/` below 400 (as in lostapp, so a redirect on `/` does not fail a deploy). Gateway and public checks use `/api/live` and `X-Afrourban-Color`. Added `swap` (= `switch` with no colour) for the Rollback workflow and a `STANDBY` value check. `shellcheck` clean.
  - [x] 6.6 Infra tests (owns `infra/tests/`)
    - Read lostapp's `infra/tests/test_swarm_gateway.py` and port the useful parts.
    - **`test_gateway.py`:** render the template with `envsubst` for `ACTIVE_COLOR=blue` and the hostnames, then run `nginx -t` in `nginx:1.28-alpine` via `docker run` (skip if Docker is missing). Assert:
      - the admin server has no `location /` that proxies to the backend
      - the app server never proxies to the backend
      - `www` returns 301
      - `X-Afrourban-Color` is present
    - **`test_stacks.py`:** `docker stack config -c` for each stack with dummy env (skip without Docker) succeeds. No published `ports:` in any stack.
    - **`test_keys.py`:** both keys files parse. Every frontend key is outside a deny list (`SQL_`, `AWS_`, `RESEND`, `SECRET_KEY`, `VALKEY`). `deploy.sh render-env` fails when a required key is missing.
    - Run `pytest infra/tests`.
    - **Started**: 2026-12-16 12:26:22 UTC+1
    - **Completed**: 2026-12-16 12:28:21 UTC+1
    - **Duration**: 1m 59s
    - **Implementation notes**: `test_gateway.py` (real nginx: `nginx -t`, every routing rule, 444, 301, admin 403/404, colour header; plus a static template check that runs without Docker), `test_stacks.py` (`docker stack config` per stack, missing image refused, no `ports:`, limits, aliases) and `test_keys.py` (contract match, frontend deny list, `render-env`, `load-env.sh` never evaluates values). 40 passed. Fixed `task test:infra`: `poetry -C` changes directory, so it now uses `poetry -P backend`.
  - [x] 6.7 Create/update component documentation
    - Create `infra/docs/deployment.md` (part 1): overview diagram, how a deploy works step by step, liveness vs readiness, what is and isn't blue/green (expand/contract migrations, Celery hand-over), settings and secrets (allow-lists), and rolling back by hand with `deploy.sh`.
    - Create `infra/docs/architecture.md`: why Swarm blue/green, network layout, routing rules, and capacity numbers.
    - **Started**: 2026-12-16 12:28:21 UTC+1
    - **Completed**: 2026-12-16 12:29:42 UTC+1
    - **Duration**: 1m 21s
    - **Implementation notes**: Created `infra/docs/deployment.md` and `infra/docs/architecture.md`; updated `infra/docs/AGENTS.MD` (structure, docs list, key concepts). Rollback is documented as started from a `v*` tag.
  - [x] 6.8 Create phase completion summary
    - Create `docs/tasks/TASK-6.0-INFRA-SWARM-RUNTIME-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 12:29:42 UTC+1
    - **Completed**: 2026-12-16 12:30:50 UTC+1
    - **Duration**: 1m 8s
    - **Implementation notes**: `docs/tasks/TASK-6.0-INFRA-SWARM-RUNTIME-COMPLETION-SUMMARY.md`.

### Phase 7: GitHub Actions

**Status**: Complete
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-16 12:36:14 UTC+1
**Phase Completed**: 2026-12-16 12:41:43 UTC+1

Needs Phases 1–3 and 6.

- [x] 7.0 Add CI, CD, the reusable deploy job and rollback
  - **Relevant Documentation:**
    - `infra/docs/deployment.md` - Deploy flow written in Phase 6
    - `backend/docs/testing.md` - Backend test runner and settings
    - `frontend/docs/testing.md` - Vitest and Playwright
    - `docs/features/infrastructure/design.md` - FR-23 to FR-26, decision 2
    - `/Users/ernestjumbe/Documents/Projects/lostapp/infra/docs/deployment.md` - Template: CI/CD/rollback behaviour
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Quality gates (Ruff, mypy, pytest, ESLint, Vitest, Playwright, `next build`)
  - **Parallel Group A**:
    - [x] 7.1 CI (owns `.github/workflows/ci.yml`)
      - **Triggers:** `pull_request` to `main`, `workflow_call`. `permissions: contents: read`. A concurrency group per ref.
      - **Job `backend`:** Python 3.13, `pip install poetry==2.2.1`, `poetry install --with=main,dev,prd`, then `ruff check .`, `mypy .` and `pytest`.
      - **Job `frontend`:** Node 24 (`actions/setup-node` with npm cache), then `npm ci`, `npm run lint`, `npm run typecheck`, `npm run test` and `npx next build`. Run Playwright in a separate job only if it finishes in under 10 minutes; otherwise note it.
      - **Job `infra`:** `hashicorp/setup-terraform` with `terraform_version: 1.17.x`, then `fmt -check`, `init -backend=false` and `validate`; `shellcheck`; `pytest infra/tests` (Docker is available on `ubuntu-latest`).
      - **Job `images`:** `docker build --target prod` for both apps (no push) to catch Dockerfile breakage.
      - **Started**: 2026-12-16 12:36:14 UTC+1
      - **Completed**: 2026-12-16 12:37:40 UTC+1
      - **Duration**: 1m 26s
      - **Implementation notes**: Five jobs: backend, frontend, e2e (Playwright: 20 tests, 33 s locally, so it stays in CI), infra, images (matrix, `docker build --target prod`, not pushed; shares the GHA cache scope with CD). `ruff format --check` is not included: ~50 existing files are unformatted. The infra job installs only pytest 9.0.2 and PyYAML 6.0.3 (from `backend/poetry.lock`); Terraform providers come from a cached local mirror (lostapp's approach). Actions pinned to commit SHAs.
    - [x] 7.2 CD (owns `.github/workflows/cd.yml`)
      - **Triggers:** `push: tags: ['v*']` and `workflow_dispatch` (input `ref`). `permissions: contents: read, packages: write`. Concurrency `deploy-production`, not cancelled.
      - If the commit is not on `main`, call `ci.yml` first.
      - **Build job:** `docker/login-action` to GHCR with `GITHUB_TOKEN`. For each image, skip if `docker manifest inspect ghcr.io/...:sha-<sha>` succeeds; otherwise use `docker/build-push-action` with `target: prod` and tag `sha-<sha>`.
      - **Deploy job:** calls `deploy.yml` with the images and `release_id = github.ref_name`.
      - **Started**: 2026-12-16 12:37:40 UTC+1
      - **Completed**: 2026-12-16 12:38:10 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: No `ref` input on `workflow_dispatch`: the run's own ref must be a `v*` tag, and Plan rejects anything else. Plan also checks `vars.PRODUCTION_ENABLED` and whether the commit is on `main` (via the compare API). Build waits for CI (no candidate/promote step and no image scan, unlike lostapp), so a `sha-` image always means CI passed. Image names: `ghcr.io/<owner>/afrourban-{backend,frontend}:sha-<full commit>`. The frontend is built with `RELEASE_ID=<tag>`.
    - [x] 7.3 Reusable deploy (owns `.github/workflows/deploy.yml`)
      - **Inputs:** `backend_image`, `frontend_image`, `release_id`, `mode` (`deploy`/`swap`). `environment: production`.
      - **Steps:**
        1. Get the runner's public IP.
        2. Add an inbound rule for TCP 22 from that IP to the deploy firewall (`DEPLOY_FIREWALL_ID`) with `DEPLOY_FIREWALL_TOKEN` (DigitalOcean API with curl, or `doctl`).
        3. Poll until SSH answers.
        4. Write `DEPLOY_SSH_KEY` and `SSH_KNOWN_HOSTS` (fail if empty).
        5. Set `DOCKER_HOST=ssh://deploy@${DROPLET_IP}`.
        6. Run `infra/swarm/deploy.sh "$MODE"`, with every secret and variable exported as env.
        7. **Always** remove the firewall rule (`if: always()`), and clean up any stale rule.
      - Write a run summary: live colour, release, images.
      - **Started**: 2026-12-16 12:38:10 UTC+1
      - **Completed**: 2026-12-16 12:38:40 UTC+1
      - **Duration**: 30s
      - **Implementation notes**: Inputs `mode` (`deploy`/`swap`), `backend_image`, `frontend_image`, `release_id`; output `color`. Fails fast if `DROPLET_IP`, `DEPLOY_FIREWALL_ID`, `DEPLOY_SSH_KEY`, `DEPLOY_FIREWALL_TOKEN` or a real `SSH_KNOWN_HOSTS` line is missing. Removes stale port-22 rules before adding the runner's /32. `deploy.sh` writes the run summary (release, images, previous colour).
    - [x] 7.4 Rollback (owns `.github/workflows/rollback.yml`)
      - **Trigger:** `workflow_dispatch` with inputs `mode` (`swap`/`version`) and `version`. Production admits only `v*` tags, so the run must start from a `v*` tag ("Use workflow from" → a tag that contains `rollback.yml`, e.g. the current release). A job condition refuses anything else: `github.ref_type == 'tag' && startsWith(github.ref_name, 'v')`.
      - **`swap`:** call `deploy.yml` with `mode: swap`.
      - **`version`:** resolve the tag to its commit, require that it is a `v*` tag, check both images exist in GHCR (never rebuild), then call `deploy.yml` with `mode: deploy`.
      - **Started**: 2026-12-16 12:38:40 UTC+1
      - **Completed**: 2026-12-16 12:39:05 UTC+1
      - **Duration**: 25s
      - **Implementation notes**: The first step refuses a ref that is not a `v*` tag. `version` accepts only a `v*` tag, which keeps production released-code-only, and checks both images exist with `docker buildx imagetools inspect`.
  - [x] 7.5 Validate (after Parallel Group A)
    - Run `actionlint` on `.github/workflows/*.yml`.
    - Open a pull request with Phases 1–7 and confirm every CI job passes. **(user)** Make CI a required check on `main` with a branch ruleset in GitHub (or add one to Terraform later).
    - **Started**: 2026-12-16 12:39:05 UTC+1
    - **Completed**: 2026-12-16 12:40:10 UTC+1
    - **Duration**: 1m 5s
    - **Implementation notes**: `actionlint` 1.7.12 is clean after fixing one SC2337 (`docker info | grep -q` under pipefail). The CI infra commands were run locally in a fresh venv: 40 passed, ShellCheck clean. **Not done:** the pull request and a real CI run, because nothing is committed or pushed yet, and the `main` ruleset **(user)**.
  - [x] 7.6 Create/update component documentation
    - `infra/docs/deployment.md` (part 2): a pieces table (workflows and files), the CI → CD → deploy flow, the Rollback workflow, "production deploys only from `v*` tags", and that there are no reviewers.
    - **Started**: 2026-12-16 12:40:10 UTC+1
    - **Completed**: 2026-12-16 12:41:30 UTC+1
    - **Duration**: 1m 20s
    - **Implementation notes**: `infra/docs/deployment.md`: status note, workflow rows in the files table, a new section "The pipeline: CI → CD → deploy" (diagram, workflow table, releasing commands, images, required-check ruleset), and rollback run instructions. Also `infra/docs/AGENTS.MD` (structure and two key concepts), plus CI sections in `backend/docs/testing.md` and `frontend/docs/testing.md`.
  - [x] 7.7 Create phase completion summary
    - Create `docs/tasks/TASK-7.0-INFRA-GITHUB-ACTIONS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-16 12:41:30 UTC+1
    - **Completed**: 2026-12-16 12:41:43 UTC+1
    - **Duration**: 13s
    - **Implementation notes**: `docs/tasks/TASK-7.0-INFRA-GITHUB-ACTIONS-COMPLETION-SUMMARY.md`.

### Phase 8: Provisioning, first deploy and closeout

**Status**: In Progress (waiting on maintainer steps 8.2–8.6)
**Progress**: 3/9 tasks complete (33%)
**Phase Started**: 2026-12-16 23:40:15 UTC+1
**Phase Completed**: TBD

Needs Phases 1–7. This phase is sequential with no parallel groups: each step needs the one before. Steps marked **(user)** use the maintainer's accounts and tokens. An agent writes the exact commands into `infra/docs/deployment.md` and waits.

- [>] 8.0 Provision production, deploy `v0.1.0`, and close out the documentation
  - **Relevant Documentation:**
    - `infra/docs/deployment.md` - One-time setup and first deploy
    - `infra/docs/digitalocean.md` - Packer, Terraform and Ansible steps
    - `infra/docs/setup.md` - Local stack
    - `docs/features/infrastructure/design.md` - "Account boundaries", Verification
    - `docs/AGENTS.MD` - Project orientation
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Recent Changes and Documentation sections to update
  - [x] 8.1 Write the one-time setup checklist (owns `infra/docs/deployment.md` "One-time manual set-up")
    - Write one numbered list in this order: accounts and tokens (8.2), state bucket, Packer, Terraform, host key pin, Ansible, database init, first deploy, admin user, launch.
    - Every command must be copy-pasteable, and every token scope written out (see 8.2).
    - **Started**: 2026-12-16 23:40:15 UTC+1
    - **Completed**: 2026-12-16 23:43:10 UTC+1
    - **Duration**: 2m 55s
    - **Implementation notes**: Added "One-time manual set-up (first deploy)" to `infra/docs/deployment.md`: 11 numbered steps (accounts and scopes, keychain storage with prompting `-w`, loading credentials, state bucket with the `aws` CLI against Spaces, Packer, Terraform, host key pin, Ansible, database init, first deploy, admin user) and a checklist for 8.6. Fixes found while checking each command: `backend "s3" {}` is now enabled in `versions.tf` (no hand edit; checks use `init -backend=false`); `ansible.cfg` loads only `inventory/production.ini` (loading the folder let `production.ini.example`'s `<droplet_ip>` override the real host, verified with `ansible-inventory`); new outputs `deploy_access_client_id` and `deploy_access_client_secret` (sensitive) for the curl check. Local preflight: Packer 1.16.3, Terraform 1.17.3, Ansible core 2.22.1, the collections and `~/.ssh/afrourban_admin` exist; of the keychain entries, only the Cloudflare token is stored.
  - [ ] 8.2 **(user)** Create AfroUrban's own accounts, tokens and keys
    - **Cloudflare (AfroUrban account):**
      - Turn on Zero Trust, pick the team domain, and enable the One-time PIN login method (note its ID).
      - Create a custom API token. Account permissions: Cloudflare Tunnel Edit, Access: Apps and Policies Edit, Access: Service Tokens Edit, Access: Organizations, Identity Providers, and Groups Read. Zone permissions, for `afrourban.co` only: DNS Edit and Zone Settings Edit.
      - Note the account ID.
    - **Resend (AfroUrban account):** add the domain `mail.afrourban.co` (region `eu-west-1`), copy the DKIM value and any record names it shows, and create a **sending-only** API key restricted to that domain.
    - **Sentry (optional, AfroUrban org):** create projects `afrourban-backend` and `afrourban-frontend` and copy the DSNs.
    - **DigitalOcean (shared team, new AfroUrban credentials):**
      - a full-access API token for Terraform
      - a Spaces admin key
      - a custom-scope token with `firewall` read and update (`deploy_firewall_token`)
      - create the bucket `afrourban-terraform-state` by hand (private, versioning on)
    - **GitHub:** a fine-grained PAT for `ernestjumbe/afrourban` only, with Administration, Environments, Secrets and Variables set to read and write.
    - **SSH:** run `ssh-keygen -t ed25519 -f ~/.ssh/afrourban_admin`.
    - **Shell:** keep the tokens in your shell or a password manager: `AFROURBAN_DIGITALOCEAN_TOKEN`, `AFROURBAN_CLOUDFLARE_API_TOKEN`, the Spaces keys and `GITHUB_TOKEN`. **Never commit them.**
    - **Waiting on**: the maintainer (follow `infra/docs/deployment.md`, One-time manual set-up).
    - **Started**: TBD
    - **Completed**: TBD
    - **Duration**: TBD
  - [ ] 8.3 **(user)** Build the image and apply Terraform
    - `cd infra/packer && packer init droplet.pkr.hcl && packer build droplet.pkr.hcl`.
    - In `infra/terraform`: copy `backend.hcl.example` to `backend.hcl`, `production.tfvars.example` to `production.tfvars`, and `secrets.tfvars.example` to `production.secrets.tfvars`, then fill them in. Set `admin_access_emails` and `site_access_emails` to the maintainer's own email (decision 6). These files are git-ignored.
    - Run `scripts/list-dns-records.sh afrourban.co`. Copy the existing records (verification TXT, DMARC, and MX and SPF if added since) into `dns_records` with their `id` (decision 5). Leave `email_dns_record_ids` empty unless the script lists Resend records.
    - `export DIGITALOCEAN_TOKEN="$AFROURBAN_DIGITALOCEAN_TOKEN" TF_VAR_cloudflare_api_token="$AFROURBAN_CLOUDFLARE_API_TOKEN"` (plus the Spaces keys and `GITHUB_TOKEN`).
    - `terraform init -backend-config=backend.hcl`, then `terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan`. **Review it:** the existing records must show only `will be imported` plus comment or TTL changes. Then `terraform apply tfplan`.
    - Pin the host key: put the output of `ssh-keyscan -t ed25519 "$(terraform output -raw droplet_ip)"` into `ssh_known_hosts` and apply again.
    - **Waiting on**: the maintainer (follow `infra/docs/deployment.md`, One-time manual set-up).
    - **Started**: TBD
    - **Completed**: TBD
    - **Duration**: TBD
  - [ ] 8.4 **(user)** Prepare the droplet and the database
    - `cd infra/ansible && terraform -chdir=../terraform output -raw ansible_inventory > inventory/production.ini`.
    - `ansible-playbook hardening.yml -i inventory/production.ini --tags hardening_fail2ban`.
    - `export AFROURBAN_DEPLOY_SSH_PUBLIC_KEY="$(terraform -chdir=../terraform output -raw deploy_ssh_public_key)"`, then `ansible-playbook swarm.yml -i inventory/production.ini`.
    - `cd ../terraform && scripts/init-database.sh`.
    - **Waiting on**: the maintainer (follow `infra/docs/deployment.md`, One-time manual set-up).
    - **Started**: TBD
    - **Completed**: TBD
    - **Duration**: TBD
  - [ ] 8.5 **(user)** First deploy and admin account
    - Merge Phases 1–7 to `main`, then `git tag v0.1.0 && git push origin v0.1.0`. Watch the CD run.
    - Create the Django superuser on the droplet as `afrourban`:

      ```bash
      docker exec -it $(docker ps -qf name=afrourban-blue_backend | head -1) /bin/sh /etc/afrourban/load-env.sh python manage.py createsuperuser
      ```

      Use the live colour shown by `deploy.sh status`.
    - Run `python manage.py legal_bootstrap` the same way. It creates the draft legal pages; releases do not run it.
    - **Waiting on**: the maintainer (follow `infra/docs/deployment.md`, One-time manual set-up).
    - **Started**: TBD
    - **Completed**: TBD
    - **Duration**: TBD
  - [ ] 8.6 Verify production (design "Verification" steps 5–6)
    - `deploy.sh status` shows blue live.
    - `https://afrourban.co` shows the Cloudflare Access login, and after the one-time PIN the site loads.
    - `curl -sI -H "CF-Access-Client-Id: …" -H "CF-Access-Client-Secret: …" https://afrourban.co/api/live` shows `X-Afrourban-Color: blue`.
    - `https://afrourban.co/admin/` returns 404 behind Access. `https://admin.afrourban.co/admin/` reaches the Django login after the PIN.
    - A registration sends a verification email from `noreply@mail.afrourban.co`. An uploaded organization logo loads from the Spaces URL.
    - Push `v0.1.1` (an empty change): the deploy switches to green with no failed requests (run a `curl` loop during it). Then Rollback `swap` returns to blue.
    - **Waiting on**: the maintainer (follow `infra/docs/deployment.md`, One-time manual set-up).
    - **Started**: TBD
    - **Completed**: TBD
    - **Duration**: TBD
  - [x] 8.7 Create/update component and project documentation
    - Create `infra/docs/rebuild-production.md`: teardown and rebuild, step by step (droplet replacement versus full rebuild; data lives in managed PostgreSQL and Spaces).
    - `infra/docs/AGENTS.MD`: final structure and links to every infra doc.
    - Root `AGENTS.md`:
      - Recent Changes entry for `infrastructure`
      - Active Technologies: Python 3.13, Node 24, Terraform, Packer, Ansible, Docker Swarm
      - Documentation links
      - fix "Python 3.11+" in the Quick reference
    - `docs/architecture.md`: production topology (Cloudflare → tunnel → gateway → colours) and the BFF boundary at the edge.
    - Add a "Launch" section to `infra/docs/deployment.md`: set `site_access_enabled = false`, `terraform apply`, check the site is public, and check that `/admin/` is still only on the admin host.
    - **Started**: 2026-12-16 23:43:10 UTC+1
    - **Completed**: 2026-12-16 23:45:00 UTC+1
    - **Duration**: 1m 50s
    - **Implementation notes**: New `infra/docs/rebuild-production.md` (where the data lives, replace the droplet, restore the database, tear down). Added `prevent_destroy` to the PostgreSQL cluster (it had none, unlike the media bucket) and fixed the reserved-IP comment (the host key does not survive a rebuild). Added the "Launch" section to `deployment.md`. Updated `infra/docs/AGENTS.MD`, `infra/docs/digitalocean.md`, root `AGENTS.md` (Recent Changes, Active Technologies, structure, commands, docs, key concept), `docs/architecture.md` (Production section: Cloudflare → tunnel → gateway → colours, BFF boundary) and `docs/AGENTS.MD`. Root Quick reference already said Python 3.13 (Phase 1). `task infra:validate`: Terraform 6 passed, infra tests 40 passed.
  - [x] 8.8 Update the design document
    - Add "Last Updated" notes to `docs/features/infrastructure/design.md` for every decision changed during implementation.
    - **Started**: 2026-12-16 23:45:00 UTC+1
    - **Completed**: 2026-12-16 23:45:30 UTC+1
    - **Duration**: 30s
    - **Implementation notes**: `design.md`: status and Last Updated bumped; new §10 "Decisions changed during implementation" (18 rows across phases 1–8, each with the reason and phase).
  - [>] 8.9 Create phase completion summary
    - Create `docs/tasks/TASK-8.0-INFRA-PROVISION-AND-CLOSEOUT-COMPLETION-SUMMARY.md`: what was provisioned (names, not secrets), verification results, and follow-ups such as staging or launch.
    - **Started**: 2026-12-16 23:45:30 UTC+1
    - **Completed**: TBD
    - **Duration**: TBD
    - **Implementation notes**: Summary written with the agent work and an empty "Provisioned" section; finish it with names and verification results after 8.6.
