"""The four endpoints (design 7.4)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.images.models import ImageUpload
from apps.images.tests.factories import image_file, ready_upload
from apps.users.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

START = "/api/v1/images/uploads/"
BODY = {"kind": "avatar", "content_type": "image/png", "size": 100}


@pytest.fixture(autouse=True)
def _clear_throttle() -> None:
    cache.clear()


def _client(user: Any = None) -> APIClient:
    client = APIClient()
    client.force_authenticate(user or UserFactory.create())
    return client


def test_the_whole_way(django_capture_on_commit_callbacks: Callable[..., Any]) -> None:
    client = _client()
    started = client.post(START, BODY, format="json")
    assert started.status_code == 201
    answer = started.json()
    assert set(answer) == {"id", "url", "fields", "expires_at", "max_bytes"}
    assert answer["url"] == f"/api/uploads/images/{answer['id']}"
    assert (answer["fields"], answer["max_bytes"]) == ({}, 10_485_760)

    own = f"{START}{answer['id']}/"
    missing = client.post(f"{own}finish/")
    assert (missing.status_code, missing.json()["code"]) == (409, "upload_missing")

    sent = client.post(f"{own}file/", {"file": image_file()}, format="multipart")
    assert (sent.status_code, sent.content) == (204, b"")
    with django_capture_on_commit_callbacks(execute=True):
        finished = client.post(f"{own}finish/")
    assert finished.status_code == 202
    assert finished.json() == {
        "id": answer["id"],
        "status": "processing",
        "failure_code": "",
    }
    assert client.get(own).json() == {
        "id": answer["id"],
        "status": "ready",
        "failure_code": "",
    }
    again = client.post(f"{own}finish/")
    assert (again.status_code, again.json()["status"]) == (202, "ready")


@pytest.mark.parametrize(
    ("change", "field", "message"),
    [
        ({"kind": "other"}, "kind", None),
        (
            {"content_type": "image/gif"},
            "content_type",
            "Use a JPEG, PNG or WebP image.",
        ),
        ({"size": 10_485_761}, "size", "Images must be 10 MB or smaller."),
        ({"size": 0}, "size", None),
        ({"size": -1}, "size", None),
    ],
)
def test_start_refuses(change: dict[str, Any], field: str, message: str | None) -> None:
    response = _client().post(START, {**BODY, **change}, format="json")
    assert response.status_code == 400
    errors = response.json()["errors"]
    assert list(errors) == [field]
    assert message is None or errors[field] == [message]


@pytest.mark.parametrize("kind", ["quiz_choice", "quiz_question"])
def test_quiz_pictures_are_for_staff(kind: str) -> None:
    body = {**BODY, "kind": kind}
    assert _client().post(START, body, format="json").status_code == 403


def test_thirty_uploads_an_hour_for_each_person() -> None:
    first, second = _client(), _client()
    codes = {first.post(START, BODY, format="json").status_code for _ in range(30)}
    assert codes == {201}
    assert first.post(START, BODY, format="json").status_code == 429
    assert second.post(START, BODY, format="json").status_code == 201


def test_somebody_elses_upload_does_not_exist() -> None:
    upload = ready_upload(owner=UserFactory.create(), kind="avatar", status="pending")
    staff_upload = ready_upload(owner=None, kind="avatar")
    client = _client()
    for upload_id in (upload.pk, staff_upload.pk, uuid.uuid4()):
        own = f"{START}{upload_id}/"
        assert client.get(own).status_code == 404
        assert client.post(f"{own}finish/").status_code == 404
        sent = client.post(f"{own}file/", {"file": image_file()}, format="multipart")
        assert sent.status_code == 404


def test_signed_out() -> None:
    client = APIClient()
    own = f"{START}{uuid.uuid4()}/"
    assert client.post(START, BODY, format="json").status_code == 401
    assert client.get(own).status_code == 401
    assert client.post(f"{own}finish/").status_code == 401
    assert client.post(f"{own}file/").status_code == 401


def test_files_never_pass_through_django_in_production(settings: Any) -> None:
    user = UserFactory.create()
    upload = ready_upload(owner=user, kind="avatar", status="pending")
    settings.IMAGE_UPLOAD_DIRECT = True
    response = _client(user).post(
        f"{START}{upload.pk}/file/", {"file": image_file()}, format="multipart"
    )
    assert response.status_code == 404


def test_the_local_file_endpoint_checks_size_and_state() -> None:
    client = _client()
    own = f"{START}{client.post(START, BODY, format='json').json()['id']}/file/"
    for content in (b"", b"x" * 10_485_761):
        response = client.post(
            own, {"file": image_file(content=content)}, format="multipart"
        )
        assert response.status_code == 400
    ImageUpload.objects.update(status="processing")
    response = client.post(own, {"file": image_file()}, format="multipart")
    assert response.status_code == 404


def test_the_endpoints_are_in_the_internal_docs_only() -> None:
    from config.api_schema import InternalSchemaGenerator, PublicSchemaGenerator

    def paths(generator: Any) -> set[str]:
        schema = generator().get_schema(request=None, public=True)
        return {path for path in schema["paths"] if "/images/" in path}

    assert len(paths(InternalSchemaGenerator)) == 4
    assert paths(PublicSchemaGenerator) == set()
