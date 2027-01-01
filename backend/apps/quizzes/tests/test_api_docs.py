"""Schema and documentation tests for quizzes (FR-45)."""

from __future__ import annotations

import pytest
import yaml
from rest_framework.test import APIClient

from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

USER_EXPECTED_OPERATIONS: dict[str, set[str]] = {
    "/api/v1/quizzes/": {"get"},
    "/api/v1/quizzes/tags/": {"get"},
    "/api/v1/quizzes/filters/": {"get"},
    "/api/v1/quizzes/bookmarks/": {"get"},
    "/api/v1/quizzes/{quiz_id}/bookmark/": {"get", "post", "delete"},
    "/api/v1/quizzes/{quiz_id}/attempts/": {"post"},
    "/api/v1/quizzes/attempts/": {"get"},
    "/api/v1/quizzes/attempts/{attempt_id}/": {"get"},
    "/api/v1/quizzes/attempts/{attempt_id}/next-question/": {"post"},
    "/api/v1/quizzes/attempts/{attempt_id}/answers/": {"post"},
    "/api/v1/quizzes/attempts/{attempt_id}/abandon/": {"post"},
    "/api/v1/quizzes/{quiz_id}/games/": {"post"},
    "/api/v1/quizzes/games/{code}/": {"get"},
    "/api/v1/quizzes/games/{code}/join/": {"post"},
    "/api/v1/quizzes/games/{code}/sync/": {"post"},
    "/api/v1/quizzes/games/{code}/start/": {"post"},
    "/api/v1/quizzes/games/{code}/answers/": {"post"},
    "/api/v1/quizzes/games/{code}/leave/": {"post"},
    "/api/v1/quizzes/games/{code}/invitees/": {"get"},
    "/api/v1/quizzes/games/{code}/invites/": {"post"},
    "/api/v1/quizzes/games/{code}/players/{player_id}/remove/": {"post"},
    "/api/v1/quizzes/games/{code}/players/{player_id}/report-name/": {"post"},
}

PUBLIC_EXPECTED_OPERATIONS: dict[str, set[str]] = {
    "/api/v1/quizzes/{quiz_id}/": {"get"},
    "/api/v1/quizzes/question-of-the-day/": {"get"},
    "/api/v1/quizzes/question-of-the-day/answers/": {"post"},
    "/api/v1/quizzes/question-of-the-day/events/": {"post"},
}

STAFF_EXPECTED_OPERATIONS: dict[str, set[str]] = {
    "/api/v1/admin/quizzes/": {"get", "post"},
    "/api/v1/admin/quizzes/tags/": {"get", "post"},
    "/api/v1/admin/quizzes/tags/{tag_id}/": {"patch", "delete"},
    "/api/v1/admin/quizzes/questions/": {"get", "post"},
    "/api/v1/admin/quizzes/questions/{question_id}/": {"get", "patch", "delete"},
    "/api/v1/admin/quizzes/questions/{question_id}/activate/": {"post"},
    "/api/v1/admin/quizzes/questions/{question_id}/deactivate/": {"post"},
    "/api/v1/admin/quizzes/questions/{question_id}/choices/": {"post"},
    "/api/v1/admin/quizzes/questions/{question_id}/choices/{choice_id}/": {
        "patch",
        "delete",
    },
    "/api/v1/admin/quizzes/{quiz_id}/": {"get", "patch", "delete"},
    "/api/v1/admin/quizzes/{quiz_id}/publish/": {"post"},
    "/api/v1/admin/quizzes/{quiz_id}/unpublish/": {"post"},
    "/api/v1/admin/quizzes/{quiz_id}/questions/": {"post"},
    "/api/v1/admin/quizzes/{quiz_id}/questions/{question_id}/": {"delete"},
}

ALL_EXPECTED_OPERATIONS = (
    USER_EXPECTED_OPERATIONS | PUBLIC_EXPECTED_OPERATIONS | STAFF_EXPECTED_OPERATIONS
)


def _operation_methods(schema: dict, path: str) -> set[str]:
    return {m for m in schema["paths"].get(path, {}) if m in HTTP_METHODS}


def _load_schema(response) -> dict:
    return yaml.safe_load(response.content.decode("utf-8"))


@pytest.fixture
def internal_schema() -> dict:
    client = APIClient()
    client.force_authenticate(user=UserFactory())
    response = client.get("/api/v1/docs/internal/schema/")
    assert response.status_code == 200
    return _load_schema(response)


def test_expected_operation_counts():
    """The expected inventory is 14 staff, 22 user and 4 public paths."""

    assert len(USER_EXPECTED_OPERATIONS) == 22
    assert len(STAFF_EXPECTED_OPERATIONS) == 14
    assert sum(len(m) for m in USER_EXPECTED_OPERATIONS.values()) == 24
    assert sum(len(m) for m in STAFF_EXPECTED_OPERATIONS.values()) == 23
    assert sum(len(m) for m in ALL_EXPECTED_OPERATIONS.values()) == 51


def test_internal_schema_includes_every_quiz_path_with_exact_methods(
    internal_schema: dict,
):
    """Internal schema publishes each quiz path with exactly the expected methods."""

    for path, expected_methods in ALL_EXPECTED_OPERATIONS.items():
        assert path in internal_schema["paths"], path
        assert _operation_methods(internal_schema, path) == expected_methods, path


def test_internal_schema_has_no_unexpected_quiz_paths(internal_schema: dict):
    """Internal schema has no quiz path or operation beyond the 51 expected."""

    quiz_paths = {
        path
        for path in internal_schema["paths"]
        if path.startswith(("/api/v1/quizzes/", "/api/v1/admin/quizzes/"))
    }
    assert quiz_paths == set(ALL_EXPECTED_OPERATIONS)
    total = sum(len(_operation_methods(internal_schema, p)) for p in quiz_paths)
    assert total == 51


def test_user_quiz_paths_have_authenticated_scope(internal_schema: dict):
    """Learner-facing quiz operations carry the authenticated access scope."""

    for path in USER_EXPECTED_OPERATIONS:
        for method in _operation_methods(internal_schema, path):
            operation = internal_schema["paths"][path][method]
            assert operation.get("x-access-scope") == "authenticated", (path, method)


def test_staff_quiz_paths_have_staff_scope(internal_schema: dict):
    """Authoring quiz operations carry the staff access scope."""

    for path in STAFF_EXPECTED_OPERATIONS:
        for method in _operation_methods(internal_schema, path):
            operation = internal_schema["paths"][path][method]
            assert operation.get("x-access-scope") == "staff", (path, method)


def test_public_schema_has_only_the_public_quiz_paths():
    """Public schema exposes no other quiz path."""

    response = APIClient().get("/api/v1/docs/public/schema/")
    assert response.status_code == 200
    schema = _load_schema(response)

    quiz_paths = {p for p in schema["paths"] if "quizzes" in p}
    assert quiz_paths == set(PUBLIC_EXPECTED_OPERATIONS)
