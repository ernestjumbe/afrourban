"""Where images are kept. The only code that knows S3 (design 7.5).

Originals are private and temporary, in the ``incoming_images`` storage. The large and
the small file are public, in the default storage.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.files.base import ContentFile, File
from django.core.files.storage import default_storage, storages
from django.utils import timezone

from apps.images.kinds import MAX_IMAGE_BYTES, ImageKind
from apps.images.processing import ProcessedImage

# Long enough for 10 MB on a slow phone connection.
FORM_VALID_FOR = timedelta(minutes=10)
LOCAL_UPLOAD_PATH = "/api/uploads/images/"

_LARGE_NAME = re.compile(
    rf"(images/(?:{'|'.join(ImageKind)})/[0-9a-f]{{8}}(?:-[0-9a-f]{{4}}){{3}}"
    r"-[0-9a-f]{12})-large\.webp"
)


class ImageStorageError(Exception):
    """Storage did not do what we asked. Holds the kind of error, never a file name."""


@dataclass(frozen=True)
class SignedForm:
    """Where a browser sends the file, and the fields to send with it."""

    url: str
    fields: dict[str, str]
    expires_at: datetime


@contextmanager
def _storage_errors() -> Iterator[None]:
    try:
        yield
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "unknown")
        raise ImageStorageError(f"ClientError {code}") from error
    except (BotoCoreError, OSError) as error:
        raise ImageStorageError(type(error).__name__) from error


def _incoming() -> Any:
    return storages["incoming_images"]


def _is_s3(storage: Any) -> bool:
    return hasattr(storage, "bucket_name")


def _key(storage: Any, name: str) -> str:
    return f"{storage.location}/{name}"


# ------------------------------------------------------------------ originals
def original_sign(*, upload_id: uuid.UUID, content_type: str) -> SignedForm:
    """Allow one browser to send one file, for ten minutes.

    Storage itself refuses another name, another type, public access and a file that is
    empty or over the limit (tested on Spaces, design 7.9).
    """

    expires_at = timezone.now() + FORM_VALID_FOR
    if not settings.IMAGE_UPLOAD_DIRECT:
        return SignedForm(
            url=f"{LOCAL_UPLOAD_PATH}{upload_id}", fields={}, expires_at=expires_at
        )

    storage = _incoming()
    exact = {"acl": "private", "Content-Type": content_type}
    with _storage_errors():
        form = storage.bucket.meta.client.generate_presigned_post(
            storage.bucket_name,
            _key(storage, str(upload_id)),
            Fields=exact,
            Conditions=[
                *({name: value} for name, value in exact.items()),
                ["content-length-range", 1, MAX_IMAGE_BYTES],
            ],
            ExpiresIn=int(FORM_VALID_FOR.total_seconds()),
        )
    return SignedForm(url=form["url"], fields=form["fields"], expires_at=expires_at)


def original_save(*, upload_id: uuid.UUID, file: File) -> None:
    """Store an original that came through Django: staff forms and local development."""

    with _storage_errors():
        _incoming().save(str(upload_id), file)


def original_size(*, upload_id: uuid.UUID) -> int | None:
    """Return the size in bytes, or ``None`` when no file has arrived."""

    with _storage_errors():
        try:
            return _incoming().size(str(upload_id))
        except FileNotFoundError:
            return None


def original_read(*, upload_id: uuid.UUID) -> bytes | None:
    """Return at most one byte more than the limit, or ``None`` without a file."""

    storage = _incoming()
    with _storage_errors():
        try:
            if _is_s3(storage):
                answer = storage.bucket.meta.client.get_object(
                    Bucket=storage.bucket_name, Key=_key(storage, str(upload_id))
                )
                with closing(answer["Body"]) as body:
                    return body.read(MAX_IMAGE_BYTES + 1)
            with storage.open(str(upload_id), "rb") as file:
                return file.read(MAX_IMAGE_BYTES + 1)
        except FileNotFoundError:
            return None
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise


def original_delete(*, upload_id: uuid.UUID) -> None:
    """Delete the original for good. It may hold where a photo was taken."""

    with _storage_errors():
        _delete(_incoming(), str(upload_id))


# ------------------------------------------------------------------ resized images
def image_name_new(*, kind: str) -> str:
    """Return a new name for a large file.

    Store the name before writing the files. After a crash the cleanup then finds them.
    """

    return f"images/{ImageKind(kind).value}/{uuid.uuid4()}-large.webp"


def small_image_name(name: str | None) -> str | None:
    """Return the name of the small file, or ``None`` for an image without one."""

    match = _LARGE_NAME.fullmatch(name or "")
    return f"{match[1]}-small.webp" if match else None


def image_save(*, name: str, image: ProcessedImage) -> None:
    """Write both files, the small one first, so that a large one always has it."""

    small_name = small_image_name(name)
    if small_name is None:
        raise ValueError("Not a name from image_name_new().")
    with _storage_errors():
        for file_name, data in ((small_name, image.small), (name, image.large)):
            saved = default_storage.save(file_name, ContentFile(data))
            if saved != file_name:
                raise ImageStorageError("NameTaken")


def image_read(*, name: str) -> bytes | None:
    """Return a stored image, or ``None`` when the file is missing."""

    with _storage_errors():
        try:
            with default_storage.open(name, "rb") as file:
                return bytes(file.read())
        except FileNotFoundError:
            return None


def image_delete(*, name: str) -> None:
    """Delete an image in both sizes, with every stored version. Missing is fine."""

    names = [name, small_image_name(name)]
    with _storage_errors():
        for file_name in filter(None, names):
            _delete(default_storage, file_name)


def _delete(storage: Any, name: str) -> None:
    """Delete one file for good. On S3 a plain delete keeps it as an old version."""

    if not _is_s3(storage):
        storage.delete(name)
        return
    client, bucket = storage.bucket.meta.client, storage.bucket_name
    key = _key(storage, name)
    pages = client.get_paginator("list_object_versions").paginate(
        Bucket=bucket, Prefix=key
    )
    versions = [
        version["VersionId"]
        for page in pages
        for version in [*page.get("Versions", []), *page.get("DeleteMarkers", [])]
        # The prefix also finds longer names.
        if version["Key"] == key
    ]
    for version_id in versions:
        client.delete_object(Bucket=bucket, Key=key, VersionId=version_id)
