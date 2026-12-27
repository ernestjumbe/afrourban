"""The quizzes on a profile page (FR-11 to FR-15)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.quizzes.models import (
    AttemptStatus,
    GamePlayerStatus,
    GameStatus,
    Quiz,
    QuizAttempt,
)
from apps.quizzes.profile_selectors import QuizKind, profile_quiz_page
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizFactory,
    QuizGameFactory,
    QuizGamePlayerFactory,
    TagFactory,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

NOW = timezone.now()


def _days_ago(days: int) -> datetime:
    return NOW - timedelta(days=days)


def _solo(user: CustomUser, quiz: Quiz, right: int, total: int, days: int) -> None:
    QuizAttemptFactory(
        user=user,
        quiz=quiz,
        status=AttemptStatus.COMPLETED,
        correct_count=right,
        total_questions=total,
        ended_at=_days_ago(days),
    )


def _game(
    user: CustomUser, quiz: Quiz, *, place: int, finished: int, right: int, days: int
) -> QuizAttempt:
    """A finished game of `finished` players in which the user got this place."""

    game = QuizGameFactory(quiz=quiz, status=GameStatus.FINISHED)
    QuizGamePlayerFactory(game=game, user=user, seat=1, place=place)
    others = [p for p in range(1, finished + 1) if p != place]
    for seat, other in enumerate(others, start=2):
        QuizGamePlayerFactory(game=game, seat=seat, place=other)
    return QuizAttemptFactory(
        user=user,
        quiz=quiz,
        game=game,
        status=AttemptStatus.COMPLETED,
        correct_count=right,
        total_questions=10,
        ended_at=_days_ago(days),
    )


def _page(
    user: CustomUser, kind: QuizKind, offset: int = 0, limit: int = 20
) -> list[dict[str, Any]]:
    return profile_quiz_page(user=user, kind=kind, offset=offset, limit=limit)[1]


@pytest.fixture
def user() -> CustomUser:
    return UserFactory.create()


@pytest.fixture
def quiz() -> Quiz:
    return QuizFactory(title="Highlife legends", is_published=True)


def test_one_row_for_each_quiz_with_the_best_score_and_the_last_date(
    user: CustomUser, quiz: Quiz
) -> None:
    tag = TagFactory(name="Music")
    quiz.tags.add(tag)
    _solo(user, quiz, 9, 10, days=5)
    _solo(user, quiz, 3, 10, days=1)
    _solo(UserFactory.create(), quiz, 10, 10, days=0)

    [row] = _page(user, "solo")

    assert list(row.pop("tags")) == [tag]
    assert row == {
        "quiz_id": quiz.pk,
        "title": "Highlife legends",
        "best_correct": 9,
        "best_total": 10,
        "last_played_at": _days_ago(1),
        "best_place": None,
        "best_place_of": None,
    }


@pytest.mark.parametrize(
    ("older", "newer", "best"),
    [
        ((8, 10), (4, 5), (4, 5)),  # equal shares: the latest
        ((4, 5), (8, 10), (8, 10)),
        ((2, 3), (66, 100), (2, 3)),  # 66.67% and 66%, both "67%" or "66%" rounded
        ((0, 5), (0, 10), (0, 10)),
    ],
)
def test_the_best_score_is_the_highest_share(
    user: CustomUser,
    quiz: Quiz,
    older: tuple[int, int],
    newer: tuple[int, int],
    best: tuple[int, int],
) -> None:
    _solo(user, quiz, *older, days=2)
    _solo(user, quiz, *newer, days=1)

    [row] = _page(user, "solo")
    assert (row["best_correct"], row["best_total"]) == best


def test_unfinished_attempts_and_unpublished_quizzes_are_left_out(
    user: CustomUser, quiz: Quiz
) -> None:
    QuizAttemptFactory(user=user, quiz=quiz)
    QuizAttemptFactory(
        user=user, quiz=quiz, status=AttemptStatus.ABANDONED, ended_at=NOW
    )
    _solo(user, QuizFactory(is_published=False), 5, 5, days=1)

    assert profile_quiz_page(user=user, kind="solo", offset=0, limit=5) == (0, [])


def test_solo_and_together_are_apart(user: CustomUser, quiz: Quiz) -> None:
    other = QuizFactory(is_published=True)
    _solo(user, quiz, 5, 10, days=1)
    _game(user, other, place=1, finished=2, right=7, days=1)

    assert [row["quiz_id"] for row in _page(user, "solo")] == [quiz.pk]
    assert [row["quiz_id"] for row in _page(user, "together")] == [other.pk]


def test_the_best_place_and_score_can_come_from_different_games(
    user: CustomUser, quiz: Quiz
) -> None:
    _game(user, quiz, place=1, finished=2, right=4, days=1)
    _game(user, quiz, place=1, finished=4, right=5, days=3)
    _game(user, quiz, place=3, finished=6, right=9, days=2)

    [row] = _page(user, "together")
    assert (row["best_place"], row["best_place_of"]) == (1, 4)
    assert row["best_correct"] == 9
    assert row["last_played_at"] == _days_ago(1)


def test_games_that_the_member_left_do_not_count_and_leavers_are_not_players(
    user: CustomUser, quiz: Quiz
) -> None:
    left = _game(user, quiz, place=1, finished=3, right=10, days=1)
    QuizAttempt.objects.filter(pk=left.pk).update(status=AttemptStatus.ABANDONED)
    assert _page(user, "together") == []

    played = _game(user, quiz, place=2, finished=2, right=5, days=2)
    QuizGamePlayerFactory(
        game=played.game, seat=6, place=None, status=GamePlayerStatus.LEFT
    )
    [row] = _page(user, "together")
    assert (row["best_place"], row["best_place_of"]) == (2, 2)


def test_pages_are_in_order_and_take_a_fixed_number_of_queries(
    user: CustomUser, django_assert_num_queries: Any
) -> None:
    quizzes = [QuizFactory(is_published=True) for _ in range(5)]
    for days, quiz in enumerate(quizzes):
        _game(user, quiz, place=1, finished=2, right=5, days=days)

    for limit in (1, 5):
        with django_assert_num_queries(7):
            count, rows = profile_quiz_page(
                user=user, kind="together", offset=0, limit=limit
            )
            assert [len(row["tags"]) for row in rows] == [0] * limit
        assert count == 5
    assert [r["quiz_id"] for r in rows] == [quiz.pk for quiz in quizzes]
    assert [r["quiz_id"] for r in _page(user, "together", 2, 2)] == [
        quiz.pk for quiz in quizzes[2:4]
    ]
    assert profile_quiz_page(user=user, kind="together", offset=9, limit=5) == (5, [])
