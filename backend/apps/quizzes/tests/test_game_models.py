"""Tests for the multiplayer game models and shared rules."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.quizzes.game_rules import game_expire_if_due
from apps.quizzes.models import (
    AttemptStatus,
    GameClosedReason,
    GameStatus,
    QuizAttempt,
    QuizGame,
    QuizGamePlayer,
    QuizNameReport,
)
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizGameFactory,
    QuizGamePlayerFactory,
    make_game_finished,
    make_game_lobby,
    make_game_playing,
)

pytestmark = pytest.mark.django_db


def test_a_host_has_one_open_lobby() -> None:
    game = QuizGameFactory()
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizGameFactory(host=game.host)

    game.status = GameStatus.PLAYING
    game.save()
    QuizGameFactory(host=game.host)


def test_seats_are_unique_and_limited_to_six() -> None:
    game = make_game_lobby(player_count=6)
    for seat in (6, 7, 0):
        with pytest.raises(IntegrityError), transaction.atomic():
            QuizGamePlayerFactory(game=game, seat=seat)
    QuizGamePlayerFactory(game=game, seat=None, status="removed")
    QuizGamePlayerFactory(game=game, seat=None, status="removed")


def test_a_user_joins_a_game_once() -> None:
    game = make_game_lobby()
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizGamePlayerFactory(game=game, user=game.host, seat=5)


def test_solo_and_game_attempts_can_be_in_progress_together() -> None:
    game = make_game_playing()
    QuizAttemptFactory(quiz=game.quiz, user=game.host)
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttemptFactory(quiz=game.quiz, user=game.host)
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttemptFactory(quiz=game.quiz, user=game.host, game=game)


def test_a_name_is_reported_once_in_a_game() -> None:
    game = make_game_lobby()
    user = game.players.get(seat=2).user
    assert user is not None
    QuizNameReport.objects.create(game=game, reported_user=user, reported_name="A")
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizNameReport.objects.create(game=game, reported_user=user, reported_name="A")


def test_deleting_a_user_keeps_the_game_and_score() -> None:
    game = make_game_finished()
    player = game.players.get(seat=2)
    user = player.user
    assert user is not None and game.host is not None
    QuizNameReport.objects.create(
        game=game, reported_user=user, reported_by=game.host, reported_name="Rude"
    )

    user.delete()

    player.refresh_from_db()
    assert player.user is None
    assert (player.correct_count, player.place) == (0, 2)
    assert QuizAttempt.objects.filter(game=game).count() == 1
    assert not QuizNameReport.objects.exists()

    game.host.delete()
    assert QuizGame.objects.get(pk=game.pk).host is None
    assert QuizGamePlayer.objects.filter(game=game).count() == 2


@pytest.mark.parametrize(
    ("minutes", "status"),
    [(119, GameStatus.LOBBY), (121, GameStatus.CLOSED)],
)
def test_a_lobby_expires_after_two_hours(minutes: int, status: str) -> None:
    game = make_game_lobby()
    now = timezone.now()
    QuizGame.objects.update(created_at=now - timedelta(minutes=minutes))

    game_expire_if_due(game_id=game.pk, now=now)

    game.refresh_from_db()
    assert game.status == status


def test_an_idle_game_expires_and_abandons_its_attempts() -> None:
    game = make_game_playing()
    now = timezone.now()
    solo = QuizAttemptFactory(quiz=game.quiz, user=game.host)
    QuizGame.objects.update(last_activity_at=now - timedelta(minutes=31))

    game_expire_if_due(game_id=game.pk, now=now)

    game.refresh_from_db()
    solo.refresh_from_db()
    assert game.closed_reason == GameClosedReason.EXPIRED
    assert game.ended_at == now
    assert set(game.attempts.values_list("status", flat=True)) == {
        AttemptStatus.ABANDONED
    }
    assert solo.status == AttemptStatus.IN_PROGRESS


def test_a_finished_game_never_expires() -> None:
    game = make_game_finished()
    game_expire_if_due(game_id=game.pk, now=timezone.now() + timedelta(days=90))
    game.refresh_from_db()
    assert game.status == GameStatus.FINISHED
