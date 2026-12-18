# ruff: noqa: F403,F405

from .base import *
from .secrets import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

INSTALLED_APPS += [
    "debug_toolbar",
    "django_extensions",
]

MIDDLEWARE += [
    "debug_toolbar.middleware.DebugToolbarMiddleware",
]

ALLOWED_HOSTS = ["*"]

# Behind the local HTTPS gateway (infra/docker-compose.https.yml), trust its
# X-Forwarded-Proto so the admin's CSRF origin check accepts https://localhost:8443.
if get_secret("DJANGO_SECURE_PROXY_SSL", "false").lower() == "true":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


# Database configuration - supports both SQLite and PostgreSQL
if SQL_ENGINE == "django.db.backends.sqlite3":
    DATABASES = {
        "default": {
            "ENGINE": SQL_ENGINE,
            "NAME": BASE_DIR / SQL_DATABASE,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": SQL_ENGINE,
            "NAME": SQL_DATABASE,
            "USER": SQL_USER,
            "PASSWORD": SQL_PASSWORD,
            "HOST": SQL_HOST,
            "PORT": int(SQL_PORT) if SQL_PORT else 5432,
        }
    }

STATIC_ROOT = os.path.join(BASE_DIR, "static")
MEDIA_ROOT = os.path.join(BASE_DIR, "media")
STATIC_URL = "static/"

MEDIA_URL = "/media/"

INTERNAL_IPS = [
    "127.0.0.1",
    "localhost",
]

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# WebAuthn / Passkey settings
USERS_WEBAUTHN_RP_ID = "localhost"
USERS_WEBAUTHN_RP_NAME = "Afrourban"
# The browser origin passkey ceremonies run on; the HTTPS override
# (infra/docker-compose.https.yml) sets https://localhost:3443.
USERS_WEBAUTHN_ORIGIN = get_secret("USERS_WEBAUTHN_ORIGIN", "http://localhost:8000")
USERS_WEBAUTHN_CHALLENGE_TIMEOUT_SECONDS = 300  # 5 minutes
USERS_WEBAUTHN_MAX_CREDENTIALS_PER_USER = 5

# Email verification base URL (feature 012).
# Points to the Next.js frontend dev server.
USERS_EMAIL_VERIFICATION_BASE_URL = get_secret(
    "USERS_EMAIL_VERIFICATION_BASE_URL", "http://localhost:3030"
)

HTML_MINIFY = False

# Mailpit in the Compose stack (infra/docker-compose.local.yml).
EMAIL_HOST = get_secret("EMAIL_HOST", "mailpit")
EMAIL_HOST_USER = ""
EMAIL_HOST_PASSWORD = ""
EMAIL_PORT = int(get_secret("EMAIL_PORT", "1025"))
EMAIL_USE_TLS = False


def show_toolbar(request):
    return True


DEBUG_TOOLBAR_CONFIG = {
    "INTERCEPT_REDIRECTS": False,
    "SHOW_TOOLBAR_CALLBACK": show_toolbar,
    "INSERT_BEFORE": "</head>",
    "RENDER_PANELS": True,
}
