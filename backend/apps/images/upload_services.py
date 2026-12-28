"""Uploads: start, finish, resize and use (design 7.1 and 7.5).

Never log a file name, an upload ID or a person here.
"""

from __future__ import annotations

import time
import uuid
from datetime import timedelta
from typing import TypedDict

import structlog
from celery.exceptions import SoftTimeLimitExceeded
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.common.exceptions import Conflict
from apps.images.deletion_services import image_deletion_list
from apps.images.kinds import (
    ALLOWED_CONTENT_TYPES,
    FAILURE_MESSAGES,
    MAX_IMAGE_BYTES,
    FailureCode,
    ImageKind,
)
from apps.images.models import DeletionReason, ImageUpload, UploadStatus
from apps.images.processing import ImageRejected, image_process
from apps.images.storage import (
    ImageStorageError,
    SignedForm,
    image_name_new,
    image_save,
    original_delete,
    original_read,
    original_sign,
    original_size,
)
from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)

# After this long the worker must have stopped, so finish may queue the upload again.
PROCESSING_STALE_AFTER = timedelta(minutes=2)


class StaffImageResult(TypedDict):
    """What a staff form gets back: a file name, or why there is none.

    Both are empty when storage failed.
    """

    file_name: str
    failure_code: str


# ------------------------------------------------------------------ start
def image_upload_start(
    *, user: CustomUser, kind: str, content_type: str, size: int
) -> tuple[ImageUpload, SignedForm]:
    """Create an upload and say where to send the file (FR-1 to FR-4)."""

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValidationError(
            {"content_type": [FAILURE_MESSAGES[FailureCode.WRONG_TYPE]]}
        )
    if size > MAX_IMAGE_BYTES:
        raise ValidationError({"size": [FAILURE_MESSAGES[FailureCode.TOO_LARGE]]})
    if size < 1:
        raise ValidationError({"size": [FAILURE_MESSAGES[FailureCode.UNREADABLE]]})
    if kind == ImageKind.QUIZ_CHOICE and not (
        user.is_staff and user.has_perm("quizzes.change_question")
    ):
        raise PermissionDenied

    upload = ImageUpload(
        owner=user, kind=kind, content_type=content_type, declared_size=size
    )
    form = original_sign(upload_id=upload.pk, content_type=content_type)
    upload.save(force_insert=True)
    return upload, form


# ------------------------------------------------------------------ finish
def image_upload_finish(*, upload: ImageUpload) -> ImageUpload:
    """Check that the file arrived, and queue the resizing (FR-6).

    Calling it again changes nothing, unless the worker seems to have stopped.
    """

    now = timezone.now()
    started = upload.processing_started_at
    is_stale = (
        upload.status == UploadStatus.PROCESSING
        and started is not None
        and started < now - PROCESSING_STALE_AFTER
    )
    if upload.status != UploadStatus.PENDING and not is_stale:
        return upload

    size = original_size(upload_id=upload.pk)
    if size is None:
        raise Conflict("The file has not arrived.", code="upload_missing")

    # Only when nobody else was faster: two requests must not queue it twice.
    unchanged = ImageUpload.objects.filter(
        pk=upload.pk, status=upload.status, processing_started_at=started
    )
    if not 0 < size <= MAX_IMAGE_BYTES:
        code = FailureCode.TOO_LARGE if size else FailureCode.UNREADABLE
        if unchanged.update(status=UploadStatus.FAILED, failure_code=code):
            original_forget(upload_id=upload.pk)
    elif unchanged.update(
        status=UploadStatus.PROCESSING,
        upload_finished_at=upload.upload_finished_at or now,
        processing_started_at=now,
    ):
        transaction.on_commit(lambda: _queue(upload.pk))
    upload.refresh_from_db()
    return upload


def _queue(upload_id: uuid.UUID) -> None:
    from apps.images.tasks import process_upload

    process_upload.delay(str(upload_id))


# ------------------------------------------------------------------ resizing, in the worker
def image_upload_is_processing(*, upload_id: str) -> bool:
    """Whether there is still something to do."""

    return ImageUpload.objects.filter(
        pk=upload_id, status=UploadStatus.PROCESSING
    ).exists()


def image_upload_process(*, upload_id: str) -> None:
    """Resize a member's image. Does nothing when it is already done.

    When storage fails, the upload stays "being prepared" and keeps its original.
    Finishing it again then queues it again.
    """

    upload = ImageUpload.objects.filter(
        pk=upload_id, status=UploadStatus.PROCESSING
    ).first()
    if upload is None:
        return
    try:
        _prepare(upload=upload)
    except ImageStorageError as error:
        logger.error("image_not_prepared", outcome="storage_error", error=str(error))


