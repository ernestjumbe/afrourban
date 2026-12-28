"""Input and output of the notification endpoints."""

from __future__ import annotations

from rest_framework import serializers

from apps.common.pagination import PageSerializer
from apps.members.serializers import MemberSummarySerializer
from apps.notifications.models import NotificationKind

INVITE_STATES = ["open", "started", "over"]
CHANGED_FACTS = ["title", "time", "place"]


class EventNewsPlaceSerializer(serializers.Serializer):
    """Where an event is, without the street, postcode, state or web address (FR-25)."""

    type = serializers.CharField(read_only=True, help_text="`physical` or `web`.")
    venue = serializers.CharField(read_only=True, allow_null=True)
    city = serializers.CharField(read_only=True, allow_null=True)
    country = serializers.CharField(read_only=True, allow_null=True)


class EventFactsSerializer(serializers.Serializer):
    """An event at one moment."""

    title = serializers.CharField(read_only=True)
    start_at = serializers.DateTimeField(read_only=True)
    end_at = serializers.DateTimeField(read_only=True)
    timezone = serializers.CharField(
        read_only=True,
        help_text="The event's time zone at that moment, like `Africa/Lagos`.",
    )
    place = EventNewsPlaceSerializer(
        read_only=True, allow_null=True, help_text="Null for a removed event."
    )


class EventNewsSerializer(serializers.Serializer):
    """What changed in an event. A removed event has only its old facts."""

    id = serializers.IntegerField(read_only=True, allow_null=True)
    category = serializers.CharField(read_only=True, allow_null=True)
    changed = serializers.ListField(
        child=serializers.ChoiceField(choices=CHANGED_FACTS),
        read_only=True,
        help_text=(
            "In this order. `place` also stands for a new street, postcode, state or "
            "web address, which are only on the event itself."
        ),
    )
    old = EventFactsSerializer(read_only=True)
    new = EventFactsSerializer(read_only=True, allow_null=True)


class NotificationSerializer(serializers.Serializer):
    """One notification. The last three fields are null unless it is an invite.

    News about an event has an `event` and no `actor`. All other news is the opposite.
    """

    id = serializers.IntegerField(read_only=True)
    kind = serializers.ChoiceField(choices=NotificationKind.choices, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    actor = MemberSummarySerializer(read_only=True, allow_null=True)
    event = EventNewsSerializer(read_only=True, allow_null=True)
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
