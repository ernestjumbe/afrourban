"""Contract tests for the dependency readiness endpoint (/api/v1/health/ready/)."""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from django.urls import resolve
from rest_framework.test import APIClient

from apps.health import selectors
from apps.health.apis import HealthReadyApi
from apps.users.tests.factories import UserFactory

READY_PATH = "/api/v1/health/ready/"
SECRET_URL = "postgres://afrourban:s3cret-password@db.internal:25060/afrourban"


def _fail_with(exc: Exception):
    def probe() -> None:
        raise exc

    return probe


@pytest.mark.django_db
def test_ready_returns_ok_when_database_and_cache_answer():
    response = APIClient().get(READY_PATH)

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": {"ok": True}, "cache": {"ok": True}},
    }


@pytest.mark.django_db
def test_ready_returns_503_when_database_probe_fails(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        selectors, "_probe_database", _fail_with(ConnectionError(SECRET_URL))
    )

    response = APIClient().get(READY_PATH)

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["database"] == {"ok": False, "error": "ConnectionError"}
    assert body["checks"]["cache"] == {"ok": True}


@pytest.mark.django_db
def test_ready_returns_503_when_cache_probe_fails(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        selectors, "_probe_cache", _fail_with(TimeoutError("redis://:pw@valkey:6379/0"))
    )

    response = APIClient().get(READY_PATH)

    assert response.status_code == 503
    assert response.json()["checks"]["cache"] == {"ok": False, "error": "TimeoutError"}


@pytest.mark.django_db
def test_ready_never_exposes_connection_details(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        selectors, "_probe_database", _fail_with(RuntimeError(SECRET_URL))
    )
    monkeypatch.setattr(
        selectors, "_probe_cache", _fail_with(RuntimeError("redis://:pw@valkey:6379/0"))
    )
    logged: list[dict[str, Any]] = []
    monkeypatch.setattr(
        "apps.health.apis.log_readiness_evaluated", lambda **kw: logged.append(kw)
    )

    response = APIClient().get(READY_PATH)

    text = response.content.decode()
    for leak in ("password", "s3cret", "redis://", "postgres://", "db.internal"):
        assert leak not in text
        assert leak not in repr(logged)
    assert logged[0]["failed_checks"] == ["database", "cache"]


@pytest.mark.django_db
def test_ready_needs_no_authentication_and_is_unthrottled():
    resolved = resolve(READY_PATH)

    assert resolved.func.view_class is HealthReadyApi
    assert HealthReadyApi.throttle_classes == []
    assert HealthReadyApi.authentication_classes == []

    anonymous = APIClient().get(READY_PATH)
    authenticated_client = APIClient()
    authenticated_client.force_authenticate(user=UserFactory())
    authenticated = authenticated_client.get(READY_PATH)

    assert anonymous.status_code == authenticated.status_code == 200


@pytest.mark.django_db
def test_ready_appears_in_public_schema():
    response = APIClient().get("/api/v1/docs/public/schema/")
    schema = yaml.safe_load(response.content.decode("utf-8"))

    operation = schema["paths"][READY_PATH]["get"]
    assert operation["summary"] == "Dependency readiness check"
    assert operation["x-access-scope"] == "public"
    assert set(operation["responses"]) >= {"200", "503"}


def test_process_health_endpoint_is_unchanged_by_readiness(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        selectors, "_probe_database", _fail_with(ConnectionError("down"))
    )

    response = APIClient().get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
