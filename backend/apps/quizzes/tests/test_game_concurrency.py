"""Games when requests arrive at the same moment.

SQLite ignores row locks, so these only run on PostgreSQL. See `docs/testing.md`.
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Barrier
from typing import Any

import pytest
from django.db import connection, connections
from rest_framework.exceptions import APIException

from apps.quizzes.game_services import (
    game_answer,
    game_create,
    game_join,
    game_leave,
    game_start,
    game_sync,
)
from apps.quizzes.models import (
    AttemptStatus,
    GamePlayerStatus,
    GameStatus,
    QuizAttempt,
    QuizGame,
)
from apps.quizzes.tests.factories import (
    make_game_lobby,
    make_game_playing,
    make_published_quiz,
)
from apps.users.tests.factories import UserFactory

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Needs PostgreSQL row locks."
    ),
]


def run_together(calls: list[Callable[[], Any]]) -> list[Any]:
    """Run every call at the same moment. Refusals are returned, other errors raised."""

    barrier = Barrier(len(calls))

    def run(call: Callable[[], Any]) -> Any:
        try:
            barrier.wait(timeout=10)
            return call()
        except APIException as error:
            return error
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(run, call) for call in calls]
        return [future.result(timeout=30) for future in futures]


def refusals(results: list[Any]) -> list[Any]:
    return [r.get_codes() for r in results if isinstance(r, APIException)]


def test_ten_people_joining_at_once_fill_exactly_six_places() -> None:
    game = make_game_lobby(player_count=1)
    users = [UserFactory.create() for _ in range(10)]

    results = run_together(
        [partial(game_join, user=user, code=game.code) for user in users]
    )

    assert refusals(results) == ["game_full"] * 5
    active = game.players.filter(status=GamePlayerStatus.ACTIVE)
    assert sorted(active.values_list("seat", flat=True)) == [1, 2, 3, 4, 5, 6]


def test_one_person_joining_twice_at_once_gets_one_place() -> None:
    game = make_game_lobby(player_count=1)
    user = UserFactory.create()

    results = run_together([lambda: game_join(user=user, code=game.code)] * 4)

    assert refusals(results) == []
    assert game.players.filter(user=user).count() == 1


def test_creating_twice_at_once_leaves_one_lobby() -> None:
    quiz = make_published_quiz()
    host = UserFactory.create()

    results = run_together([lambda: game_create(user=host, quiz=quiz)] * 4)

    assert refusals(results) == []
    assert QuizGame.objects.filter(host=host, status=GameStatus.LOBBY).count() == 1


def test_starting_twice_at_once_starts_once() -> None:
    game = make_game_lobby(player_count=3)

    results = run_together([lambda: game_start(user=game.host, code=game.code)] * 3)

    assert refusals(results) == ["game_not_in_lobby"] * 2
    assert QuizAttempt.objects.filter(game=game).count() == 3


def test_joining_while_the_host_starts_never_leaves_a_player_without_questions() -> (
    None
):
    game = make_game_lobby(player_count=2)
    user = UserFactory.create()

    run_together(
        [
            lambda: game_start(user=game.host, code=game.code),
            lambda: game_join(user=user, code=game.code),
        ]
    )

    active = game.players.filter(status=GamePlayerStatus.ACTIVE).count()
    assert QuizAttempt.objects.filter(game=game).count() == active


def test_last_answers_at_once_finish_the_game_once() -> None:
    game = make_game_playing(player_count=6)
    game.current_position = game.total_questions
    game.save()
    for attempt in game.attempts.all():
        row = attempt.attempt_questions.get(position=1)
        attempt.attempt_questions.filter(position=game.total_questions).update(
            served_at=row.served_at, deadline_at=row.deadline_at
        )
    players = list(game.players.select_related("user"))
    question = (
        QuizAttempt.objects.filter(game=game)
        .first()
        .attempt_questions.get(position=game.total_questions)  # type: ignore[union-attr]
        .question
    )
    choice = question.choices.get(is_correct=True)

    # Everyone also syncs, so that answers and advancing compete for the same rows.
    calls: list[Callable[[], Any]] = []
    for player in players:
        calls.append(
            partial(
                game_answer,
                user=player.user,
                code=game.code,
                question_id=question.id,
                choice_id=choice.id,
            )
        )
        calls.append(partial(game_sync, user=player.user, code=game.code))
    results = run_together(calls)

    assert refusals(results) == []
    game.refresh_from_db()
    assert game.status == GameStatus.FINISHED
    assert set(game.attempts.values_list("status", flat=True)) == {
        AttemptStatus.COMPLETED
    }
    assert set(game.players.values_list("correct_count", flat=True)) == {1}
    assert game.players.filter(place=1).exists()


def test_everyone_leaving_at_once_closes_the_game() -> None:
    game = make_game_playing(player_count=6)
    users = [player.user for player in game.players.select_related("user")]

    results = run_together(
        [partial(game_leave, user=user, code=game.code) for user in users]
    )

    assert refusals(results) == []
    game.refresh_from_db()
    assert game.status == GameStatus.CLOSED
    assert not game.attempts.filter(status=AttemptStatus.IN_PROGRESS).exists()
