"""Inviting followers to a game (FR-30 to FR-34)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    request_follow,
)
from apps.notifications.models import Notification
from apps.quizzes.models import QuizGame, QuizGameInvite
from apps.quizzes.tests.factories import QuizGamePlayerFactory, make_game_lobby
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_throttle() -> Any:
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def host() -> CustomUser:
    return MemberFactory.create(username="hosting")


@pytest.fixture
def game(host: CustomUser) -> QuizGame:
    return make_game_lobby(player_count=1, host=host)


def _client(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _follower(host: CustomUser, **kwargs: Any) -> CustomUser:
    return FollowFactory.create(
        follower=MemberFactory.create(**kwargs), followed=host
    ).follower


def _url(game: QuizGame, action: str = "invites/") -> str:
    return f"/api/v1/quizzes/games/{game.code}/{action}"


def _invite(
    game: QuizGame, guest: CustomUser | str, by: CustomUser | None = None
) -> Any:
    user = by or game.host
    assert user is not None
    username = guest if isinstance(guest, str) else guest.username
    return _client(user).post(_url(game), {"username": username})


def _expect(response: Any, status: int, code: str) -> None:
    assert (response.status_code, response.json().get("code")) == (status, code)


def test_inviting_tells_the_follower_once_and_takes_no_seat(
    game: QuizGame, host: CustomUser
) -> None:
    guest = _follower(host, username="kwame")

    for name in ("kwame", "KWAME"):
        response = _invite(game, name)
        assert response.status_code == 200
        assert response.json() == {"invite_state": "invited"}

    assert QuizGameInvite.objects.get().user == guest
    notification = Notification.objects.get()
    assert (notification.recipient, notification.actor) == (guest, host)
    assert (notification.kind, notification.game) == ("quiz_invite", game)
    assert game.players.count() == 1


def test_a_new_game_gives_a_new_notification(host: CustomUser) -> None:
    guest = _follower(host)
    first = make_game_lobby(player_count=1, host=host)
    _invite(first, guest)
    QuizGame.objects.update(status="closed")
    _invite(make_game_lobby(player_count=1, host=host), guest)

    assert Notification.objects.filter(recipient=guest).count() == 2


def test_only_followers_can_be_invited(game: QuizGame, host: CustomUser) -> None:
    followed = MemberFactory.create()
    FollowFactory.create(follower=host, followed=followed)
    asker = MemberFactory.create()
    request_follow(follower=asker, followed=host)

    for person in (followed, asker, host):
        _expect(_invite(game, person), 409, "not_a_follower")
    assert not QuizGameInvite.objects.exists()


def test_blocked_and_unknown_people_look_the_same(
    game: QuizGame, host: CustomUser
) -> None:
    blocker = _follower(host)
    BlockFactory.create(blocker=blocker, blocked=host)

    answers = [_invite(game, name) for name in (blocker.username, "nobody")]
    assert [a.status_code for a in answers] == [404, 404]
    assert answers[0].json() == answers[1].json()


def test_guests_and_strangers_cannot_invite(game: QuizGame, host: CustomUser) -> None:
    guest, stranger = _follower(host), MemberFactory.create()
    QuizGamePlayerFactory(game=game, user=guest, seat=2)
    person = _follower(guest)

    _expect(_invite(game, person, by=guest), 403, "not_host")
    _expect(_client(guest).get(_url(game, "invitees/")), 403, "not_host")
    assert _invite(game, person, by=stranger).status_code == 404
    assert _client(stranger).get(_url(game, "invitees/")).status_code == 404
    for action, method in (("invites/", "post"), ("invitees/", "get")):
        assert getattr(APIClient(), method)(_url(game, action)).status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "playing"},
        {"status": "finished"},
        {"created_at": timezone.now() - timedelta(hours=3)},
    ],
)
def test_only_an_open_lobby(
    game: QuizGame, host: CustomUser, changes: dict[str, Any]
) -> None:
    guest = _follower(host)
    QuizGame.objects.filter(pk=game.pk).update(**changes)

    _expect(_invite(game, guest), 409, "game_not_in_lobby")
    _expect(_client(host).get(_url(game, "invitees/")), 409, "game_not_in_lobby")


def test_staff_hosts_have_no_followers(game: QuizGame, host: CustomUser) -> None:
    guest = _follower(host)
    host.is_staff = True
    host.save()

    _expect(_invite(game, guest), 409, "no_member_profile")
    _expect(_client(host).get(_url(game, "invitees/")), 409, "no_member_profile")


def test_players_are_in_the_game_and_removed_people_stay_out(
    game: QuizGame, host: CustomUser
) -> None:
    guest = _follower(host)
    _invite(game, guest)
    player = QuizGamePlayerFactory(game=game, user=guest, seat=2)
    assert _invite(game, guest).json() == {"invite_state": "in_game"}

    remove = _url(game, f"players/{player.pk}/remove/")
    assert _client(host).post(remove).status_code == 200

    assert not QuizGameInvite.objects.exists()
    _expect(_invite(game, guest), 409, "removed_from_game")
    assert _client(host).get(_url(game, "invitees/")).json()["results"] == []


def test_at_most_twenty_invites(game: QuizGame, host: CustomUser) -> None:
    guests = [_follower(host) for _ in range(21)]
    QuizGameInvite.objects.bulk_create(
        QuizGameInvite(game=game, user=guest) for guest in guests[:19]
    )

    assert _invite(game, guests[19]).status_code == 200
    _expect(_invite(game, guests[20]), 409, "too_many_invites")
    # Inviting someone again still changes nothing.
    assert _invite(game, guests[0]).status_code == 200


def test_the_list_shows_each_followers_state(game: QuizGame, host: CustomUser) -> None:
    _follower(host, username="amara", profile__display_name="Amara Okafor")
    invited = _follower(host, username="kwame")
    playing = _follower(host, username="thabo")
    private = PrivateMemberFactory.create(username="zainab")
    FollowFactory.create(follower=private, followed=host)
    _invite(game, invited)
    QuizGamePlayerFactory(game=game, user=playing, seat=2)
    client = _client(host)

    body = client.get(_url(game, "invitees/")).json()

    assert body["count"] == 4
    assert body["results"][3] == {
        "username": "amara",
        "name": "Amara Okafor",
        "avatar": None,
        "avatar_small": None,
        "invite_state": "can_invite",
    }
    states = {row["username"]: row["invite_state"] for row in body["results"]}
    assert states == {
        "zainab": "can_invite",
        "thabo": "in_game",
        "kwame": "invited",
        "amara": "can_invite",
    }
    found = client.get(_url(game, "invitees/"), {"search": "oka"}).json()
    assert [row["username"] for row in found["results"]] == ["amara"]
    page = client.get(_url(game, "invitees/"), {"page_size": 3}).json()
    assert len(page["results"]) == 3 and page["next"]


def test_the_list_takes_a_fixed_number_of_queries(
    game: QuizGame, host: CustomUser
) -> None:
    client, counts = _client(host), set()
    for _ in range(2):
        for _ in range(4):
            _follower(host)
        with CaptureQueriesContext(connection) as queries:
            client.get(_url(game, "invitees/"))
        counts.add(len(queries))

    assert len(counts) == 1


def test_invites_are_limited(
    monkeypatch: pytest.MonkeyPatch, game: QuizGame, host: CustomUser
) -> None:
    rates = dict(ScopedRateThrottle.THROTTLE_RATES)
    assert rates["quiz_game_invite"] == "60/hour"
    monkeypatch.setattr(
        ScopedRateThrottle, "THROTTLE_RATES", rates | {"quiz_game_invite": "1/hour"}
    )
    guest = _follower(host)

    assert _invite(game, guest).status_code == 200
    assert _invite(game, guest).status_code == 429
