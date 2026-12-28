"""Input and output of inviting followers to a game."""

from __future__ import annotations

from rest_framework import serializers

from apps.common.pagination import PageQuerySerializer, PageSerializer

INVITE_STATES = ["can_invite", "invited", "in_game"]


class InviteesQuerySerializer(PageQuerySerializer):
    """Query parameters of the list of followers."""

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=100,
        help_text="Every word must start the username or a word of the name.",
    )


class InviteeSerializer(serializers.Serializer):
    """A follower of the host."""

    username = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    avatar = serializers.CharField(read_only=True, allow_null=True)
    avatar_small = serializers.CharField(read_only=True, allow_null=True)
    invite_state = serializers.ChoiceField(choices=INVITE_STATES, read_only=True)


class InviteeListSerializer(PageSerializer):
    """One page of followers."""

    results = InviteeSerializer(many=True, read_only=True)


class InviteInputSerializer(serializers.Serializer):
    """Who to invite."""

    username = serializers.CharField(max_length=255)


class InviteStateSerializer(serializers.Serializer):
    """Whether the person is invited or already plays."""

    invite_state = serializers.ChoiceField(choices=INVITE_STATES, read_only=True)
