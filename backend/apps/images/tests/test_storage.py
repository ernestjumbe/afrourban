"""Storage: the signed form, private originals and deleting every version.

S3 answers come from botocore's ``Stubber``. Nothing here contacts Spaces.
"""

from __future__ import annotations

import base64
import json
import uuid
from collections.abc import Iterator
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.response import StreamingBody
from botocore.stub import Stubber
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage, storages
from django.utils import timezone

from apps.images import storage
from apps.images.kinds import MAX_IMAGE_BYTES
from apps.images.processing import ProcessedImage

ID = uuid.UUID("0b0e7f0e-3f0c-4d6c-9d51-5f8f0a9f9a10")
LARGE = f"images/avatar/{ID}-large.webp"
SMALL = f"images/avatar/{ID}-small.webp"
IMAGE = ProcessedImage(large=b"large", small=b"small")
BUCKET = "afrourban-media"


@pytest.fixture
def s3(settings: Any) -> Iterator[Any]:
    """Both storages as in production, with made-up keys."""

    options = {
        "bucket_name": BUCKET,
        "region_name": "ams3",
        "endpoint_url": "https://ams3.digitaloceanspaces.com",
        "access_key": "dummy",
        "secret_key": "dummy",
        "signature_version": "s3v4",
        "addressing_style": "virtual",
    }
    backend = "storages.backends.s3.S3Storage"
    settings.IMAGE_UPLOAD_DIRECT = True
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": backend, "OPTIONS": {**options, "location": "media"}},
        "incoming_images": {
            "BACKEND": backend,
            "OPTIONS": {**options, "location": "tmp/uploads"},
        },
    }
    yield storages


def _stub(name: str) -> Stubber:
    return Stubber(storages[name].bucket.meta.client)


def test_the_signed_form_allows_exactly_one_private_file(s3: Any) -> None:
    before = timezone.now()
    form = storage.original_sign(upload_id=ID, content_type="image/png")

    assert form.url == f"https://{BUCKET}.ams3.digitaloceanspaces.com/"
    assert form.fields["key"] == f"tmp/uploads/{ID}"
    assert form.fields["acl"] == "private"
    assert form.fields["Content-Type"] == "image/png"
    policy = json.loads(base64.b64decode(form.fields["policy"]))
    for condition in (
        {"key": f"tmp/uploads/{ID}"},
        {"bucket": BUCKET},
        {"acl": "private"},
        {"Content-Type": "image/png"},
        ["content-length-range", 1, 10_485_760],
    ):
        assert condition in policy["conditions"]
    assert timedelta(minutes=9) < form.expires_at - before < timedelta(minutes=11)


def test_locally_the_file_goes_through_our_own_address(settings: Any) -> None:
    form = storage.original_sign(upload_id=ID, content_type="image/png")
    assert (form.url, form.fields) == (f"/api/uploads/images/{ID}", {})


def test_an_original_in_a_folder(image_folders: Path) -> None:
    assert storage.original_size(upload_id=ID) is None
    assert storage.original_read(upload_id=ID) is None

    storage.original_save(upload_id=ID, file=ContentFile(b"first"))
    storage.original_save(upload_id=ID, file=ContentFile(b"second"))

    assert [path.name for path in (image_folders / "incoming").iterdir()] == [str(ID)]
    assert not (image_folders / "media").exists()
    assert storage.original_size(upload_id=ID) == 6
    assert storage.original_read(upload_id=ID) == b"second"
    storage.original_delete(upload_id=ID)
    storage.original_delete(upload_id=ID)
    assert storage.original_size(upload_id=ID) is None


def test_reading_stops_one_byte_after_the_limit(image_folders: Path) -> None:
    storage.original_save(
        upload_id=ID, file=ContentFile(b"x" * (MAX_IMAGE_BYTES + 500))
    )
    data = storage.original_read(upload_id=ID)
    assert data is not None and len(data) == MAX_IMAGE_BYTES + 1


def test_reading_an_original_from_s3(s3: Any) -> None:
    place = {"Bucket": BUCKET, "Key": f"tmp/uploads/{ID}"}
    body = StreamingBody(BytesIO(b"data"), 4)
    with _stub("incoming_images") as stub:
        stub.add_response("head_object", {"ContentLength": 4}, place)
        stub.add_client_error("head_object", "404", http_status_code=404)
        stub.add_response("get_object", {"Body": body}, place)
        stub.add_client_error("get_object", "NoSuchKey", http_status_code=404)
        assert storage.original_size(upload_id=ID) == 4
        assert storage.original_size(upload_id=ID) is None
        assert storage.original_read(upload_id=ID) == b"data"
        assert storage.original_read(upload_id=ID) is None
        stub.assert_no_pending_responses()


