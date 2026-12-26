"""Tests for creating, joining and leaving the lobby of a game."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import cast

import pytest
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from structlog.testing import capture_logs

from apps.quizzes import game_services
from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_rules import CODE_ALPHABET, LOBBY_LIFETIME
from apps.quizzes.game_services import (
    CREATE_ATTEMPTS,
    game_create,
    game_join,
    game_leave,
    game_player_remove,
)
from apps.quizzes.models import (
    GameClosedReason,
    GamePlayerStatus,
    GameStatus,
    Question,
    QuizGame,
    QuizGamePlayer,
)
from apps.quizzes.tests.factories import (
    QuizFactory,
    make_game_finished,
    make_game_lobby,
    make_game_playing,
    make_published_quiz,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _user(**kwargs: str) -> CustomUser:
    return cast(CustomUser, UserFactory(**kwargs))


def _user_in_seat(game: QuizGame, seat: int) -> CustomUser:
    user = game.players.get(seat=seat).user
    assert user is not None
    return user


def _seats(game: QuizGame) -> list[int | None]:
    return list(game.players.order_by("seat").values_list("seat", flat=True))


def _error_code(exc: pytest.ExceptionInfo[APIException]) -> str:
    code = exc.value.get_codes()
    assert isinstance(code, str)
    return code


def _make_old(game: QuizGame) -> None:
    QuizGame.objects.filter(pk=game.pk).update(
        created_at=timezone.now() - LOBBY_LIFETIME
    )


def _make_closed() -> QuizGame:
    return make_game_lobby(
        status=GameStatus.CLOSED, closed_reason=GameClosedReason.HOST_LEFT
    )


def _fix_codes(monkeypatch: pytest.MonkeyPatch, *codes: str) -> list[str]:
    """Hand out these codes in turn and return the list of unused ones."""

    left = list(codes)
    monkeypatch.setattr(game_services, "_make_code", lambda: left.pop(0))
    return left


# --- Create ---


def test_create_opens_a_lobby_with_the_host_in_seat_one() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3)

    game = game_create(user=user, quiz=quiz)

    game.refresh_from_db()
    assert (game.status, game.host, game.quiz) == (GameStatus.LOBBY, user, quiz)
    assert game.total_questions == 3
    assert len(game.code) == 6
    assert set(game.code) <= set(CODE_ALPHABET)
    player = game.players.get()
    assert (player.user, player.seat) == (user, 1)
    assert player.status == GamePlayerStatus.ACTIVE


@pytest.mark.parametrize("problem", ["unpublished", "small_pool"])
def test_create_refuses_an_unavailable_quiz(problem: str) -> None:
    lobby = make_game_lobby()
    assert lobby.host is not None
    quiz = make_published_quiz(question_count=3, pool_size=4)
    # The service must read the quiz again: this instance is out of date.
    if problem == "unpublished":
        type(quiz).objects.filter(pk=quiz.pk).update(is_published=False)
    else:
        question = Question.objects.filter(quiz_questions__quiz=quiz).first()
        assert question is not None
        Question.objects.filter(pk=question.pk).update(is_active=False)

    with pytest.raises(Conflict) as exc:
        game_create(user=lobby.host, quiz=quiz)

    assert _error_code(exc) == "quiz_unavailable"
    lobby.refresh_from_db()
    assert lobby.status == GameStatus.LOBBY


def test_create_replaces_the_open_lobby_of_the_host_only() -> None:
    old, other = make_game_lobby(), make_game_lobby()
    assert old.host is not None

    new = game_create(user=old.host, quiz=old.quiz)

    old.refresh_from_db()
    other.refresh_from_db()
    assert old.status == GameStatus.CLOSED
    assert old.closed_reason == GameClosedReason.REPLACED
    assert new.status == other.status == GameStatus.LOBBY


def test_create_leaves_a_game_being_played_alone() -> None:
    playing = make_game_playing()
    assert playing.host is not None

    game_create(user=playing.host, quiz=playing.quiz)

    playing.refresh_from_db()
    assert playing.status == GameStatus.PLAYING
    assert playing.attempts.filter(status="in_progress").count() == 2


def test_create_tries_again_when_the_code_is_taken(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    taken = make_game_lobby(code="AAAAAA")
    unused = _fix_codes(monkeypatch, "AAAAAA", "BBBBBB")

    game = game_create(user=_user(), quiz=taken.quiz)

    assert game.code == "BBBBBB"
    assert unused == []


def test_create_gives_up_after_a_few_taken_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_game_lobby(code="AAAAAA")
    old = make_game_lobby()
    assert old.host is not None
    unused = _fix_codes(monkeypatch, *["AAAAAA"] * CREATE_ATTEMPTS)

    with pytest.raises(Conflict):
        game_create(user=old.host, quiz=old.quiz)

    assert unused == []
    old.refresh_from_db()
    assert old.status == GameStatus.LOBBY


# --- Join ---


def test_six_people_can_join_and_a_seventh_is_refused() -> None:
    game = make_game_lobby(player_count=1)
    for _ in range(5):
        game_join(user=_user(), code=game.code)
    assert _seats(game) == [1, 2, 3, 4, 5, 6]

    with pytest.raises(Conflict) as exc:
        game_join(user=_user(), code=game.code)

    assert _error_code(exc) == "game_full"
    assert game.players.count() == 6


def test_join_accepts_a_loosely_typed_code_and_records_activity() -> None:
    long_ago = timezone.now() - timedelta(hours=1)
    game = make_game_lobby(code="K7MPQ4", last_activity_at=long_ago)

    joined = game_join(user=_user(), code=" k7m-pq4 ")

    assert joined.pk == game.pk
    game.refresh_from_db()
    assert game.last_activity_at > long_ago


@pytest.mark.parametrize(
    "make_game",
    [
        lambda: make_game_lobby(player_count=6),
        make_game_playing,
        make_game_finished,
        _make_closed,
    ],
    ids=["full_lobby", "playing", "finished", "closed"],
)
def test_joining_twice_changes_nothing(make_game: Callable[[], QuizGame]) -> None:
    game = make_game()
    before = list(game.players.values())

    assert game_join(user=_user_in_seat(game, 2), code=game.code).pk == game.pk

    assert list(game.players.values()) == before


@pytest.mark.parametrize(
    ("make_game", "code"),
    [
        (make_game_playing, "game_already_started"),
        (make_game_finished, "game_closed"),
        (_make_closed, "game_closed"),
        (lambda: make_game_playing(player_count=6), "game_already_started"),
    ],
    ids=["playing", "finished", "closed", "playing_and_full"],
)
def test_join_is_refused_outside_the_lobby(
    make_game: Callable[[], QuizGame], code: str
) -> None:
    game = make_game()
    with pytest.raises(Conflict) as exc:
        game_join(user=_user(), code=game.code)
    assert _error_code(exc) == code


@pytest.mark.parametrize(
    "make_game", [make_game_lobby, make_game_playing, _make_closed]
)
@pytest.mark.parametrize(
    ("status", "error", "code"),
    [
        (GamePlayerStatus.REMOVED, PermissionDenied, "removed_from_game"),
        (GamePlayerStatus.LEFT, Conflict, "left_game"),
    ],
)
def test_former_players_cannot_join_again(
    make_game: Callable[[], QuizGame],
    status: str,
    error: type[APIException],
    code: str,
) -> None:
    game = make_game()
    user = _user_in_seat(game, 2)
    game.players.filter(user=user).update(status=status)

    with pytest.raises(error) as exc:
        game_join(user=user, code=game.code)

    assert _error_code(exc) == code


def test_an_expired_lobby_stays_closed_after_a_refused_join() -> None:
    game = make_game_lobby()
    _make_old(game)

    with pytest.raises(Conflict) as exc:
        game_join(user=_user(), code=game.code)

    assert _error_code(exc) == "game_closed"
    game.refresh_from_db()
    assert game.status == GameStatus.CLOSED
    assert game.closed_reason == GameClosedReason.EXPIRED


# --- Remove ---


def test_a_removed_player_loses_the_seat_and_cannot_return() -> None:
    game = make_game_lobby(player_count=3)
    assert game.host is not None
    player = game.players.get(seat=2)
    user = _user_in_seat(game, 2)

    for _ in range(2):  # Removing again succeeds and changes nothing.
        game_player_remove(user=game.host, code=game.code, player_id=player.pk)
        player.refresh_from_db()
        assert (player.status, player.seat) == (GamePlayerStatus.REMOVED, None)

    with pytest.raises(PermissionDenied) as exc:
        game_join(user=user, code=game.code)
    assert _error_code(exc) == "removed_from_game"

    newcomer = _user()
    game_join(user=newcomer, code=game.code)
    assert game.players.get(user=newcomer).seat == 2


def test_only_the_host_can_remove() -> None:
    game = make_game_lobby(player_count=3)
    with pytest.raises(PermissionDenied) as exc:
        game_player_remove(
            user=_user_in_seat(game, 2),
            code=game.code,
            player_id=game.players.get(seat=3).pk,
        )
    assert _error_code(exc) == "not_host"


@pytest.mark.parametrize(
    "make_game", [make_game_playing, make_game_finished, _make_closed]
)
def test_remove_is_refused_outside_the_lobby(
    make_game: Callable[[], QuizGame],
) -> None:
    game = make_game()
    assert game.host is not None
    with pytest.raises(Conflict) as exc:
        game_player_remove(
            user=game.host, code=game.code, player_id=game.players.get(seat=2).pk
        )
    assert _error_code(exc) == "game_not_in_lobby"


def test_remove_needs_another_player_of_the_same_game() -> None:
    game, other = make_game_lobby(), make_game_lobby()
    assert game.host is not None

    with pytest.raises(ValidationError):
        game_player_remove(
            user=game.host, code=game.code, player_id=game.players.get(seat=1).pk
        )
    with pytest.raises(QuizGamePlayer.DoesNotExist):
        game_player_remove(
            user=game.host, code=game.code, player_id=other.players.get(seat=2).pk
        )

    assert _seats(game) == _seats(other) == [1, 2]


# --- Leave ---


def test_a_player_can_leave_and_the_lowest_free_seat_is_reused() -> None:
    game = make_game_lobby(player_count=4)
    first, second = _user_in_seat(game, 2), _user_in_seat(game, 3)
    game_leave(user=first, code=game.code)
    game_leave(user=second, code=game.code)
    assert _seats(game) == [1, 4]

    newcomer = _user()
    game_join(user=newcomer, code=game.code)
    game_join(user=first, code=game.code)

    assert game.players.get(user=newcomer).seat == 2
    assert game.players.get(user=first).seat == 3


def test_the_lobby_closes_when_the_host_leaves() -> None:
    game = make_game_lobby()
    assert game.host is not None

    game_leave(user=game.host, code=game.code)

    game.refresh_from_db()
    assert game.status == GameStatus.CLOSED
    assert game.closed_reason == GameClosedReason.HOST_LEFT
    assert game.players.get(user=game.host).status == GamePlayerStatus.LEFT


@pytest.mark.parametrize("make_game", [make_game_finished, _make_closed])
def test_leaving_a_game_that_is_over_does_nothing(
    make_game: Callable[[], QuizGame],
) -> None:
    game = make_game()
    before = list(game.players.values())
    game_leave(user=_user_in_seat(game, 2), code=game.code)
    assert list(game.players.values()) == before


# --- All ---


def test_unknown_codes_and_strangers_are_not_found() -> None:
    game = make_game_lobby()
    user = _user()

    with pytest.raises(QuizGame.DoesNotExist):
        game_join(user=user, code="ZZZZZZ")
    with pytest.raises(QuizGame.DoesNotExist):
        game_leave(user=user, code="ZZZZZZ")
    with pytest.raises(QuizGamePlayer.DoesNotExist):
        game_leave(user=user, code=game.code)
    with pytest.raises(QuizGamePlayer.DoesNotExist):
        game_player_remove(
            user=user, code=game.code, player_id=game.players.get(seat=2).pk
        )


def test_logs_contain_no_code_and_no_name() -> None:
    host = _user(username="hostname_x")
    guest = _user(username="guestname_x")
    quiz = make_published_quiz()

    with capture_logs() as logs:
        game = game_create(user=host, quiz=quiz)
        game_join(user=guest, code=game.code)
        game_leave(user=guest, code=game.code)
        game_join(user=guest, code=game.code)
        game_player_remove(
            user=host, code=game.code, player_id=game.players.get(user=guest).pk
        )
        game_leave(user=host, code=game.code)
        with pytest.raises(Conflict):
            game_join(user=_user(), code=game.code)
        with pytest.raises(Conflict):
            game_create(user=host, quiz=QuizFactory())

    assert [entry["outcome"] for entry in logs] == [
        "game_created",
        "game_joined",
        "game_left",
        "game_joined",
        "game_player_removed",
        "game_closed",
        "game_left",
        "game_join_rejected",
        "game_create_rejected",
    ]
    text = str(logs)
    for secret in (game.code, "hostname_x", "guestname_x"):
        assert secret not in text
