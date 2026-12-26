"""Versioned routing tests for quizzes."""

import pytest
from django.urls import resolve, reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

# (method, route name, kwargs) for all 18 user operations.
USER_OPERATIONS: list[tuple[str, str, dict[str, int | str]]] = [
    ("GET", "quizzes:quiz-list", {}),
    ("GET", "quizzes:tag-list", {}),
    ("GET", "quizzes:quiz-detail", {"quiz_id": 1}),
    ("POST", "quizzes:quiz-attempt-start", {"quiz_id": 1}),
    ("GET", "quizzes:attempt-list", {}),
    ("GET", "quizzes:attempt-detail", {"attempt_id": 1}),
    ("POST", "quizzes:attempt-next-question", {"attempt_id": 1}),
    ("POST", "quizzes:attempt-answer", {"attempt_id": 1}),
    ("POST", "quizzes:attempt-abandon", {"attempt_id": 1}),
    ("POST", "quizzes:game-create", {"quiz_id": 1}),
    ("GET", "quizzes:game-detail", {"code": "K7MPQ4"}),
    ("POST", "quizzes:game-join", {"code": "K7MPQ4"}),
    ("POST", "quizzes:game-sync", {"code": "K7MPQ4"}),
    ("POST", "quizzes:game-start", {"code": "K7MPQ4"}),
    ("POST", "quizzes:game-answer", {"code": "K7MPQ4"}),
    ("POST", "quizzes:game-leave", {"code": "K7MPQ4"}),
    (
        "POST",
        "quizzes:game-player-remove",
        {"code": "K7MPQ4", "player_id": 1},
    ),
    (
        "POST",
        "quizzes:game-player-report-name",
        {"code": "K7MPQ4", "player_id": 1},
    ),
]

# (method, route name, kwargs) for all 23 staff operations.
ADMIN_OPERATIONS: list[tuple[str, str, dict[str, int]]] = [
    ("GET", "admin-quizzes:admin-tag-list", {}),
    ("POST", "admin-quizzes:admin-tag-list", {}),
    ("PATCH", "admin-quizzes:admin-tag-detail", {"tag_id": 1}),
    ("DELETE", "admin-quizzes:admin-tag-detail", {"tag_id": 1}),
    ("GET", "admin-quizzes:admin-question-list", {}),
    ("POST", "admin-quizzes:admin-question-list", {}),
    ("GET", "admin-quizzes:admin-question-detail", {"question_id": 1}),
    ("PATCH", "admin-quizzes:admin-question-detail", {"question_id": 1}),
    ("DELETE", "admin-quizzes:admin-question-detail", {"question_id": 1}),
    ("POST", "admin-quizzes:admin-question-activate", {"question_id": 1}),
    ("POST", "admin-quizzes:admin-question-deactivate", {"question_id": 1}),
    ("POST", "admin-quizzes:admin-choice-list", {"question_id": 1}),
    (
        "PATCH",
        "admin-quizzes:admin-choice-detail",
        {"question_id": 1, "choice_id": 1},
    ),
    (
        "DELETE",
        "admin-quizzes:admin-choice-detail",
        {"question_id": 1, "choice_id": 1},
    ),
    ("GET", "admin-quizzes:admin-quiz-list", {}),
    ("POST", "admin-quizzes:admin-quiz-list", {}),
    ("GET", "admin-quizzes:admin-quiz-detail", {"quiz_id": 1}),
    ("PATCH", "admin-quizzes:admin-quiz-detail", {"quiz_id": 1}),
    ("DELETE", "admin-quizzes:admin-quiz-detail", {"quiz_id": 1}),
    ("POST", "admin-quizzes:admin-quiz-publish", {"quiz_id": 1}),
    ("POST", "admin-quizzes:admin-quiz-unpublish", {"quiz_id": 1}),
    ("POST", "admin-quizzes:admin-quiz-question-list", {"quiz_id": 1}),
    (
        "DELETE",
        "admin-quizzes:admin-quiz-question-detail",
        {"quiz_id": 1, "question_id": 1},
    ),
]

ALL_OPERATIONS = USER_OPERATIONS + ADMIN_OPERATIONS

# Anyone can see what a published quiz is.
PUBLIC_ROUTE = "quizzes:quiz-detail"


def _v1_path(name: str, kwargs: dict[str, int]) -> str:
    return reverse(f"quizzes-v1:{name}", kwargs=kwargs)


def _call(client: APIClient, method: str, path: str):
    method = method.upper()
    if method == "GET":
        return client.get(path)
    if method == "POST":
        return client.post(path, {}, format="json")
    if method == "PATCH":
        return client.patch(path, {}, format="json")
    if method == "DELETE":
        return client.delete(path)
    raise ValueError(f"Unsupported method: {method}")


def test_operation_inventory_totals_41():
    """The quiz API exposes 9 user and 23 staff operations."""

    assert len(USER_OPERATIONS) == 18
    assert len(ADMIN_OPERATIONS) == 23
    assert len(ALL_OPERATIONS) == 41


@pytest.mark.parametrize(("method", "name", "kwargs"), ALL_OPERATIONS)
def test_quiz_routes_reverse_under_api_v1(method: str, name: str, kwargs: dict):
    """Every route name exists in the versioned namespace and resolves back."""

    path = _v1_path(name, kwargs)

    assert path.startswith("/api/v1/")
    match = resolve(path)
    assert match.namespaces[0] == "quizzes-v1"
    assert match.view_name == f"quizzes-v1:{name}"


@pytest.mark.parametrize(
    ("method", "name", "kwargs"),
    [operation for operation in ALL_OPERATIONS if operation[1] != PUBLIC_ROUTE],
)
def test_quiz_api_v1_routes_are_registered(method: str, name: str, kwargs: dict):
    """Every quiz operation but the public one needs authentication."""

    response = _call(APIClient(), method, _v1_path(name, kwargs))

    assert response.status_code not in {404, 405}
    assert response.status_code == 401


@pytest.mark.parametrize(("method", "name", "kwargs"), ALL_OPERATIONS)
def test_legacy_unversioned_quiz_routes_are_rejected(
    method: str, name: str, kwargs: dict
):
    """Quizzes are available only through the versioned API namespace."""

    legacy_path = _v1_path(name, kwargs).replace("/api/v1/", "/api/", 1)

    response = _call(APIClient(), method, legacy_path)

    assert response.status_code == 404
