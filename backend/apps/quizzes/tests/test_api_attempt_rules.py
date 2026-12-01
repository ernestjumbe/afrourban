"""Attempt rule API tests (FR-24..FR-37, FR-40)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
)
from apps.quizzes.tests.factories import make_published_quiz
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

BASE_URL = "/api/v1/quizzes/"
LIST_URL = f"{BASE_URL}attempts/"
FORBIDDEN_KEYS = {"is_correct", "correct_choice_id"}
RESULT_KEYS = ("questions", "correct_count", "score_percent")


def _start_url(quiz_id: int) -> str:
    return f"{BASE_URL}{quiz_id}/attempts/"


def _detail_url(attempt_id: int) -> str:
    return f"{LIST_URL}{attempt_id}/"


def _next_url(attempt_id: int) -> str:
    return f"{LIST_URL}{attempt_id}/next-question/"


def _answer_url(attempt_id: int) -> str:
    return f"{LIST_URL}{attempt_id}/answers/"


def _abandon_url(attempt_id: int) -> str:
    return f"{LIST_URL}{attempt_id}/abandon/"


def _client(user: Any = None) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user if user is not None else UserFactory())
    return client


def _start(client: APIClient, quiz: Quiz) -> Any:
    return client.post(_start_url(quiz.pk), format="json")


def _start_ok(client: APIClient, quiz: Quiz) -> dict[str, Any]:
    response = _start(client, quiz)
    assert response.status_code == 201, response.json()
    return response.json()  # type: ignore[no-any-return]


def _serve(client: APIClient, attempt_id: int) -> Any:
    return client.post(_next_url(attempt_id), format="json")


def _answer(
    client: APIClient, attempt_id: int, *, question_id: int, choice_id: int
) -> Any:
    return client.post(
        _answer_url(attempt_id),
        {"question_id": question_id, "choice_id": choice_id},
        format="json",
    )


def _serve_ok(client: APIClient, attempt_id: int) -> dict[str, Any]:
    response = _serve(client, attempt_id)
    assert response.status_code == 200, response.json()
    return response.json()  # type: ignore[no-any-return]


def _answer_served(client: APIClient, attempt_id: int, served: dict[str, Any]) -> Any:
    question = served["question"]
    return _answer(
        client,
        attempt_id,
        question_id=question["id"],
        choice_id=question["choices"][0]["id"],
    )


def _complete(client: APIClient, attempt_id: int) -> None:
    for _ in range(50):
        served = _serve_ok(client, attempt_id)
        answered = _answer_served(client, attempt_id, served)
        assert answered.status_code == 200
        if answered.json()["status"] == "completed":
            return
    raise AssertionError("attempt did not complete")


def _question_order(attempt_id: int) -> list[int]:
    return list(
        QuizAttemptQuestion.objects.filter(attempt_id=attempt_id)
        .order_by("position")
        .values_list("question_id", flat=True)
    )


def _expire_question(attempt_id: int, question_id: int, *, seconds_past: int) -> None:
    QuizAttemptQuestion.objects.filter(
        attempt_id=attempt_id, question_id=question_id
    ).update(deadline_at=timezone.now() - timedelta(seconds=seconds_past))


def _status(attempt_id: int) -> str:
    return QuizAttempt.objects.get(pk=attempt_id).status


def _walk(value: Any):
    """Yield every dict in a JSON structure."""

    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _assert_no_leak(payload: Any) -> None:
    for node in _walk(payload):
        assert not FORBIDDEN_KEYS & node.keys(), node
        if "correct_count" in node or "score_percent" in node:
            for key in RESULT_KEYS:
                assert node.get(key) is None, (key, node)


# Starting (FR-24..FR-26)


def test_start_unpublished_quiz_returns_404():
    quiz = make_published_quiz()
    Quiz.objects.filter(pk=quiz.pk).update(is_published=False)

    response = _start(_client(), quiz)

    assert response.status_code == 404
    assert QuizAttempt.objects.count() == 0


def test_start_unknown_quiz_returns_404():
    assert _client().post(_start_url(999999)).status_code == 404


def test_start_with_too_small_active_pool_returns_409_quiz_unavailable():
    quiz = make_published_quiz(question_count=3, pool_size=4)
    question = Question.objects.filter(quizzes=quiz).first()
    assert question is not None
    Question.objects.filter(pk=question.pk).update(is_active=False)

    response = _start(_client(), quiz)

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "quiz_unavailable"
    assert body["status"] == 409
    assert QuizAttempt.objects.count() == 0


def test_start_reports_no_abandoned_attempt_on_first_start():
    quiz = make_published_quiz()

    data = _start_ok(_client(), quiz)

    assert data["status"] == "in_progress"
    assert data["abandoned_attempt_id"] is None
    assert data["total_questions"] == quiz.question_count


def test_start_again_abandons_in_progress_attempt():
    quiz = make_published_quiz()
    client = _client()
    first = _start_ok(client, quiz)

    second = _start_ok(client, quiz)

    assert second["abandoned_attempt_id"] == first["id"]
    assert second["id"] != first["id"]
    assert _status(first["id"]) == AttemptStatus.ABANDONED
    in_progress = QuizAttempt.objects.filter(
        quiz=quiz, status=AttemptStatus.IN_PROGRESS
    )
    assert [attempt.pk for attempt in in_progress] == [second["id"]]


def test_restart_keeps_question_set_with_different_order_every_time():
    quiz = make_published_quiz(question_count=3, pool_size=8)
    client = _client()
    previous_id = _start_ok(client, quiz)["id"]
    previous = _question_order(previous_id)

    for _ in range(8):
        current_id = _start_ok(client, quiz)["id"]
        current = _question_order(current_id)

        assert set(current) == set(previous)
        assert current != previous
        previous = current


def test_start_after_abandon_endpoint_reuses_set_in_new_order():
    quiz = make_published_quiz(question_count=3, pool_size=8)
    client = _client()
    first_id = _start_ok(client, quiz)["id"]
    assert client.post(_abandon_url(first_id)).status_code == 200

    second = _start_ok(client, quiz)

    assert second["abandoned_attempt_id"] is None
    assert set(_question_order(second["id"])) == set(_question_order(first_id))
    assert _question_order(second["id"]) != _question_order(first_id)


def test_start_after_completion_draws_fresh_sets_with_new_order():
    quiz = make_published_quiz(question_count=3, pool_size=30)
    client = _client()
    previous_id = _start_ok(client, quiz)["id"]
    _complete(client, previous_id)
    assert _status(previous_id) == AttemptStatus.COMPLETED

    sets = {frozenset(_question_order(previous_id))}
    for _ in range(5):
        current_id = _start_ok(client, quiz)["id"]
        assert _question_order(current_id) != _question_order(previous_id)
        sets.add(frozenset(_question_order(current_id)))
        _complete(client, current_id)
        previous_id = current_id

    # With 4060 possible sets, six identical draws are practically impossible.
    assert len(sets) > 1


# Answers and deadlines (FR-30..FR-32, FR-36)


def test_answer_after_deadline_and_grace_is_timed_out():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    question_id = served["question"]["id"]
    _expire_question(attempt_id, question_id, seconds_past=60)

    response = _answer_served(client, attempt_id, served)

    assert response.status_code == 200
    body = response.json()
    assert body["result"] == "timed_out"
    assert body["resolved_count"] == 1
    item = QuizAttemptQuestion.objects.get(
        attempt_id=attempt_id, question_id=question_id
    )
    assert item.selected_choice is None
    assert item.outcome == AttemptQuestionOutcome.TIMED_OUT
    assert item.outcome != AttemptQuestionOutcome.CORRECT


def test_answer_inside_grace_period_is_recorded(settings):
    settings.QUIZZES_ANSWER_GRACE_SECONDS = 30
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    question_id = served["question"]["id"]
    _expire_question(attempt_id, question_id, seconds_past=5)

    response = _answer_served(client, attempt_id, served)

    assert response.status_code == 200
    assert response.json()["result"] == "recorded"
    item = QuizAttemptQuestion.objects.get(
        attempt_id=attempt_id, question_id=question_id
    )
    assert item.selected_choice_id == served["question"]["choices"][0]["id"]


def test_answer_past_grace_period_is_timed_out_when_grace_is_small(settings):
    settings.QUIZZES_ANSWER_GRACE_SECONDS = 1
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    _expire_question(attempt_id, served["question"]["id"], seconds_past=5)

    response = _answer_served(client, attempt_id, served)

    assert response.json()["result"] == "timed_out"


def test_missed_deadline_does_not_abandon_attempt():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    first = _serve_ok(client, attempt_id)
    _expire_question(attempt_id, first["question"]["id"], seconds_past=60)

    second = _serve_ok(client, attempt_id)

    assert second["status"] == "in_progress"
    assert second["position"] == 2
    assert second["question"]["id"] != first["question"]["id"]
    assert _status(attempt_id) == AttemptStatus.IN_PROGRESS
    detail = client.get(_detail_url(attempt_id)).json()
    assert detail["status"] == "in_progress"
    assert detail["resolved_count"] == 1
    # The timed-out question can no longer be answered.
    stale = _answer_served(client, attempt_id, first)
    assert stale.status_code == 409
    assert stale.json()["code"] == "not_current_question"


def test_all_questions_timed_out_still_lets_attempt_continue_until_touched():
    quiz = make_published_quiz(question_count=2, pool_size=4)
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    first = _serve_ok(client, attempt_id)
    _expire_question(attempt_id, first["question"]["id"], seconds_past=60)
    second = _serve_ok(client, attempt_id)
    _expire_question(attempt_id, second["question"]["id"], seconds_past=60)

    assert _status(attempt_id) == AttemptStatus.IN_PROGRESS
    final = _serve_ok(client, attempt_id)

    assert final["question"] is None
    assert final["status"] == "completed"
    assert QuizAttempt.objects.get(pk=attempt_id).correct_count == 0


# State conflicts and validation (FR-30, FR-35)


def test_answer_for_other_question_returns_409_not_current_question():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    other_id = next(
        question_id
        for question_id in _question_order(attempt_id)
        if question_id != served["question"]["id"]
    )
    other_choice = Choice.objects.filter(question_id=other_id).first()
    assert other_choice is not None

    response = _answer(
        client, attempt_id, question_id=other_id, choice_id=other_choice.pk
    )

    assert response.status_code == 409
    assert response.json()["code"] == "not_current_question"
    assert _status(attempt_id) == AttemptStatus.IN_PROGRESS


def test_answer_before_next_question_returns_409_no_question_served():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    question_id = _question_order(attempt_id)[0]
    choice = Choice.objects.filter(question_id=question_id).first()
    assert choice is not None

    response = _answer(client, attempt_id, question_id=question_id, choice_id=choice.pk)

    assert response.status_code == 409
    assert response.json()["code"] == "no_question_served"


def test_choice_from_another_question_returns_400():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    foreign = Choice.objects.exclude(question_id=served["question"]["id"]).first()
    assert foreign is not None

    response = _answer(
        client,
        attempt_id,
        question_id=served["question"]["id"],
        choice_id=foreign.pk,
    )

    assert response.status_code == 400
    item = QuizAttemptQuestion.objects.get(
        attempt_id=attempt_id, question_id=served["question"]["id"]
    )
    assert item.outcome == AttemptQuestionOutcome.PENDING


def _finished_attempt(client: APIClient, quiz: Quiz, how: str) -> int:
    attempt_id = _start_ok(client, quiz)["id"]
    if how == "completed":
        _complete(client, attempt_id)
        assert _status(attempt_id) == AttemptStatus.COMPLETED
    else:
        assert client.post(_abandon_url(attempt_id)).status_code == 200
    return attempt_id


@pytest.mark.parametrize("how", ["completed", "abandoned"])
def test_finished_attempt_rejects_next_question_answer_and_abandon(how):
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _finished_attempt(client, quiz, how)
    question_id = _question_order(attempt_id)[0]
    choice = Choice.objects.filter(question_id=question_id).first()
    assert choice is not None

    responses = [
        _serve(client, attempt_id),
        _answer(client, attempt_id, question_id=question_id, choice_id=choice.pk),
        client.post(_abandon_url(attempt_id)),
    ]

    for response in responses:
        assert response.status_code == 409
        assert response.json()["code"] == "attempt_not_in_progress"
    assert _status(attempt_id) == how


def test_abandon_returns_200_and_marks_attempt_abandoned():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]

    response = client.post(_abandon_url(attempt_id))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == attempt_id
    assert body["status"] == "abandoned"
    assert body["ended_at"] is not None
    assert _status(attempt_id) == AttemptStatus.ABANDONED


# Ownership and authentication (FR-37, FR-42)


def test_other_users_attempt_returns_404_on_every_attempt_endpoint():
    quiz = make_published_quiz()
    owner = _client()
    attempt_id = _start_ok(owner, quiz)["id"]
    served = _serve_ok(owner, attempt_id)
    intruder = _client()

    responses = [
        intruder.get(_detail_url(attempt_id)),
        _serve(intruder, attempt_id),
        _answer_served(intruder, attempt_id, served),
        intruder.post(_abandon_url(attempt_id)),
    ]

    assert [response.status_code for response in responses] == [404] * 4
    assert _status(attempt_id) == AttemptStatus.IN_PROGRESS
    assert intruder.get(LIST_URL).json()["results"] == []


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "start"),
        ("get", "list"),
        ("get", "detail"),
        ("post", "next"),
        ("post", "answer"),
        ("post", "abandon"),
    ],
)
def test_anonymous_requests_return_401(method, path):
    urls = {
        "start": _start_url(1),
        "list": LIST_URL,
        "detail": _detail_url(1),
        "next": _next_url(1),
        "answer": _answer_url(1),
        "abandon": _abandon_url(1),
    }

    response = getattr(APIClient(), method)(urls[path], format="json")

    assert response.status_code == 401


# No answer leakage (FR-40)


def test_in_progress_attempt_responses_never_leak_answers():
    quiz = make_published_quiz()
    client = _client()

    start = client.post(_start_url(quiz.pk), format="json")
    assert start.status_code == 201
    # Restart so the start response also carries abandoned_attempt_id.
    restart = client.post(_start_url(quiz.pk), format="json")
    assert restart.status_code == 201
    attempt_id = restart.json()["id"]

    served = client.post(_next_url(attempt_id), format="json")
    assert served.status_code == 200
    answered = _answer_served(client, attempt_id, served.json())
    assert answered.status_code == 200
    served_again = client.post(_next_url(attempt_id), format="json")
    assert served_again.status_code == 200
    detail = client.get(_detail_url(attempt_id))
    listing = client.get(LIST_URL)
    assert detail.status_code == listing.status_code == 200

    assert detail.json()["status"] == "in_progress"
    for response in (start, restart, served, answered, served_again, detail, listing):
        _assert_no_leak(response.json())
    for key in RESULT_KEYS:
        assert detail.json().get(key) is None
        assert restart.json().get(key) is None


def test_abandoned_attempt_responses_never_leak_answers():
    quiz = make_published_quiz()
    client = _client()
    attempt_id = _start_ok(client, quiz)["id"]
    served = _serve_ok(client, attempt_id)
    answered = _answer_served(client, attempt_id, served)
    assert answered.status_code == 200
    _serve_ok(client, attempt_id)

    abandoned = client.post(_abandon_url(attempt_id))
    assert abandoned.status_code == 200
    detail = client.get(_detail_url(attempt_id))
    listing = client.get(f"{LIST_URL}?status=abandoned")
    restart = client.post(_start_url(quiz.pk), format="json")
    assert detail.status_code == listing.status_code == 200
    assert restart.status_code == 201

    assert detail.json()["status"] == "abandoned"
    assert listing.json()["results"][0]["id"] == attempt_id
    for response in (abandoned, detail, listing, restart):
        _assert_no_leak(response.json())
    for key in RESULT_KEYS:
        assert abandoned.json().get(key) is None
        assert detail.json().get(key) is None
