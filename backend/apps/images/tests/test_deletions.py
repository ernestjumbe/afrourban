"""The deletion list and the daily cleanup (FR-20 to FR-28)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models.signals import post_delete
from django.utils import timezone
from wagtail.images.models import Image, Rendition
from wagtail.images.signal_handlers import post_delete_file_cleanup

from apps.events.models import Event
from apps.events.tests.factories import EventFactory, OrganizationEventFactory
from apps.images import deletion_services
from apps.images.models import DeletionReason, ImageDeletion, ImageUpload
from apps.images.services import (
    image_deletion_list,
    image_deletions_expedite,
    images_cleanup,
)
from apps.images.storage import ImageStorageError, original_save, original_size
from apps.images.tasks import cleanup
from apps.images.tests.factories import image_file, ready_upload, stored_image
from apps.members.models import ProfileReport
from apps.organizations.tests.factories import OrganizationFactory
from apps.profiles.tests.factories import ProfileFactory
from apps.quizzes.models import Choice
from apps.quizzes.tests.factories import QuestionFactory
from apps.users.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

WEEK = timedelta(days=7)
OnCommit = Callable[..., Any]


def _image() -> str:
    return stored_image(kind="event_cover")


def _rows() -> dict[str, str]:
    return dict(ImageDeletion.objects.values_list("file_name", "reason"))


def _listed(name: str, **values: Any) -> ImageDeletion:
    image_deletion_list(
        name=name, reason=DeletionReason.REPLACED, source="", due_now=True, **values
    )
    return ImageDeletion.objects.get(file_name=name)


# ------------------------------------------------------------------ listing
def test_replacing_lists_the_old_image_for_a_week() -> None:
    old, new = _image(), _image()
    event = EventFactory.create(cover_image=old)
    assert _rows() == {}

    event.cover_image = new
    event.save(update_fields=["cover_image"])

    row = ImageDeletion.objects.get()
    assert (row.file_name, row.reason) == (old, "replaced")
    assert row.source == f"events.Event.cover_image #{event.pk}"
    assert abs(row.delete_after - timezone.now() - WEEK) < timedelta(minutes=1)
    assert default_storage.exists(old)


@pytest.mark.parametrize("empty", [None, ""])
def test_removing_lists_the_image(empty: str | None) -> None:
    old = _image()
    event = EventFactory.create(cover_image=old)
    event.cover_image = empty
    event.save()
    assert _rows() == {old: "removed"}


def test_a_new_file_with_the_same_name_still_replaces() -> None:
    default_storage.save("photo.png", ContentFile(b"x"))
    event = EventFactory.create(cover_image="photo.png")
    event.cover_image = image_file(name="photo.png")
    event.save()
    assert event.cover_image.name != "photo.png"
    assert _rows() == {"photo.png": "replaced"}


def test_saves_that_do_not_touch_the_image_list_nothing(
    django_assert_num_queries: Any,
) -> None:
    old = _image()
    event = EventFactory.create(cover_image=old)
    event.title = "Another"
    event.save()
    event.cover_image = _image()
    with django_assert_num_queries(1):
        event.save(update_fields=["title"])
    Event.objects.defer("cover_image").get().save()
    Event.objects.get().save_base(raw=True)
    assert _rows() == {}


def test_both_images_of_a_business() -> None:
    logo, cover = _image(), _image()
    business = OrganizationFactory.create(logo=logo, cover_image=cover)
    event = _image()
    OrganizationEventFactory.create(organization=business, cover_image=event)
    business.delete()
    assert _rows() == dict.fromkeys((logo, cover, event), "owner_deleted")


def test_cascades_and_bulk_deletions() -> None:
    picture, first, second = _image(), _image(), _image()
    question = QuestionFactory.create()
    Choice.objects.create(question=question, image=picture)
    question.delete()
    for name in (first, second):
        EventFactory.create(cover_image=name)
    Event.objects.all().delete()
    assert _rows() == dict.fromkeys((picture, first, second), "owner_deleted")


def test_a_rolled_back_change_lists_nothing() -> None:
    event = EventFactory.create(cover_image=_image())
    with pytest.raises(RuntimeError), transaction.atomic():
        event.cover_image = None
        event.save()
        assert ImageDeletion.objects.exists()
        raise RuntimeError
    assert _rows() == {}


def test_listing_twice_keeps_one_row_and_the_earlier_date() -> None:
    name = _image()
    image_deletion_list(
        name=name, reason=DeletionReason.REMOVED, source="a", due_now=False
    )
    later = ImageDeletion.objects.get().delete_after
    image_deletion_list(
        name=name, reason=DeletionReason.REPLACED, source="b", due_now=True
    )
    row = ImageDeletion.objects.get()
    assert (row.reason, row.source) == ("removed", "a")
    assert row.delete_after < later - timedelta(days=6)
    image_deletion_list(name=name, reason=DeletionReason.REPLACED, source="b")
    assert ImageDeletion.objects.get().delete_after == row.delete_after
    image_deletion_list(name="", reason=DeletionReason.REPLACED, source="")
    assert ImageDeletion.objects.count() == 1


def test_a_cms_image_is_listed_but_its_copies_go_at_once(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    assert post_delete_file_cleanup not in post_delete._live_receivers(Image)[0]
    assert post_delete_file_cleanup in post_delete._live_receivers(Rendition)[0]

    image = Image.objects.create(title="x", file=image_file())
    name = image.file.name
    copy = image.get_rendition("width-10").file.name
    with django_capture_on_commit_callbacks(execute=True):
        image.delete()
    assert _rows() == {name: "owner_deleted"}
    assert default_storage.exists(name) and not default_storage.exists(copy)


# ------------------------------------------------------------------ the cleanup
def test_only_due_images_are_deleted_in_both_sizes(image_folders: Path) -> None:
    due, later = _image(), _image()
    _listed(due)
    image_deletion_list(name=later, reason=DeletionReason.REPLACED, source="")
    now = timezone.now()

    assert images_cleanup(now=now)["deleted"] == 1
    assert _rows() == {later: "replaced"}
    assert len([p for p in image_folders.rglob("*.webp")]) == 2

    assert images_cleanup(now=now + WEEK + timedelta(minutes=1))["deleted"] == 1
    assert list(image_folders.rglob("*.webp")) == []


def test_an_image_in_use_leaves_the_list_and_stays() -> None:
    name = _image()
    ProfileFactory.create(avatar=name)
    _listed(name)
    assert images_cleanup(now=timezone.now())["still_used"] == 1
    assert _rows() == {}
    assert default_storage.exists(name)


def test_an_open_report_keeps_the_picture_until_it_is_handled() -> None:
    name = _image()
    report = ProfileReport.objects.create(
        reported_user=UserFactory.create(), reason="other", reported_avatar=name
    )
    _listed(name)
    assert images_cleanup(now=timezone.now())["held"] == 1
    assert ImageDeletion.objects.get().attempts == 0
    assert default_storage.exists(name)

    report.handled_at = timezone.now()
    report.save()
    assert images_cleanup(now=timezone.now())["deleted"] == 1
    assert not default_storage.exists(name)


def test_a_failed_deletion_is_tried_again_and_reported_the_fifth_time(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bad, good = _image(), _image()
    row = _listed(bad)
    _listed(good)
    real = deletion_services.image_delete

    def broken(*, name: str) -> None:
        if name == bad:
            raise ImageStorageError("ClientError SlowDown")
        real(name=name)

    logger = logging.getLogger("apps.images")
    with (
        mock.patch.object(deletion_services, "image_delete", broken),
        mock.patch.object(logger, "propagate", True),
    ):
        for attempt in range(1, 6):
            counts = images_cleanup(now=timezone.now())
            assert (counts["failed"], counts["deleted"]) == (1, int(attempt == 1))
            row.refresh_from_db()
            assert (row.attempts, row.last_error) == (attempt, "ClientError SlowDown")
            assert len(caplog.records) == (attempt == 5)
    assert bad not in caplog.text

    assert cleanup()["deleted"] == 1
    assert _rows() == {}


def test_old_uploads_go_and_take_their_unused_files_along(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    user = UserFactory.create()
    unused = ready_upload(owner=user, kind="avatar")
    staff = ready_upload(owner=None, kind="avatar")
    used = ready_upload(owner=user, kind="avatar", status="used")
    pending = ready_upload(owner=user, kind="avatar", status="pending", file_name="")
    original_save(upload_id=pending.pk, file=ContentFile(b"x"))
    # A staff form was saved: the field uses the image, though the row says "ready".
    ProfileFactory.create(avatar=staff.file_name)
    recent = ready_upload(owner=user, kind="avatar")

    old = timezone.now() - timedelta(hours=25)
    ImageUpload.objects.exclude(pk=recent.pk).update(created_at=old)
    with django_capture_on_commit_callbacks(execute=True):
        counts = images_cleanup(now=timezone.now())

    assert counts == {
        "uploads": 4,
        "deleted": 1,
        "still_used": 0,
        "held": 0,
        "failed": 0,
    }
    assert ImageUpload.objects.get() == recent
    assert not default_storage.exists(unused.file_name)
    for kept in (staff, used, recent):
        assert default_storage.exists(kept.file_name)
    assert original_size(upload_id=pending.pk) is None
    assert _rows() == {}


def test_a_staff_image_replaced_on_the_same_day_waits_a_week() -> None:
    """Staff forms cannot mark their upload as used, so its row says "ready"."""

    first = ready_upload(owner=None, kind="avatar")
    profile = ProfileFactory.create(avatar=first.file_name)
    profile.avatar = ready_upload(owner=None, kind="avatar").file_name
    profile.save()
    old = timezone.now() - timedelta(hours=25)
    ImageUpload.objects.update(created_at=old)

    assert images_cleanup(now=timezone.now())["deleted"] == 0

    assert default_storage.exists(first.file_name)
    assert default_storage.exists(profile.avatar.name)
    row = ImageDeletion.objects.get()
    assert row.file_name == first.file_name
    assert row.delete_after > timezone.now() + timedelta(days=6)


def test_expediting_makes_only_these_images_due() -> None:
    first, second = _image(), _image()
    for name in (first, second):
        image_deletion_list(name=name, reason=DeletionReason.REMOVED, source="")
    assert image_deletions_expedite(names=[first, "unknown"]) == 1
    assert images_cleanup(now=timezone.now())["deleted"] == 1
    assert _rows() == {second: "removed"}


def test_the_cleanup_is_scheduled_after_the_account_purge(settings: Any) -> None:
    entry = settings.CELERY_BEAT_SCHEDULE["images-cleanup"]
    assert entry["task"] == cleanup.name
    assert (entry["schedule"].hour, entry["schedule"].minute) == ({4}, {0})
