"""Images and uploads for tests, also those of the apps that use images."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.images.models import ImageUpload, UploadStatus
from apps.images.processing import image_process
from apps.images.storage import image_name_new, image_save


def image_bytes(
    format: str = "PNG",
    size: tuple[int, int] = (40, 30),
    mode: str = "RGB",
    colour: Any = "red",
    **options: Any,
) -> bytes:
    """Return a small real image."""

    output = BytesIO()
    Image.new(mode, size, colour).save(output, format, **options)
    return output.getvalue()


def image_file(
    *,
    name: str = "photo.png",
    content_type: str = "image/png",
    content: bytes | None = None,
) -> SimpleUploadedFile:
    """Return a file as a form or a request sends it."""

    return SimpleUploadedFile(
        name, image_bytes() if content is None else content, content_type
    )


def stored_image(*, kind: str) -> str:
    """Store both files of a small image and return the name. Use ``image_folders``."""

    name = image_name_new(kind=kind)
    image_save(name=name, image=image_process(data=image_bytes(), kind=kind))
    return name


def ready_upload(*, owner: Any, kind: str, **fields: Any) -> ImageUpload:
    """Return an upload that can be used, with its files."""

    values: dict[str, Any] = {
        "content_type": "image/png",
        "declared_size": 100,
        "status": UploadStatus.READY,
        "file_name": stored_image(kind=kind),
        **fields,
    }
    return ImageUpload.objects.create(owner=owner, kind=kind, **values)
