"""The old endpoint by user ID follows the rules of the members app (FR-52)."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    request_follow,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db


def _get(viewer: CustomUser, member: CustomUser) -> Any:
    client = APIClient()
    client.force_authenticate(user=viewer)
    return client.get(f"/api/v1/profiles/{member.pk}/")


def test_others_never_see_the_age_and_a_bio_only_when_they_may() -> None:
    public = MemberFactory.create(profile__bio="Hello", profile__display_name="Amara")
    private = PrivateMemberFactory.create(profile__bio="Hello")
    follower, asker = MemberFactory.create(), MemberFactory.create()
    FollowFactory.create(follower=follower, followed=private)
    request_follow(follower=asker, followed=private)

    for viewer, member, bio in (
        (asker, public, "Hello"),
        (follower, private, "Hello"),
        (asker, private, ""),
        (StaffUserFactory.create(), private, ""),
    ):
        body = _get(viewer, member).json()
        assert body["bio"] == bio
        assert body["age"] is None and body["age_verified"] is False
        assert set(body) == {
            "user_id",
            "display_name",
            "bio",
            "avatar",
            "avatar_small",
            "age",
            "age_verified",
            "created_at",
        }


@pytest.mark.parametrize("reason", ["blocked", "blocker", "inactive", "staff"])
def test_no_page_means_404(reason: str) -> None:
    viewer = MemberFactory.create()
    member = MemberFactory.create(
        is_active=reason != "inactive", is_staff=reason == "staff"
    )
    if reason == "blocked":
        BlockFactory.create(blocker=viewer, blocked=member)
    if reason == "blocker":
        BlockFactory.create(blocker=member, blocked=viewer)

    assert _get(viewer, member).status_code == 404


@pytest.mark.parametrize("fields", [{}, {"is_staff": True}])
def test_the_owner_still_sees_everything(fields: dict[str, bool]) -> None:
    member = PrivateMemberFactory.create(
        profile__bio="Hello",
        profile__age_verification_status="self_declared",
        **fields,
    )

    body = _get(member, member).json()

    assert body["bio"] == "Hello"
    assert body["email"] == member.email
    assert body["age"] == member.profile.age
    assert body["age_verified"] is True
