"""The member endpoints that read (design 7.5)."""

from __future__ import annotations

from typing import Any

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.members.selectors import PARTS
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    YoungMemberFactory,
    request_follow,
)
from apps.quizzes.models import AttemptStatus
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizFactory,
    TagFactory,
    make_game_finished,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/members/"
ALL_ON = {f"profile__show_{part}": True for part in PARTS}


@pytest.fixture(autouse=True)
def _clear_throttle() -> Any:
    cache.clear()
    yield
    cache.clear()


def client_for(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _play(user: CustomUser, *, count: int = 1) -> None:
    for _ in range(count):
        quiz = QuizFactory(title="Highlife legends", is_published=True)
        quiz.tags.add(TagFactory(name="Music"))
        QuizAttemptFactory(
            user=user,
            quiz=quiz,
            status=AttemptStatus.COMPLETED,
            correct_count=2,
            ended_at=timezone.now(),
        )


def test_a_stranger_sees_a_private_profile_without_details() -> None:
    PrivateMemberFactory.create(
        username="amara",
        profile__display_name="Amara Okafor",
        profile__bio="Secret",
        **ALL_ON,
    )

    response = client_for(MemberFactory.create()).get(f"{BASE}AMARA/")

    assert response.status_code == 200
    assert response.json() == {
        "username": "amara",
        "name": "Amara Okafor",
        "avatar": None,
        "avatar_small": None,
        "is_private": True,
        "follow_state": "none",
        "bio": None,
        "solo_quizzes": None,
        "group_quizzes": None,
        "following": None,
        "followers": None,
        "settings": None,
    }


def test_visible_parts_have_a_count_and_five_items() -> None:
    member = MemberFactory.create(
        profile__bio="Hello", profile__avatar="avatars/a.png", **ALL_ON
    )
    _play(member, count=6)
    for _ in range(6):
        FollowFactory.create(followed=member)
    PrivateMemberFactory.create()
    FollowFactory.create(follower=PrivateMemberFactory.create(), followed=member)

    body = client_for(MemberFactory.create()).get(f"{BASE}{member.username}/").json()

    assert body["bio"] == "Hello"
    assert body["avatar"].startswith("http://testserver/")
    assert body["avatar"].endswith("/avatars/a.png")
    assert body["solo_quizzes"]["count"] == 6
    assert len(body["solo_quizzes"]["results"]) == 5
    row = body["solo_quizzes"]["results"][0]
    assert row["title"] == "Highlife legends"
    assert [tag["name"] for tag in row["tags"]] == ["Music"]
    assert (row["best_correct"], row["best_total"]) == (2, 3)
    assert row["best_place"] is None
    assert body["followers"]["count"] == 6
    assert len(body["followers"]["results"]) == 5
    assert body["followers"]["results"][0]["follow_state"] == "none"
    assert body["group_quizzes"] == {"count": 0, "results": []}
    assert body["following"] == {"count": 0, "results": []}


def test_members_see_their_own_hidden_parts_and_settings() -> None:
    member = YoungMemberFactory.create(profile__show_following=True)

    body = client_for(member).get(f"{BASE}{member.username}/").json()

    assert body["follow_state"] == "self"
    assert body["settings"] == {
        "show_solo_quizzes": False,
        "show_group_quizzes": False,
        "show_following": True,
        "show_followers": False,
    }
    assert all(body[part] == {"count": 0, "results": []} for part in PARTS)


def test_staff_see_a_profile_without_a_follow_state() -> None:
    member = MemberFactory.create()

    body = client_for(StaffUserFactory.create()).get(f"{BASE}{member.username}/")

    assert body.status_code == 200
    assert body.json()["follow_state"] is None


@pytest.mark.parametrize(
    "path",
    ["", "quizzes/?kind=solo", "quizzes/?kind=together", "following/", "followers/"],
)
def test_every_reason_for_404_gives_the_same_body(path: str) -> None:
    viewer = MemberFactory.create()
    blocker = MemberFactory.create(username="target", **ALL_ON)
    client = client_for(viewer)

    def answer() -> dict[str, Any]:
        response = client.get(f"{BASE}target/{path}")
        assert response.status_code == 404
        return response.json()

    block = BlockFactory.create(blocker=blocker, blocked=viewer)
    bodies = [answer()]
    block.delete()
    assert client.get(f"{BASE}target/{path}").status_code == 200
    for field, value in (("is_active", False), ("is_staff", True)):
        CustomUser.objects.filter(pk=blocker.pk).update(**{field: value})
        bodies.append(answer())
    CustomUser.objects.filter(pk=blocker.pk).update(username="other")
    bodies.append(answer())
    if path:
        MemberFactory.create(username="target")  # everything off
        bodies.append(answer())

    assert all(body == bodies[0] for body in bodies)


def test_quizzes_are_paged_and_need_a_kind() -> None:
    member = MemberFactory.create(**ALL_ON)
    _play(member, count=3)
    client = client_for(MemberFactory.create())
    url = f"{BASE}{member.username}/quizzes/"

    first = client.get(url, {"kind": "solo", "page_size": 2}).json()
    assert (first["count"], len(first["results"])) == (3, 2)
    assert first["previous"] is None
    second = client.get(first["next"]).json()
    assert (len(second["results"]), second["next"]) == (1, None)
    assert client.get(second["previous"]).json() == first
    assert client.get(url, {"kind": "together"}).json()["count"] == 0
    for query in ({}, {"kind": "all"}, {"kind": "solo", "page": 0}):
        assert client.get(url, query).status_code == 400


def test_lists_of_people_are_paged_and_leave_private_members_out() -> None:
    member = MemberFactory.create(**ALL_ON)
    shown = MemberFactory.create()
    hidden = PrivateMemberFactory.create()
    for person in (shown, hidden):
        FollowFactory.create(follower=person, followed=member)
        FollowFactory.create(follower=member, followed=person)

    for path in ("followers/", "following/"):
        url = f"{BASE}{member.username}/{path}"
        seen = client_for(MemberFactory.create()).get(url).json()
        assert seen["count"] == 1
        assert [p["username"] for p in seen["results"]] == [shown.username]
        own = client_for(member).get(url, {"page_size": 1}).json()
        assert own["count"] == 2 and len(own["results"]) == 1


def test_search_finds_people_and_needs_two_characters() -> None:
    MemberFactory.create(username="amara")
    client = client_for(MemberFactory.create())

    body = client.get(BASE, {"search": "ama"}).json()
    assert [person["username"] for person in body["results"]] == ["amara"]
    for query in ({}, {"search": ""}, {"search": "a"}, {"search": " a "}):
        assert client.get(BASE, query).status_code == 400


def test_the_callers_requests_and_blocked_people() -> None:
    member = PrivateMemberFactory.create()
    asker, blocked = MemberFactory.create(), MemberFactory.create()
    request_follow(follower=asker, followed=member)
    BlockFactory.create(blocker=member, blocked=blocked)
    client = client_for(member)

    requests = client.get(f"{BASE}me/requests/").json()
    assert [p["username"] for p in requests["results"]] == [asker.username]
    assert requests["results"][0]["follow_state"] == "none"
    blocks = client.get(f"{BASE}me/blocked/").json()
    assert [p["username"] for p in blocks["results"]] == [blocked.username]


def _strings(value: Any) -> list[str]:
    """Every key and value in an answer, as text."""

    if isinstance(value, dict):
        return [s for k, v in value.items() for s in [str(k), *_strings(v)]]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return [str(value)]


def test_no_answer_about_someone_else_leaks_private_data() -> None:
    """No email, user ID, age, phone number, date of birth, attempt ID or game code."""

    quiz_ids = 5_000_000
    viewer = MemberFactory.create()
    member = MemberFactory.create(
        pk=777_001,
        username="target",
        email="secret@example.com",
        profile__display_name="secret@example.com",
        profile__phone_number="+4470012345",
        **ALL_ON,
    )
    FollowFactory.create(follower=viewer, followed=member)
    FollowFactory.create(follower=member, followed=viewer)
    # A follow from the owner, so that "target" is also in somebody's lists.
    host = MemberFactory.create(username="hosting", **ALL_ON)
    FollowFactory.create(follower=member, followed=host)
    FollowFactory.create(follower=host, followed=member)
    quiz = QuizFactory(pk=quiz_ids, is_published=True)
    attempt = QuizAttemptFactory(
        pk=888_001,
        user=member,
        quiz=quiz,
        status=AttemptStatus.COMPLETED,
        correct_count=1,
        ended_at=timezone.now(),
    )
    game = make_game_finished(player_count=2)
    game.quiz.is_published = True
    game.quiz.save()
    player = game.players.get(seat=1)
    game.attempts.filter(user=player.user).update(user=member)
    player.user = member
    player.save()

    client = client_for(viewer)
    urls = [
        "target/",
        "hosting/",
        "?search=target",
        "target/quizzes/?kind=solo",
        "target/quizzes/?kind=together",
        "target/following/",
        "target/followers/",
        "hosting/followers/",
        f"{viewer.username}/followers/",
    ]
    for url in urls:
        response = client.get(BASE + url)
        assert response.status_code == 200, url
        strings = _strings(response.json())
        text = "\n".join(strings)
        assert "secret" not in text, url
        assert "@" not in text, url
        assert "+44" not in text and "1990" not in text, url
        assert game.code not in text, url
        exact = {str(member.pk), str(attempt.pk)}
        exact |= {str(a.pk) for a in game.attempts.all() if a.pk > 100}
        assert not exact & set(strings), url
        forbidden = {"id", "user_id", "email", "age", "date_of_birth", "phone_number"}
        keys = _keys(response.json(), skip="tags")
        assert not forbidden & keys, url
        assert not {k for k in keys if "attempt" in k or "code" in k or "game" in k}
    together = client.get(f"{BASE}target/quizzes/?kind=together").json()
    assert together["count"] == 1


def _keys(value: Any, *, skip: str) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {
            k for key, v in value.items() if key != skip for k in _keys(v, skip=skip)
        }
    if isinstance(value, list):
        return {k for item in value for k in _keys(item, skip=skip)}
    return set()
