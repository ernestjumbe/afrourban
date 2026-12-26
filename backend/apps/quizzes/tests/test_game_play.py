"""Tests for playing a game in step (FR-17 to FR-31).

Stored times are moved into the past; nothing here waits.
"""

from __future__ import annotations

import random
from datetime import timedelta

import pytest
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_play import game_answer, game_start, game_sync
from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    GameStatus,
    Question,
    Quiz,
    QuizAttemptQuestion,
    QuizGame,
    QuizGamePlayer,
)
from apps.quizzes.tests.factories import (
    make_game_lobby,
    make_game_playing,
    make_published_quiz,
)
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


def _user(game: QuizGame, seat: int) -> CustomUser:
    user = game.players.select_related("user").get(seat=seat).user
    assert user is not None
    return user


def _items(game: QuizGame, position: int):  # type: ignore[no-untyped-def]
    return QuizAttemptQuestion.objects.filter(attempt__game=game, position=position)


def _shift(game: QuizGame, seconds: float) -> None:
    """Make the current question older by ``seconds``."""

    delta = timedelta(seconds=seconds)
    game.refresh_from_db()
    QuizGame.objects.filter(pk=game.pk).update(
        opens_at=F("opens_at") - delta, deadline_at=F("deadline_at") - delta
    )
    _items(game, game.current_position or 1).update(
        served_at=F("served_at") - delta, deadline_at=F("deadline_at") - delta
    )


def _open(game: QuizGame) -> None:
    """Skip the countdown."""

    _shift(game, 5.01)


def _answer(game: QuizGame, seat: int, *, right: bool = True) -> QuizGame:
    game.refresh_from_db()
    question = _items(game, game.current_position or 1).first().question
    choice = question.choices.filter(is_correct=right).first()
    return game_answer(
        user=_user(game, seat),
        code=game.code,
        question_id=question.pk,
        choice_id=choice.pk,
    )


def _code(error: pytest.ExceptionInfo[Conflict]) -> object:
    return error.value.get_codes()


def test_start_gives_everyone_the_same_questions() -> None:
    lobby = make_game_lobby(player_count=3)
    game = game_start(user=_user(lobby, 1), code=lobby.code, rng=random.Random(1))

    assert game.status == GameStatus.PLAYING
    assert game.current_position == 1
    assert game.started_at is not None and game.opens_at is not None
    assert game.opens_at - game.started_at == timedelta(seconds=5)
    sets = [
        list(a.attempt_questions.values_list("position", "question_id"))
        for a in game.attempts.all()
    ]
    assert len(sets) == 3 and len(sets[0]) == 3
    assert sets[0] == sets[1] == sets[2]


def test_start_is_refused() -> None:
    game = make_game_lobby(player_count=2)
    with pytest.raises(PermissionDenied) as denied:
        game_start(user=_user(game, 2), code=game.code)
    assert denied.value.get_codes() == "not_host"

    alone = make_game_lobby(player_count=1)
    with pytest.raises(Conflict) as error:
        game_start(user=_user(alone, 1), code=alone.code)
    assert _code(error) == "not_enough_players"

    Quiz.objects.filter(pk=game.quiz_id).update(is_published=False)
    with pytest.raises(Conflict) as error:
        game_start(user=_user(game, 1), code=game.code)
    assert _code(error) == "quiz_unavailable"
    game.refresh_from_db()
    assert game.status == GameStatus.LOBBY and not game.attempts.exists()

    Quiz.objects.filter(pk=game.quiz_id).update(is_published=True, question_count=5)
    with pytest.raises(Conflict) as error:
        game_start(user=_user(game, 1), code=game.code)
    assert _code(error) == "quiz_unavailable"

    playing = make_game_playing()
    with pytest.raises(Conflict) as error:
        game_start(user=_user(playing, 1), code=playing.code)
    assert _code(error) == "game_not_in_lobby"


@pytest.mark.parametrize(("own", "limit"), [(15, 15), (25, 25), (60, 25)])
def test_time_limit_is_capped_in_games_only(own: int, limit: int) -> None:
    quiz = make_published_quiz()
    Question.objects.update(time_limit_seconds=own)
    lobby = make_game_lobby(quiz=quiz)
    game = game_start(user=_user(lobby, 1), code=lobby.code)

    assert game.deadline_at is not None and game.opens_at is not None
    assert game.deadline_at - game.opens_at == timedelta(seconds=limit)
    item = _items(game, 1).first()
    assert item.time_limit_seconds == limit
    assert (item.served_at, item.deadline_at) == (game.opens_at, game.deadline_at)
    assert item.question.time_limit_seconds == own


