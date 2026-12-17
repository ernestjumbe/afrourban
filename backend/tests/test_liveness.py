"""The /livez probe in config/wsgi.py answers before Django and never needs a database."""

from __future__ import annotations

from typing import Any

import pytest

from config import wsgi


def _call(path: str) -> tuple[str, list[tuple[str, str]], bytes]:
    captured: dict[str, Any] = {}

    def start_response(status: str, headers: list[tuple[str, str]], *_: Any) -> None:
        captured["status"] = status
        captured["headers"] = headers

    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "SERVER_NAME": "testserver",
        "SERVER_PORT": "80",
        "wsgi.url_scheme": "http",
        "wsgi.input": None,
    }
    body = b"".join(wsgi.application(environ, start_response))
    return captured["status"], captured["headers"], body


def test_livez_answers_ok_without_calling_django(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: Any) -> None:
        raise AssertionError("Django must not handle /livez")

    monkeypatch.setattr(wsgi, "_django_application", fail)

    status, headers, body = _call("/livez")

    assert status == "200 OK"
    assert body == b"ok"
    assert ("Cache-Control", "no-store") in headers


def test_other_paths_are_delegated_to_django(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def django_app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        seen.append(environ["PATH_INFO"])
        start_response("204 No Content", [])
        return [b""]

    monkeypatch.setattr(wsgi, "_django_application", django_app)

    status, _, _ = _call("/api/v1/health/")

    assert seen == ["/api/v1/health/"]
    assert status == "204 No Content"


def test_livez_prefix_paths_are_not_treated_as_liveness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def django_app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        seen.append(environ["PATH_INFO"])
        start_response("404 Not Found", [])
        return [b""]

    monkeypatch.setattr(wsgi, "_django_application", django_app)

    _call("/livez/extra")

    assert seen == ["/livez/extra"]
