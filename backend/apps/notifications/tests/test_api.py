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

from apps.events.models import Event
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.members.services import follow_create
from apps.members.tests.factories import FollowFactory, MemberFactory
from apps.notifications.models import Notification, NotificationKind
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


OLD_LOCATION = {
    "type": "physical",
    "web_url": None,
    "country": "United Kingdom",
    "state": "Secret old state",
    "city": "Leeds",
    "postcode": "Secret old postcode",
    "venue": None,
    "street": "Secret old street",
}
OLD: dict[str, Any] = {
    "title": "Afrobeat Night",
    "start_at": "2027-01-02T19:00:00+00:00",
    "end_at": "2027-01-02T23:00:00+00:00",
    "location": OLD_LOCATION,
}


def _changed(user: CustomUser, *, event: Event | None = None, **new: Any) -> Event:
    """Tell the user about a change, as the events app does."""

    event = event or EventFactory.create(category="music")
    EventBookmarkFactory.create(user=user, event=event)
    Notification.objects.create(
        recipient=user,
        kind=NotificationKind.EVENT_CHANGED,
        event=event,
        event_old=OLD,
        event_new={**OLD, **new},
    )
    return event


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
            "avatar_small": None,
            "is_private": False,
            "follow_state": "none",
        },
        "event": None,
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


def test_event_news_takes_a_fixed_number_of_queries() -> None:
    user = MemberFactory.create()
    client = _client(user)
    seen = set()
    for more in (1, 19):
        for _ in range(more):
            _changed(user, title="Afrobeats Night")
        with CaptureQueriesContext(connection) as queries:
            body = client.get(BASE, {"page_size": 20}).json()
        seen.add(len(queries))

    assert len(body["results"]) == 20
    assert len(seen) == 1


def test_a_changed_event_says_what_is_new_and_names_nobody() -> None:
    user = MemberFactory.create()
    event = _changed(
        user,
        title="Afrobeats Night",
        end_at="2027-01-03T00:00:00+00:00",
        location={
            **OLD_LOCATION,
            "country": "Nigeria",
            "city": "Lagos",
            "venue": "The Shrine",
            "street": "Secret new street",
        },
        timezone="Africa/Lagos",
    )

    response = _client(user).get(BASE)

    [item] = response.json()["results"]
    assert item.pop("created_at")
    assert item == {
        "id": Notification.objects.get().pk,
        "kind": "event_changed",
        "is_read": False,
        "actor": None,
        "event": {
            "id": event.pk,
            "category": "music",
            "changed": ["title", "time", "place"],
            "old": {
                "title": "Afrobeat Night",
                "start_at": "2027-01-02T19:00:00Z",
                "end_at": "2027-01-02T23:00:00Z",
                # Saved before events had a time zone.
                "timezone": "UTC",
                "place": {
                    "type": "physical",
                    "venue": None,
                    "city": "Leeds",
                    "country": "United Kingdom",
                },
            },
            "new": {
                "title": "Afrobeats Night",
                "start_at": "2027-01-02T19:00:00Z",
                "end_at": "2027-01-03T00:00:00Z",
                "timezone": "Africa/Lagos",
                "place": {
                    "type": "physical",
                    "venue": "The Shrine",
                    "city": "Lagos",
                    "country": "Nigeria",
                },
            },
        },
        "quiz_title": None,
        "invite_state": None,
        "game_code": None,
    }
    assert b"Secret" not in response.content


@pytest.mark.parametrize("field", ["street", "postcode", "state"])
def test_a_new_address_is_a_new_place_but_is_not_told(field: str) -> None:
    user = MemberFactory.create()
    _changed(user, location={**OLD_LOCATION, field: "Secret"})

    response = _client(user).get(BASE)

    event = response.json()["results"][0]["event"]
    assert event["changed"] == ["place"]
    assert event["old"]["place"] == event["new"]["place"]
    assert b"Secret" not in response.content


def test_an_online_event_never_gives_its_web_address() -> None:
    user = MemberFactory.create()
    online = {**dict.fromkeys(OLD_LOCATION), "type": "web"}
    _changed(user, location={**online, "web_url": "https://secret.example"})

    response = _client(user).get(BASE)

    event = response.json()["results"][0]["event"]
    assert event["changed"] == ["place"]
    assert event["new"]["place"] == {
        "type": "web",
        "venue": None,
        "city": None,
        "country": None,
    }
    assert b"secret.example" not in response.content


@pytest.mark.parametrize("factory", [MemberFactory, StaffUserFactory])
def test_a_removed_event_has_only_its_old_title_and_times(factory: Any) -> None:
    user = factory.create()
    Notification.objects.create(
        recipient=user,
        kind=NotificationKind.EVENT_REMOVED,
        event_old={key: OLD[key] for key in ("title", "start_at", "end_at")},
    )
    client = _client(user)

    [item] = client.get(BASE).json()["results"]

    assert client.get(f"{BASE}unread-count/").json() == {"count": 1}
    assert (item["kind"], item["actor"]) == ("event_removed", None)
    assert item["event"] == {
        "id": None,
        "category": None,
        "changed": [],
        "old": {
            "title": "Afrobeat Night",
            "start_at": "2027-01-02T19:00:00Z",
            "end_at": "2027-01-02T23:00:00Z",
            "timezone": "UTC",
            "place": None,
        },
        "new": None,
    }


def test_staff_get_event_news_and_nothing_about_people() -> None:
    staff = StaffUserFactory.create()
    Notification.objects.create(
        recipient=staff,
        actor=MemberFactory.create(),
        kind=NotificationKind.NEW_FOLLOWER,
    )
    client = _client(staff)
    assert client.get(BASE).json()["results"] == []
    assert client.get(f"{BASE}unread-count/").json() == {"count": 0}

    _changed(staff, title="Afrobeats Night")
    [item] = client.get(BASE).json()["results"]
    assert item["kind"] == "event_changed"
    assert client.get(f"{BASE}unread-count/").json() == {"count": 1}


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