def test_a_question_closes_when_everyone_has_answered() -> None:
    game = make_game_playing(player_count=3)
    _answer(game, 1)
    assert _answer(game, 2, right=False).current_position == 1

    after = _answer(game, 3)

    assert after.current_position == 2
    assert after.opens_at is not None
    assert timedelta(seconds=3) < after.opens_at - timezone.now()
    assert after.opens_at - timezone.now() <= timedelta(seconds=4)
    assert _items(game, 2).filter(served_at=after.opens_at).count() == 3


def test_nobody_waits_for_an_away_player() -> None:
    game = make_game_playing(player_count=3)
    QuizGamePlayer.objects.filter(game=game, seat=3).update(
        last_seen_at=timezone.now() - timedelta(seconds=16)
    )
    _answer(game, 1)
    assert _answer(game, 2).current_position == 2
    outcome = _items(game, 1).get(attempt__user=_user(game, 3)).outcome
    assert outcome == AttemptQuestionOutcome.TIMED_OUT


def test_a_returning_player_is_waited_for() -> None:
    game = make_game_playing(player_count=2)
    QuizGamePlayer.objects.filter(game=game, seat=2).update(
        last_seen_at=timezone.now() - timedelta(seconds=16)
    )
    _items(game, 1).filter(attempt__user=_user(game, 1)).update(
        outcome=AttemptQuestionOutcome.CORRECT
    )
    assert game_sync(user=_user(game, 2), code=game.code).current_position == 1


def test_a_question_closes_after_the_deadline_and_grace() -> None:
    game = make_game_playing()
    _shift(game, 25)  # One second past the deadline, inside the grace period.
    assert game_sync(user=_user(game, 1), code=game.code).current_position == 1
    _shift(game, 1.5)
    assert game_sync(user=_user(game, 1), code=game.code).current_position == 2
    # One sync closes one question; the next one is still in its countdown.
    assert game_sync(user=_user(game, 1), code=game.code).current_position == 2


def test_an_answer_in_the_grace_period_counts_with_the_full_time() -> None:
    game = make_game_playing()
    _shift(game, 25)
    _answer(game, 1)
    item = _items(game, 1).get(attempt__user=_user(game, 1))
    assert item.outcome == AttemptQuestionOutcome.CORRECT


def test_a_late_answer_is_refused_and_moves_the_game_on() -> None:
    game = make_game_playing()
    _shift(game, 27)
    with pytest.raises(Conflict) as error:
        _answer(game, 1)
    assert _code(error) == "not_current_question"
    game.refresh_from_db()
    assert game.current_position == 2


def test_refused_answers() -> None:
    game = make_game_playing()
    first, second = (_items(game, n).first().question for n in (1, 2))
    host = _user(game, 1)

    with pytest.raises(ValidationError):
        game_answer(
            user=host,
            code=game.code,
            question_id=first.pk,
            choice_id=second.choices.first().pk,
        )
    with pytest.raises(Conflict) as error:
        game_answer(
            user=host,
            code=game.code,
            question_id=second.pk,
            choice_id=second.choices.first().pk,
        )
    assert _code(error) == "not_current_question"

    _answer(game, 1, right=False)
    with pytest.raises(Conflict) as error:
        _answer(game, 1)
    assert _code(error) == "already_answered"
    item = _items(game, 1).get(attempt__user=host)
    assert item.outcome == AttemptQuestionOutcome.INCORRECT

    _answer(game, 2)  # Question 2 is now in its countdown.
    with pytest.raises(Conflict) as error:
        _answer(game, 1)
    assert _code(error) == "not_current_question"

    lobby = make_game_lobby()
    with pytest.raises(Conflict) as error:
        game_answer(user=_user(lobby, 1), code=lobby.code, question_id=1, choice_id=1)
    assert _code(error) == "not_current_question"


