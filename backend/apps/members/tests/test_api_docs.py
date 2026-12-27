"""Schema tests for the members app."""

from __future__ import annotations

import pytest
import yaml
from rest_framework.test import APIClient

from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/members/"
METHODS = {"get", "post", "put", "patch", "delete"}
EXPECTED = {
    BASE: {"get"},
    f"{BASE}me/privacy/": {"get", "patch"},
    f"{BASE}me/requests/": {"get"},
    f"{BASE}me/requests/{{username}}/accept/": {"post"},
    f"{BASE}me/requests/{{username}}/decline/": {"post"},
    f"{BASE}me/followers/{{username}}/": {"delete"},
    f"{BASE}me/blocked/": {"get"},
    f"{BASE}{{username}}/": {"get"},
    f"{BASE}{{username}}/quizzes/": {"get"},
    f"{BASE}{{username}}/following/": {"get"},
    f"{BASE}{{username}}/followers/": {"get"},
    f"{BASE}{{username}}/follow/": {"post", "delete"},
    f"{BASE}{{username}}/block/": {"post", "delete"},
    f"{BASE}{{username}}/report/": {"post"},
}


def _paths(url: str, client: APIClient) -> dict:
    response = client.get(url)
    assert response.status_code == 200
    schema = yaml.safe_load(response.content.decode("utf-8"))
    return {p: ops for p, ops in schema["paths"].items() if "members" in p}


def test_internal_schema_has_every_operation_for_signed_in_users() -> None:
    client = APIClient()
    client.force_authenticate(user=UserFactory.create())

    paths = _paths("/api/v1/docs/internal/schema/", client)

    assert {p: METHODS & set(ops) for p, ops in paths.items()} == EXPECTED
    for path, operations in paths.items():
        for method in METHODS & set(operations):
            operation = operations[method]
            assert operation["x-access-scope"] == "authenticated", (path, method)
            assert "401" in operation["responses"], (path, method)
            assert operation["summary"], (path, method)


def test_public_schema_has_none() -> None:
    assert _paths("/api/v1/docs/public/schema/", APIClient()) == {}
