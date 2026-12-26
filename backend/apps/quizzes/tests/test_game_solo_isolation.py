"""Tests that multiplayer games leave solo quizzes alone (FR-35, FR-42 to FR-44)."""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import timedelta
from typing import Any, cast

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from structlog.testing import capture_logs

from apps.quizzes.exceptions import Conflict
from apps.quizzes.models import (
    AttemptStatus,
    Quiz,
    QuizAttempt,
    QuizGame,
)
from apps.quizzes.selectors import (
    attempt_get_for_user,
    attempt_get_latest_for_user,
    attempt_list_for_user,
    quiz_list,
    quiz_list_with_progress,
)
from apps.quizzes.services import (
    attempt_abandon,
    attempt_answer,
    attempt_serve_next_question,
    attempt_start,
    quiz_delete,
)
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    make_game_finished,
    make_game_lobby,
    make_game_playing,
    make_published_quiz,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _user() -> CustomUser:
    return cast(CustomUser, UserFactory())


def _host(game: QuizGame) -> CustomUser:
    assert game.host is not None
    return game.host


def _host_attempt(game: QuizGame) -> QuizAttempt:
    return QuizAttempt.objects.get(game=game, user=game.host)


def _set_status(attempt: QuizAttempt, status: str) -> None:
    attempt.status = status
    attempt.save(update_fields=["status"])


def _snapshot(attempt: QuizAttempt) -> tuple[Any, ...]:
    """Everything the solo services could change on an attempt."""

    attempt.refresh_from_db()
    return (
        attempt.status,
        attempt.ended_at,
        attempt.correct_count,
        list(
            attempt.attempt_questions.order_by("position").values_list(
                "question_id",
                "outcome",
                "served_at",
                "deadline_at",
                "answered_at",
                "selected_choice_id",
            )
        ),
    )


def _question_ids(attempt: QuizAttempt) -> list[int]:
    return list(
        attempt.attempt_questions.order_by("position").values_list(
            "question_id", flat=True
        )
    )


def _with_progress(*, user: CustomUser, quiz: Quiz) -> Any:
    return quiz_list_with_progress(
        queryset=quiz_list(published_only=True), user=user
    ).get(pk=quiz.pk)


def _serve(user: CustomUser, attempt: QuizAttempt) -> Any:
    return attempt_serve_next_question(user=user, attempt_id=attempt.pk)


def _answer(user: CustomUser, attempt: QuizAttempt) -> Any:
    """Answer the open question with a valid choice, so only the game stops it."""

    first = attempt.attempt_questions.order_by("position")[0]
    choice = first.question.choices.order_by("position")[0]
    return attempt_answer(
        user=user,
        attempt_id=attempt.pk,
        question_id=first.question_id,
        choice_id=choice.pk,
    )


def _abandon(user: CustomUser, attempt: QuizAttempt) -> Any:
    return attempt_abandon(user=user, attempt_id=attempt.pk)


@pytest.mark.parametrize("status", AttemptStatus.values)
@pytest.mark.parametrize(
    ("call", "action"),
    [(_serve, "serve"), (_answer, "answer"), (_abandon, "abandon")],
    ids=["serve", "answer", "abandon"],
)
def test_solo_services_refuse_a_game_attempt_in_every_state(
    call: Callable[[CustomUser, QuizAttempt], Any], action: str, status: str
) -> None:
    game = make_game_playing()
    attempt = _host_attempt(game)
    _set_status(attempt, status)
    before = _snapshot(attempt)

    with capture_logs() as logs, pytest.raises(Conflict) as exc:
        call(_host(game), attempt)

    assert exc.value.get_codes() == "attempt_in_game"
    assert _snapshot(attempt) == before
    assert [
        (log["outcome"], log["reason"], log["attempt_id"])
        for log in logs
        if log["event"] == "quiz_service_outcome"
    ] == [(f"attempt_{action}_rejected", "attempt_in_game", attempt.pk)]


