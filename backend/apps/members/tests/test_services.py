"""Following, requests and privacy (FR-16 to FR-21, FR-43, FR-44, FR-57)."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.exceptions import APIException

from apps.common.exceptions import Conflict
from apps.members.models import Follow, FollowStatus
from apps.members.selectors import PARTS
from apps.members.services import (
    follow_create,
    follow_delete,
    follower_remove,
    privacy_update,
    request_accept,
    request_decline,
)
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    YoungMemberFactory,
    request_follow,
)
from apps.notifications.models import Notification
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db


def _told() -> list[tuple[Any, ...]]:
    return list(
        Notification.objects.order_by("pk").values_list("recipient", "actor", "kind")
    )


def _status(follower: CustomUser, followed: CustomUser) -> str | None:
    return (
        Follow.objects.filter(follower=follower, followed=followed)
        .values_list("status", flat=True)
        .first()
    )


def test_following_a_public_member_works_at_once() -> None:
    user, member = MemberFactory.create(), MemberFactory.create(username="amara")

    for _ in range(2):
        assert follow_create(user=user, username="AMARA") == "following"

    assert Follow.objects.get().accepted_at is not None
    assert _told() == [(member.pk, user.pk, "new_follower")]


@pytest.mark.parametrize("factory", [PrivateMemberFactory, YoungMemberFactory])
def test_following_a_private_member_asks(factory: Any) -> None:
    user, member = MemberFactory.create(), factory.create()

    for _ in range(2):
        assert follow_create(user=user, username=member.username) == "requested"

    assert Follow.objects.get().accepted_at is None
    assert _told() == [(member.pk, user.pk, "follow_request")]


def test_stopping_and_following_again_tells_once() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()
    for _ in range(2):
        follow_create(user=user, username=member.username)
        assert follow_delete(user=user, username=member.username) == "none"
    assert follow_delete(user=user, username=member.username) == "none"

    assert not Follow.objects.exists()
    assert len(_told()) == 1


def test_a_request_can_be_withdrawn() -> None:
    user, member = MemberFactory.create(), PrivateMemberFactory.create()
    request_follow(follower=user, followed=member)

    follow_delete(user=user, username=member.username)

    assert not Follow.objects.exists()


def test_accepting_tells_the_asker_once() -> None:
    member, asker = PrivateMemberFactory.create(), MemberFactory.create()
    request_follow(follower=asker, followed=member)

    for _ in range(2):
        request_accept(user=member, username=asker.username)

    assert Follow.objects.get().accepted_at is not None
    assert _status(asker, member) == FollowStatus.ACCEPTED
    assert _told() == [(asker.pk, member.pk, "request_accepted")]


def test_a_withdrawn_request_cannot_be_accepted() -> None:
    member, asker = PrivateMemberFactory.create(), MemberFactory.create()

    with pytest.raises(Follow.DoesNotExist):
        request_accept(user=member, username=asker.username)


def test_declining_removes_only_a_request_and_tells_nobody() -> None:
    member, asker = PrivateMemberFactory.create(), MemberFactory.create()
    follower = MemberFactory.create()
    request_follow(follower=asker, followed=member)
    FollowFactory.create(follower=follower, followed=member)

    for person in (asker, asker, follower):
        request_decline(user=member, username=person.username)

    assert _status(asker, member) is None
    assert _status(follower, member) == FollowStatus.ACCEPTED
    assert _told() == []


def test_removing_a_follower_leaves_the_other_direction_and_tells_nobody() -> None:
    member, follower = MemberFactory.create(), MemberFactory.create()
    FollowFactory.create(follower=follower, followed=member)
    FollowFactory.create(follower=member, followed=follower)

    for _ in range(2):
        follower_remove(user=member, username=follower.username)

    assert _status(follower, member) is None
    assert _status(member, follower) == FollowStatus.ACCEPTED
    assert _told() == []


def test_nobody_follows_themselves() -> None:
    user = MemberFactory.create()

    with pytest.raises(APIException) as error:
        follow_create(user=user, username=user.username)
    assert error.value.get_codes() == ["cannot_follow_self"]


def test_blocked_and_unknown_people_are_the_same() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()
    BlockFactory.create(blocker=member, blocked=user)

    for username in (member.username, "nobody"):
        with pytest.raises(CustomUser.DoesNotExist):
            follow_create(user=user, username=username)


@pytest.mark.parametrize(
    "service",
    [follow_create, follow_delete, request_accept, request_decline, follower_remove],
)
def test_staff_have_no_member_profile(service: Any) -> None:
    with pytest.raises(Conflict) as error:
        service(
            user=StaffUserFactory.create(is_email_verified=True),
            username=MemberFactory.create().username,
        )
    assert error.value.get_codes() == "no_member_profile"


def test_going_private_keeps_followers() -> None:
    member = MemberFactory.create()
    FollowFactory.create(followed=member)

    privacy_update(user=member, is_private=True)

    member.profile.refresh_from_db()
    assert member.profile.is_private
    assert Follow.objects.get().status == FollowStatus.ACCEPTED


def test_going_public_accepts_and_tells_everyone_who_waits() -> None:
    member = PrivateMemberFactory.create()
    askers = [MemberFactory.create() for _ in range(2)]
    for asker in askers:
        request_follow(follower=asker, followed=member)
    request_follow(follower=member, followed=PrivateMemberFactory.create())

    privacy_update(user=member, is_private=False)

    for asker in askers:
        assert _status(asker, member) == FollowStatus.ACCEPTED
    assert Follow.objects.filter(status=FollowStatus.REQUESTED).count() == 1
    assert sorted(_told()) == sorted(
        (asker.pk, member.pk, "request_accepted") for asker in askers
    )


def test_changing_parts_of_a_private_profile_accepts_nobody() -> None:
    member = PrivateMemberFactory.create()
    request_follow(follower=MemberFactory.create(), followed=member)

    privacy_update(user=member, show_followers=True)

    member.profile.refresh_from_db()
    assert member.profile.show_followers and not member.profile.show_following
    assert Follow.objects.get().status == FollowStatus.REQUESTED


@pytest.mark.parametrize("born", ["young", None])
def test_under_18_or_without_a_date_stays_private_but_chooses_parts(
    born: str | None,
) -> None:
    member = (
        YoungMemberFactory.create()
        if born
        else MemberFactory.create(profile__date_of_birth=None)
    )

    with pytest.raises(Conflict) as error:
        privacy_update(user=member, is_private=False, show_following=True)
    assert error.value.get_codes() == "private_until_18"
    member.profile.refresh_from_db()
    assert not member.profile.show_following

    privacy_update(user=member, is_private=True, **{f"show_{p}": True for p in PARTS})  # type: ignore[arg-type]
    member.profile.refresh_from_db()
    assert all(getattr(member.profile, f"show_{part}") for part in PARTS)
