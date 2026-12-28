"""Test settings for afrourban project.

Inherits from base settings with overrides suitable for the test runner:
- SQLite in-memory database
- In-memory email backend
- No debug toolbar
"""

import tempfile
from pathlib import Path

from .base import *  # noqa: F401,F403
from .secrets import *  # noqa: F401,F403

# Fixed so the tests never depend on the environment or a backend/.env file (CI has
# neither). Test-only: it signs nothing outside the test run.
SECRET_KEY = "test-only-secret-key-not-used-outside-the-test-suite"

DEBUG = False

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "afrourban-test-cache",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# WebAuthn / Passkey settings for test environment
USERS_WEBAUTHN_RP_ID = "localhost"
USERS_WEBAUTHN_RP_NAME = "Afrourban"
USERS_WEBAUTHN_ORIGIN = "http://localhost:8000"
USERS_WEBAUTHN_CHALLENGE_TIMEOUT_SECONDS = 300
USERS_WEBAUTHN_MAX_CREDENTIALS_PER_USER = 5

# Username-change cooldown override for tests (feature 006 placeholder).
USERS_USERNAME_CHANGE_COOLDOWN_DAYS = 7

# Run Celery tasks in the test process: no broker needed.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Files that a test writes without the `image_folders` fixture never reach the project.
_TEST_FILES = Path(tempfile.gettempdir()) / "afrourban-tests"
MEDIA_ROOT = _TEST_FILES / "media"
MEDIA_URL = "/media/"
STORAGES = {
    **STORAGES,  # noqa: F405
    "incoming_images": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": _TEST_FILES / "incoming", "allow_overwrite": True},
    },
}

# A small list, so tests that load places stay quick.
PLACES_DATA_FILE = (
    BASE_DIR / "apps" / "places" / "tests" / "data" / "places_sample.jsonl.gz"  # noqa: F405
)

# On, so that the tests of both features run. tests/test_quizzes_only.py turns it off.
EVENTS_AND_BRAND_SPACES_ENABLED = True

# Tests never use a real key, also when backend/.env has one.
GEOAPIFY_API_KEY = ""
GEOAPIFY_DAILY_LIMIT = 2800