def test_solo_serve_does_not_time_out_or_open_game_questions() -> None:
    game = make_game_playing()
    attempt = _host_attempt(game)
    attempt.attempt_questions.filter(position=1).update(
        deadline_at=timezone.now() - timedelta(minutes=1)
    )
    before = _snapshot(attempt)

    with pytest.raises(Conflict):
        _serve(_host(game), attempt)

    assert _snapshot(attempt) == before


def test_solo_endpoints_return_409_attempt_in_game() -> None:
    game = make_game_playing()
    attempt = _host_attempt(game)
    first = attempt.attempt_questions.order_by("position")[0]
    choice = first.question.choices.order_by("position")[0]
    client = APIClient()
    client.force_authenticate(user=_host(game))
    url = f"/api/v1/quizzes/attempts/{attempt.pk}/"

    responses = [
        client.post(f"{url}next-question/"),
        client.post(
            f"{url}answers/",
            {"question_id": first.question_id, "choice_id": choice.pk},
            format="json",
        ),
        client.post(f"{url}abandon/"),
    ]

    assert [(r.status_code, r.json()["code"]) for r in responses] == [
        (409, "attempt_in_game")
    ] * 3


def test_starting_solo_leaves_the_game_attempt_in_progress() -> None:
    game = make_game_playing()
    game_attempt = _host_attempt(game)
    before = _snapshot(game_attempt)

    result = attempt_start(user=_host(game), quiz=game.quiz)

    assert result.abandoned_attempt_id is None
    assert result.attempt.game_id is None
    assert result.attempt.status == AttemptStatus.IN_PROGRESS
    assert _snapshot(game_attempt) == before


def test_starting_solo_during_a_game_abandons_only_the_old_solo_attempt() -> None:
    user = _user()
    quiz = make_published_quiz()
    old_solo = attempt_start(user=user, quiz=quiz).attempt
    game_attempt = _host_attempt(make_game_playing(quiz=quiz, host=user))

    result = attempt_start(user=user, quiz=quiz)

    old_solo.refresh_from_db()
    game_attempt.refresh_from_db()
    assert result.abandoned_attempt_id == old_solo.pk
    assert old_solo.status == AttemptStatus.ABANDONED
    assert game_attempt.status == AttemptStatus.IN_PROGRESS


@pytest.mark.parametrize("status", AttemptStatus.values)
def test_game_attempt_does_not_influence_the_next_solo_questions(status: str) -> None:
    quiz = make_published_quiz(question_count=3, pool_size=12)
    game = make_game_playing(quiz=quiz)
    _set_status(_host_attempt(game), status)

    for seed in range(5):
        newcomer = attempt_start(
            user=_user(), quiz=quiz, rng=random.Random(seed)
        ).attempt
        # Each round is the host's first solo attempt again.
        QuizAttempt.objects.filter(user=game.host, game__isnull=True).delete()
        after_game = attempt_start(
            user=_host(game), quiz=quiz, rng=random.Random(seed)
        ).attempt
        assert _question_ids(after_game) == _question_ids(newcomer)


def test_abandoned_solo_questions_return_even_after_a_newer_game() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=12)
    solo = attempt_start(user=user, quiz=quiz).attempt
    attempt_abandon(user=user, attempt_id=solo.pk)
    _finished_game_attempt(user=user, quiz=quiz)

    again = attempt_start(user=user, quiz=quiz).attempt

    assert set(_question_ids(again)) == set(_question_ids(solo))


def _finished_game_attempt(*, user: CustomUser, quiz: Quiz) -> QuizAttempt:
    """Give the user a completed game attempt with every answer right."""

    game = make_game_finished(quiz=quiz)
    attempt = _host_attempt(game)
    attempt.user = user
    attempt.save(update_fields=["user"])
    return attempt


def test_latest_attempt_ignores_games() -> None:
    game = make_game_playing()
    host = _host(game)
    assert attempt_get_latest_for_user(user=host, quiz=game.quiz) is None

    solo = QuizAttemptFactory(quiz=game.quiz, user=host)
    QuizAttempt.objects.filter(pk=solo.pk).update(
        started_at=timezone.now() - timedelta(days=1)
    )

    assert attempt_get_latest_for_user(user=host, quiz=game.quiz) == solo


