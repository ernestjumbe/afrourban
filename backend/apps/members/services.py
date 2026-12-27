"""Following, requests and privacy (FR-16 to FR-21, FR-43, FR-44, FR-57).

Every change locks the profiles involved and then reads the state again (design 7.4).
Nobody is told about a declined request or a removed follower.
"""

from __future__ import annotations

from typing import Unpack, TypedDict

import structlog
from django.db import transaction
from django.utils import timezone

from apps.members.exceptions import (
    cannot_do_to_self,
    no_member_profile,
    private_until_18,
)
from apps.members.locks import lock_profiles
from apps.members.models import Follow, FollowStatus
from apps.members.selectors import is_member, member_get, members_visible_to
from apps.notifications.models import NotificationKind
from apps.notifications.services import notification_create
from apps.profiles.models import Profile
from apps.profiles.selectors import profile_is_locked_private, profile_is_private
from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)


class PrivacyChanges(TypedDict, total=False):
    """The settings that the member sent."""

    is_private: bool
    show_solo_quizzes: bool
    show_group_quizzes: bool
    show_following: bool
    show_followers: bool


def log_member_outcome(
    *, outcome: str, user_id: int, other_id: int | None = None
) -> None:
    """Log with IDs only: never names, notes or search words."""

    logger.info("member_outcome", outcome=outcome, user_id=user_id, other_id=other_id)


def require_member(user: CustomUser) -> None:
    """Raise ``409 no_member_profile`` for someone without a profile page."""

    if not is_member(user):
        raise no_member_profile()


def _lock_with(*, user: CustomUser, username: str) -> CustomUser:
    """Lock both profiles and return the other member as they are after that.

    Raises ``CustomUser.DoesNotExist`` when the user cannot see them, also when that
    changed while waiting for the lock.
    """

    member = member_get(viewer=user, username=username)
    lock_profiles(user.pk, member.pk)
    return members_visible_to(user).get(pk=member.pk)


@transaction.atomic
def follow_create(*, user: CustomUser, username: str) -> str:
    """Follow a member, or ask to when they are private. Returns the follow state."""

    require_member(user)
    member = _lock_with(user=user, username=username)
    if member.pk == user.pk:
        raise cannot_do_to_self("follow")

    is_request = profile_is_private(member.profile)
    follow, created = Follow.objects.get_or_create(
        follower=user,
        followed=member,
        defaults={
            "status": FollowStatus.REQUESTED if is_request else FollowStatus.ACCEPTED,
            "accepted_at": None if is_request else timezone.now(),
        },
    )
    if created:
        notification_create(
            recipient=member,
            actor=user,
            kind=NotificationKind.FOLLOW_REQUEST
            if is_request
            else NotificationKind.NEW_FOLLOWER,
        )
        log_member_outcome(
            outcome="follow_requested" if is_request else "followed",
            user_id=user.pk,
            other_id=member.pk,
        )
    return "following" if follow.status == FollowStatus.ACCEPTED else "requested"


@transaction.atomic
def follow_delete(*, user: CustomUser, username: str) -> str:
    """Stop following, or withdraw the request. Returns the follow state."""

    require_member(user)
    member = _lock_with(user=user, username=username)
    if member.pk == user.pk:
        raise cannot_do_to_self("follow")

    deleted, _ = Follow.objects.filter(follower=user, followed=member).delete()
    if deleted:
        log_member_outcome(outcome="unfollowed", user_id=user.pk, other_id=member.pk)
    return "none"


@transaction.atomic
def request_accept(*, user: CustomUser, username: str) -> None:
    """Accept a request to follow the user. Accepting twice changes nothing.

    Raises ``Follow.DoesNotExist`` when the request was withdrawn.
    """

    require_member(user)
    asker = _lock_with(user=user, username=username)
    follow = Follow.objects.get(follower=asker, followed=user)
    if follow.status == FollowStatus.ACCEPTED:
        return
    _accept(follow)
    log_member_outcome(outcome="request_accepted", user_id=user.pk, other_id=asker.pk)


def _accept(follow: Follow) -> None:
    follow.status = FollowStatus.ACCEPTED
    follow.accepted_at = timezone.now()
    follow.save(update_fields=["status", "accepted_at"])
    notification_create(
        recipient=follow.follower,
        actor=follow.followed,
        kind=NotificationKind.REQUEST_ACCEPTED,
    )


@transaction.atomic
def request_decline(*, user: CustomUser, username: str) -> None:
    """Remove a request to follow the user. An accepted one stays."""

    require_member(user)
    asker = _lock_with(user=user, username=username)
    deleted, _ = Follow.objects.filter(
        follower=asker, followed=user, status=FollowStatus.REQUESTED
    ).delete()
    if deleted:
        log_member_outcome(
            outcome="request_declined", user_id=user.pk, other_id=asker.pk
        )


@transaction.atomic
def follower_remove(*, user: CustomUser, username: str) -> None:
    """Remove a follower of the user. A request that still waits stays."""

    require_member(user)
    follower = _lock_with(user=user, username=username)
    deleted, _ = Follow.objects.filter(
        follower=follower, followed=user, status=FollowStatus.ACCEPTED
    ).delete()
    if deleted:
        log_member_outcome(
            outcome="follower_removed", user_id=user.pk, other_id=follower.pk
        )


@transaction.atomic
def privacy_update(*, user: CustomUser, **changes: Unpack[PrivacyChanges]) -> None:
    """Save the member's choices. Opening a profile accepts all waiting requests."""

    require_member(user)
    lock_profiles(user.pk)
    profile = Profile.objects.get(pk=user.pk)
    if changes.get("is_private") is False and profile_is_locked_private(profile):
        raise private_until_18()

    was_private = profile_is_private(profile)
    for name, value in changes.items():
        setattr(profile, name, value)
    profile.save(update_fields=[*changes, "updated_at"])

    if was_private and not profile_is_private(profile):
        requests = Follow.objects.filter(followed=user, status=FollowStatus.REQUESTED)
        for follow in requests.select_related("follower", "followed"):
            _accept(follow)
    log_member_outcome(outcome="privacy_changed", user_id=user.pk)
