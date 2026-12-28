"""Listing images that stop being used (FR-20).

Signals, because the Django admin, account purges and database cascades do not pass
through one service. ``QuerySet.update()`` sends none: code that changes an image field
that way must list the old file itself.
"""

from __future__ import annotations

from collections import defaultdict
from functools import partial
from typing import Any

from django.db import connections, transaction
from django.db.models import Model
from django.db.models.signals import post_delete, pre_save

from apps.images.deletion_services import image_deletion_list
from apps.images.kinds import IMAGE_FIELDS
from apps.images.models import (
    DeletionReason,
    ImageDeletion,
    ImageUpload,
    UploadStatus,
)
from apps.images.selectors import field_split, image_is_used
from apps.images.upload_services import original_forget


def connect_signals() -> None:
    """Watch every image field, and replace Wagtail's own deletion of originals."""

    from wagtail.images.models import Image
    from wagtail.images.signal_handlers import post_delete_file_cleanup

    fields: dict[type[Model], list[str]] = defaultdict(list)
    for model, field in map(field_split, IMAGE_FIELDS):
        fields[model].append(field)
    for model, names in fields.items():
        uid = f"images:{model._meta.label}"
        pre_save.connect(
            partial(_list_replaced, names), sender=model, weak=False, dispatch_uid=uid
        )
        post_delete.connect(
            partial(_list_deleted, names), sender=model, weak=False, dispatch_uid=uid
        )
    post_delete.connect(
        _forget_upload, sender=ImageUpload, dispatch_uid="images:ImageUpload"
    )
    # Wagtail still deletes the smaller copies that it made, at once.
    post_delete.disconnect(post_delete_file_cleanup, sender=Image)


def _source(instance: Model, field: str) -> str:
    return f"{instance._meta.label}.{field} #{instance.pk}"


def _list_replaced(
    names: list[str],
    sender: type[Model],
    instance: Model,
    raw: bool,
    using: str,
    update_fields: frozenset[str] | None,
    **kwargs: Any,
) -> None:
    if raw or instance._state.adding or instance.pk is None:
        return
    deferred = instance.get_deferred_fields()
    saved = [
        name
        for name in names
        if name not in deferred and (update_fields is None or name in update_fields)
    ]
    if not saved:
        return

    stored = sender._base_manager.using(using).filter(pk=instance.pk)
    if connections[using].in_atomic_block:
        # Two people can replace the same image at once. The second must see the first
        # one's image, or nobody lists it. The same lock as the update that follows.
        stored = stored.select_for_update(no_key=True)
    before = stored.values(*saved).first() or {}

    for name in saved:
        old, new = before.get(name), getattr(instance, name)
        if not old or (new and new._committed and new.name == old):
            continue
        image_deletion_list(
            name=old,
            reason=DeletionReason.REPLACED if new else DeletionReason.REMOVED,
            source=_source(instance, name),
        )


def _list_deleted(names: list[str], instance: Model, **kwargs: Any) -> None:
    for name in names:
        file = getattr(instance, name)
        if file:
            image_deletion_list(
                name=file.name,
                reason=DeletionReason.OWNER_DELETED,
                source=_source(instance, name),
            )


def _forget_upload(instance: ImageUpload, **kwargs: Any) -> None:
    """List what a deleted upload leaves behind, also when its owner was deleted."""

    if instance.status == UploadStatus.USED:
        return
    name = instance.file_name
    # A staff form cannot mark its upload as used. If its image is in a field, or was
    # replaced since and waits for its week, it is not an unused upload.
    if (
        name
        and not image_is_used(name=name)
        and not ImageDeletion.objects.filter(file_name=name).exists()
    ):
        image_deletion_list(
            name=name, reason=DeletionReason.UNUSED_UPLOAD, source="", due_now=True
        )
    if instance.status in (UploadStatus.PENDING, UploadStatus.PROCESSING):
        transaction.on_commit(partial(original_forget, upload_id=instance.pk))
