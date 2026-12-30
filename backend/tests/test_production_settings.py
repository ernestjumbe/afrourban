"""config.settings.production imports cleanly from a full (fake) production environment.

The module is imported fresh with ``importlib`` and removed again afterwards, so the
running test settings are never replaced. Every value below is a dummy.
"""

from __future__ import annotations

import base64
import importlib
import sys
from collections.abc import Iterator
from types import ModuleType

import pytest
import sentry_sdk
from django.core.exceptions import ImproperlyConfigured

from config.sentry import scrub_event

MODULE = "config.settings.production"
# production does `from .base import *` and `from .secrets import *`; both read the
# environment at import time, so they are re-imported too and restored afterwards.
FRESH = ("config.settings.base", "config.settings.secrets", MODULE)

FAKE_ENV = {
    "DJANGO_ENV": "production",
    "SECRET_KEY": base64.b64encode(b"x" * 50).decode(),
    "DJANGO_ALLOWED_HOSTS": "afrourban.example.test, admin.afrourban.example.test ,backend",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "https://afrourban.example.test",
    "ADMIN_HOSTNAME": "admin.afrourban.example.test",
    "CF_ACCESS_TEAM_DOMAIN": "example-team.cloudflareaccess.com",
    "CF_ACCESS_ADMIN_AUD": "dummy-aud",
    "SQL_HOST": "db.example.test",
    "SQL_PORT": "25060",
    "SQL_DATABASE": "afrourban",
    "SQL_USER": "afrourban",
    "SQL_PASSWORD": "dummy",
    "REDIS_URL": "redis://:dummy@valkey:6379/0",
    "CELERY_BROKER_URL": "redis://:dummy@valkey:6379/5",
    "CELERY_RESULT_BACKEND": "redis://:dummy@valkey:6379/5",
    "MEDIA_S3_BUCKET": "afrourban-media",
    "MEDIA_S3_REGION": "ams3",
    "MEDIA_S3_ENDPOINT_URL": "https://ams3.digitaloceanspaces.com",
    "AWS_ACCESS_KEY_ID": "dummy",
    "AWS_SECRET_ACCESS_KEY": "dummy",
    "RESEND_API_KEY": "re_dummy",
    "DEFAULT_FROM_EMAIL": "AfroUrban <no-reply@mail.afrourban.example.test>",
    "USERS_EMAIL_VERIFICATION_BASE_URL": "https://afrourban.example.test",
}


def _import_fresh(name: str) -> ModuleType:
    for module in FRESH:
        sys.modules.pop(module, None)
    return importlib.import_module(name)


@pytest.fixture
def production_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for key, value in FAKE_ENV.items():
        monkeypatch.setenv(key, value)
    for key in (
        "SENTRY_DSN",
        "MEDIA_S3_CUSTOM_DOMAIN",
        "SQL_CONNECT_TIMEOUT",
        "SQL_SSLMODE",
    ):
        monkeypatch.delenv(key, raising=False)
    originals = {name: sys.modules.get(name) for name in FRESH}
    yield
    for name, module in originals.items():
        if module is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = module


@pytest.fixture
def production(production_env: None) -> ModuleType:
    return _import_fresh(MODULE)


def test_debug_is_off_and_hosts_are_parsed(production: ModuleType):
    assert production.DEBUG is False
    assert production.ALLOWED_HOSTS == [
        "afrourban.example.test",
        "admin.afrourban.example.test",
        "backend",
    ]
    assert production.CSRF_TRUSTED_ORIGINS == ["https://afrourban.example.test"]
    assert production.SECRET_KEY == "x" * 50


def test_database_requires_tls_and_fails_fast(production: ModuleType):
    db = production.DATABASES["default"]
    assert db["ENGINE"] == "django.db.backends.postgresql"
    assert db["OPTIONS"]["sslmode"] == "require"
    assert db["OPTIONS"]["connect_timeout"] == 5
    assert db["CONN_HEALTH_CHECKS"] is True


def test_celery_uses_its_own_valkey_database(production: ModuleType):
    assert production.CACHES["default"]["LOCATION"].endswith("/0")
    assert production.CELERY_BROKER_URL.endswith("/5")
    assert production.CELERY_RESULT_BACKEND.endswith("/5")
    assert production.CACHES["default"]["OPTIONS"]["SOCKET_TIMEOUT"] == 2


def test_cache_options_do_not_leak_into_base_settings(production: ModuleType):
    base = sys.modules["config.settings.base"]

    assert "SOCKET_TIMEOUT" not in base.CACHES["default"].get("OPTIONS", {})


