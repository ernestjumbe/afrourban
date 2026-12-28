"""API views for notifications (design 7.5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import PageQuerySerializer, page_payload
from apps.common.timezones import DEFAULT_TIMEZONE
from apps.members.serializers import member_summaries
from apps.notifications.models import EVENT_KINDS, Notification
from apps.notifications.selectors import (
    notification_list_for,
    notification_unread_count,
)
from apps.notifications.serializers import (
    NotificationListSerializer,
    NotificationSerializer,
    ReadInputSerializer,
    UnreadCountSerializer,
)
from apps.notifications.services import notifications_mark_read
from apps.quizzes.game_rules import game_is_expired
from apps.quizzes.models import GameStatus, QuizGame

NOTIFICATIONS_TAG = ["Notifications"]

_UNAUTHORIZED = {
    401: OpenApiResponse(description="Authentication credentials were not provided.")
}
_BAD_REQUEST = {400: OpenApiResponse(description="Invalid input.")}


def _invite_state(*, game: QuizGame, now: datetime) -> str:
    """Whether the game can still be joined.

    An old lobby is only closed when somebody opens it, so its age counts too.
    """

    if game_is_expired(game=game, now=now):
        return "over"
    if game.status == GameStatus.LOBBY:
        return "open"
    return "started" if game.status == GameStatus.PLAYING else "over"


def _invite_fields(*, notification: Notification, now: datetime) -> dict[str, Any]:
    game = notification.game
    if game is None:
        return {"quiz_title": None, "invite_state": None, "game_code": None}
    state = _invite_state(game=game, now=now)
    return {
        "quiz_title": game.quiz.title,
        "invite_state": state,
        "game_code": game.code if state == "open" else None,
    }


def _event_facts(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Return what the page may show of a snapshot. The rest stays here (FR-25)."""

    location = snapshot.get("location")
    return {
        "title": snapshot["title"],
        "start_at": datetime.fromisoformat(snapshot["start_at"]),
        "end_at": datetime.fromisoformat(snapshot["end_at"]),
        # Snapshots from before events had a time zone were shown in UTC.
        "timezone": snapshot.get("timezone", DEFAULT_TIMEZONE),
        "place": location
        and {key: location[key] for key in ("type", "venue", "city", "country")},
    }


def _event_fields(*, notification: Notification) -> dict[str, Any] | None:
    if notification.kind not in EVENT_KINDS:
        return None
    event, new = notification.event, notification.event_new
    old: dict[str, Any] = notification.event_old or {}
    changed = []
    if new is not None:
        facts = {
            "title": ["title"],
            "time": ["start_at", "end_at"],
            # The whole location, so that a new street counts too.
            "place": ["location"],
        }
        changed = [
            fact
            for fact, keys in facts.items()
            if any(old[key] != new[key] for key in keys)
        ]
    return {
        "id": event and event.pk,
        "category": event and event.category,
        "changed": changed,
        "old": _event_facts(old),
        "new": new and _event_facts(new),
    }


class NotificationListApi(APIView):
    """GET /api/v1/notifications/"""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationListSerializer

    @extend_schema(
        summary="List the caller's notifications",
        description=(
            "Newest first, and only while they are true: a follow that ended, a "
            "withdrawn request, a blocked person or a removed bookmark takes the "
            "notification away. News about an event never says who changed it. "
            "Reading the list does not mark anything as read."
        ),
        operation_id="notifications_list",
        parameters=[PageQuerySerializer],
        responses={200: NotificationListSerializer, **_BAD_REQUEST, **_UNAUTHORIZED},
        tags=NOTIFICATIONS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return one page."""

        query = PageQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        page, page_size = (
            query.validated_data["page"],
            query.validated_data["page_size"],
        )
        notifications = notification_list_for(user=request.user)
        start = (page - 1) * page_size
        shown = list(notifications[start : start + page_size])

        actors = {n.actor.pk: n.actor for n in shown if n.actor is not None}
        summaries = dict(
            zip(actors, member_summaries(actors.values(), request=request), strict=True)
        )
        now = timezone.now()
        results = [
            {
                "id": notification.pk,
                "kind": notification.kind,
                "created_at": notification.created_at,
                "is_read": notification.read_at is not None,
                "actor": summaries.get(notification.actor_id),
                "event": _event_fields(notification=notification),
                **_invite_fields(notification=notification, now=now),
            }
            for notification in shown
        ]
        return Response(
            page_payload(
                request=request,
                page=page,
                page_size=page_size,
                count=notifications.count(),
                results=NotificationSerializer(results, many=True).data,
            )
        )


class NotificationUnreadCountApi(APIView):
    """GET /api/v1/notifications/unread-count/"""

    permission_classes = [IsAuthenticated]
    serializer_class = UnreadCountSerializer

    @extend_schema(
        summary="Count the caller's unread notifications",
        description="Counts only what the list shows.",
        operation_id="notifications_unread_count",
        responses={200: UnreadCountSerializer, **_UNAUTHORIZED},
        tags=NOTIFICATIONS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return the count."""

        return Response({"count": notification_unread_count(user=request.user)})


class NotificationReadApi(APIView):
    """POST /api/v1/notifications/read/"""

    permission_classes = [IsAuthenticated]
    serializer_class = ReadInputSerializer

    @extend_schema(
        summary="Mark notifications as read",
        description="Marks `up_to_id` and older ones. Later ones stay unread.",
        operation_id="notifications_read",
        request=ReadInputSerializer,
        responses={204: None, **_BAD_REQUEST, **_UNAUTHORIZED},
        tags=NOTIFICATIONS_TAG,
    )
    def post(self, request: Request) -> Response:
        """Mark what the caller saw."""

        serializer = ReadInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notifications_mark_read(user=request.user, **serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)