def staff_image_process(*, upload_id: str, kind: str) -> StaffImageResult:
    """Resize an image from a staff form.

    The form cannot make the row: the admin saves in one transaction, so nobody else
    would see it. With the row, the cleanup finds the image of a form that was not saved.
    """

    now = timezone.now()
    upload, created = ImageUpload.objects.get_or_create(
        pk=upload_id,
        defaults={
            "kind": kind,
            "status": UploadStatus.PROCESSING,
            "upload_finished_at": now,
            "processing_started_at": now,
        },
    )
    if upload.status == UploadStatus.PROCESSING:
        try:
            _prepare(upload=upload)
        except ImageStorageError as error:
            # Nobody will ask again for this one.
            _fail(upload=upload, code="")
            original_forget(upload_id=upload.pk)
            logger.error(
                "image_not_prepared", outcome="storage_error", error=str(error)
            )
        upload.refresh_from_db()
    is_ready = upload.status == UploadStatus.READY
    return {
        "file_name": upload.file_name if is_ready else "",
        "failure_code": upload.failure_code,
    }


def _prepare(*, upload: ImageUpload) -> None:
    """Make both files, then mark the upload as ready or failed.

    Every change has the condition that this run is still the latest one. A run that
    was overtaken cannot replace the result, and its files go on the deletion list.
    """

    begun = time.monotonic()
    name = image_name_new(kind=upload.kind)
    earlier_name = upload.file_name
    # Before the files exist: if the worker stops halfway, the cleanup knows the name.
    if not _still_ours(upload).update(file_name=name):
        return
    upload.file_name = name
    if earlier_name:
        _list_unused(earlier_name)

    outcome = "ready"
    try:
        data = original_read(upload_id=upload.pk)
        if data is None:
            raise ImageRejected(FailureCode.UNREADABLE)
        if len(data) > MAX_IMAGE_BYTES:
            raise ImageRejected(FailureCode.TOO_LARGE)
        image = image_process(data=data, kind=upload.kind)
        image_save(name=name, image=image)
        if not _still_ours(upload).update(status=UploadStatus.READY, failure_code=""):
            outcome = "overtaken"
            _list_unused(name)
    except ImageRejected as error:
        outcome = error.code.value
        _fail(upload=upload, code=error.code)
    except SoftTimeLimitExceeded:
        outcome = "too_slow"
        _fail(upload=upload, code=FailureCode.UNREADABLE)

    original_forget(upload_id=upload.pk)
    logger.info(
        "image_prepared",
        outcome=outcome,
        kind=upload.kind,
        duration_ms=round((time.monotonic() - begun) * 1000),
    )


def _still_ours(upload: ImageUpload):
    return ImageUpload.objects.filter(
        pk=upload.pk, status=UploadStatus.PROCESSING, file_name=upload.file_name
    )


def _fail(*, upload: ImageUpload, code: str) -> None:
    _still_ours(upload).update(
        status=UploadStatus.FAILED, failure_code=code, file_name=""
    )
    # Perhaps one of the two files was written.
    _list_unused(upload.file_name)


def _list_unused(name: str) -> None:
    image_deletion_list(
        name=name, reason=DeletionReason.UNUSED_UPLOAD, source="", due_now=True
    )


def original_forget(*, upload_id: uuid.UUID) -> None:
    """Delete the original. If that fails, the bucket's rule for ``tmp/`` does it."""

    try:
        original_delete(upload_id=upload_id)
    except ImageStorageError as error:
        logger.warning("image_original_not_deleted", error=str(error))


# ------------------------------------------------------------------ use
def image_upload_use(*, user: CustomUser, upload_id: uuid.UUID, kind: str) -> str:
    """Mark an upload as used and return the file name for the image field (FR-7).

    Call it in the transaction that saves the field. When that fails, the upload can
    be used again. The caller checks who may change the field.
    """

    upload = (
        ImageUpload.objects.select_for_update()
        .filter(pk=upload_id, owner=user, kind=kind)
        .first()
    )
    if upload is not None and upload.status in (
        UploadStatus.PENDING,
        UploadStatus.PROCESSING,
    ):
        raise Conflict("The image is still being prepared.", code="upload_not_ready")
    if upload is None or upload.status != UploadStatus.READY:
        raise ValidationError(
            "This upload cannot be used. Upload the image again.",
            code="upload_not_usable",
        )
    upload.status = UploadStatus.USED
    upload.save(update_fields=["status"])
    return upload.file_name


def image_uploads_unused_names(*, user: CustomUser) -> list[str]:
    """Return the files of a person that no field holds yet, for the account purge."""

    return list(
        ImageUpload.objects.filter(owner=user)
        .exclude(status=UploadStatus.USED)
        .exclude(file_name="")
        .values_list("file_name", flat=True)
    )
