# Backend configuration (`config`)

The `config` package wires Django apps, API infrastructure, settings, WSGI, and
Celery. Domain apps live in [apps/](../../apps/), not here. Backend-wide docs are in
[backend/docs](../../docs/AGENTS.MD).

## Structure

- [settings/](../settings/): `base`, `local`, `development`, `production`, `test`,
  and the `secrets` loader. `staging.py` does not exist (there is no staging).
- [urls.py](../urls.py): root URLconf; mounts each app's `api_v1_urlpatterns` under `/api/v1/`.
- [api_schema.py](../api_schema.py): scoped schemas and documentation views.
- [api_governance.py](../api_governance.py): validates `docs/api/deprecations.yaml`.
- [exceptions.py](../exceptions.py): Problem Details conversion for DRF errors.
- [wsgi.py](../wsgi.py) and [celery.py](../celery.py): process entrypoints
  (`gunicorn config.wsgi:application`, `celery -A config.celery ...`). `wsgi.py`
  answers `GET /livez` itself (see below).
- [admin_access.py](../admin_access.py): `AdminAccessMiddleware`, which verifies the
  Cloudflare Access JWT for `/admin/`, `/cms/` and `/documents/` (production only).

## Key concepts

- `base.BASE_DIR` resolves to this `config/` directory, while the secrets loader's
  `BASE_DIR` is `backend/` (it loads `backend/.env`).
- Logger names in `LOGGING` use the `apps.<domain>` module prefix.
- `CELERY_BEAT_SCHEDULE` in `base.py` holds periodic tasks. Its first entry,
  `users-purge-due-account-deletions`, runs `users.purge_due_account_deletions`
  daily at 03:00 UTC. `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30) sets the
  account deletion grace period. `images.cleanup` runs daily at 04:00 UTC.
- `STORAGES["incoming_images"]` holds originals that wait for resizing: private `tmp/uploads/` in
  the bucket, `backend/incoming/` locally. `IMAGE_UPLOAD_DIRECT` says whether browsers send files
  straight to the bucket (production) or through Django. See the
  [images app](../../apps/images/docs/architecture.md).
- `api_schema.py` classifies `/api/v1/auth/` paths as authenticated unless they
  are listed in `_AUTH_PUBLIC_ENDPOINT_PREFIXES` (for example the account
  deletion cancel link).
- Celery uses `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` when set, otherwise
  `REDIS_URL`. Production puts the cache on Valkey database 0 and Celery on
  database 5. Connection URLs are never logged (they carry passwords).
- `GEOAPIFY_API_KEY` and `GEOAPIFY_DAILY_LIMIT` (default 2800) are for address search in the
  [places app](../../apps/places/docs/architecture.md). Both are optional. The `urllib3` logger
  stays at INFO, because at DEBUG it writes the web address of each request.
- `get_secret` strips surrounding whitespace from `/run/secrets/<NAME>` files.

## Production settings (`settings/production.py`)

Selected by `DJANGO_ENV=production`. Every value comes from `get_secret`; the full
key list is `infra/swarm/env/backend.keys` (design:
[infrastructure](../../../docs/features/infrastructure/design.md), FR-6/FR-7).

| Group | Settings | Env keys |
| --- | --- | --- |
| Core | `DEBUG=False`, hosts and CSRF origins (comma-separated) | `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` |
| Secret key | base64-decoded by `secrets.decode_key` (any `DJANGO_ENV` other than local/dev/development) | `SECRET_KEY` (base64) |
| Proxy and cookies | trusts `X-Forwarded-Proto`; no HTTPS redirect (Cloudflare does it); secure cookies; HSTS 3600 s | none |
| Database | PostgreSQL, `sslmode=require`, `connect_timeout` (default 5), `CONN_MAX_AGE=60`, health checks | `SQL_HOST`, `SQL_PORT`, `SQL_DATABASE`, `SQL_USER`, `SQL_PASSWORD`, `SQL_CONNECT_TIMEOUT` |
| Cache and Celery | 2 s Valkey socket timeouts | `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` |
| Static | WhiteNoise right after `SecurityMiddleware`; `STATIC_ROOT=backend/staticfiles` (`BASE_DIR` here is the `secrets` one, `backend/`, because `secrets` is star-imported after `base`) | none |
| Media | DigitalOcean Spaces via django-storages: `media/` prefix, `public-read`, no signed URLs, no overwrite. Originals: `tmp/uploads/`, private, signed forms | `MEDIA_S3_BUCKET`, `MEDIA_S3_REGION`, `MEDIA_S3_ENDPOINT_URL`, `MEDIA_S3_CUSTOM_DOMAIN`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` |
| Email | Resend over SMTP (`smtp.resend.com:2587`, STARTTLS, user `resend`). DigitalOcean blocks 25, 465 and 587 | `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` |
| Admin access | `AdminAccessMiddleware` right after `AuthenticationMiddleware`; start-up fails if the hostname is set without team domain and audience | `ADMIN_HOSTNAME`, `CF_ACCESS_TEAM_DOMAIN`, `CF_ACCESS_ADMIN_AUD`, `CF_ACCESS_CONTENT_AUD` (optional) |
| Address search | off without a key | `GEOAPIFY_API_KEY`, `GEOAPIFY_DAILY_LIMIT` |
| Sentry | only when a DSN is set, through [sentry.py](../sentry.py): no user identity, request bodies, SQL values or row values in database errors, and no local variables from the events API, the quiz bookmark API, the places API or when people are told about an event they bookmarked. The text of an address search is cut from errors, breadcrumbs (`before_breadcrumb`) and traces (`before_send_span`; this SDK has no `before_send_transaction`). Outgoing requests get no trace headers. Other reports keep their variables, which can show a user's email address. Logged errors are not sent | `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE`, `SENTRY_RELEASE` |

