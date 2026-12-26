"""Tests for reporting a player's name (FR-45 to FR-49)."""

from __future__ import annotations

import pytest
from rest_framework.exceptions import PermissionDenied

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_reports import game_name_report
from apps.quizzes.models import QuizGame, QuizGamePlayer, QuizNameReport
from apps.quizzes.tests.factories import (
    make_game_finished,
    make_game_lobby,
    make_game_playing,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _guest(game: QuizGame) -> QuizGamePlayer:
    return game.players.select_related("user").get(seat=2)


@pytest.mark.parametrize("make", [make_game_lobby, make_game_finished])
def test_the_host_reports_a_name_once(make) -> None:  # type: ignore[no-untyped-def]
    game = make()
    guest = _guest(game)
    assert guest.user is not None
    guest.user.username = shown = "rude_name"
    guest.user.save()

    game_name_report(user=game.host, code=game.code, player_id=guest.pk)
    guest.user.username = "new_name"
    guest.user.save()
    game_name_report(user=game.host, code=game.code, player_id=guest.pk)

    report = QuizNameReport.objects.get()
    assert report.reported_name == shown
    assert (report.reported_user, report.reported_by) == (guest.user, game.host)
    assert report.handled_at is None


def test_only_the_host_reports() -> None:
    game = make_game_lobby(player_count=3)
    guest = _guest(game)
    other = game.players.get(seat=3)
    assert guest.user is not None
    with pytest.raises(PermissionDenied) as error:
        game_name_report(user=guest.user, code=game.code, player_id=other.pk)
    assert error.value.get_codes() == "not_host"
    with pytest.raises(QuizGamePlayer.DoesNotExist):
        game_name_report(user=UserFactory.create(), code=game.code, player_id=other.pk)


def test_refused_reports() -> None:
    lobby = make_game_lobby(player_count=3)
    assert lobby.host is not None
    seated_by_number = _guest(lobby)
    assert seated_by_number.user is not None
    seated_by_number.user.username = "someone@example.com"
    seated_by_number.user.save()
    former = lobby.players.get(seat=3)
    assert former.user is not None
    former.user.is_active = False
    former.user.save()
    playing = make_game_playing()

    for game, player in (
        (lobby, lobby.players.get(seat=1)),
        (lobby, seated_by_number),
        (lobby, former),
        (playing, _guest(playing)),
    ):
        assert game.host is not None
        with pytest.raises(Conflict) as error:
            game_name_report(user=game.host, code=game.code, player_id=player.pk)
        assert error.value.get_codes() == "report_not_available"
    assert not QuizNameReport.objects.exists()


def test_a_player_of_another_game_is_not_found() -> None:
    game, other = make_game_lobby(), make_game_lobby()
    assert game.host is not None
    with pytest.raises(QuizGamePlayer.DoesNotExist):
        game_name_report(user=game.host, code=game.code, player_id=_guest(other).pk)
