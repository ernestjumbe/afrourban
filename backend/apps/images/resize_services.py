"""Give images from before the images app their two sizes (FR-30)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from enum import StrEnum

from django.db import transaction
from django.db.models import Model

from apps.images.deletion_services import image_deletion_list
from apps.images.kinds import IMAGE_FIELDS, ImageKind
from apps.images.models import DeletionReason, ImageDeletion
from apps.images.processing import ImageRejected, ProcessedImage, image_process
from apps.images.selectors import field_split
from apps.images.storage import (
    ImageStorageError,
    image_name_new,
    image_read,
    image_save,
    small_image_name,
)
from apps.images.tasks import processing_lock


class ResizeResult(StrEnum):
    """What happened to one image."""

    RESIZED = "resized"
    SKIPPED = "skipped"
    MISSING = "missing"
    UNREADABLE = "unreadable"
    CHANGED = "changed meanwhile"
    FAILED = "storage failed"


def images_resize_existing(
    *, dry_run: bool, limit: int | None
) -> Iterator[tuple[str, int, ResizeResult]]:
    """Resize one image after the other, and yield the field, row and result of each.

    ``limit`` counts the images that needed resizing.
    """

    tried = 0
    for label, kind in IMAGE_FIELDS.items():
        if kind is None:
            continue
        model, field = field_split(label)
        rows = model._base_manager.exclude(**{field: ""}).exclude(
            **{f"{field}__isnull": True}
        )
        for pk, name in list(rows.order_by("pk").values_list("pk", field)):
            if small_image_name(name) is not None:
                yield label, pk, ResizeResult.SKIPPED
                continue
            if limit is not None and tried >= limit:
                return
            tried += 1
            if dry_run:
                result = _check(name=name, kind=kind)
            else:
                result = _resize(
                    model=model, field=field, label=label, pk=pk, name=name, kind=kind
                )
            yield label, pk, result


def _check(*, name: str, kind: ImageKind) -> ResizeResult:
    """Say what a real run would do, without writing anything."""

    try:
        data = image_read(name=name)
        if data is None:
            return ResizeResult.MISSING
        _process(data=data, kind=kind)
    except ImageRejected:
        return ResizeResult.UNREADABLE
    except ImageStorageError:
        return ResizeResult.FAILED
    return ResizeResult.RESIZED


def _process(*, data: bytes, kind: ImageKind) -> ProcessedImage:
    """Resize in turn with the worker: two large images at once need too much memory."""

    while True:
        with processing_lock() as is_ours:
            if is_ours:
                return image_process(data=data, kind=kind)
        time.sleep(1)


def _resize(
    *, model: type[Model], field: str, label: str, pk: int, name: str, kind: ImageKind
) -> ResizeResult:
    source = f"{label} #{pk}"
    try:
        data = image_read(name=name)
        if data is None:
            return ResizeResult.MISSING
        image = _process(data=data, kind=kind)
        new_name = image_name_new(kind=kind)
        # Listed before it is written: if the command stops here, the cleanup finds it.
        image_deletion_list(
            name=new_name, reason=DeletionReason.UNUSED_UPLOAD, source=source
        )
        image_save(name=new_name, image=image)
    except ImageRejected:
        return ResizeResult.UNREADABLE
    except ImageStorageError:
        return ResizeResult.FAILED

    with transaction.atomic():
        # `update` sends no signals, so nobody is told and `updated_at` stays.
        changed = model._base_manager.filter(pk=pk, **{field: name}).update(
            **{field: new_name}
        )
        if not changed:
            return ResizeResult.CHANGED
        ImageDeletion.objects.filter(file_name=new_name).delete()
        image_deletion_list(name=name, reason=DeletionReason.RESIZED, source=source)
    return ResizeResult.RESIZED
