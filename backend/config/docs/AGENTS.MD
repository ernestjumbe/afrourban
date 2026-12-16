# Backend configuration (`config`)

The `config` package wires Django apps, API infrastructure, settings, WSGI, and
Celery. Domain apps live in [apps/](../../apps/), not here. Backend-wide docs are in
[backend/docs](../../docs/AGENTS.MD).

## Structure

- [settings/](../settings/): `base`, `local`, `development`, `staging`, `production`,
  `test`, and the `secrets` loader. `staging.py` does not exist yet, and
  `production.py` is currently empty.
- [urls.py](../urls.py): root URLconf; mounts each app's `api_v1_urlpatterns` under `/api/v1/`.
- [api_schema.py](../api_schema.py): scoped schemas and documentation views.
- [api_governance.py](../api_governance.py): validates `docs/api/deprecations.yaml`.
- [exceptions.py](../exceptions.py): Problem Details conversion for DRF errors.
- [wsgi.py](../wsgi.py) and [celery.py](../celery.py): process entrypoints
  (`gunicorn config.wsgi:application`, `celery -A config.celery ...`).

## Key concepts

- `base.BASE_DIR` resolves to this `config/` directory, while the secrets loader's
  `BASE_DIR` is `backend/` (it loads `backend/.env`).
- Logger names in `LOGGING` use the `apps.<domain>` module prefix.
- `CELERY_BEAT_SCHEDULE` in `base.py` holds periodic tasks. Its first entry,
  `users-purge-due-account-deletions`, runs `users.purge_due_account_deletions`
  daily at 03:00 UTC. `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30) sets the
  account deletion grace period.
- `api_schema.py` classifies `/api/v1/auth/` paths as authenticated unless they
  are listed in `_AUTH_PUBLIC_ENDPOINT_PREFIXES` (for example the account
  deletion cancel link).
- See [architecture](../../docs/architecture.md), [setup](../../docs/setup.md), and
  [testing](../../docs/testing.md).
