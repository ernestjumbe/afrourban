"""Questions that staff choose for visitors, and the totals kept about them."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.quizzes.models import Question, SampleQuestion, SampleQuestionResult
from apps.quizzes.sample_question_services import (
    SampleQuestionTotals,
    sample_question_compare,
)
from apps.quizzes.selectors import question_of_the_day_choices
from apps.quizzes.tests.factories import (
    QuizFactory,
    QuizQuestionFactory,
    make_published_quiz,
    make_ready_question,
)

pytestmark = pytest.mark.django_db

URL = "/api/v1/quizzes/question-of-the-day/"
NOW = datetime(2027, 1, 8, 12, tzinfo=timezone.utc)
TODAY = NOW.date()
DAY = timedelta(days=1)


@pytest.fixture(autouse=True)
def now(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Set the clock everywhere these features read it."""

    def set_now(value: datetime) -> None:
        for module in ("selectors", "sample_question_services", "admin"):
            monkeypatch.setattr(f"apps.quizzes.{module}.timezone.now", lambda: value)

    set_now(NOW)
    return set_now


@pytest.fixture
def automatic() -> int:
    """A published quiz, and the ID of its question for today."""

    make_published_quiz()
    return next(iter(question_of_the_day_choices()))


def _other(question_id: int) -> Question:
    question = Question.objects.exclude(pk=question_id).first()
    assert question is not None
    return question


def _choose(question: Question, **fields: Any) -> SampleQuestion:
    return SampleQuestion.objects.create(
        **{
            "question": question,
            "starts_on": TODAY,
            "ends_on": TODAY,
            "compare": False,
            **fields,
        }
    )


def _shown_ids(times: int = 40) -> set[int]:
    return {APIClient().get(URL).json()["question"]["id"] for _ in range(times)}


def _event(question_id: int, event: str) -> int:
    return (
        APIClient()
        .post(f"{URL}events/", {"question_id": question_id, "event": event}, "json")
        .status_code
    )


def _answer(question: Question, *, right: bool = True) -> Any:
    choice = question.choices.filter(is_correct=right).first()
    assert choice is not None
    return APIClient().post(
        f"{URL}answers/", {"question_id": question.pk, "choice_id": choice.pk}, "json"
    )


def test_a_chosen_question_replaces_the_automatic_one_on_its_days(automatic, now):
    question = _other(automatic)
    _choose(question, ends_on=TODAY + DAY)

    assert _shown_ids(5) == {question.pk}
    now(NOW + DAY)
    assert _shown_ids(5) == {question.pk}
    now(NOW + 2 * DAY)
    assert question_of_the_day_choices() == {
        next(iter(question_of_the_day_choices())): False
    }


def test_comparing_gives_visitors_either_question(automatic):
    question = _other(automatic)
    _choose(question, compare=True)

    assert _shown_ids() == {question.pk, automatic}
    assert _answer(question).status_code == 200
    assert _answer(Question.objects.get(pk=automatic)).status_code == 200


def test_other_answers_stay_hidden_while_comparing(automatic):
    chosen = _other(automatic)
    _choose(chosen, compare=True)
    hidden = Question.objects.exclude(pk__in=[automatic, chosen.pk]).first()
    assert hidden is not None

    response = _answer(hidden)

    assert response.status_code == 404
    assert "correct_choice_id" not in response.json()


def test_choosing_the_automatic_question_shows_it_once(automatic):
    _choose(Question.objects.get(pk=automatic), compare=True)

    assert question_of_the_day_choices() == {automatic: True}


@pytest.mark.parametrize("why", ["inactive", "draft"])
def test_a_question_visitors_may_not_see_falls_back(automatic, why):
    if why == "inactive":
        question = _other(automatic)
        _choose(question)
        Question.objects.filter(pk=question.pk).update(is_active=False)
    else:
        question = make_ready_question()
        QuizQuestionFactory(quiz=QuizFactory(is_published=False), question=question)
        _choose(question)

    assert question.pk not in question_of_the_day_choices()
    assert len(question_of_the_day_choices()) == 1


