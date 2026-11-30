# Infrastructure (`infra/`)

Compose files, container images, startup scripts, and private env files for the
repository's stack. Drive it through the root [Taskfile](../../Taskfile.yml)
(`task up`, `task down`, `task logs`, `task migrate`; `ENV` defaults to `local`).
Container images and startup scripts support the repository's local stack.
The checked-in local Compose file is the runnable topology to inspect first;
other environment directories are not equivalent deployment configurations.

## Quick reference

- **Stack**: Docker Compose, Python/Poetry images, Next.js development image,
  Celery worker/beat, and Flower.
- **Entrypoints**: [local Compose](../docker-compose.local.yml),
  [Django Dockerfile](../docker/local/django/Dockerfile),
  [entrypoint](../docker/local/django/entrypoint), and [start](../docker/local/django/start).
- **Patterns**: repository-root build context (`..`), `backend/` bind-mounted at `/app`, external environment injection,
  PostgreSQL wait loop, startup migrations, and process health checks.

## Structure

- `docker-compose.<env>.yml`: Compose topologies (only `local` exists today).
- `env/`: git-ignored service env files such as `.env.docker`; never commit or print values.
- [docker/local/django/](../docker/local/django/): current Python 3.12 multi-stage image and scripts.
- [docker/local/celery/](../docker/local/celery/): beat and Flower startup scripts.
- [docker/development/](../docker/development/), [docker/staging/](../docker/staging/), and [docker/production/](../docker/production/):
  older environment-specific Dockerfiles/scripts; inspect before reuse.
- [Frontend Dockerfile](../../frontend/Dockerfile.local): Node 20 development server.

## Documentation

- [Setup](setup.md): prerequisites, commands, environment boundaries, and caveats.
- [Backend setup](../../backend/docs/setup.md) and
  [frontend setup](../../frontend/docs/setup.md).
- [Project setup](../../docs/setup.md): choose native or container workflow.

## Key concepts

- PostgreSQL, Redis-compatible services, and email are not declared in the local
  Compose topology; they must be reachable separately.
- The Django health check is process-only, not a dependency readiness check.
- `depends_on` does not mean all application dependencies are healthy.
- Worker/beat/Flower definitions do not prove any business tasks exist.
