# Backend

Django 5.1 + DRF API for afrourban, structured per the
[HackSoft Django styleguide](https://github.com/HackSoftware/Django-Styleguide).
Run every native command from this `backend/` directory.

## Quick reference

- **Stack**: Django 5.1.2, DRF, SimpleJWT, drf-spectacular, structlog, Celery.
- **Entrypoints**: [manage.py](../manage.py), [urls.py](../config/urls.py),
  [wsgi.py](../config/wsgi.py), and [celery.py](../config/celery.py).
- **Commands**: `task test:backend`, `task lint:backend`, `task typecheck:backend`
  (see the root [Taskfile.yml](../../Taskfile.yml)).
- **Patterns**: thin `*Api` classes in `apis.py`, writes in `services.py`, reads in
  `selectors.py`, explicit settings modules, versioned routes, centralized DRF errors.

## Structure

- [config/](../config/): project wiring - [settings/](../config/settings/) (`base`,
  `local`, `development`, `staging`, `production`, `test`), URLs, WSGI, Celery,
  schema views, deprecation governance, and exception handling.
  See [config/docs/AGENTS.MD](../config/docs/AGENTS.MD).
- `apps/<domain>/`: one Django app per domain. `AppConfig.name` is `apps.<domain>`;
  the app label stays `<domain>` so `AUTH_USER_MODEL`, model references, and
  migrations are unchanged.
- [tests/](../tests/): repository-level tests (for example the pre-commit contract).
- [docs/api/](api/README.md): OpenAPI artifacts and the deprecation registry
  (`deprecations.yaml` is read at runtime by `config.api_governance`).

## Per-app layout

| File | Responsibility |
| --- | --- |
| `apis.py` | DRF `*Api` classes: parse input, call a service/selector, serialize output. |
| `services.py` | Business logic and writes; keyword-only arguments; transactions. |
| `selectors.py` | Read/query logic returning querysets or objects. |
| `serializers.py` | Input/output serializers used by the APIs. |
| `models.py` | Data model and constraints only. |
| `urls.py` | `api_v1_urlpatterns` mounted under `/api/v1/` by `config/urls.py`. |
| `tests/` | Pytest suites for the app. |

## Documentation

- [Architecture](architecture.md): routing, authentication, errors, and model links.
- [Setup](setup.md): native environment and settings selection.
- [Testing](testing.md): pytest configuration and quality gates.
- [System overview](../../docs/architecture.md) and
  [container setup](../../infra/docs/setup.md).
- Domain docs: [users](../apps/users/docs/AGENTS.MD),
  [profiles](../apps/profiles/docs/AGENTS.MD),
  [organizations](../apps/organizations/docs/AGENTS.MD),
  [events](../apps/events/docs/AGENTS.MD), [images](../apps/images/docs/AGENTS.MD) (uploads, sizes and deleting), [places](../apps/places/docs/AGENTS.MD)
  (standard place names), [quizzes](../apps/quizzes/docs/AGENTS.MD)
  ([feature design](../../docs/features/quiz-app/design.md)), and
  [emails](../apps/emails/docs/AGENTS.MD),
  [health](../apps/health/docs/AGENTS.MD).
- [API docs](api/README.md): contracts and deprecation policy.

## Key concepts

- `manage.py` defaults to local settings; pytest selects `config.settings.test`.
- Business endpoints use JWT by default; internal documentation uses sessions.
- The health route reports process availability, not dependency health.
- WSGI and Celery have their own settings-selection defaults.
- Celery autodiscovery does not imply implemented business tasks.
- The quizzes app mounts `/api/v1/quizzes/` (users) and `/api/v1/admin/quizzes/`
  (staff). In multiplayer games a question gets at most `QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS`
  (25). Its answer timing grace period is the `QUIZZES_ANSWER_GRACE_SECONDS`
  setting (environment variable of the same name, default `2`).