def test_media_goes_to_spaces_with_stable_public_urls(production: ModuleType):
    default = production.STORAGES["default"]
    assert default["BACKEND"] == "storages.backends.s3.S3Storage"
    assert default["OPTIONS"]["querystring_auth"] is False
    assert default["OPTIONS"]["default_acl"] == "public-read"
    assert default["OPTIONS"]["custom_domain"] is None
    assert production.STORAGES["staticfiles"]["BACKEND"].startswith("whitenoise.")


def test_images_wait_in_a_private_place_and_are_sent_there_directly(
    production: ModuleType,
):
    incoming = production.STORAGES["incoming_images"]
    options = incoming["OPTIONS"]
    assert incoming["BACKEND"] == "storages.backends.s3.S3Storage"
    assert options["bucket_name"] == "afrourban-media"
    assert options["location"] == "tmp/uploads"
    assert options["default_acl"] == "private"
    assert options["querystring_auth"] is True
    assert options["addressing_style"] == "virtual"
    assert options["signature_version"] == "s3v4"
    assert production.IMAGE_UPLOAD_DIRECT is True


def test_email_goes_through_resend(production: ModuleType):
    assert production.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
    assert production.EMAIL_HOST == "smtp.resend.com"
    assert production.EMAIL_HOST_USER == "resend"
    assert production.EMAIL_HOST_PASSWORD == "re_dummy"
    assert production.EMAIL_USE_TLS is True
    # DigitalOcean blocks 25, 465 and 587 on droplets.
    assert production.EMAIL_PORT == 2587
    assert production.EMAIL_TIMEOUT == 10


def test_middleware_order(production: ModuleType):
    mw = production.MIDDLEWARE
    security = mw.index("django.middleware.security.SecurityMiddleware")
    auth = mw.index("django.contrib.auth.middleware.AuthenticationMiddleware")
    assert mw[security + 1] == "whitenoise.middleware.WhiteNoiseMiddleware"
    assert mw[auth + 1] == "config.admin_access.AdminAccessMiddleware"


def test_proxy_and_cookie_settings(production: ModuleType):
    assert production.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert production.SECURE_SSL_REDIRECT is False
    assert production.SESSION_COOKIE_SECURE is True
    assert production.CSRF_COOKIE_SECURE is True
    assert production.SECURE_HSTS_SECONDS == 3600


def test_sentry_is_not_initialised_without_dsn(production: ModuleType):
    assert production.SENTRY_DSN == ""
    assert not sentry_sdk.get_client().is_active()


def test_wagtail_admin_links_point_at_the_admin_hostname(production: ModuleType):
    assert production.WAGTAILADMIN_BASE_URL == "https://admin.afrourban.example.test"
    assert "config.admin_access.AdminAccessMiddleware" in production.MIDDLEWARE


def test_admin_hostname_without_access_settings_fails_start_up(
    production_env: None, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("CF_ACCESS_ADMIN_AUD")

    with pytest.raises(ImproperlyConfigured):
        _import_fresh(MODULE)


def test_quiz_tool_audience_is_optional(
    production_env: None, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("CF_ACCESS_CONTENT_AUD", raising=False)
    assert _import_fresh(MODULE).CF_ACCESS_CONTENT_AUD == ""

    monkeypatch.setenv("CF_ACCESS_CONTENT_AUD", "dummy-content-aud")
    assert _import_fresh(MODULE).CF_ACCESS_CONTENT_AUD == "dummy-content-aud"


@pytest.mark.parametrize("name", ["config.settings.local", "config.settings.test"])
def test_other_settings_modules_still_import(
    name: str, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("DJANGO_ENV", "local")
    monkeypatch.setenv("SECRET_KEY", "dummy")
    names = (*FRESH, name)
    originals = {module: sys.modules.get(module) for module in names}
    try:
        sys.modules.pop(name, None)
        module = _import_fresh(name)
        assert module.DATABASES
    finally:
        for module_name, original in originals.items():
            if original is None:
                sys.modules.pop(module_name, None)
            else:
                sys.modules[module_name] = original


def test_sentry_starts_with_the_filter_when_there_is_a_dsn(
    production_env: None, monkeypatch: pytest.MonkeyPatch
):
    started: list[dict[str, object]] = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: started.append(options))
    monkeypatch.setenv("SENTRY_DSN", "https://key@sentry.example.test/1")
    originals = {module: sys.modules.get(module) for module in FRESH}
    try:
        _import_fresh(MODULE)
    finally:
        for module, original in originals.items():
            sys.modules.pop(module, None)
            if original is not None:
                sys.modules[module] = original

    assert [options["before_send"] for options in started] == [scrub_event]
