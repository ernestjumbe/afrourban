"""Celery tasks for images. Resizing runs one image at a time (design 7.5)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from apps.images.services import images_cleanup
from apps.images.upload_services import (
    StaffImageResult,
    image_upload_is_processing,
    image_upload_process,
    staff_image_process,
)

LOCK_KEY = "images:processing"
# Longer than the task may run, so that a stopped worker blocks the others only briefly.
LOCK_SECONDS = 90
TIME_LIMITS = {"soft_time_limit": 55, "time_limit": 60}
RETRY_SECONDS = 1


@contextmanager
def processing_lock() -> Iterator[bool]:
    """Give the one turn there is, across all worker processes. False when it is taken."""

    token = str(uuid.uuid4())
    is_ours = cache.add(LOCK_KEY, token, LOCK_SECONDS)
    try:
        yield is_ours
    finally:
        # After 90 seconds somebody else may have it.
        if is_ours and cache.get(LOCK_KEY) == token:
            cache.delete(LOCK_KEY)


@shared_task(bind=True, name="images.process_upload", max_retries=None, **TIME_LIMITS)
def process_upload(self: Any, upload_id: str) -> None:
    """Resize a member's image."""

    if not image_upload_is_processing(upload_id=upload_id):
        return
    with processing_lock() as is_ours:
        if is_ours:
            image_upload_process(upload_id=upload_id)
            return
    raise self.retry(countdown=RETRY_SECONDS)


@shared_task(bind=True, name="images.process_original", max_retries=None, **TIME_LIMITS)
def process_original(self: Any, upload_id: str, kind: str) -> StaffImageResult:
    """Resize an image from a staff form, which waits for the answer.

    The form sends it with an expiry, so it is not tried for longer than the form waits.
    """

    with processing_lock() as is_ours:
        if is_ours:
            return staff_image_process(upload_id=upload_id, kind=kind)
    raise self.retry(countdown=RETRY_SECONDS)


@shared_task(name="images.cleanup")
def cleanup() -> dict[str, int]:
    """Delete images that nobody uses any more. Runs daily."""

    return images_cleanup(now=timezone.now())
