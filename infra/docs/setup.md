# Container setup

## Prerequisites

- Docker and Docker Compose, with ports 8000, 3030, and 5557 available by default.
- Private configuration at `infra/env/.env.docker`, as referenced by
  [infra/docker-compose.local.yml](../docker-compose.local.yml).
- Reachable PostgreSQL, Redis-compatible cache/broker, and SMTP services. The
  checked-in local Compose file does not create database, cache, or email services.

## Getting started

Run from the repository root after configuring external services:

```bash
task up        # docker compose -f infra/docker-compose.local.yml up --build -d
task logs      # follow all service logs
```

Compose resolves relative paths from `infra/`: Django images build with the
repository root as context (see the root `.dockerignore`) and mount `../backend`
at `/app`; the frontend builds from and mounts `../frontend`.

Default published surfaces:

- Frontend: `http://localhost:3030`.
- Django: `http://localhost:8000`; process check: `/api/v1/health/`.
- Flower: host port 5557 mapped to container port 5555, subject to successful startup.

Inspect status and startup failures rather than assuming a successful build
means all services are ready:

```bash
docker compose -f infra/docker-compose.local.yml ps
docker compose -f infra/docker-compose.local.yml logs --tail=100 django frontend celery_worker celery_beat flower
```

Treat logs as potentially sensitive; do not publish configuration or connection strings.

## Configuration

- Services read `infra/env/.env.docker`. Compose `${...}` interpolation also depends on
  shell/Compose inputs; a service `env_file` is not itself the source for every
  interpolated value.
- The frontend defaults `API_URL` to `http://django:8000/api/v1`, using Compose DNS
  for server-side requests. This is not a browser-facing URL.
- `FRONTEND_PORT` defaults to 3030; frontend validation permits 3030 through 4000.
  Compose sets `SITE_URL` to the corresponding localhost address.
- Django containers select `config.settings.local`. Backend SQL and Redis
  configuration are described in [backend setup](../../backend/docs/setup.md).
- Flower's [script](../docker/local/celery/flower/start) waits for worker inspection and
  requires `CELERY_BROKER` for its command. Django's Celery settings use
  `REDIS_URL`; keep those connection inputs consistent.

For example, override the frontend port through the shell:

```bash
FRONTEND_PORT=3031 docker compose -f infra/docker-compose.local.yml up --build --remove-orphans
```

Backend local settings currently hard-code email verification links to frontend
port 3030. Adjusting the Compose frontend port does not change that backend setting.

## Development workflow

- The [local Django image](../docker/local/django/Dockerfile) builds with Python 3.12 and
  Poetry 2.2.1, installs dev dependencies, and runs as a non-root user.
- The [entrypoint](../docker/local/django/entrypoint) unconditionally waits for PostgreSQL.
  Even though local Django settings support SQLite, this container entrypoint is
  not a SQLite startup path.
- [Django startup](../docker/local/django/start) runs `makemigrations`, `migrate`,
  `legal_bootstrap` (creates draft legal pages for the Wagtail CMS at `/cms/`; idempotent),
  `collectstatic` (which also collects the Wagtail admin assets), and optional non-interactive superuser creation before
  `runserver_plus`. Its strict-shell flow references `EXIT_CODE` after conditional
  assignment, so an unset/empty superuser email can interrupt startup. Review
  generated migrations in the bind-mounted checkout and diagnose script failures.
- `backend/` is mounted at `/app`; frontend dependencies have a named
  volume at `/app/node_modules`. The frontend runs `next dev`, not a standalone
  production build.
- Celery worker/beat depend on service startup, not Django's health status.
  Beat launches its scheduler; no business schedule/workload is established here.
- Django health checks only process status, and frontend health checks request `/`.
  Neither proves database, broker, or mail readiness.

Stop the stack without deleting persistent volumes:

```bash
task down      # docker compose -f infra/docker-compose.local.yml down
```

Run Django management commands in the running container with `task migrate`,
`task makemigrations`, or `task shell:backend`.

### Other environment scripts

[Development](../docker/development/django/Dockerfile), [staging](../docker/staging/django/Dockerfile), and
[production](../docker/production/django/Dockerfile) use older Python 3.11.4/Poetry 1.8.3 image recipes
that copy `backend/` into `/app` from a repository-root build context.
They declare `/entrypoint` without copying the corresponding script into that
image. The staging start script selects `config.settings.staging`, which does not
exist yet; production selects `config.settings.production`, which is empty. Treat these as incomplete
artifacts, not verified production deployment instructions.

## Legal pages CMS

The Wagtail admin is served by Django at `http://localhost:8000/cms/`. Optional
backend variables: `WAGTAILADMIN_BASE_URL` (default `http://localhost:8000`),
`LEGAL_REQUIRE_TERMS_ON_REGISTRATION` (default `True`) and
`LEGAL_TRUST_X_FORWARDED_FOR` (default `False`; enable only behind a proxy that
overwrites `X-Forwarded-For`). The env files are gitignored, so add these
yourself where needed.
