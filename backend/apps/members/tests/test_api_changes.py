"""The member endpoints that change something, their errors and limits."""

from __future__ import annotations

from typing import Any

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.members.models import Block, Follow, ProfileReport
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    YoungMemberFactory,
    request_follow,
)
from apps.members.tests.test_api_members import BASE, client_for
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

# Every route with a method, for tests that treat them all alike.
READS = [
    "?search=someone",
    "someone/",
    "someone/quizzes/?kind=solo",
    "someone/following/",
    "someone/followers/",
]
OWN_READS = ["me/privacy/", "me/requests/", "me/blocked/"]
CHANGES = [
    ("post", "someone/follow/"),
    ("delete", "someone/follow/"),
    ("post", "someone/block/"),
    ("delete", "someone/block/"),
    ("patch", "me/privacy/"),
    ("post", "me/requests/someone/accept/"),
    ("post", "me/requests/someone/decline/"),
    ("delete", "me/followers/someone/"),
]
REPORT = ("post", "someone/report/")


@pytest.fixture(autouse=True)
def _clear_throttle() -> Any:
    cache.clear()
    yield
    cache.clear()


@pytest.mark.parametrize(
    ("method", "path"),
    [*[("get", path) for path in READS + OWN_READS], *CHANGES, REPORT],
)
def test_signed_out_people_get_nothing(method: str, path: str) -> None:
    MemberFactory.create(username="someone")

    assert getattr(APIClient(), method)(BASE + path).status_code == 401


@pytest.mark.parametrize(
    ("method", "path"), [*[("get", path) for path in OWN_READS], *CHANGES]
)
def test_staff_have_no_member_profile(method: str, path: str) -> None:
    MemberFactory.create(username="someone")

    response = getattr(client_for(StaffUserFactory.create()), method)(BASE + path)

    assert response.status_code == 409
    assert response.json()["code"] == "no_member_profile"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        change
        for change in [*CHANGES, REPORT]
        if change not in (("delete", "someone/block/"), ("patch", "me/privacy/"))
    ],
)
def test_changes_to_unknown_and_blocked_people_look_the_same(
    method: str, path: str
) -> None:
    user = MemberFactory.create()
    client = client_for(user)

    def send() -> Any:
        response = getattr(client, method)(BASE + path, {"reason": "name"})
        assert response.status_code == 404
        return response.json()

    unknown = send()
    BlockFactory.create(blocker=MemberFactory.create(username="someone"), blocked=user)
    assert send() == unknown


@pytest.mark.parametrize("action", ["follow", "block", "report"])
def test_nobody_does_it_to_themselves(action: str) -> None:
    user = MemberFactory.create()

    response = client_for(user).post(
        f"{BASE}{user.username}/{action}/", {"reason": "name"}
    )

    assert response.status_code == 400
    assert response.json()["code"] == f"cannot_{action}_self"


def test_follow_and_unfollow_answer_with_the_state() -> None:
    client = client_for(MemberFactory.create())
    for member, state in (
        (MemberFactory.create(), "following"),
        (PrivateMemberFactory.create(), "requested"),
    ):
        url = f"{BASE}{member.username}/follow/"
        response = client.post(url)
        assert (response.status_code, response.json()) == (200, {"follow_state": state})
        profile = client.get(f"{BASE}{member.username}/").json()
        assert profile["follow_state"] == state
        response = client.delete(url)
        assert (response.status_code, response.json()) == (
            200,
            {"follow_state": "none"},
        )


def test_answering_requests_and_removing_a_follower() -> None:
    member = PrivateMemberFactory.create()
    first, second = MemberFactory.create(), MemberFactory.create()
    for asker in (first, second):
        request_follow(follower=asker, followed=member)
    client = client_for(member)

    requests = f"{BASE}me/requests/"
    assert client.post(f"{requests}{first.username}/accept/").status_code == 204
    assert client.post(f"{requests}{second.username}/decline/").status_code == 204
    assert Follow.objects.get().follower == first
    assert client.post(f"{requests}{second.username}/accept/").status_code == 404
    url = f"{BASE}me/followers/{first.username}/"
    assert client.delete(url).status_code == 204
    assert not Follow.objects.exists()


def test_block_and_unblock() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()
    url = f"{BASE}{member.username}/block/"
    client = client_for(user)

    assert client.post(url).status_code == 204
    assert Block.objects.exists()
    assert client.get(f"{BASE}{member.username}/").status_code == 404
    assert client.delete(url).status_code == 204
    assert client.get(f"{BASE}{member.username}/").status_code == 200


def test_report() -> None:
    member = MemberFactory.create()
    client = client_for(StaffUserFactory.create())
    url = f"{BASE}{member.username}/report/"

    for body in ({}, {"reason": "x"}, {"reason": "bio", "note": "x" * 501}):
        assert client.post(url, body).status_code == 400
    response = client.post(url, {"reason": "bio", "note": "x" * 500})
    assert response.status_code == 204
    assert ProfileReport.objects.get().reason == "bio"


def test_privacy_settings() -> None:
    member = MemberFactory.create(username="amara")
    FollowFactory.create(followed=member)
    client = client_for(member)
    url = f"{BASE}me/privacy/"

    start = {
        "username": "amara",
        "is_private": False,
        "is_locked": False,
        "show_solo_quizzes": False,
        "show_group_quizzes": False,
        "show_following": False,
        "show_followers": False,
        "follower_count": 1,
        "request_count": 0,
    }
    assert client.get(url).json() == start

    changes = {"is_private": True, "show_following": True}
    response = client.patch(url, {**changes, "username": "x"}, format="json")
    assert response.status_code == 200
    assert response.json() == start | changes
    request_follow(follower=MemberFactory.create(), followed=member)
    assert client.get(url).json()["request_count"] == 1
    opened = client.patch(url, {"is_private": False}, format="json").json()
    assert (opened["follower_count"], opened["request_count"]) == (2, 0)
    assert opened["show_following"] is True
    bad = client.patch(url, {"is_private": None}, format="json")
    assert bad.status_code == 400


def test_a_member_under_18_cannot_open_the_profile() -> None:
    client = client_for(YoungMemberFactory.create())
    url = f"{BASE}me/privacy/"

    assert client.get(url).json()["is_locked"] is True
    response = client.patch(url, {"is_private": False}, format="json")
    assert response.status_code == 409
    assert response.json()["code"] == "private_until_18"
    response = client.patch(url, {"show_following": True}, format="json")
    assert response.json()["show_following"] is True


@pytest.mark.parametrize(
    ("scope", "method", "path"),
    [
        ("member_search", "get", "?search=someone"),
        ("member_follow", "post", "someone/follow/"),
        ("profile_report", "post", "someone/report/"),
    ],
)
def test_limits_are_for_each_user(
    monkeypatch: pytest.MonkeyPatch, scope: str, method: str, path: str
) -> None:
    rates = dict(ScopedRateThrottle.THROTTLE_RATES)
    assert scope in rates
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", rates | {scope: "2/hour"})
    MemberFactory.create(username="someone")
    client, other = (
        client_for(MemberFactory.create()),
        client_for(MemberFactory.create()),
    )

    def send(who: APIClient) -> int:
        data = {"reason": "name"} if method == "post" else None
        return getattr(who, method)(BASE + path, data).status_code

    assert [send(client) < 300 for _ in range(2)] == [True, True]
    assert send(client) == 429
    assert send(other) < 300
