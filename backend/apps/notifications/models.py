"""Notifications to members (design 7.2)."""

from __future__ import annotations

from django.conf import settings
from django.db import models


class NotificationKind(models.TextChoices):
    """What a notification tells."""

    QUIZ_INVITE = "quiz_invite", "Quiz invite"
    FOLLOW_REQUEST = "follow_request", "Follow request"
    REQUEST_ACCEPTED = "request_accepted", "Request accepted"
    NEW_FOLLOWER = "new_follower", "New follower"
    EVENT_CHANGED = "event_changed", "Event changed"
    EVENT_REMOVED = "event_removed", "Event removed"


# News about an event names nobody, so these kinds have no actor.
EVENT_KINDS = [NotificationKind.EVENT_CHANGED, NotificationKind.EVENT_REMOVED]


class Notification(models.Model):
    """Something another member did, or news about an event the user bookmarked.

    Rows stay when their cause ends. The selectors leave them out (FR-37).
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        help_text="User who is told.",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications_caused",
        blank=True,
        null=True,
        help_text="Member who did it. Empty for news about events.",
    )
    kind = models.CharField(max_length=20, choices=NotificationKind.choices)
    game = models.ForeignKey(
        "quizzes.QuizGame",
        on_delete=models.CASCADE,
        related_name="notifications",
        blank=True,
        null=True,
        help_text="Game of a quiz invite. Empty for other kinds.",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="notifications",
        blank=True,
        null=True,
        help_text="Event that changed. Empty for other kinds, also for a removal.",
    )
    event_old = models.JSONField(
        blank=True, null=True, help_text="The event as the recipient last knew it."
    )
    event_new = models.JSONField(
        blank=True, null=True, help_text="The event after the change."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(
        blank=True, null=True, help_text="When the recipient saw it."
    )

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient", "-created_at"],
                name="notifications_recipient_idx",
            ),
            models.Index(
                fields=["recipient"],
                condition=models.Q(read_at__isnull=True),
                name="notifications_unread_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(kind__in=EVENT_KINDS, actor__isnull=True)
                    | (~models.Q(kind__in=EVENT_KINDS) & models.Q(actor__isnull=False))
                ),
                name="notifications_actor_unless_event",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact notification summary."""

        return f"Notification(id={self.pk}, kind={self.kind})"
