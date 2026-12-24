# afrourban

## Backend Pre-Commit Workflow

Use the repository-owned pre-commit workflow in every local clone so the same backend quality gates
run before `git commit` succeeds.

### Install

The Django project lives in `backend/`; run Poetry from there (or use `task install:backend`).

```bash
cd backend
poetry install
poetry run pre-commit install
```

### Verify

```bash
cd backend
poetry run pre-commit run --all-files
```

### Commit-Time Gates

Every contributor runs the same three backend quality gates, in this order, before a commit is
accepted:

- `backend-ruff`
- `backend-mypy`
- `backend-pytest`

The hooks validate repository-wide backend state rather than silently reducing checks to only the
currently staged filenames.

### Retry After Failure

If a hook fails during a commit, fix the reported issue and retry the same commit flow. After
fixing the failure, run `git commit` again.

## Local Frontend Startup

The repository now includes a dedicated Next.js frontend service in the default local compose stack.

### Start the full local stack

Common commands are wrapped by the root [Taskfile](Taskfile.yml) (`task --list`). The
stack includes PostgreSQL, Valkey and Mailpit; see [infra/docs/setup.md](infra/docs/setup.md).

```bash
cp infra/env/.env.local.example infra/env/.env.local   # once
task up        # docker compose -f infra/docker-compose.yml -f infra/docker-compose.local.yml --env-file infra/env/.env.local up --build -d --renew-anon-volumes
task down
```

Expected local URLs:

- Django API: `http://localhost:8000`
- Frontend: `http://localhost:3030`
- Mailpit (outgoing email): `http://localhost:8025`

### Override the frontend port

Choose any port from `3030` through `4000`, and update `SITE_URL` and
`USERS_EMAIL_VERIFICATION_BASE_URL` in `infra/env/.env.local` to match:

```bash
FRONTEND_PORT=3031 FRONTEND_HOST_PORT=3031 task up
```

### Run frontend checks directly

```bash
cd frontend
npm run lint
npm run typecheck
npm run test
npm run test:e2e
npm run build
```

## Frontend Ownership Boundaries

- Shared shell primitives live in `frontend/src/components/page-shell.tsx` and `frontend/src/components/site-navigation.tsx`.
- Route-local homepage copy and composition live in `frontend/src/app/page.tsx`, with presentational homepage modules in `home-hero.tsx`, `topic-cloth.tsx`, `home-sections.tsx` and `home-notice.tsx` in `frontend/src/components/`.
- Frontend authentication lives in `frontend/src/auth.ts` (Auth.js v5), `frontend/src/lib/auth/django.ts` (server-only Django client), `frontend/src/proxy.ts` (session refresh and protected prefixes), and the `/login` route under `frontend/src/app/login/`.
