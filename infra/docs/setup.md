# Container setup

## Prerequisites

- Docker Desktop (or Docker Engine) with Compose v2, and [Task](https://taskfile.dev).
- Free host ports, by default: 3030 (frontend; 3443 and 8443 with `task up:https`), 8000 (backend), 5432 (Postgres),
  6379 (Valkey), 8025 and 1025 (Mailpit), 5557 (Flower). Every one can be moved; see
  [Ports](#ports).

## Getting started

From the repository root:

```bash
cp infra/env/.env.local.example infra/env/.env.local   # once; the values work as-is
task up                                                 # build and start everything
task logs                                               # follow the logs
```

`task up` runs:

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.local.yml \
  --env-file infra/env/.env.local up --build -d --renew-anon-volumes
```

Then open:

| What | URL |
| --- | --- |
| Site | http://localhost:3030 |
| Backend API docs | http://localhost:8000/api/v1/docs/public/ |
| Django admin | http://localhost:8000/admin/ |
| Mailpit (all outgoing email) | http://localhost:8025 |
| Flower (Celery) | http://localhost:5557 |

Set `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` and `DJANGO_SUPERUSER_USERNAME`
in `.env.local` to have a superuser created on start. The username is 3-30 letters,
numbers, `_` or `.`, never an email address. Without it the stack starts, but only prints
what to add.

Check the stack:

```bash
docker compose -p afrourban ps                       # all healthy or running
curl -s localhost:8000/api/v1/health/ready/          # {"status":"ok",...}
curl -s localhost:3030/api/health                    # {"status":"ok"}
```

Stop it (data volumes are kept): `task down`. Delete the local database too:
`docker compose -p afrourban down -v`.

## Services

| Service | Image / target | Notes |
| --- | --- | --- |
| `db` | `postgres:17-alpine` | named volume `postgres_data` |
| `valkey` | `valkey/valkey:8.1-alpine` | append-only, `noeviction`; cache db 0, Celery db 5 |
| `mailpit` | `axllent/mailpit` | catches every email the backend sends |
| `backend` | `backend/Dockerfile` `dev` | `start`: migrate, `places_load`, `events_set_local_days`, `legal_bootstrap`, optional superuser, `runserver_plus` |
| `celery-worker` | same image | `celery worker` |
| `celery-beat` | same image | `start-celerybeat`; runs `CELERY_BEAT_SCHEDULE` |
| `flower` | same image | local only |
| `frontend` | `frontend/Dockerfile` `dev` | `next dev` on `FRONTEND_PORT` |

Start order: `backend`, `celery-worker` and `celery-beat` wait for healthy `db` and
`valkey`; `frontend` waits for a healthy `backend`. Healthchecks: `db` `pg_isready`,
`valkey` `PING`, `backend` `GET /livez`, `frontend` `GET /api/live`.

The source folders are bind-mounted (`backend/` and `frontend/` at `/app`), so code
changes reload without a rebuild. The frontend's `node_modules` and `.next` are
anonymous volumes refreshed on every `task up`; after changing dependencies,
`task up` is enough.

## Configuration

- Containers read `infra/env/.env.local` (`env_file`). The same file is passed with
  `--env-file`, so it also feeds `${...}` interpolation in the Compose files (ports,
  `POSTGRES_*`). Keys and their meanings: [infra/env/.env.example](../env/.env.example).
- The backend runs `config.settings.local` with `DJANGO_ENV=local` (the secret key
  is used as-is). Mail goes to `mailpit:1025` (`EMAIL_HOST`, `EMAIL_PORT`).
- The frontend calls the backend server-side at `http://backend:8000/api/v1`
  (Compose DNS; never a browser URL).
- Never put real secrets in `infra/env/`. Production values live only in the
  GitHub `production` environment (see `docs/deployment.md`, added in Phase 6).

### Ports

Override any host port in `.env.local` or the shell (the shell wins), for example
when another project already uses 8000 and 6379:

```bash
BACKEND_HOST_PORT=8010 VALKEY_HOST_PORT=6380 MAILPIT_SMTP_PORT=1026 task up
```

Variables: `FRONTEND_HOST_PORT`, `BACKEND_HOST_PORT`, `DB_HOST_PORT`,
`VALKEY_HOST_PORT`, `MAILPIT_UI_PORT`, `MAILPIT_SMTP_PORT`, `FLOWER_HOST_PORT`.
To change the frontend's own port, set `FRONTEND_PORT` (3030–4000) and update
`SITE_URL` and `USERS_EMAIL_VERIFICATION_BASE_URL` to match.

## Development workflow

```bash
task migrate          # python manage.py migrate in the backend container
task makemigrations   # generate migrations (commit them; containers never do this)
task shell:backend    # Django shell
task seed             # sample legal pages, accounts, organizations, events, quizzes
```

`task seed` is idempotent; what it creates and the shared account password are
described in [backend setup](../../backend/docs/setup.md#development-seed-data).

Native (non-container) workflows are in [backend setup](../../backend/docs/setup.md)
and [frontend setup](../../frontend/docs/setup.md).

## Legal pages CMS

The Wagtail admin is served by Django at `http://localhost:8000/cms/`. The local
`start` script runs `legal_bootstrap`, which creates draft Terms, Privacy and Cookie
pages (idempotent; nothing is published). Optional backend variables:

- `WAGTAILADMIN_BASE_URL` (default `http://localhost:8000`)
- `LEGAL_REQUIRE_TERMS_ON_REGISTRATION` (default `True`)
- `LEGAL_TRUST_X_FORWARDED_FOR` (default `False`; enable only behind a proxy that
  overwrites `X-Forwarded-For`)

In production editors open `https://<ADMIN_HOSTNAME>/cms/`, behind the same Cloudflare
Access application as `/admin/`. The gateway routes `/cms/` and `/documents/` there, and
`config/admin_access.py` verifies the Access token for them. Production derives
`WAGTAILADMIN_BASE_URL` from `ADMIN_HOSTNAME`, so no extra variable is needed.

## Local HTTPS

`task up:https` starts the same local stack behind an nginx gateway that terminates
TLS, for work that needs a secure origin (secure cookies, passkeys, service workers):

```bash
task up:https     # creates the certificate on first run, then starts everything
task logs:https
task down:https
```

| What | URL |
| --- | --- |
| Site | https://localhost:3443 |
| Django admin / API docs | https://localhost:8443/admin/, https://localhost:8443/api/v1/docs/public/ |

- Files: [docker-compose.https.yml](../docker-compose.https.yml) (layered on the local
  override) and [nginx/local/gateway.conf](../nginx/local/gateway.conf).
- Certificate: `task certs:local` runs `infra/nginx/local/make-certs.sh`, which uses
  [mkcert](https://github.com/FiloSottile/mkcert) when installed (trusted after
  `mkcert -install`, which it runs) and otherwise a self-signed certificate your
  browser warns about. Files go to `infra/nginx/local/certs/` (git-ignored); renew
  with `task certs:local -- --force`.
- In this mode `next dev` listens on 3443 inside its container so `SITE_URL` keeps
  matching `FRONTEND_PORT`; the plain-HTTP site port (3030) is not published. The
  backend stays on http://localhost:8000 too, and emailed links point at
  https://localhost:3443. Passkeys work on the HTTPS site: the backend expects
  origin https://localhost:3443 (`USERS_WEBAUTHN_ORIGIN`) with relying party ID
  `localhost`.
- Host ports: `HTTPS_FRONTEND_HOST_PORT` and `HTTPS_BACKEND_HOST_PORT`. Changing the
  site port also means changing the 3443 values in the override.
- Run `task down` or `task down:https` before switching between modes.

## Production-image smoke test

Runs the `prod` images (gunicorn, the Next.js standalone server) against the local
db, Valkey and Mailpit. It is not how production runs (that is Docker Swarm) and
it does not exercise Spaces uploads, Resend, Cloudflare or the admin Access check.

```bash
cp infra/env/.env.production.example infra/env/.env.production
task down
docker compose -f infra/docker-compose.yml -f infra/docker-compose.production.yml \
  --env-file infra/env/.env.production up -d db valkey mailpit
docker compose -f infra/docker-compose.yml -f infra/docker-compose.production.yml \
  --env-file infra/env/.env.production run --rm backend python manage.py migrate --noinput
RELEASE_ID=sha-local task up ENV=production
curl -s localhost:8000/livez                  # ok
curl -s localhost:8000/api/v1/health/ready/   # {"status":"ok",...}
curl -s localhost:3030/api/live               # {"status":"ok"}
curl -s localhost:3030/api/health             # {"status":"ok"}
task down ENV=production
```

The footer shows `Release <RELEASE_ID>`. `SQL_SSLMODE=disable` in the template exists
only because the local Postgres has no TLS; production always uses `require`.

## Troubleshooting

- **Port already allocated**: another stack holds the port; see [Ports](#ports).
- **Frontend `Module not found` after a dependency change**: run `task up` (it
  rebuilds and refreshes the `node_modules` volume). A plain `docker compose up`
  without `--renew-anon-volumes` keeps the old volume.
- **Backend keeps waiting for PostgreSQL**: check `SQL_HOST=db` and that `SQL_*`
  match `POSTGRES_*` in the env file. The entrypoint gives up after 60 tries
  (`DB_WAIT_SECONDS`).
- **No email in Mailpit**: check `EMAIL_HOST=mailpit` and `EMAIL_PORT=1025`.
- Logs can contain request data; do not paste them publicly.
