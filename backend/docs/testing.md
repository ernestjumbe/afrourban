# Backend testing

## Configuration and scope

[pyproject.toml](../pyproject.toml) configures pytest-django with
`DJANGO_SETTINGS_MODULE=config.settings.test`, `pythonpath=["."]`, and
`testpaths=["apps", "tests"]`. Run commands from `backend/` (or use
`task test:backend` from the repository root). [conftest.py](../conftest.py)
replaces pytest-django's `admin_user` fixture, because every account needs a username.

[Test settings](../config/settings/test.py) use in-memory SQLite, local-memory cache and
email, and MD5 password hashing for speed. These are test-only substitutes, not
PostgreSQL, Redis, SMTP, or production-security validation.

## Commands

Use the smallest affected scope first:

```bash
poetry run pytest apps/health/tests tests/test_pre_commit_config.py
poetry run pytest apps/users/tests/test_registration.py -q
```

Run the backend suite and static gates when appropriate:

```bash
poetry run ruff check .     # task lint:backend
poetry run mypy .            # task typecheck:backend
poetry run pytest            # task test:backend
poetry run pre-commit run --all-files   # task precommit
```

[Pre-commit configuration](../../.pre-commit-config.yaml) always runs backend-wide
Ruff, mypy, then pytest (via `poetry -C backend run ...`) with `pass_filenames: false`; staging fewer files does not
narrow these gates. Enable it with `poetry run pre-commit install`; the
[README](../../README.md) documents the shared workflow and retry process.

## Runner notes

The [Taskfile](../../Taskfile.yml) `test:backend` task runs `poetry run pytest` in
`backend/`, matching the pre-commit gate. Avoid `python manage.py test`; it does not
collect pytest-style function tests.

The repository also has placeholder `apps/users/tests.py` and `apps/profiles/tests.py`
alongside the active `tests/` packages. Select current test files explicitly when
narrowing scope.

## Where tests live

- [apps/users/tests/](../apps/users/tests/): registration, verification, privacy,
  username migrations/cooldown, API versioning, schema visibility, and deprecations.
- [apps/profiles/tests/](../apps/profiles/tests/): API visibility, versioning, and schemas.
- [apps/organizations/tests/](../apps/organizations/tests/) and
  [apps/events/tests/](../apps/events/tests/): service/selector behavior and API contracts,
  permissions, assets, and documentation.
- [apps/quizzes/tests/](../apps/quizzes/tests/): models and constraints, permission
  helper, authoring and attempt services and selectors, question selection, the
  Django admin site, and the staff (`test_api_admin_*.py`, including a permission
  matrix for all 23 operations) and user (`test_api_browse.py`, `test_api_filters.py`,
  `test_api_attempt_flow.py`, `test_api_attempt_rules.py`) API contracts,
  `test_api_versioning.py` and `test_api_docs.py` (all 46 operations), plus shared `factories.py`. Timing is tested by moving `deadline_at`, not by sleeping.
- [apps/health/tests/](../apps/health/tests/): process-only status, failure handling,
  logging, readiness probes (`test_readiness.py`), and public/internal schema inclusion.
- [tests/](../tests/docs/AGENTS.MD): repository pre-commit configuration, README
  workflow assertions, and the `config/` package (liveness, admin access,
  production settings); not a catch-all domain test directory.

Tests use pytest database marks, DRF `APIClient`, monkeypatching, and app-local
factory-boy factories. Follow the neighboring test's style and add behavioral
cases for the contract being changed.

## Row locks on PostgreSQL

SQLite ignores row locks, so tests of simultaneous requests skip themselves there, in CI
too. Run them by hand after a change to locking, on a throwaway server:

```bash
docker run -d --rm --name quiz-test-db -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:55432:5432 postgres:17-alpine
poetry run pytest apps/quizzes apps/members apps/notifications apps/events apps/images apps/places tests --ds=config.settings.test_postgres
docker stop quiz-test-db
```

[test_postgres.py](../config/settings/test_postgres.py) reads other addresses from
`TEST_POSTGRES_HOST`, `_PORT`, `_USER`, `_PASSWORD` and `_DB`.

## Boundaries

- Schema/versioning tests live in apps even though shared routing and schema code
  live in `config/`.
- Health tests intentionally ignore dependency outages; passing them does not
  prove service readiness.
- Frontend Vitest and Playwright checks are separate. See
  [frontend testing](../../frontend/docs/testing.md).

## CI

The `Backend (ruff, mypy, pytest)` job in
[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs on every pull request
into `main`, on Python 3.13 with `poetry install --with=main,dev,prd`. It runs, in order,
`ruff check .`, `mypy .`, `python manage.py makemigrations --check --dry-run` and
`pytest` (SQLite, `config.settings.test`; no services needed). `ruff format --check` is
not enforced yet: about 50 existing files are not formatted with it. See
[deployment](../../infra/docs/deployment.md#the-pipeline-ci--cd--deploy) for how CI gates
releases.
