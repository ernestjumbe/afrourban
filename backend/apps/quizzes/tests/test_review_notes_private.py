"""Staff-only review notes must never reach a user-facing response."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.quizzes.models import Choice, Question
from apps.quizzes.tests.factories import make_published_quiz
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/quizzes/"
MARKER = "PRIVATE-REVIEW-NOTE-7f3a"


@pytest.fixture
def quiz() -> Any:
    published = make_published_quiz()
    Question.objects.update(review_notes=MARKER)
    assert Question.objects.filter(review_notes=MARKER).exists()
    return published


def _check(response: Any, status_code: int = 200) -> dict[str, Any]:
    """Return the body after checking that the notes are not in it."""

    assert response.status_code == status_code, response.content
    body = response.content.decode()
    assert MARKER not in body
    assert "review_notes" not in body
    data: dict[str, Any] = response.json()
    return data


def test_the_marker_is_visible_to_staff(quiz):
    """Guards the other tests: the marker would be found if it leaked."""

    client = APIClient()
    client.force_authenticate(user=StaffUserFactory(is_superuser=True))

    response = client.get("/api/v1/admin/quizzes/questions/")

    assert MARKER in response.content.decode()


def test_browsing_and_a_whole_attempt_never_show_review_notes(quiz):
    client = APIClient()
    client.force_authenticate(user=UserFactory())

    _check(client.get(BASE))
    _check(client.get(f"{BASE}{quiz.pk}/"))
    _check(client.get(f"{BASE}tags/"))

    attempt = _check(client.post(f"{BASE}{quiz.pk}/attempts/", format="json"), 201)
    attempt_url = f"{BASE}attempts/{attempt['id']}/"
    _check(client.get(attempt_url))

    for _ in range(quiz.question_count):
        served = _check(client.post(f"{attempt_url}next-question/", format="json"))
        question_id = served["question"]["id"]
        choice = Choice.objects.filter(question_id=question_id).first()
        assert choice is not None
        _check(
            client.post(
                f"{attempt_url}answers/",
                {"question_id": question_id, "choice_id": choice.pk},
                format="json",
            )
        )

    finished = _check(client.get(attempt_url))
    assert finished["status"] == "completed"
    assert finished["questions"], "the review of a finished attempt must be covered"
    _check(client.get(f"{BASE}attempts/"))


def test_question_of_the_day_never_shows_review_notes(quiz):
    client = APIClient()

    question = _check(client.get(f"{BASE}question-of-the-day/"))["question"]

    _check(
        client.post(
            f"{BASE}question-of-the-day/answers/",
            {"question_id": question["id"], "choice_id": question["choices"][0]["id"]},
            format="json",
        )
    )
