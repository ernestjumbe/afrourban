"""Uploads in progress, and images waiting to be deleted (design 7.3)."""

from __future__ import annotations

import uuid
from enum import StrEnum

from django.conf import settings
from django.db import models

from apps.images.kinds import FAILURE_MESSAGES, KIND_CHOICES


class UploadStatus(models.TextChoices):
    """How far an upload has come."""

    PENDING = "pending", "Waiting for the file"
    PROCESSING = "processing", "Being prepared"
    READY = "ready", "Ready to use"
    FAILED = "failed", "Refused"
    USED = "used", "Used"


class ImageUpload(models.Model):
    """One attempt to send an image. Deleted a day later, used or not."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="image_uploads",
        blank=True,
        null=True,
        help_text="Who sent it. Empty for images from staff forms.",
    )
    kind = models.CharField(max_length=32, choices=KIND_CHOICES)
    content_type = models.CharField(
        max_length=32, blank=True, help_text="As the browser named it."
    )
    declared_size = models.PositiveIntegerField(
        default=0, help_text="Bytes, as the browser counted them."
    )
    status = models.CharField(
        max_length=16, choices=UploadStatus.choices, default=UploadStatus.PENDING
    )
    failure_code = models.CharField(
        max_length=32, choices=list(FAILURE_MESSAGES.items()), blank=True
    )
    file_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="The large file. Set before it is written, so that it can be found.",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    upload_finished_at = models.DateTimeField(blank=True, null=True)
    processing_started_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "image upload"
        verbose_name_plural = "image uploads"

    def __str__(self) -> str:
        """Return a summary without the owner."""

        return f"ImageUpload(id={self.pk}, kind={self.kind}, status={self.status})"


class DeletionReason(StrEnum):
    """Why an image is no longer used."""

    REPLACED = "replaced"
    REMOVED = "removed"
    OWNER_DELETED = "owner_deleted"
    UNUSED_UPLOAD = "unused_upload"
    RESIZED = "resized"


REASON_CHOICES = [
    (DeletionReason.REPLACED.value, "Replaced"),
    (DeletionReason.REMOVED.value, "Removed"),
    (DeletionReason.OWNER_DELETED.value, "What it belonged to was deleted"),
    (DeletionReason.UNUSED_UPLOAD.value, "Uploaded but never used"),
    (DeletionReason.RESIZED.value, "Replaced by smaller versions"),
]


class ImageDeletion(models.Model):
    """An image that nothing uses, and when to delete it."""

    file_name = models.CharField(
        max_length=255,
        unique=True,
        help_text="The large file. The small one beside it goes too.",
    )
    reason = models.CharField(max_length=16, choices=REASON_CHOICES)
    source = models.CharField(
        max_length=255, blank=True, help_text="Where it was used. Never a name."
    )
    listed_at = models.DateTimeField(auto_now_add=True)
    delete_after = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(
        default=0, help_text="How often deleting it failed."
    )
    last_error = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "image waiting to be deleted"
        verbose_name_plural = "images waiting to be deleted"
        ordering = ["delete_after", "pk"]

    def __str__(self) -> str:
        """Return a compact summary."""

        return f"ImageDeletion(id={self.pk}, reason={self.reason})"