def test_game_in_progress_is_not_an_attempt_in_progress() -> None:
    game = make_game_playing()
    host = _host(game)

    progress = _with_progress(user=host, quiz=game.quiz)
    assert progress.has_attempt_in_progress is False
    assert progress.best_correct_count is None

    QuizAttemptFactory(quiz=game.quiz, user=host)
    progress = _with_progress(user=host, quiz=game.quiz)
    assert progress.has_attempt_in_progress is True


def test_best_result_includes_finished_games() -> None:
    game = make_game_finished()
    host = _host(game)
    QuizAttemptFactory(
        quiz=game.quiz, user=host, status=AttemptStatus.COMPLETED, correct_count=1
    )

    progress = _with_progress(user=host, quiz=game.quiz)

    assert progress.best_correct_count == game.total_questions
    assert progress.best_total_questions == game.total_questions


def test_best_result_keeps_a_better_solo_attempt() -> None:
    game = make_game_finished()
    loser = game.players.get(seat=2).user
    assert loser is not None
    QuizAttemptFactory(
        quiz=game.quiz, user=loser, status=AttemptStatus.COMPLETED, correct_count=2
    )

    assert _with_progress(user=loser, quiz=game.quiz).best_correct_count == 2


@pytest.mark.parametrize("status", AttemptStatus.values)
def test_attempt_list_shows_game_attempts_only_when_completed(status: str) -> None:
    game = make_game_playing()
    host = _host(game)
    attempt = _host_attempt(game)
    _set_status(attempt, status)
    solo = QuizAttemptFactory(quiz=game.quiz, user=host, status=status)

    expected = {solo.pk}
    if status == AttemptStatus.COMPLETED:
        expected.add(attempt.pk)

    assert {a.pk for a in attempt_list_for_user(user=host)} == expected
    assert {
        a.pk
        for a in attempt_list_for_user(user=host, quiz_id=game.quiz_id, status=status)
    } == expected


def test_attempt_list_loads_games_without_extra_queries(
    django_assert_num_queries: Any,
) -> None:
    user = _user()
    quiz = make_published_quiz()
    for _ in range(3):
        _finished_game_attempt(user=user, quiz=quiz)

    with django_assert_num_queries(1):
        codes = {a.game.code for a in attempt_list_for_user(user=user) if a.game}

    assert len(codes) == 3


@pytest.mark.parametrize("status", AttemptStatus.values)
def test_attempt_get_returns_game_attempts_in_every_state(status: str) -> None:
    game = make_game_playing()
    attempt = _host_attempt(game)
    _set_status(attempt, status)

    loaded = attempt_get_for_user(user=_host(game), attempt_id=attempt.pk)

    assert loaded.pk == attempt.pk
    assert loaded.game == game


@pytest.mark.parametrize("status", [AttemptStatus.IN_PROGRESS, AttemptStatus.ABANDONED])
def test_unfinished_game_attempt_detail_has_no_review(status: str) -> None:
    game = make_game_playing()
    attempt = _host_attempt(game)
    _set_status(attempt, status)
    client = APIClient()
    client.force_authenticate(user=_host(game))

    response = client.get(f"/api/v1/quizzes/attempts/{attempt.pk}/")

    assert response.status_code == 200
    data = response.json()
    assert data["questions"] is None
    assert data["correct_count"] is None
    assert data["score_percent"] is None
    assert "correct_choice_id" not in response.content.decode()


def test_quiz_with_only_a_lobby_cannot_be_deleted() -> None:
    game = make_game_lobby()
    assert not QuizAttempt.objects.filter(quiz=game.quiz).exists()

    with pytest.raises(Conflict) as exc:
        quiz_delete(quiz=game.quiz)

    assert exc.value.get_codes() == "in_use"
    assert str(exc.value.detail) == (
        "The quiz has attempts or games. Unpublish it instead."
    )
    assert Quiz.objects.filter(pk=game.quiz_id).exists()