def test_the_game_stands_still_while_everyone_is_away() -> None:
    game = make_game_playing()
    _shift(game, 600)
    QuizGamePlayer.objects.filter(game=game).update(
        last_seen_at=timezone.now() - timedelta(minutes=10)
    )
    after = game_sync(user=_user(game, 2), code=game.code)
    assert after.current_position == 2
    assert after.opens_at is not None and after.opens_at > timezone.now()


def test_after_thirty_idle_minutes_the_game_closes_instead() -> None:
    game = make_game_playing()
    QuizGame.objects.update(last_activity_at=timezone.now() - timedelta(minutes=31))
    after = game_sync(user=_user(game, 1), code=game.code)
    assert (after.status, after.closed_reason) == ("closed", "expired")
    with pytest.raises(Conflict) as error:
        _answer(game, 1)
    assert _code(error) == "game_closed"


def test_sync_writes_presence_at_most_every_five_seconds() -> None:
    game = make_game_lobby()
    player = game.players.get(seat=2)
    before = player.last_seen_at
    game_sync(user=_user(game, 2), code=game.code)
    player.refresh_from_db()
    assert player.last_seen_at == before

    old = timezone.now() - timedelta(seconds=6)
    QuizGamePlayer.objects.filter(pk=player.pk).update(last_seen_at=old)
    QuizGame.objects.update(last_activity_at=old)
    after = game_sync(user=_user(game, 2), code=game.code)
    player.refresh_from_db()
    assert player.last_seen_at > old and after.last_activity_at > old


def _play_to_the_end(game: QuizGame, answers: dict[int, list[bool | None]]) -> None:
    for position in range(1, game.total_questions + 1):
        if position > 1:
            _open(game)
        for seat, results in answers.items():
            result = results[position - 1]
            if result is not None:
                _answer(game, seat, right=result)
        game.refresh_from_db()
        if game.current_position == position and game.status == GameStatus.PLAYING:
            _shift(game, 30)
            game_sync(user=_user(game, 1), code=game.code)


def test_the_last_answer_finishes_the_game_for_everyone() -> None:
    game = make_game_playing(player_count=2)
    _play_to_the_end(game, {1: [True, False, True], 2: [False, None, True]})

    game.refresh_from_db()
    assert game.status == GameStatus.FINISHED and game.ended_at is not None
    assert set(game.attempts.values_list("status", flat=True)) == {
        AttemptStatus.COMPLETED
    }
    first, second = game.players.order_by("seat")
    assert (first.correct_count, first.place) == (2, 1)
    assert (second.correct_count, second.place) == (1, 2)
    assert first.answer_time_ms is not None and second.answer_time_ms is not None
    assert first.answer_time_ms % 100 == 0
    # An unanswered question counts as the full limit.
    assert second.answer_time_ms >= 25_000


def test_equal_scores_and_times_share_a_place() -> None:
    game = make_game_playing(player_count=4)
    game_id = game.pk
    opened = _items(game, 1).first().served_at
    # Seats 2 and 3 differ by 30 ms, which is the same tenth of a second.
    times = {1: 1.0, 2: 2.0, 3: 2.03, 4: 3.0}
    for position in (1, 2):
        _items(game, position).update(
            served_at=opened, time_limit_seconds=25, outcome="correct"
        )
    for seat, seconds in times.items():
        QuizAttemptQuestion.objects.filter(
            attempt__game=game, attempt__user=_user(game, seat), position__lte=2
        ).update(answered_at=opened + timedelta(seconds=seconds / 2))
    _items(game, 3).update(served_at=opened, deadline_at=opened, time_limit_seconds=25)
    QuizGame.objects.filter(pk=game_id).update(
        current_position=3, deadline_at=timezone.now() - timedelta(seconds=5)
    )

    game_sync(user=_user(game, 1), code=game.code)

    places = game.players.order_by("seat").values_list("place", "answer_time_ms")
    assert list(places) == [(1, 26_000), (2, 27_000), (2, 27_000), (4, 28_000)]


def test_a_deleted_account_does_not_stop_the_game() -> None:
    game = make_game_playing(player_count=3)
    _user(game, 3).delete()
    _answer(game, 1)
    assert _answer(game, 2).current_position == 2
    _open(game)
    _answer(game, 1)
    _answer(game, 2)
    _open(game)
    _answer(game, 1)
    assert _answer(game, 2).status == GameStatus.FINISHED
    assert game.players.get(seat=3).place is None
