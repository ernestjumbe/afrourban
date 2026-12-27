"""Who follows whom, who blocked whom, and reports about profiles (design 7.2)."""

from __future__ import annotations

from django.conf import settings
from django.db import models


class FollowStatus(models.TextChoices):
    """Whether a follow is in effect or still waits for an answer."""

    REQUESTED = "requested", "Requested"
    ACCEPTED = "accepted", "Accepted"


class ReportReason(models.TextChoices):
    """What a reported profile is reported for."""

    NAME = "name", "Name"
    PICTURE = "picture", "Picture"
    BIO = "bio", "Bio"
    OTHER = "other", "Something else"


class Follow(models.Model):
    """One member following another, or asking to."""

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="following_set",
        help_text="Member who follows.",
    )
    followed = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="follower_set",
        help_text="Member who is followed.",
    )
    status = models.CharField(
        max_length=16,
        choices=FollowStatus.choices,
        help_text="A request waits until the followed member accepts it.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the follow took effect. Empty for a request.",
    )

    class Meta:
        verbose_name = "follow"
        verbose_name_plural = "follows"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["followed", "status", "-created_at"],
                name="members_follow_followed_idx",
            ),
            models.Index(
                fields=["follower", "status", "-created_at"],
                name="members_follow_follower_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["follower", "followed"], name="members_follow_unique"
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F("followed")),
                name="members_follow_not_self",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact follow summary."""

        return f"Follow({self.follower_id} -> {self.followed_id}, {self.status})"


class Block(models.Model):
    """One member blocking another. It works in both directions."""

    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocks_made",
        help_text="Member who blocked.",
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocks_received",
        help_text="Member who was blocked.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "block"
        verbose_name_plural = "blocks"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["blocker", "blocked"], name="members_block_unique"
            ),
            models.CheckConstraint(
                condition=~models.Q(blocker=models.F("blocked")),
                name="members_block_not_self",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact block summary."""

        return f"Block({self.blocker_id} -> {self.blocked_id})"


class ProfileReport(models.Model):
    """A report to staff about a profile, with a copy of what it showed."""

    NOTE_MAX_LENGTH = 500

    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile_reports",
        help_text="Member whose profile was reported.",
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="profile_reports_made",
        blank=True,
        null=True,
        help_text="Who reported it. Empty after their account is deleted.",
    )
    reason = models.CharField(max_length=16, choices=ReportReason.choices)
    note = models.TextField(
        max_length=NOTE_MAX_LENGTH,
        blank=True,
        help_text="What the reporter wrote.",
    )
    reported_name = models.CharField(
        max_length=255, help_text="The name when it was reported."
    )
    reported_username = models.CharField(
        max_length=255, help_text="The username when it was reported."
    )
    reported_bio = models.TextField(
        blank=True, help_text="The bio when it was reported."
    )
    reported_avatar = models.CharField(
        max_length=255,
        blank=True,
        help_text="File name of the picture when it was reported.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When staff handled the report. Empty while it is open.",
    )
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="profile_reports_handled",
        blank=True,
        null=True,
        help_text="Staff user who handled the report.",
    )

    class Meta:
        verbose_name = "profile report"
        verbose_name_plural = "profile reports"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["reported_user", "reported_by"],
                condition=models.Q(handled_at__isnull=True),
                name="members_report_one_open",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact report summary."""

        return f"ProfileReport(id={self.pk}, reported_user={self.reported_user_id})"