def test_everything_is_counted_as_totals_only(automatic):
    question = Question.objects.get(pk=automatic)

    assert _event(automatic, "shown") == 204
    assert _event(automatic, "shown") == 204
    _answer(question, right=True)
    _answer(question, right=False)
    assert _event(automatic, "signed_up") == 204

    result = SampleQuestionResult.objects.get()
    assert (result.day, result.question_id, result.is_chosen) == (
        TODAY,
        automatic,
        False,
    )
    assert (result.shown, result.answered, result.correct, result.signed_up) == (
        2,
        2,
        1,
        1,
    )
    # A field about a person here would break what the privacy text promises.
    assert {field.name for field in SampleQuestionResult._meta.fields} == {
        "id",
        "day",
        "question",
        "is_chosen",
        "shown",
        "answered",
        "correct",
        "signed_up",
    }


def test_an_account_made_the_day_after_counts_and_later_does_not(automatic, now):
    _event(automatic, "shown")

    now(NOW + DAY)
    assert _event(automatic, "signed_up") == 204
    now(NOW + 2 * DAY)
    assert _event(automatic, "signed_up") == 404
    assert SampleQuestionResult.objects.get().signed_up == 1


def test_events_for_other_questions_and_bad_input_are_refused(automatic):
    other = _other(automatic).pk

    assert _event(other, "shown") == 404
    assert _event(other, "signed_up") == 404
    assert _event(automatic, "answered") == 400
    assert not SampleQuestionResult.objects.exists()


def _result(question: Question, day: Any, is_chosen: bool, shown: int, signed_up: int):
    SampleQuestionResult.objects.create(
        question=question,
        day=day,
        is_chosen=is_chosen,
        shown=shown,
        signed_up=signed_up,
    )


def test_only_days_with_both_kinds_are_compared(automatic):
    one, two = Question.objects.get(pk=automatic), _other(automatic)
    _result(one, TODAY, False, 1000, 10)
    _result(two, TODAY, True, 1000, 60)
    _result(two, TODAY - DAY, True, 9000, 0)

    comparison = sample_question_compare(SampleQuestionResult.objects.all())

    assert comparison is not None
    assert (comparison.days, comparison.chosen.shown, comparison.chosen.signed_up) == (
        1,
        1000,
        60,
    )
    assert comparison.verdict == "Chosen questions lead to more accounts."


def test_few_visits_give_no_verdict(automatic):
    _result(Question.objects.get(pk=automatic), TODAY, False, 20, 1)
    _result(_other(automatic), TODAY, True, 20, 3)

    comparison = sample_question_compare(SampleQuestionResult.objects.all())

    assert comparison is not None
    assert comparison.verdict.startswith("Too early")


def test_rates_survive_no_visits_and_lost_counts():
    assert SampleQuestionTotals("x", 0, 0, 0).sign_up_range is None
    low, high = SampleQuestionTotals("x", 1, 2, 3).sign_up_range or (0, 0)
    assert 0 <= low <= high <= 100


@pytest.fixture
def staff(client):
    client.force_login(
        get_user_model().objects.create_superuser(
            email="staff@example.com", password="pass-12345", username="staff"
        )
    )
    return client


def _save(staff, question: Question, ends_on: Any = TODAY) -> Any:
    return staff.post(
        reverse("admin:quizzes_samplequestion_add"),
        {
            "question": question.pk,
            "starts_on": TODAY,
            "ends_on": ends_on,
            "compare": "on",
            "note": "",
        },
    )


def test_staff_choose_a_question_in_the_admin(staff, automatic):
    question = _other(automatic)

    assert _save(staff, question, TODAY - DAY).status_code == 200
    assert _save(staff, make_ready_question()).status_code == 200
    assert not SampleQuestion.objects.exists()

    assert _save(staff, question).status_code == 302
    assert question_of_the_day_choices()[question.pk] is True
    page = staff.get(reverse("admin:quizzes_samplequestion_changelist"))
    assert b"Shown" in page.content


def test_results_page_compares_and_cannot_be_changed(staff, automatic):
    url = reverse("admin:quizzes_samplequestionresult_changelist")
    assert b"No day in this list has both kinds" in staff.get(url).content

    _result(Question.objects.get(pk=automatic), TODAY, False, 1000, 10)
    _result(_other(automatic), TODAY, True, 1000, 60)
    page = staff.get(url).content.decode()

    assert "Chosen questions lead to more accounts." in page
    assert "6.0" in page
    assert (
        staff.get(reverse("admin:quizzes_samplequestionresult_add")).status_code == 403
    )