`SILENCED_SYSTEM_CHECKS` hides three deliberate `check --deploy` warnings (W005,
W008, W021); the comment above it says why.

## Liveness (`GET /livez`)

`wsgi.application` returns `200 ok` for exactly `/livez` without calling Django, so
the container healthcheck proves gunicorn is serving even when the database is
down. Dependency state belongs to `/api/v1/health/ready/`, never to liveness.

## Admin access (`admin_access.py`)

Ported from lostapp. The staff paths in `ADMIN_PATH_PREFIXES` are checked:
Django `/admin/`, the Wagtail CMS `/cms/` and its `/documents/`. They are checked only
when `ADMIN_HOSTNAME` is set (it is empty in local and test settings):

- on `ADMIN_HOSTNAME`: a valid `Cf-Access-Jwt-Assertion` is required (RS256,
  audience `CF_ACCESS_ADMIN_AUD`, issuer `https://<CF_ACCESS_TEAM_DOMAIN>`, keys from
  `/cdn-cgi/access/certs`, cached for an hour), otherwise 403;
- on `localhost` / `127.0.0.1` / `[::1]`: allowed (SSH-tunnel fallback);
- on any other host: 404.

The quiz tool's paths, `/api/v1/admin/quizzes/…` and exactly `/api/v1/auth/token/`, are
checked on `ADMIN_HOSTNAME` only. They need a token for `CF_ACCESS_CONTENT_AUD`; a staff
token gets 403, and so does every request when that setting is missing. **Never add them
to `ADMIN_PATH_PREFIXES`:** that answers 404 on every other host, and the Next.js server
signs members in through `/api/v1/auth/token/`.

Production sets `WAGTAILADMIN_BASE_URL` to `https://<ADMIN_HOSTNAME>`, so links in
Wagtail's notification emails point at the protected host.

`WAGTAILIMAGES_MAX_UPLOAD_SIZE`, `_MAX_IMAGE_PIXELS` and `_EXTENSIONS` give CMS images the limits of all
other images.

`WAGTAILADMIN_NOTIFICATION_USE_HTML` and `WAGTAILADMIN_USER_PASSWORD_RESET_FORM` give staff
emails an HTML version. `apps.emails` is listed above the Wagtail apps so that its
templates replace Wagtail's. See [emails](../../apps/emails/docs/architecture.md).

Tests: `tests/test_admin_access.py`, `tests/test_liveness.py`,
`tests/test_production_settings.py`.

- See [architecture](../../docs/architecture.md), [setup](../../docs/setup.md), and
  [testing](../../docs/testing.md).
