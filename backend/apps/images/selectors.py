"""Reading whether an image is used, and the address of its small version."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.db.models import Manager, Model
from django.db.models.fields.files import FieldFile
from django.http import HttpRequest
from rest_framework.request import Request

from apps.images.kinds import HOLDS, IMAGE_FIELDS
from apps.images.storage import small_image_name


def field_split(label: str) -> tuple[type[Model], str]:
    """Return the model and the field name of an ``app.Model.field`` label."""

    model_label, field = label.rsplit(".", 1)
    return apps.get_model(model_label), field


def _all_rows(model: type[Model]) -> Manager[Any]:
    # The default manager of a model may hide rows, and a hidden row uses its image too.
    return model._base_manager


def image_is_used(*, name: str) -> bool:
    """Whether any image field holds this file (FR-23)."""

    return any(
        _all_rows(model).filter(**{field: name}).exists()
        for model, field in map(field_split, IMAGE_FIELDS)
    )


def image_is_held(*, name: str) -> bool:
    """Whether something keeps the file, although nothing uses it (FR-28)."""

    return any(
        _all_rows(model).filter(**{field: name}, **condition).exists()
        for (model, field), condition in (
            (field_split(label), condition) for label, condition in HOLDS.items()
        )
    )


def small_image_url(
    *, file: FieldFile | None, request: HttpRequest | Request | None = None
) -> str | None:
    """Return the address of the small file, or ``None`` when there is none (FR-19).

    With a request, the address is absolute, as that of the large file is.
    """

    small_name = small_image_name(file.name) if file else None
    if not file or not small_name:
        return None
    url: str = file.storage.url(small_name)
    return request.build_absolute_uri(url) if request is not None else url
