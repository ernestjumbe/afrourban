"""Tests for codes and the names players see (FR-3, FR-12, FR-13, FR-49)."""

from __future__ import annotations

import pytest

from apps.profiles.models import Profile
from apps.quizzes.game_selectors import (
    game_get_by_code,
    game_get_for_player,
    normalize_game_code,
    player_can_be_reported,
    player_name,
)
from apps.quizzes.models import QuizGame, QuizGamePlayer
from apps.quizzes.tests.factories import QuizGamePlayerFactory, make_game_lobby
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _player(*, username: str, display_name: str | None) -> QuizGamePlayer:
    user = UserFactory()
    Profile.objects.filter(user=user).delete()
    if display_name is not None:
        Profile.objects.create(user=user, display_name=display_name)
    player = QuizGamePlayerFactory(user=user, seat=3)
    player = QuizGamePlayer.objects.select_related("user__profile").get(pk=player.pk)
    # Set on the object only: the database refuses a username with "@".
    player.user.username = username
    return player


@pytest.mark.parametrize(
    ("username", "display_name", "expected", "reportable"),
    [
        ("amina_o", " Amina ", "Amina", True),
        ("amina_o", "", "amina_o", True),
        ("amina_o", "   ", "amina_o", True),
        ("amina_o", None, "amina_o", True),
        ("amina_o", "amina@example.com", "amina_o", True),
        ("amina@example.com", "", "Player 3", False),
        ("amina@example.com", "amina@example.com", "Player 3", False),
    ],
)
def test_name_order(
    username: str, display_name: str | None, expected: str, reportable: bool
) -> None:
    player = _player(username=username, display_name=display_name)
    assert player_name(player) == expected
    assert player_can_be_reported(player) is reportable


def test_deactivated_and_deleted_players_are_former_players() -> None:
    player = _player(username="amina_o", display_name="Amina")
    assert player.user is not None
    player.user.is_active = False
    assert player_name(player) == "Former player"
    assert not player_can_be_reported(player)
    player.user = None
    assert player_name(player) == "Former player"
    assert not player_can_be_reported(player)


def test_codes_ignore_case_spaces_and_hyphens() -> None:
    assert normalize_game_code(" k7m-pq 4\n") == "K7MPQ4"


def test_games_are_found_by_code_and_player() -> None:
    game = make_game_lobby(code="K7MPQ4")
    assert game_get_by_code(code="k7m pq4") == game
    assert game_get_for_player(user=game.host, code="K7MPQ4") == game
    with pytest.raises(QuizGame.DoesNotExist):
        game_get_for_player(user=UserFactory(), code="K7MPQ4")
    with pytest.raises(QuizGame.DoesNotExist):
        game_get_by_code(code="AAAAAA")