@pytest.mark.parametrize(
    ("name", "small"),
    [
        (LARGE, SMALL),
        (SMALL, None),
        ("avatars/12_ab.jpg", None),
        (f"images/other/{ID}-large.webp", None),
        (f"x/{LARGE}", None),
        (f"{LARGE}\n", None),
        ("", None),
        (None, None),
    ],
)
def test_only_our_own_names_have_a_small_file(
    name: str | None, small: str | None
) -> None:
    assert storage.small_image_name(name) == small


def test_the_small_file_is_written_first(image_folders: Path) -> None:
    name = storage.image_name_new(kind="avatar")
    saved: list[str] = []
    real = default_storage.save

    def spy(name: str, content: Any) -> str:
        saved.append(name)
        return real(name, content)

    with mock.patch.object(default_storage, "save", spy):
        storage.image_save(name=name, image=IMAGE)

    small = storage.small_image_name(name)
    assert saved == [small, name]
    assert default_storage.open(name).read() == b"large"
    assert default_storage.open(small).read() == b"small"

    storage.image_delete(name=name)
    storage.image_delete(name=name)
    assert not default_storage.exists(name) and not default_storage.exists(small)


def test_other_names_are_not_written(image_folders: Path) -> None:
    with pytest.raises(ValueError):
        storage.image_save(name="avatars/a.webp", image=IMAGE)


def test_an_older_image_has_one_file(image_folders: Path) -> None:
    default_storage.save("avatars/a.png", ContentFile(b"x"))
    default_storage.save("avatars/a.png.keep", ContentFile(b"x"))
    storage.image_delete(name="avatars/a.png")
    assert not default_storage.exists("avatars/a.png")
    assert default_storage.exists("avatars/a.png.keep")


def test_on_s3_every_version_of_both_files_goes(s3: Any) -> None:
    def _version(key: str, version: str) -> dict[str, str]:
        return {"Key": key, "VersionId": version}

    with _stub("default") as stub:
        for name in (LARGE, SMALL):
            key = f"media/{name}"
            asked = {"Bucket": BUCKET, "Prefix": key}
            stub.add_response(
                "list_object_versions",
                {
                    "IsTruncated": True,
                    "NextKeyMarker": key,
                    "NextVersionIdMarker": "1",
                    "Versions": [_version(key, "1"), _version(f"{key}.other", "9")],
                },
                asked,
            )
            stub.add_response(
                "list_object_versions",
                {
                    "IsTruncated": False,
                    "Versions": [_version(key, "2")],
                    "DeleteMarkers": [_version(key, "3")],
                },
                {**asked, "KeyMarker": key, "VersionIdMarker": "1"},
            )
            for version in ("1", "2", "3"):
                stub.add_response(
                    "delete_object",
                    {},
                    {"Bucket": BUCKET, "Key": key, "VersionId": version},
                )
        storage.image_delete(name=LARGE)
        stub.assert_no_pending_responses()


def test_a_missing_file_on_s3_is_no_error(s3: Any) -> None:
    with _stub("incoming_images") as stub:
        stub.add_response(
            "list_object_versions",
            {"IsTruncated": False},
            {"Bucket": BUCKET, "Prefix": f"tmp/uploads/{ID}"},
        )
        storage.original_delete(upload_id=ID)
        stub.assert_no_pending_responses()


def test_every_storage_error_becomes_one_kind_without_a_file_name(s3: Any) -> None:
    with _stub("default") as stub:
        stub.add_client_error("list_object_versions", "SlowDown", LARGE, 503)
        with pytest.raises(storage.ImageStorageError) as caught:
            storage.image_delete(name=LARGE)
    assert str(caught.value) == "ClientError SlowDown"

    for error, text in (
        (EndpointConnectionError(endpoint_url=LARGE), "EndpointConnectionError"),
        (PermissionError(LARGE), "PermissionError"),
    ):
        with mock.patch.object(storage, "_delete", side_effect=error):
            with pytest.raises(storage.ImageStorageError) as caught:
                storage.image_delete(name=LARGE)
        assert str(caught.value) == text
