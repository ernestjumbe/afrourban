"""Test factories and helpers for members."""

from __future__ import annotations

from datetime import date
from functools import partial
from typing import TYPE_CHECKING, Any

import factory
from django.utils import timezone

from apps.members.models import Block, Follow, FollowStatus
from apps.profiles.age import ADULT_AGE, latest_birth_date
from apps.profiles.models import Profile
from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from apps.users.models import CustomUser

ADULT_BORN = date(1990, 5, 17)


class MemberFactory(UserFactory):
    """A verified adult with a public profile. Set its fields as `profile__bio="..."`."""

    is_email_verified = True

    @factory.post_generation
    def profile(obj, create: bool, extracted: None, **fields: Any) -> None:  # type: ignore[no-untyped-def,misc]  # noqa: N805
        """Create the profile. A function gives its value when it is called."""

        values = {"date_of_birth": ADULT_BORN, **fields}
        Profile.objects.create(
            user=obj,  # type: ignore[misc]
            **{name: v() if callable(v) else v for name, v in values.items()},
        )


class PrivateMemberFactory(MemberFactory):
    """An adult who chose a private profile."""

    profile__is_private = True


def _young_born() -> date:
    return latest_birth_date(ADULT_AGE - 2, date.today())


class YoungMemberFactory(MemberFactory):
    """A member of 16, stored as registration does."""

    profile__is_private = True
    profile__date_of_birth = partial(_young_born)


class FollowFactory(factory.django.DjangoModelFactory):
    """An accepted follow. Pass `status="requested"` for a request."""

    class Meta:
        model = Follow

    follower = factory.SubFactory(MemberFactory)
    followed = factory.SubFactory(MemberFactory)
    status = FollowStatus.ACCEPTED
    accepted_at = factory.LazyAttribute(
        lambda obj: timezone.now() if obj.status == FollowStatus.ACCEPTED else None
    )


class BlockFactory(factory.django.DjangoModelFactory):
    """One member who blocked another."""

    class Meta:
        model = Block

    blocker = factory.SubFactory(MemberFactory)
    blocked = factory.SubFactory(MemberFactory)


def request_follow(*, follower: CustomUser, followed: CustomUser) -> Follow:
    """Store a request that waits for an answer."""

    return FollowFactory.create(
        follower=follower, followed=followed, status=FollowStatus.REQUESTED
    )
