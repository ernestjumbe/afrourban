"""Who has a profile page, and who sees what (design 7.3).

These rules are only written here. Views, serializers and other apps ask.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Literal

from django.db.models import (
    BooleanField,
    Case,
    CharField,
    Exists,
    F,
    OuterRef,
    Q,
    QuerySet,
    Value,
    When,
)
from django.db.models.functions import Lower, Trim

from apps.common.search import search_words
from apps.members.models import Block, Follow, FollowStatus
from apps.profiles.models import Profile
from apps.profiles.selectors import (
    profile_is_locked_private,
    profile_is_private,
    with_privacy,
)
from apps.users.models import CustomUser

Direction = Literal["following", "followers"]

# Each part of a profile page is shown to others by `Profile.show_<part>`.
PARTS = ("solo_quizzes", "group_quizzes", "following", "followers")
SEARCH_WORD_MIN_LENGTH = 2


@dataclass(frozen=True)
class MemberAccess:
    """What one viewer may see of one member."""

    is_self: bool
    can_see_details: bool
    parts: frozenset[str]
    follow_state: str | None


def member_queryset() -> QuerySet[CustomUser]:
    """Everyone who has a profile page, with their profile and `is_private_now` (FR-1)."""

    return with_privacy(
        CustomUser.objects.filter(
            is_active=True,
            is_email_verified=True,
            is_staff=False,
            is_superuser=False,
            profile__isnull=False,
        ).select_related("profile")
    )


def is_member(user: CustomUser) -> bool:
    """Whether this user has a profile page, and so can follow and invite."""

    return member_queryset().filter(pk=user.pk).exists()


def members_visible_to(viewer: CustomUser) -> QuerySet[CustomUser]:
    """Members, without anyone who blocked the viewer or was blocked by them."""

    return member_queryset().filter(
        ~Exists(Block.objects.filter(blocker=viewer.pk, blocked=OuterRef("pk"))),
        ~Exists(Block.objects.filter(blocker=OuterRef("pk"), blocked=viewer.pk)),
    )


def member_get(*, viewer: CustomUser, username: str) -> CustomUser:
    """Return the member with this username, in upper or lower case.

    Raises ``CustomUser.DoesNotExist`` for every reason that there is no page.
    """

    return members_visible_to(viewer).get(username__iexact=username)


def follow_states(*, viewer: CustomUser, user_ids: Collection[int]) -> dict[int, str]:
    """Return the viewer's follow state for each of the users.

    The result is empty for a viewer without a profile page: they cannot follow, so
    their state is ``None`` everywhere.
    """

    if not is_member(viewer):
        return {}
    states = dict.fromkeys(user_ids, "none")
    follows = Follow.objects.filter(follower=viewer.pk, followed__in=user_ids)
    for user_id, status in follows.values_list("followed", "status"):
        states[user_id] = (
            "following" if status == FollowStatus.ACCEPTED else "requested"
        )
    if viewer.pk in states:
        states[viewer.pk] = "self"
    return states


def member_access(*, viewer: CustomUser, member: CustomUser) -> MemberAccess:
    """Return what the viewer sees of a member from ``member_get`` (FR-7)."""

    state = follow_states(viewer=viewer, user_ids=[member.pk]).get(member.pk)
    is_self = viewer.pk == member.pk
    can_see_details = (
        is_self or state == "following" or not profile_is_private(member.profile)
    )
    return MemberAccess(
        is_self=is_self,
        can_see_details=can_see_details,
        parts=frozenset(
            part
            for part in PARTS
            if is_self or (can_see_details and getattr(member.profile, f"show_{part}"))
        ),
        follow_state=state,
    )


def _accepted_follow_exists(viewer: CustomUser) -> Exists:
    return Exists(
        Follow.objects.filter(
            follower=viewer.pk, followed=OuterRef("pk"), status=FollowStatus.ACCEPTED
        )
    )


def member_list_for(
    *, viewer: CustomUser, member: CustomUser, direction: Direction
) -> QuerySet[CustomUser]:
    """Return who the member follows, or who follows them, as the viewer may see it.

    Private members are left out of other people's lists, so also from the count
    (FR-23, FR-24). Whether the viewer may open the list at all is in ``member_access``.
    """

    people = members_visible_to(viewer)
    # One `filter` for each direction, so both conditions are about the same follow.
    if direction == "following":
        people = people.filter(
            follower_set__follower=member, follower_set__status=FollowStatus.ACCEPTED
        ).order_by("-follower_set__created_at", "-pk")
    else:
        people = people.filter(
            following_set__followed=member, following_set__status=FollowStatus.ACCEPTED
        ).order_by("-following_set__created_at", "-pk")

    if viewer.pk == member.pk:
        return people
    visible = Q(is_private_now=False) | Q(pk=viewer.pk)
    if is_member(viewer):
        visible |= Q(_accepted_follow_exists(viewer))
    return people.filter(visible)


def member_requests_for(*, user: CustomUser) -> QuerySet[CustomUser]:
    """Return who asks to follow the user, the newest first."""

    return (
        members_visible_to(user)
        .filter(
            following_set__followed=user, following_set__status=FollowStatus.REQUESTED
        )
        .order_by("-following_set__created_at", "-pk")
    )


def members_blocked_by(*, user: CustomUser) -> QuerySet[CustomUser]:
    """Return who the user blocked, the newest first."""

    return (
        member_queryset()
        .filter(blocks_received__blocker=user)
        .order_by("-blocks_received__created_at", "-pk")
    )


def _shown_display_name() -> Q:
    """A display name with `@` is never shown, so it must not be found or sorted by."""

    return ~Q(profile__display_name__contains="@") & ~Q(trimmed_name="")


def members_matching(
    people: QuerySet[CustomUser], *, search: str
) -> QuerySet[CustomUser]:
    """Keep the people whose username or shown name matches every word (FR-27)."""

    people = people.annotate(trimmed_name=Trim("profile__display_name"))
    for word in search_words(search):
        in_name = (
            Q(trimmed_name__istartswith=word)
            | Q(trimmed_name__icontains=f" {word}")
            | Q(trimmed_name__icontains=f"-{word}")
        )
        people = people.filter(
            Q(username__istartswith=word) | (_shown_display_name() & in_name)
        )
    return people


def member_search(*, viewer: CustomUser, search: str) -> QuerySet[CustomUser]:
    """Find members by name. Private members are found too (FR-28).

    Finds nobody without a word of at least two characters.
    """

    people = members_visible_to(viewer)
    if not any(len(w) >= SEARCH_WORD_MIN_LENGTH for w in search_words(search)):
        return people.none()

    is_followed = _accepted_follow_exists(viewer) if is_member(viewer) else Value(False)
    return (
        members_matching(people, search=search)
        .annotate(
            is_exact=Case(
                When(username__iexact=search.strip(), then=Value(True)),
                default=Value(False),
                output_field=BooleanField(),
            ),
            is_followed=is_followed,
            sort_name=Lower(
                Case(
                    When(_shown_display_name(), then=F("trimmed_name")),
                    default=F("username"),
                    output_field=CharField(),
                )
            ),
        )
        .order_by("-is_exact", "-is_followed", "sort_name", "pk")
    )


def privacy_for(*, user: CustomUser) -> dict[str, Any]:
    """Return the member's own settings and counts, for the account pages.

    The username is part of it because the one in a login token can be out of date.
    """

    profile = Profile.objects.get(pk=user.pk)
    return {
        "username": user.username,
        "is_private": profile_is_private(profile),
        "is_locked": profile_is_locked_private(profile),
        **{f"show_{part}": getattr(profile, f"show_{part}") for part in PARTS},
        "follower_count": member_list_for(
            viewer=user, member=user, direction="followers"
        ).count(),
        "request_count": member_requests_for(user=user).count(),
    }
