"""Following the people you played with (FR-29)."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.members.tests.factories import (
    BlockFactory,
    MemberFactory,
    PrivateMemberFactory,
    request_follow,
)
from apps.quizzes.game_selectors import game_get_by_code, game_state
from apps.quizzes.models import QuizGame
from apps.quizzes.tests.factories import (
    make_game_finished,
    make_game_lobby,
    make_game_playing,
)
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


def _seat(game: QuizGame, seat: int, user: CustomUser | None) -> CustomUser | None:
    game.players.filter(seat=seat).update(user=user)
    return user


def _members(game: QuizGame, user: CustomUser) -> dict[int, Any]:
    state = game_state(
        game=game_get_by_code(code=game.code), user=user, now=timezone.now()
    )
    seats = dict(game.players.values_list("pk", "seat"))
    return {seats[row["player_id"]]: row["member"] for row in state["results"]}


def test_results_hold_the_profiles_the_viewer_may_see() -> None:
    game = make_game_finished(player_count=6)
    viewer = MemberFactory.create()
    private = PrivateMemberFactory.create(username="zainab")
    _seat(game, 1, viewer)
    _seat(game, 2, MemberFactory.create(username="amara"))
    _seat(game, 3, private)
    _seat(game, 4, None)
    _seat(game, 5, MemberFactory.create(is_staff=True))
    _seat(game, 6, BlockFactory.create(blocked=viewer).blocker)
    request_follow(follower=viewer, followed=private)

    assert _members(game, viewer) == {
        1: None,
        2: {"username": "amara", "is_private": False, "follow_state": "none"},
        3: {"username": "zainab", "is_private": True, "follow_state": "requested"},
        4: None,
        5: None,
        6: None,
    }


def test_staff_and_inactive_players() -> None:
    game = make_game_finished(player_count=2)
    staff = _seat(game, 1, MemberFactory.create(is_staff=True))
    other = _seat(game, 2, MemberFactory.create())
    assert staff is not None and other is not None
    assert _members(game, staff) == {1: None, 2: None}

    CustomUser.objects.filter(pk=staff.pk).update(is_staff=False, is_active=False)
    assert _members(game, other) == {1: None, 2: None}


def _queries(game: QuizGame) -> int:
    viewer = MemberFactory.create()
    _seat(game, 1, viewer)
    for player in game.players.exclude(seat=1):
        assert player.seat is not None
        _seat(game, player.seat, MemberFactory.create())
    loaded = game_get_by_code(code=game.code)
    with CaptureQueriesContext(connection) as queries:
        game_state(game=loaded, user=viewer, now=timezone.now())
    return len(queries)


def test_queries_do_not_grow_with_players_and_come_only_after_the_end() -> None:
    finished = {_queries(make_game_finished(player_count=n)) for n in (2, 6)}
    assert len(finished) == 1

    # As many as before results had profiles: none in a lobby, answers and choices
    # while playing.
    assert _queries(make_game_lobby(player_count=6)) == 0
    playing = make_game_playing(player_count=6)
    viewer_queries = _queries(playing)
    assert viewer_queries <= 3
