"""AdminAccessMiddleware: /admin/, /cms/ and /documents/ only on ADMIN_HOSTNAME with a valid Cloudflare Access JWT."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from config import admin_access
from config.admin_access import AdminAccessMiddleware, validate_admin_access_settings

ADMIN_HOST = "admin.example.test"
TEAM = "example-team.cloudflareaccess.com"
AUD = "test-audience"

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _token(
    *, key: Any = _KEY, aud: str = AUD, iss: str = f"https://{TEAM}", exp_in: int = 300
) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "aud": aud,
            "iss": iss,
            "iat": now,
            "exp": now + exp_in,
            "email": "staff@example.test",
        },
        key,
        algorithm="RS256",
    )


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Return the test public key instead of fetching Cloudflare's certs."""

    class FakeClient:
        def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
            return SimpleNamespace(key=_KEY.public_key())

    monkeypatch.setattr(admin_access, "_jwk_client", lambda team_domain: FakeClient())


def _run(path: str, host: str, token: str | None = None) -> int:
    headers = {"HTTP_HOST": host}
    if token is not None:
        headers["HTTP_CF_ACCESS_JWT_ASSERTION"] = token
    request = RequestFactory().get(path, **headers)
    middleware = AdminAccessMiddleware(lambda _request: HttpResponse("reached"))
    return middleware(request).status_code


GATED = dict(
    ADMIN_HOSTNAME=ADMIN_HOST,
    CF_ACCESS_TEAM_DOMAIN=TEAM,
    CF_ACCESS_ADMIN_AUD=AUD,
    ALLOWED_HOSTS=[ADMIN_HOST, "afrourban.example.test", "localhost", "127.0.0.1"],
)


@override_settings(ADMIN_HOSTNAME="")
def test_does_nothing_when_admin_hostname_is_unset():
    assert _run("/admin/", "afrourban.example.test") == 200


@override_settings(**GATED)
def test_admin_host_with_valid_token_reaches_django():
    assert _run("/admin/", ADMIN_HOST, _token()) == 200


@override_settings(**GATED)
def test_admin_host_without_token_is_forbidden():
    assert _run("/admin/", ADMIN_HOST) == 403


@override_settings(**GATED)
@pytest.mark.parametrize(
    "token",
    [
        pytest.param(_token(key=_OTHER_KEY), id="wrong-signature"),
        pytest.param(_token(aud="other-app"), id="wrong-audience"),
        pytest.param(
            _token(iss="https://other.cloudflareaccess.com"), id="wrong-issuer"
        ),
        pytest.param(_token(exp_in=-60), id="expired"),
        pytest.param("not-a-jwt", id="garbage"),
    ],
)
def test_admin_host_with_bad_token_is_forbidden(token: str):
    assert _run("/admin/", ADMIN_HOST, token) == 403


@override_settings(**GATED)
def test_admin_on_public_host_is_not_found():
    assert _run("/admin/", "afrourban.example.test", _token()) == 404


@override_settings(**GATED)
@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_loopback_reaches_admin_for_ssh_tunnel(host: str):
    assert _run("/admin/", host) == 200


@override_settings(**GATED)
def test_non_admin_paths_are_untouched():
    assert _run("/api/v1/health/", "afrourban.example.test") == 200
    assert _run("/api/v1/health/", ADMIN_HOST) == 200


@override_settings(**GATED)
@pytest.mark.parametrize(
    "path", ["/cms/", "/cms/pages/3/edit/", "/documents/1/terms.pdf"]
)
def test_wagtail_paths_are_gated_like_admin(path: str):
    assert _run(path, ADMIN_HOST, _token()) == 200
    assert _run(path, ADMIN_HOST) == 403
    assert _run(path, "afrourban.example.test", _token()) == 404
    assert _run(path, "localhost") == 200


@override_settings(**GATED)
def test_admin_host_matching_ignores_port_and_case():
    assert _run("/admin/", "ADMIN.example.test:443", _token()) == 200


def test_validate_requires_team_and_audience_when_hostname_set():
    validate_admin_access_settings("", "", "")
    validate_admin_access_settings(ADMIN_HOST, TEAM, AUD)
    with pytest.raises(ImproperlyConfigured):
        validate_admin_access_settings(ADMIN_HOST, "", AUD)
    with pytest.raises(ImproperlyConfigured):
        validate_admin_access_settings(ADMIN_HOST, TEAM, "")
