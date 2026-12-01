"""Permission matrix tests for the staff quiz authoring API (FR-19, FR-20)."""

from __future__ import annotations

from typing import Any, NamedTuple

import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient

from apps.quizzes.tests.factories import (
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TextChoiceFactory,
    make_ready_question,
)
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/admin/quizzes/"


class Operation(NamedTuple):
    method: str
    path: str
    permission: str
    body: dict[str, Any] | None = None


OPERATIONS = [
    Operation("GET", "tags/", "view_tag"),
    Operation("POST", "tags/", "add_tag", {"name": "Perm Tag"}),
    Operation("PATCH", "tags/{tag}/", "change_tag", {"name": "Renamed"}),
    Operation("DELETE", "tags/{tag}/", "delete_tag"),
    Operation("GET", "questions/", "view_question"),
    Operation(
        "POST",
        "questions/",
        "add_question",
        {"text": "New question?", "time_limit_seconds": 30, "tag_ids": []},
    ),
    Operation("GET", "questions/{question}/", "view_question"),
    Operation("PATCH", "questions/{question}/", "change_question", {"text": "Edited?"}),
    Operation("DELETE", "questions/{question}/", "delete_question"),
    Operation("POST", "questions/{question}/activate/", "change_question"),
    Operation("POST", "questions/{question}/deactivate/", "change_question"),
    Operation(
        "POST",
        "questions/{question}/choices/",
        "add_choice",
        {"text": "A choice", "is_correct": False, "position": 9},
    ),
    Operation(
        "PATCH",
        "questions/{question}/choices/{choice}/",
        "change_choice",
        {"text": "Edited choice"},
    ),
    Operation("DELETE", "questions/{question}/choices/{choice}/", "delete_choice"),
    Operation("GET", "", "view_quiz"),
    Operation(
        "POST",
        "",
        "add_quiz",
        {"title": "New quiz", "difficulty": "easy", "question_count": 3},
    ),
    Operation("GET", "{quiz}/", "view_quiz"),
    Operation("PATCH", "{quiz}/", "change_quiz", {"title": "Retitled"}),
    Operation("DELETE", "{quiz}/", "delete_quiz"),
    Operation("POST", "{quiz}/publish/", "change_quiz"),
    Operation("POST", "{quiz}/unpublish/", "change_quiz"),
    Operation(
        "POST", "{quiz}/questions/", "change_quiz", {"question_ids": ["{question}"]}
    ),
    Operation("DELETE", "{quiz}/questions/{pooled}/", "change_quiz"),
]


def _operation_id(operation: Operation) -> str:
    return f"{operation.method} {operation.path or '<root>'}"


ALL_OPERATIONS = pytest.mark.parametrize("operation", OPERATIONS, ids=_operation_id)

DIFFERENT_PERMISSION = {
    "view_tag": "view_quiz",
    "add_tag": "view_tag",
    "change_tag": "view_tag",
    "delete_tag": "view_tag",
    "view_question": "view_quiz",
    "add_question": "view_question",
    "change_question": "view_question",
    "delete_question": "view_question",
    "add_choice": "view_choice",
    "change_choice": "view_choice",
    "delete_choice": "view_choice",
    "view_quiz": "view_tag",
    "add_quiz": "view_quiz",
    "change_quiz": "view_quiz",
    "delete_quiz": "view_quiz",
}


@pytest.fixture
def ids() -> dict[str, int]:
    """Create one object of each kind so permitted calls reach the view."""

    tag = TagFactory()
    question = make_ready_question(active=False)
    choice = TextChoiceFactory(question=question, text="Extra", position=7)
    quiz = QuizFactory()
    pooled = make_ready_question()
    QuizQuestionFactory(quiz=quiz, question=pooled)
    return {
        "tag": tag.pk,
        "question": question.pk,
        "choice": choice.pk,
        "quiz": quiz.pk,
        "pooled": pooled.pk,
    }


def _grant(user: Any, *codenames: str) -> Any:
    for codename in codenames:
        user.user_permissions.add(
            Permission.objects.get(content_type__app_label="quizzes", codename=codename)
        )
    # Re-fetch so the per-instance permission cache is not reused.
    return type(user).objects.get(pk=user.pk)


def _call(operation: Operation, ids: dict[str, int], user: Any | None = None) -> int:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    path = BASE + operation.path.format(**ids)
    kwargs: dict[str, Any] = {}
    if operation.body is not None:
        body = {
            key: (
                [int(ids[item.strip("{}")]) for item in value]
                if isinstance(value, list) and value and isinstance(value[0], str)
                else value
            )
            for key, value in operation.body.items()
        }
        kwargs = {"data": body, "format": "json"}
    response = client.generic(operation.method, path, **kwargs)
    return response.status_code


def test_table_covers_all_staff_operations():
    assert len(OPERATIONS) == 23
    assert len({(op.method, op.path) for op in OPERATIONS}) == 23


@ALL_OPERATIONS
def test_anonymous_gets_401(operation, ids):
    assert _call(operation, ids) == 401


@ALL_OPERATIONS
def test_non_staff_user_gets_403(operation, ids):
    user = UserFactory()

    assert _call(operation, ids, user) == 403


@ALL_OPERATIONS
def test_staff_without_permission_gets_403(operation, ids):
    staff = StaffUserFactory()

    assert _call(operation, ids, staff) == 403


@ALL_OPERATIONS
def test_staff_with_listed_permission_is_authorized(operation, ids):
    staff = _grant(StaffUserFactory(), operation.permission)

    assert _call(operation, ids, staff) not in (401, 403)


@ALL_OPERATIONS
def test_non_staff_with_permission_gets_403(operation, ids):
    user = _grant(UserFactory(), operation.permission)

    assert _call(operation, ids, user) == 403


@ALL_OPERATIONS
def test_staff_with_different_permission_gets_403(operation, ids):
    staff = _grant(StaffUserFactory(), DIFFERENT_PERMISSION[operation.permission])

    assert _call(operation, ids, staff) == 403


@ALL_OPERATIONS
def test_superuser_is_authorized(operation, ids):
    superuser = StaffUserFactory(is_superuser=True)

    assert _call(operation, ids, superuser) not in (401, 403)


@pytest.mark.parametrize("path", ["tags/", "questions/", ""])
def test_unmapped_method_on_collection_fails_closed(path, ids):
    staff = StaffUserFactory()
    client = APIClient()
    client.force_authenticate(user=staff)

    response = client.delete(BASE + path)

    assert response.status_code in (403, 405)


def test_unmapped_method_is_denied_even_with_all_mapped_permissions(ids):
    staff = _grant(StaffUserFactory(), "view_tag", "add_tag")
    client = APIClient()
    client.force_authenticate(user=staff)

    response = client.delete(BASE + "tags/")

    assert response.status_code in (403, 405)
