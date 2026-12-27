"""Input and output of the notification endpoints."""

from __future__ import annotations

from rest_framework import serializers

from apps.common.pagination import PageSerializer
from apps.members.serializers import MemberSummarySerializer
from apps.notifications.models import NotificationKind

INVITE_STATES = ["open", "started", "over"]


class NotificationSerializer(serializers.Serializer):
    """One notification. The last three fields are null unless it is an invite."""

    id = serializers.IntegerField(read_only=True)
    kind = serializers.ChoiceField(choices=NotificationKind.choices, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    actor = MemberSummarySerializer(read_only=True)
    quiz_title = serializers.CharField(read_only=True, allow_null=True)
    invite_state = serializers.ChoiceField(
        choices=INVITE_STATES, read_only=True, allow_null=True
    )
    game_code = serializers.CharField(
        read_only=True, allow_null=True, help_text="Only while the invite is `open`."
    )


class NotificationListSerializer(PageSerializer):
    """One page of notifications."""

    results = NotificationSerializer(many=True, read_only=True)


class UnreadCountSerializer(serializers.Serializer):
    """How many notifications are unread."""

    count = serializers.IntegerField(read_only=True)


class ReadInputSerializer(serializers.Serializer):
    """The newest notification that the user saw."""

    up_to_id = serializers.IntegerField(min_value=1)
