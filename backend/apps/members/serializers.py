"""Input and output of the member endpoints.

People are always named by username. User IDs and email addresses are never sent.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rest_framework import serializers
from rest_framework.request import Request

from apps.common.pagination import PageQuerySerializer, PageSerializer
from apps.images.selectors import small_image_url
from apps.members.models import ProfileReport, ReportReason
from apps.members.selectors import SEARCH_WORD_MIN_LENGTH, follow_states
from apps.profiles.names import member_name
from apps.profiles.selectors import profile_is_private
from apps.users.models import CustomUser

FOLLOW_STATES = ["none", "requested", "following", "self"]


class MemberSearchQuerySerializer(PageQuerySerializer):
    """Query parameters of the search for people."""

    search = serializers.CharField(
        min_length=SEARCH_WORD_MIN_LENGTH,
        max_length=100,
        help_text="Every word must start the username or a word of the name.",
    )


class QuizKindQuerySerializer(PageQuerySerializer):
    """Query parameters of the quizzes on a profile."""

    kind = serializers.ChoiceField(choices=["solo", "together"])


class ReportInputSerializer(serializers.Serializer):
    """What is wrong with the profile."""

    reason = serializers.ChoiceField(choices=ReportReason.choices)
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=ProfileReport.NOTE_MAX_LENGTH,
    )


class MemberSummarySerializer(serializers.Serializer):
    """A member in a list. Make the data with ``member_summaries``."""

    username = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    avatar = serializers.CharField(read_only=True, allow_null=True)
    avatar_small = serializers.CharField(
        read_only=True, allow_null=True, help_text="Null when there is only one size."
    )
    is_private = serializers.BooleanField(
        read_only=True, help_text="The privacy in force. Following then needs approval."
    )
    follow_state = serializers.ChoiceField(
        choices=FOLLOW_STATES,
        read_only=True,
        allow_null=True,
        help_text="Null when the caller has no member profile, as staff.",
    )


class MemberListSerializer(PageSerializer):
    """One page of members."""

    results = MemberSummarySerializer(many=True, read_only=True)


class QuizTagSerializer(serializers.Serializer):
    """A tag of a quiz on a profile."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    kind = serializers.CharField(
        read_only=True, help_text="`topic`, `period` or `other`."
    )
    colour = serializers.CharField(
        read_only=True, help_text="One of the topic colours, or empty."
    )


class QuizRowSerializer(serializers.Serializer):
    """One quiz that the member played."""

    quiz_id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    tags = QuizTagSerializer(many=True, read_only=True)
    best_correct = serializers.IntegerField(read_only=True)
    best_total = serializers.IntegerField(read_only=True)
    last_played_at = serializers.DateTimeField(read_only=True)
    best_place = serializers.IntegerField(read_only=True, allow_null=True)
    best_place_of = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="How many players finished that game. Null for `solo`.",
    )


class QuizRowListSerializer(PageSerializer):
    """One page of quizzes on a profile."""

    results = QuizRowSerializer(many=True, read_only=True)


class QuizPartSerializer(serializers.Serializer):
    """The first quizzes of a part of the profile page."""

    count = serializers.IntegerField(read_only=True)
    results = QuizRowSerializer(many=True, read_only=True)


class PeoplePartSerializer(serializers.Serializer):
    """The first people of a part of the profile page."""

    count = serializers.IntegerField(read_only=True)
    results = MemberSummarySerializer(many=True, read_only=True)


class ProfileSettingsSerializer(serializers.Serializer):
    """Which parts others may see."""

    show_solo_quizzes = serializers.BooleanField(read_only=True)
    show_group_quizzes = serializers.BooleanField(read_only=True)
    show_following = serializers.BooleanField(read_only=True)
    show_followers = serializers.BooleanField(read_only=True)


class MemberProfileSerializer(MemberSummarySerializer):
    """A profile page as the caller may see it. What is hidden is null."""

    bio = serializers.CharField(read_only=True, allow_null=True, allow_blank=True)
    solo_quizzes = QuizPartSerializer(read_only=True, allow_null=True)
    group_quizzes = QuizPartSerializer(read_only=True, allow_null=True)
    following = PeoplePartSerializer(read_only=True, allow_null=True)
    followers = PeoplePartSerializer(read_only=True, allow_null=True)
    settings = ProfileSettingsSerializer(
        read_only=True, allow_null=True, help_text="Only on the caller's own profile."
    )


class FollowStateSerializer(serializers.Serializer):
    """The caller's follow state after the change."""

    follow_state = serializers.ChoiceField(choices=FOLLOW_STATES, read_only=True)


class PrivacySerializer(serializers.Serializer):
    """The caller's own settings. Only the five switches can be changed."""

    username = serializers.CharField(read_only=True)
    is_private = serializers.BooleanField()
    is_locked = serializers.BooleanField(
        read_only=True, help_text="Under 18 or without a date of birth: stays private."
    )
    show_solo_quizzes = serializers.BooleanField()
    show_group_quizzes = serializers.BooleanField()
    show_following = serializers.BooleanField()
    show_followers = serializers.BooleanField()
    follower_count = serializers.IntegerField(read_only=True)
    request_count = serializers.IntegerField(read_only=True)


def member_identity(member: CustomUser, *, request: Request) -> dict[str, Any]:
    """Return what everyone may see of a member: username, name and picture."""

    avatar = member.profile.avatar
    return {
        "username": member.username,
        "name": member_name(member) or member.username,
        "avatar": request.build_absolute_uri(avatar.url) if avatar else None,
        "avatar_small": small_image_url(file=avatar, request=request),
    }


def member_summaries(
    people: Iterable[CustomUser], *, request: Request
) -> list[dict[str, Any]]:
    """Return the summaries of members, with the caller's follow state of each."""

    members = list(people)
    states = follow_states(viewer=request.user, user_ids=[m.pk for m in members])
    return [
        {
            **member_identity(member, request=request),
            "is_private": profile_is_private(member.profile),
            "follow_state": states.get(member.pk),
        }
        for member in members
    ]
