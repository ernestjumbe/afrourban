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
- See [architecture](../../docs/architecture.md), [setup](../../docs/setup.md), and
  [testing](../../docs/testing.md).
