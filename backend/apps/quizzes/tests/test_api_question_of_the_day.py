"""API tests for the public question of the day."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.quizzes.models import Question, QuizAttempt
from apps.quizzes.tests.factories import (
    QuizFactory,
    QuizQuestionFactory,
    make_published_quiz,
    make_question_image,
    make_ready_question,
)

pytestmark = pytest.mark.django_db

URL = "/api/v1/quizzes/question-of-the-day/"
ANSWER_URL = f"{URL}answers/"
DAY = datetime(2026, 12, 25, 0, 30, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def now(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Set the clock the selector reads."""

    def set_now(value: datetime) -> None:
        monkeypatch.setattr("apps.quizzes.selectors.timezone.now", lambda: value)

    set_now(DAY)
    return set_now


def _today() -> dict[str, Any]:
    response = APIClient().get(URL)
    assert response.status_code == 200
    data: dict[str, Any] = response.json()
    return data


def _answer(question_id: int, choice_id: int) -> Any:
    return APIClient().post(
        ANSWER_URL,
        {"question_id": question_id, "choice_id": choice_id},
        format="json",
    )


def test_anyone_gets_a_question_without_its_answer():
    quiz = make_published_quiz()

    data = _today()

    assert data["quiz"]["id"] == quiz.pk
    assert set(data["question"]) == {
        "id",
        "text",
        "choices",
        "image_url",
        "image_small_url",
        "image_description",
    }
    assert data["question"]["image_url"] is None
    choices = data["question"]["choices"]
    assert len(choices) == 4
    assert all(set(choice) == {"id", "text", "image_url", "image_small_url"} for choice in choices)


def test_question_stays_all_day_and_changes_the_next(now):
    make_published_quiz()
    first = _today()["question"]["id"]

    now(DAY + timedelta(hours=23))
    assert _today()["question"]["id"] == first

    now(DAY + timedelta(days=1))
    assert _today()["question"]["id"] != first


def test_only_active_questions_of_published_quizzes_are_used(now):
    draft = QuizFactory(is_published=False)
    QuizQuestionFactory(quiz=draft, question=make_ready_question())
    published = QuizFactory(is_published=True)
    QuizQuestionFactory(quiz=published, question=make_ready_question(active=False))
    make_ready_question()

    assert APIClient().get(URL).status_code == 404

    shown = make_ready_question()
    QuizQuestionFactory(quiz=draft, question=shown)
    QuizQuestionFactory(quiz=published, question=shown)

    for days in range(3):
        now(DAY + timedelta(days=days))
        data = _today()
        assert data["question"]["id"] == shown.pk
        assert data["quiz"]["id"] == published.pk


def test_answer_says_whether_it_was_right_and_saves_nothing():
    make_published_quiz()
    question = Question.objects.get(pk=_today()["question"]["id"])
    right = question.choices.get(is_correct=True).pk
    wrong = question.choices.filter(is_correct=False).values_list("pk", flat=True)[0]

    assert _answer(question.pk, right).json() == {
        "is_correct": True,
        "correct_choice_id": right,
        "image_credit": None,
    }
    assert _answer(question.pk, wrong).json() == {
        "is_correct": False,
        "correct_choice_id": right,
        "image_credit": None,
    }
    assert not QuizAttempt.objects.exists()


def test_answers_to_other_questions_stay_hidden():
    make_published_quiz()
    today = _today()["question"]["id"]
    other = Question.objects.exclude(pk=today).first()
    assert other is not None
    choice_id = other.choices.values_list("pk", flat=True)[0]

    response = _answer(other.pk, choice_id)
    assert response.status_code == 404
    assert "correct_choice_id" not in response.json()

    response = _answer(today, choice_id)
    assert response.status_code == 400
    assert "correct_choice_id" not in response.json()


def test_invalid_body_is_rejected():
    make_published_quiz()

    assert APIClient().post(ANSWER_URL, {}, format="json").status_code == 400


@pytest.mark.usefixtures("image_folders")
def test_the_image_comes_first_and_its_credit_after_an_answer():
    make_published_quiz().questions.update(**make_question_image())

    response = APIClient().get(URL)

    question = response.json()["question"]
    image = Question.objects.get(pk=question["id"]).image.name
    assert question["image_url"] == f"http://testserver/media/{image}"
    assert question["image_description"] == "A tower beside a river"
    assert b"Ama Mensah" not in response.content

    answer = _answer(question["id"], question["choices"][0]["id"])
    assert answer.json()["image_credit"] == "Photo: Ama Mensah"
    assert b"Ama Mensah" not in _answer(question["id"], 999_999).content
