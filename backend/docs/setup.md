# Backend setup

## Prerequisites

- Python 3.13 (`^3.13` in [pyproject.toml](../pyproject.toml)) and Poetry. With
  pyenv: `poetry env use $(pyenv prefix 3.13)/bin/python`, then `poetry install`.
  The local container image moves to 3.13 in the infrastructure Phase 3.
- Run native commands from `backend/`, where [manage.py](../manage.py),
  `config/`, and `apps/` live. The root [Taskfile.yml](../../Taskfile.yml) wraps the common ones.
- A configured database, Redis-compatible cache/broker when used, and SMTP service
  for registration emails. Use [test settings](../config/settings/test.py) for isolated tests.

## Getting started

Install dependencies without trying to package the application:

```bash
cd backend
poetry install --no-root --with=main,dev   # or: task install:backend
poetry run pre-commit install             # or: task install:hooks
```

Supply local configuration before starting Django. Then:

```bash
poetry run python manage.py migrate --settings=config.settings.local
poetry run python manage.py runserver 127.0.0.1:8000 --settings=config.settings.local
```

`manage.py` already defaults to local settings; the explicit flag makes selection
visible. Use `/api/v1/health/` for process status and `/api/v1/docs/public/` for
public API documentation. Internal docs require a logged-in Django session.

## Legal pages CMS (Wagtail)

Legal pages are edited in the Wagtail admin at `/cms/`. Log in with a staff account
that is a superuser or a member of the "Legal editors" group. Create the page tree
once:

```bash
poetry run python manage.py legal_bootstrap   # idempotent; creates three draft pages
```

Pages stay drafts until an editor publishes them. Publishing the Terms of Service
with a new version label asks every user to accept it again. Settings:
`WAGTAILADMIN_BASE_URL` (admin links in Wagtail emails, default
`http://localhost:8000`), `LEGAL_REQUIRE_TERMS_ON_REGISTRATION` (default `True`),
`LEGAL_TRUST_X_FORWARDED_FOR` (default `False`). See the
[legal app](../apps/legal/docs/AGENTS.MD).

## Development seed data

`seed_dev` fills a local database with sample content so every screen has something
to show. It only runs with `DEBUG` on, and it is idempotent: anything that already
exists (matched by email, name or title) is left alone.

- **Legal pages:** Privacy and Cookie pages published as `1.2`; Terms published as
  `0.9`, then `1.1`. Older sample pages are brought up to date. A live page that already
  has real content is never overwritten.
- **Accounts** (all email-verified, `@afrourban.test`): `admin` (superuser, for
  `/admin/` and `/cms/`), `editor` ("Legal editors" group), `amara` and `kwame`
  (Brand Space and event owners), and `zainab`, who accepted only Terms `0.9` and is
  sent to `/legal/accept` after signing in. `thabo` is one more adult and `nia` is 16,
  so her profile is always private.
- **Brand Spaces:** twelve fictional businesses owned by Amara and Kwame, covering
  every type, three of them online-only.
- **Events:** 21 Brand Space and personal events in every category, upcoming and
  past, in-person and online. Dates are relative to when the seed runs.
- **Quizzes:** seven published quizzes with tags, across all three difficulties, each
  with more questions than it serves per attempt. Amara has bookmarked two of them.

Every account uses one password: `DEV_SEED_PASSWORD` from the environment, or
`DEFAULT_DEV_PASSWORD` in [apps/users/seeds.py](../apps/users/seeds.py).
Verification emails are captured in memory and never sent. Each app's sample data
lives in its own `seeds.py` and is created through that app's services.

```bash
poetry run python manage.py seed_dev   # or `task seed` in the local containers
```

## Configuration

[The configuration loader](../config/settings/secrets.py) loads `backend/.env` if present.
Its `get_secret` helper checks the process environment, then `/run/secrets/<name>`,
then its caller's default. Do not copy secret values from any of these locations.

