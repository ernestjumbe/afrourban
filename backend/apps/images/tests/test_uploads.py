"""Starting, finishing, resizing and using an upload (FR-1 to FR-7, FR-18)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from celery.exceptions import Retry, SoftTimeLimitExceeded
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.common.exceptions import Conflict
from apps.images import tasks, upload_services
from apps.images.kinds import ImageKind
from apps.images.models import ImageDeletion, ImageUpload
from apps.images.services import (
    image_upload_finish,
    image_upload_start,
    image_upload_use,
)
from apps.images.storage import (
    ImageStorageError,
    original_save,
    original_size,
    small_image_name,
)
from apps.images.tests.factories import image_bytes, ready_upload
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

LIMIT = 10_485_760
OnCommit = Callable[..., Any]


@pytest.fixture(autouse=True)
def _free_lock() -> None:
    cache.delete(tasks.LOCK_KEY)


def _start(user: Any = None, kind: str = "avatar", **values: Any) -> ImageUpload:
    values = {"content_type": "image/png", "size": 100, **values}
    return image_upload_start(user=user or UserFactory.create(), kind=kind, **values)[0]


def _sent(content: bytes | None = None, **values: Any) -> ImageUpload:
    upload = _start(**values)
    data = image_bytes() if content is None else content
    original_save(upload_id=upload.pk, file=ContentFile(data))
    return upload


def _processing(**values: Any) -> ImageUpload:
    """An upload that was queued, but that the worker has not seen."""

    upload = _sent(**values)
    with mock.patch.object(upload_services, "_queue"):
        return image_upload_finish(upload=upload)


def _files(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*") if path.is_file()]


# ------------------------------------------------------------------ start
@pytest.mark.parametrize("content_type", ["image/jpeg", "image/png", "image/webp"])
@pytest.mark.parametrize("size", [1, LIMIT])
def test_start_makes_a_row_and_says_where_to_send(content_type: str, size: int) -> None:
    user = UserFactory.create()
    upload, form = image_upload_start(
        user=user, kind="avatar", content_type=content_type, size=size
    )
    stored = ImageUpload.objects.get()
    assert (stored.pk, stored.owner, stored.status) == (upload.pk, user, "pending")
    assert (stored.content_type, stored.declared_size) == (content_type, size)
    assert form.url.endswith(str(upload.pk))


@pytest.mark.parametrize(
    ("values", "field"),
    [
        ({"content_type": "image/gif"}, "content_type"),
        ({"content_type": "text/html"}, "content_type"),
        ({"size": 0}, "size"),
        ({"size": LIMIT + 1}, "size"),
    ],
)
def test_start_refuses(values: dict[str, Any], field: str) -> None:
    with pytest.raises(ValidationError) as caught:
        _start(**values)
    assert isinstance(caught.value.detail, dict) and list(caught.value.detail) == [
        field
    ]
    assert not ImageUpload.objects.exists()


@pytest.mark.parametrize("kind", ["quiz_choice", "quiz_question"])
def test_quiz_pictures_are_for_staff_who_may_change_questions(kind: str) -> None:
    allowed = StaffUserFactory.create()
    permission = Permission.objects.get(
        codename="change_question", content_type__app_label="quizzes"
    )
    allowed.user_permissions.add(permission)
    not_staff = UserFactory.create()
    not_staff.user_permissions.add(permission)

    assert _start(allowed, kind)
    for user in (
        UserFactory.create(),
        StaffUserFactory.create(is_superuser=False),
        not_staff,
    ):
        with pytest.raises(PermissionDenied):
            _start(user, kind)


# ------------------------------------------------------------------ finish
def test_the_whole_way(
    image_folders: Path, django_capture_on_commit_callbacks: OnCommit
) -> None:
    upload = _sent(kind="event_cover")
    with django_capture_on_commit_callbacks(execute=True):
        finished = image_upload_finish(upload=upload)
    assert finished.status == "processing"

    upload.refresh_from_db()
    assert (upload.status, upload.failure_code) == ("ready", "")
    assert upload.upload_finished_at is not None
    assert default_storage.exists(upload.file_name)
    assert default_storage.exists(small_image_name(upload.file_name) or "")
    # The original is gone, and nothing waits to be deleted.
    assert _files(image_folders / "incoming") == []
    assert not ImageDeletion.objects.exists()


def test_finish_without_a_file() -> None:
    with pytest.raises(Conflict) as caught:
        image_upload_finish(upload=_start())
    assert caught.value.get_codes() == "upload_missing"


@pytest.mark.parametrize(
    ("size", "code"), [(LIMIT + 1, "too_large"), (0, "unreadable")]
)
def test_finish_checks_the_real_size(size: int, code: str) -> None:
    upload = image_upload_finish(upload=_sent(b"x" * size))
    assert (upload.status, upload.failure_code) == ("failed", code)
    assert original_size(upload_id=upload.pk) is None


def test_finishing_again_queues_only_once(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    upload = _sent()
    twin = ImageUpload.objects.get()
    with mock.patch.object(tasks.process_upload, "delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            image_upload_finish(upload=upload)
            # Loaded before the first one saved, and after it.
            image_upload_finish(upload=twin)
            image_upload_finish(upload=ImageUpload.objects.get())
    assert delay.call_count == 1


def test_an_upload_that_got_stuck_is_queued_again(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    upload = _processing()
    now = timezone.now()
    for minutes, times in ((1, 0), (3, 1)):
        ImageUpload.objects.update(
            processing_started_at=now - timedelta(minutes=minutes)
        )
        with mock.patch.object(tasks.process_upload, "delay") as delay:
            with django_capture_on_commit_callbacks(execute=True):
                image_upload_finish(upload=ImageUpload.objects.get(pk=upload.pk))
        assert delay.call_count == times


@pytest.mark.parametrize("status", ["ready", "failed", "used"])
def test_finishing_a_finished_upload_changes_nothing(status: str) -> None:
    upload = ready_upload(owner=UserFactory.create(), kind="avatar", status=status)
    assert image_upload_finish(upload=upload).status == status


# ------------------------------------------------------------------ the worker
def test_a_refused_image_leaves_nothing(image_folders: Path) -> None:
    upload = _processing(content=b"just text")
    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert (upload.status, upload.failure_code) == ("failed", "wrong_type")
    assert upload.file_name == ""
    assert _files(image_folders) == []


def test_the_worker_checks_the_size_too() -> None:
    upload = _processing()
    original_save(upload_id=upload.pk, file=ContentFile(b"x" * (LIMIT + 1)))
    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert upload.failure_code == "too_large"


def test_a_task_that_runs_twice_makes_one_image(image_folders: Path) -> None:
    upload = _processing()
    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    name = upload.file_name
    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert (upload.status, upload.file_name) == ("ready", name)
    assert len(_files(image_folders / "media")) == 2


def test_two_runs_at_once_keep_one_result(image_folders: Path) -> None:
    """The lock ended early, and a second run overtakes the first."""

    upload = _processing()
    real = upload_services.image_process
    inner: list[bool] = []

    def overtaken(**values: Any) -> Any:
        if not inner:
            inner.append(True)
            upload_services.image_upload_process(upload_id=str(upload.pk))
        return real(**values)

    with mock.patch.object(upload_services, "image_process", overtaken):
        tasks.process_upload(str(upload.pk))

    upload.refresh_from_db()
    assert upload.status == "ready"
    listed = ImageDeletion.objects.get()
    assert listed.file_name != upload.file_name
    assert listed.reason == "unused_upload"
    # Every stored file is known: used by the upload, or listed.
    stored = {
        str(path.relative_to(image_folders / "media"))
        for path in _files(image_folders / "media")
    }
    assert stored == {
        name
        for large in (upload.file_name, listed.file_name)
        for name in (large, small_image_name(large))
    }


def test_after_a_crash_halfway_it_can_be_done_again() -> None:
    upload = _processing()
    with mock.patch.object(upload_services, "image_process", side_effect=MemoryError):
        with pytest.raises(MemoryError):
            tasks.process_upload(str(upload.pk))
    assert cache.get(tasks.LOCK_KEY) is None
    upload.refresh_from_db()
    first_name = upload.file_name
    assert upload.status == "processing" and first_name

    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert upload.status == "ready"
    assert ImageDeletion.objects.get().file_name == first_name


def test_a_storage_error_keeps_the_original_for_another_try() -> None:
    upload = _processing()
    with mock.patch.object(
        upload_services, "image_save", side_effect=ImageStorageError("SlowDown")
    ):
        tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert upload.status == "processing"
    assert original_size(upload_id=upload.pk)


def test_an_image_that_takes_too_long_is_refused() -> None:
    upload = _processing()
    with mock.patch.object(
        upload_services, "image_process", side_effect=SoftTimeLimitExceeded
    ):
        tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    assert (upload.status, upload.failure_code) == ("failed", "unreadable")
    assert original_size(upload_id=upload.pk) is None


def test_one_image_at_a_time() -> None:
    upload = _processing()
    cache.add(tasks.LOCK_KEY, "another worker", 90)
    with mock.patch.object(tasks.process_upload, "retry", side_effect=Retry) as retry:
        with pytest.raises(Retry):
            tasks.process_upload(str(upload.pk))
        with mock.patch.object(tasks.process_original, "retry", side_effect=Retry):
            with pytest.raises(Retry):
                tasks.process_original(str(uuid.uuid4()), "avatar")
    retry.assert_called_once_with(countdown=1)
    # The lock of somebody else stays.
    assert cache.get(tasks.LOCK_KEY) == "another worker"
    upload.refresh_from_db()
    assert upload.status == "processing"


def test_a_lock_that_ended_is_not_taken_from_the_next_worker() -> None:
    with tasks.processing_lock() as is_ours:
        assert is_ours
        cache.set(tasks.LOCK_KEY, "the next worker")
    assert cache.get(tasks.LOCK_KEY) == "the next worker"


def test_a_deleted_upload_is_skipped() -> None:
    upload = _processing()
    upload_id = str(upload.pk)
    upload.delete()
    tasks.process_upload(upload_id)
    assert not ImageUpload.objects.exists()


# ------------------------------------------------------------------ staff forms
def test_a_staff_image_gets_its_own_row() -> None:
    upload_id = uuid.uuid4()
    original_save(upload_id=upload_id, file=ContentFile(image_bytes()))
    result = tasks.process_original(str(upload_id), "organization_logo")

    upload = ImageUpload.objects.get()
    assert (upload.pk, upload.owner, upload.status) == (upload_id, None, "ready")
    assert result == {"file_name": upload.file_name, "failure_code": ""}
    assert default_storage.exists(upload.file_name)
    assert original_size(upload_id=upload_id) is None
    # Delivered twice, it gives the same answer.
    assert tasks.process_original(str(upload_id), "organization_logo") == result


def test_a_staff_image_can_be_refused_or_fail() -> None:
    refused, failed = uuid.uuid4(), uuid.uuid4()
    for upload_id, content in ((refused, b"text"), (failed, image_bytes())):
        original_save(upload_id=upload_id, file=ContentFile(content))
    assert tasks.process_original(str(refused), "avatar") == {
        "file_name": "",
        "failure_code": "wrong_type",
    }
    with mock.patch.object(
        upload_services, "image_save", side_effect=ImageStorageError("SlowDown")
    ):
        assert tasks.process_original(str(failed), "avatar") == {
            "file_name": "",
            "failure_code": "",
        }
    assert set(ImageUpload.objects.values_list("status", flat=True)) == {"failed"}
    assert original_size(upload_id=failed) is None


# ------------------------------------------------------------------ use
def test_an_upload_is_used_once() -> None:
    user = UserFactory.create()
    upload = ready_upload(owner=user, kind="avatar")
    use: dict[str, Any] = {
        "user": user,
        "upload_id": upload.pk,
        "kind": ImageKind.AVATAR,
    }
    assert image_upload_use(**use) == upload.file_name
    with pytest.raises(ValidationError) as caught:
        image_upload_use(**use)
    assert caught.value.get_codes() == ["upload_not_usable"]


def test_after_a_failed_save_the_upload_can_be_used_again() -> None:
    user = UserFactory.create()
    upload = ready_upload(owner=user, kind="avatar")
    with pytest.raises(RuntimeError), transaction.atomic():
        image_upload_use(user=user, upload_id=upload.pk, kind="avatar")
        raise RuntimeError
    upload.refresh_from_db()
    assert upload.status == "ready"


def test_only_ones_own_upload_of_the_right_kind() -> None:
    user = UserFactory.create()
    upload = ready_upload(owner=user, kind="avatar")
    staff_upload = ready_upload(owner=None, kind="avatar")
    failed = ready_upload(owner=user, kind="avatar", status="failed")
    for other_user, upload_id, kind in (
        (UserFactory.create(), upload.pk, "avatar"),
        (user, upload.pk, "event_cover"),
        (user, uuid.uuid4(), "avatar"),
        (user, staff_upload.pk, "avatar"),
        (user, failed.pk, "avatar"),
    ):
        with pytest.raises(ValidationError):
            image_upload_use(user=other_user, upload_id=upload_id, kind=kind)


@pytest.mark.parametrize("status", ["pending", "processing"])
def test_an_upload_that_is_not_ready(status: str) -> None:
    user = UserFactory.create()
    upload = ready_upload(owner=user, kind="avatar", status=status)
    with pytest.raises(Conflict) as caught:
        image_upload_use(user=user, upload_id=upload.pk, kind="avatar")
    assert caught.value.get_codes() == "upload_not_ready"


def test_logs_name_no_file_and_nobody(capsys: pytest.CaptureFixture[str]) -> None:
    upload = _processing()
    tasks.process_upload(str(upload.pk))
    upload.refresh_from_db()
    output = capsys.readouterr().out
    assert "image_prepared" in output and "duration_ms" in output
    assert str(upload.pk) not in output and upload.file_name not in output
