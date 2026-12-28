"""Stand-in for Geoapify. No test may reach the real one."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import requests
from django.core.cache import cache

SAMPLES = Path(__file__).parent / "data" / "geoapify"


class FakeGeoapify:
    """Answers each request, and keeps the requests that were made."""

    def __init__(self) -> None:
        self.requests: list[requests.PreparedRequest] = []
        self.options: list[dict[str, Any]] = []
        self.status = 200
        self.body: bytes | Exception = AssertionError("Real request to Geoapify")

    def answer(self, sample: str) -> None:
        """Answer with a file from `data/geoapify/`."""

        self.status = 200
        self.body = (SAMPLES / f"{sample}.json").read_bytes()

    def answer_results(self, *results: dict[str, Any]) -> None:
        self.status = 200
        self.body = json.dumps({"results": results}).encode()

    def fail(self, status: int, body: bytes = b"{}") -> None:
        self.status, self.body = status, body

    def send(
        self, adapter: Any, request: requests.PreparedRequest, **options: Any
    ) -> requests.Response:
        self.requests.append(request)
        self.options.append(options)
        if isinstance(self.body, Exception):
            raise self.body
        response = requests.Response()
        response.status_code = self.status
        response._content = self.body
        response.request = request
        response.url = request.url or ""
        return response


@pytest.fixture(autouse=True)
def geoapify(monkeypatch: pytest.MonkeyPatch, settings: Any) -> Iterator[FakeGeoapify]:
    """Take the place of the network. Fails each request until a test sets an answer."""

    fake = FakeGeoapify()
    monkeypatch.setattr(
        requests.adapters.HTTPAdapter,
        "send",
        lambda adapter, request, **options: fake.send(adapter, request, **options),
    )
    settings.GEOAPIFY_API_KEY = "test-key"
    cache.clear()
    yield fake
    cache.clear()
