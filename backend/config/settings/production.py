"""Production settings for afrourban.

Selected with ``DJANGO_ENV=production`` (see ``config/wsgi.py``). Every value comes
from the environment or a ``/run/secrets/<NAME>`` file through ``get_secret``; the
full list of keys is ``infra/swarm/env/backend.keys``.

Traffic arrives through Cloudflare -> cloudflared -> the nginx gateway, which
terminates nothing itself: TLS ends at Cloudflare, so Django trusts
``X-Forwarded-Proto`` and does not redirect to HTTPS (in-network health checks and
the deploy smoke test use plain HTTP).

Design: docs/features/infrastructure/design.md (FR-6, FR-7).
"""

# ruff: noqa: F403,F405

import os
from typing import Any

from config.admin_access import validate_admin_access_settings
from config.sentry import sentry_init

from .base import *
from .secrets import *
from .base import CACHES as _BASE_CACHES
from .secrets import get_secret


def _csv(name: str) -> list[str]:
    """Split a comma-separated setting, dropping blank items."""
    return [item.strip() for item in get_secret(name).split(",") if item.strip()]


# ------------------------------------------------------------------ core
DEBUG = False
ALLOWED_HOSTS = _csv("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = _csv("DJANGO_CSRF_TRUSTED_ORIGINS")

# ------------------------------------------------------------------ proxy and cookies
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Start small; raise (and add includeSubDomains) once the site is stable.
SECURE_HSTS_SECONDS = 3600
SECURE_CONTENT_TYPE_NOSNIFF = True
# `manage.py check --deploy` warnings that are deliberate here:
# W008 - Cloudflare redirects http->https at the edge; Django sees plain HTTP from
#        the gateway and in-network health checks.
# W005/W021 - HSTS starts at one hour without subdomains or preload; revisit after
#        launch (design §7).
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W008", "security.W021"]

# ------------------------------------------------------------------ database
DATABASES = {
    "default": {
        "ENGINE": SQL_ENGINE,
        "NAME": SQL_DATABASE,
        "USER": SQL_USER,
        "PASSWORD": SQL_PASSWORD,
        "HOST": SQL_HOST,
        "PORT": SQL_PORT,
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            # Managed PostgreSQL requires TLS. SQL_SSLMODE exists only for the local
            # prod-image smoke test (infra/docker-compose.production.yml), whose
            # Postgres container has no TLS. Give up quickly instead of hanging on
            # TCP when the database is unreachable.
            "sslmode": get_secret("SQL_SSLMODE", "require"),
            "connect_timeout": int(get_secret("SQL_CONNECT_TIMEOUT", "5")),
        },
    }
}

# ------------------------------------------------------------------ cache (Valkey)
# Fail fast instead of hanging a request (or the readiness probe) on a dead socket.
# A new dict, so base.CACHES is not changed for anything else that imports it.
_base_cache: dict[str, Any] = dict(_BASE_CACHES["default"])
CACHES = {
    "default": {
        **_base_cache,
        "OPTIONS": {
            **_base_cache.get("OPTIONS", {}),
            "SOCKET_CONNECT_TIMEOUT": 2,
            "SOCKET_TIMEOUT": 2,
        },
    }
}

# ------------------------------------------------------------------ static files
# WhiteNoise serves Django admin's static files from the image (collectstatic runs
# at build time). It goes right after SecurityMiddleware.
MIDDLEWARE = list(MIDDLEWARE)
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
STATIC_ROOT = BASE_DIR / "staticfiles"

# ------------------------------------------------------------------ admin access
# /admin/ and the Wagtail CMS (/cms/, /documents/) are served only on ADMIN_HOSTNAME,
# behind Cloudflare Access; Django verifies the Access JWT itself
# (config/admin_access.py). Start-up fails if the hostname is set without the team
# domain and audience needed to verify it.
ADMIN_HOSTNAME = get_secret("ADMIN_HOSTNAME")
CF_ACCESS_TEAM_DOMAIN = get_secret("CF_ACCESS_TEAM_DOMAIN")
CF_ACCESS_ADMIN_AUD = get_secret("CF_ACCESS_ADMIN_AUD")
# The quiz tool's own Access application. Optional: without it those paths answer 403 on
# the admin hostname and nothing else changes.
CF_ACCESS_CONTENT_AUD = get_secret("CF_ACCESS_CONTENT_AUD")
validate_admin_access_settings(
    ADMIN_HOSTNAME, CF_ACCESS_TEAM_DOMAIN, CF_ACCESS_ADMIN_AUD
)
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.contrib.auth.middleware.AuthenticationMiddleware") + 1,
    "config.admin_access.AdminAccessMiddleware",
)
# The Wagtail CMS (/cms/) shares the admin hostname; its notification emails link there.
if ADMIN_HOSTNAME:
    WAGTAILADMIN_BASE_URL = f"https://{ADMIN_HOSTNAME}"

# ------------------------------------------------------------------ media (DigitalOcean Spaces)
# Logos and covers are public content: objects are written public-read and served
# with stable, cacheable URLs (no signed query strings). The bucket itself does not
# allow listing. boto3 reads AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY itself.
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": get_secret("MEDIA_S3_BUCKET"),
            "region_name": get_secret("MEDIA_S3_REGION"),
            "endpoint_url": get_secret("MEDIA_S3_ENDPOINT_URL") or None,
            "custom_domain": get_secret("MEDIA_S3_CUSTOM_DOMAIN") or None,
            "location": "media",
            "default_acl": "public-read",
            "querystring_auth": False,
            "file_overwrite": False,
            "object_parameters": {"CacheControl": "public, max-age=86400"},
        },
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
    # Images as people sent them: private, and gone once they are resized. Browsers post
    # to the bucket's own hostname, which the signature needs (`virtual`).
    "incoming_images": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": get_secret("MEDIA_S3_BUCKET"),
            "region_name": get_secret("MEDIA_S3_REGION"),
            "endpoint_url": get_secret("MEDIA_S3_ENDPOINT_URL") or None,
            "location": "tmp/uploads",
            "default_acl": "private",
            "querystring_auth": True,
            "file_overwrite": True,
            "signature_version": "s3v4",
            "addressing_style": "virtual",
        },
    },
}
IMAGE_UPLOAD_DIRECT = True

# ------------------------------------------------------------------ email (Resend over SMTP)
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.resend.com"
# DigitalOcean blocks 25, 465 and 587 on droplets. 2587 is Resend's other STARTTLS port.
EMAIL_PORT = 2587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = "resend"
EMAIL_HOST_PASSWORD = get_secret("RESEND_API_KEY")
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = get_secret("DEFAULT_FROM_EMAIL")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# ------------------------------------------------------------------ Sentry (optional)
SENTRY_DSN = get_secret("SENTRY_DSN")
if SENTRY_DSN:
    sentry_init(
        dsn=SENTRY_DSN,
        environment=get_secret("SENTRY_ENVIRONMENT", "production"),
        release=os.environ.get("SENTRY_RELEASE") or None,
        traces_sample_rate=float(get_secret("SENTRY_TRACES_SAMPLE_RATE", "0")),
    )
