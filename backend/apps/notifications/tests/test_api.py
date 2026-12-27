"""The notification endpoints (design 7.5)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
import yaml
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.members.services import follow_create
from apps.members.tests.factories import FollowFactory, MemberFactory
from apps.notifications.models import Notification
from apps.quizzes.game_services import game_invite_create
from apps.quizzes.models import QuizGame
from apps.quizzes.tests.factories import QuizGameFactory, QuizGamePlayerFactory
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/notifications/"


def _client(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _followers(user: CustomUser, count: int) -> None:
    for _ in range(count):
        follow_create(user=MemberFactory.create(), username=user.username)


def _invite() -> tuple[QuizGame, CustomUser]:
    guest = MemberFactory.create()
    game = QuizGameFactory(host=MemberFactory.create())
    QuizGamePlayerFactory(game=game, user=game.host)
    assert game.host is not None
    FollowFactory.create(follower=guest, followed=game.host)
    game_invite_create(user=game.host, code=game.code, username=guest.username)
    return game, guest


def test_the_list_names_the_actor_and_holds_no_ids_of_people() -> None:
    user = MemberFactory.create()
    actor = MemberFactory.create(username="kwame", profile__display_name="Kwame")
    follow_create(user=actor, username=user.username)

    body = _client(user).get(BASE).json()

    [item] = body["results"]
    assert item.pop("created_at")
    assert item == {
        "id": Notification.objects.get().pk,
        "kind": "new_follower",
        "is_read": False,
        "actor": {
            "username": "kwame",
            "name": "Kwame",
            "avatar": None,
            "is_private": False,
            "follow_state": "none",
        },
        "quiz_title": None,
        "invite_state": None,
        "game_code": None,
    }


@pytest.mark.parametrize(
    ("changes", "state"),
    [
        ({}, "open"),
        ({"status": "playing"}, "started"),
        ({"status": "finished"}, "over"),
        ({"status": "closed"}, "over"),
        ({"created_at": timezone.now() - timedelta(hours=3)}, "over"),
    ],
)
def test_an_invite_has_a_code_only_while_it_can_be_used(
    changes: dict[str, Any], state: str
) -> None:
    game, guest = _invite()
    QuizGame.objects.filter(pk=game.pk).update(**changes)

    [item] = _client(guest).get(BASE).json()["results"]

    assert item["quiz_title"] == game.quiz.title
    assert item["invite_state"] == state
    assert item["game_code"] == (game.code if state == "open" else None)


def test_reading_marks_what_was_seen() -> None:
    user = MemberFactory.create()
    _followers(user, 3)
    client = _client(user)
    newest, middle, _ = client.get(BASE).json()["results"]
    assert client.get(f"{BASE}unread-count/").json() == {"count": 3}

    response = client.post(f"{BASE}read/", {"up_to_id": middle["id"]})

    assert response.status_code == 204
    assert client.get(f"{BASE}unread-count/").json() == {"count": 1}
    read = [item["is_read"] for item in client.get(BASE).json()["results"]]
    assert read == [False, True, True]
    for bad in ({}, {"up_to_id": 0}, {"up_to_id": "x"}):
        assert client.post(f"{BASE}read/", bad).status_code == 400
    assert newest["id"] > middle["id"]


def test_lists_are_paged_and_take_a_fixed_number_of_queries() -> None:
    user = MemberFactory.create()
    client = _client(user)
    counts: dict[str, set[int]] = {BASE: set(), f"{BASE}unread-count/": set()}
    for _ in range(2):
        _followers(user, 4)
        for url, seen in counts.items():
            with CaptureQueriesContext(connection) as queries:
                assert client.get(url).status_code == 200
            seen.add(len(queries))

    assert counts == {BASE: {5}, f"{BASE}unread-count/": {2}}
    page = client.get(BASE, {"page_size": 5}).json()
    assert (page["count"], len(page["results"])) == (8, 5)
    assert len(client.get(page["next"]).json()["results"]) == 3


def test_staff_get_an_empty_list() -> None:
    client = _client(StaffUserFactory.create())

    assert client.get(BASE).json()["results"] == []
    assert client.get(f"{BASE}unread-count/").json() == {"count": 0}


def test_signed_out_people_get_nothing_and_the_docs_say_so() -> None:
    expected = {BASE: "get", f"{BASE}unread-count/": "get", f"{BASE}read/": "post"}
    for url, method in expected.items():
        assert getattr(APIClient(), method)(url).status_code == 401

    def paths(url: str, client: APIClient) -> dict[str, Any]:
        schema = yaml.safe_load(client.get(url).content.decode("utf-8"))
        return {p: ops for p, ops in schema["paths"].items() if "notifications" in p}

    docs = "/api/v1/docs/{}/schema/"
    internal = paths(docs.format("internal"), _client(MemberFactory.create()))
    assert {p: next(iter(ops)) for p, ops in internal.items()} == expected
    for url, method in expected.items():
        assert internal[url][method]["x-access-scope"] == "authenticated"
    assert paths(docs.format("public"), APIClient()) == {}
