"""The list of images that nothing uses, and the daily cleanup (design 7.6)."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import datetime, timedelta

import structlog
from django.db import transaction
from django.utils import timezone

from apps.images.models import DeletionReason, ImageDeletion, ImageUpload
from apps.images.selectors import image_is_held, image_is_used
from apps.images.storage import ImageStorageError, image_delete

logger = structlog.get_logger(__name__)
# Sentry reports errors of the standard logger. It does not see structlog.
error_logger = logging.getLogger(__name__)

DELETE_AFTER = timedelta(days=7)
UPLOADS_KEPT = timedelta(hours=24)
ATTEMPTS_BEFORE_ERROR = 5


def image_deletion_list(
    *, name: str, reason: DeletionReason, source: str, due_now: bool = False
) -> None:
    """Put an image on the list. Twice keeps one row, with the earlier date.

    Call it in the transaction of the change. Listing an image that is still used is
    harmless: the cleanup checks (FR-23).
    """

    if not name:
        return
    now = timezone.now()
    due = now if due_now else now + DELETE_AFTER
    row, created = ImageDeletion.objects.get_or_create(
        file_name=name,
        defaults={"reason": reason, "source": source, "delete_after": due},
    )
    if not created:
        ImageDeletion.objects.filter(pk=row.pk, delete_after__gt=due).update(
            delete_after=due
        )


def image_deletions_expedite(*, names: Iterable[str]) -> int:
    """Make listed images due at once (FR-25, FR-27). Returns how many changed."""

    now = timezone.now()
    return ImageDeletion.objects.filter(
        file_name__in=list(names), delete_after__gt=now
    ).update(delete_after=now)


def images_cleanup(*, now: datetime) -> dict[str, int]:
    """Forget old uploads, then delete the images that are due (FR-22 to FR-28)."""

    counts = {"uploads": 0, "deleted": 0, "still_used": 0, "held": 0, "failed": 0}

    old = ImageUpload.objects.filter(created_at__lt=now - UPLOADS_KEPT)
    for pk in list(old.values_list("pk", flat=True)):
        with transaction.atomic():
            # The lock: somebody could be using it at this moment.
            upload = ImageUpload.objects.select_for_update().filter(pk=pk).first()
            if upload is not None:
                # If it was never used, the signal lists its files.
                upload.delete()
                counts["uploads"] += 1

    # The uploads above became due just now.
    due = ImageDeletion.objects.filter(delete_after__lte=max(now, timezone.now()))
    for pk in list(due.values_list("pk", flat=True)):
        with transaction.atomic():
            row = (
                ImageDeletion.objects.select_for_update(skip_locked=True)
                .filter(pk=pk)
                .first()
            )
            if row is not None:
                counts[_delete_listed(row=row)] += 1

    logger.info("images_cleanup", **counts)
    return counts


def _delete_listed(*, row: ImageDeletion) -> str:
    """Delete one image, unless it is used or kept. Returns what happened."""

    if image_is_used(name=row.file_name):
        row.delete()
        return "still_used"
    if image_is_held(name=row.file_name):
        return "held"
    try:
        image_delete(name=row.file_name)
    except ImageStorageError as error:
        row.attempts += 1
        row.last_error = str(error)[:255]
        row.save(update_fields=["attempts", "last_error"])
        if row.attempts >= ATTEMPTS_BEFORE_ERROR:
            error_logger.error(
                "An unused image could not be deleted after %s attempts. "
                "See row %s of the deletion list.",
                row.attempts,
                row.pk,
            )
        return "failed"
    row.delete()
    return "deleted"