| Module | Behavior |
| --- | --- |
| [base](../config/settings/base.py) | Common apps, JWT/DRF/schema/logging, SQLite baseline, Redis-compatible cache and Celery configuration. |
| [local](../config/settings/local.py) | Debug toolbar/extensions, SQLite or PostgreSQL branch, development media, SMTP defaults. |
| [development](../config/settings/development.py) | Debug tooling and SQL connection fields; not the SQLite branch used by local settings. |
| [test](../config/settings/test.py) | In-memory SQLite, local-memory cache and email, fast password hasher. |
| [production](../config/settings/production.py) | Behind Cloudflare: PostgreSQL over TLS, Valkey, WhiteNoise, Spaces media, Resend SMTP, admin access check, optional Sentry. See [config docs](../config/docs/AGENTS.MD#production-settings-settingsproductionpy). |

Important inputs and local behavior:

- The loader exports `SECRET_KEY`, `SQL_ENGINE`, `SQL_DATABASE`, `SQL_USER`,
  `SQL_PASSWORD`, `SQL_HOST`, and `SQL_PORT`; configure appropriate values privately.
- For native local development, set `DJANGO_ENV=local`: the loader keeps the
  configured secret key unchanged for `local`/`dev`/`development`, but otherwise base64-decodes
  it. This switch is separate from selecting `DJANGO_SETTINGS_MODULE`.
- Local SQLite uses `SQL_ENGINE=django.db.backends.sqlite3` and resolves a relative
  `SQL_DATABASE` below the configuration package. `base.BASE_DIR` is `config/`,
  not the repository root. Local static/media roots are also below that directory.
- `REDIS_URL` configures cache and Celery. Native processes need a host-reachable
  address rather than assuming container DNS works on the host.
- Local SMTP targets `EMAIL_HOST` (default `mailpit`) on `EMAIL_PORT` (default 1025)
  without TLS. The Compose stack provides Mailpit; natively, run one or override.
- Local WebAuthn configuration uses `localhost` and origin `http://localhost:8000`.
  A browser ceremony on another origin requires deliberate matching configuration.
- `USERS_EMAIL_VERIFICATION_BASE_URL` sets the frontend origin in emailed links
  (local default `http://localhost:3030`; development settings still hard-code it).
  Account deletion cancel links use the same base URL.
- `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30) sets how long a scheduled
  account deletion waits. Celery beat purges due accounts daily; without beat,
  run the purge by hand:

  ```bash
  poetry run python manage.py purge_account_deletions --dry-run
  poetry run python manage.py purge_account_deletions
  ```

Production dependencies (main group): `whitenoise`, `django-storages[s3]`,
`boto3`, `sentry-sdk[django,celery]`, `cryptography` and `pyjwt[crypto]`.
`gunicorn` is in the `prd` group.

Production reads every value with `get_secret`. The full list of keys, with the
required ones marked, is `infra/swarm/env/backend.keys` (added in the
infrastructure Phase 6); the settings groups are described in the
[config docs](../config/docs/AGENTS.MD). Never put real values in the repository.

Settings selection is entrypoint-specific:

- [manage.py](../manage.py) and [Celery](../config/celery.py) default to
  `config.settings.local`.
- [WSGI](../config/wsgi.py) defaults to `config.settings.<DJANGO_ENV>`, or `base` if
  `DJANGO_ENV` is absent.
- An existing `DJANGO_SETTINGS_MODULE` takes precedence over these defaults.

## Development workflow

- Keep model changes in the owning app and generate/review migrations there.
- **Expand/contract migrations.** Production deploys blue/green: the old and new
  releases run at the same time against one database, and migrations run before
  traffic moves. Every migration must therefore work with the release before it:
  - add columns nullable or with a database default;
  - rename in two releases (add the new column and write both; then switch reads
    and stop writing the old one);
  - drop a column or table only after no running release reads it;
  - backfill large tables in a task, not inside the migration.
- Run focused tests and quality gates from [testing](testing.md).
- Consult [API docs](api/README.md) when changing versioned contracts.
- Use [Compose instructions](../../infra/docs/setup.md) for container networking,
  automatic migrations, and startup limitations rather than reusing native assumptions.

## Container image

[backend/Dockerfile](../Dockerfile) (build context `backend/`) has two targets:

- `dev`: dependencies including the dev group, `runserver_plus`, bind-mounted by
  the local Compose stack.
- `prod`: main + `prd` dependencies only, no compilers, curl or Poetry, static files
  collected at build time into `/app/staticfiles`, runs gunicorn as user
  `afrourban` (uid 1000). `RELEASE_ID` is a build argument (also used as
  `SENTRY_RELEASE`).

Start scripts are in [backend/docker/](../docker/): `entrypoint` (waits for
PostgreSQL when `SQL_HOST` is set), `start` (local server), `start-celerybeat`,
`start-flower`.

```bash
docker build --target prod --build-arg RELEASE_ID=sha-local -t afrourban-backend:local backend
```
