"""The command for images from before the images app (FR-30)."""

from __future__ import annotations

from io import StringIO
from typing import Any
from unittest import mock

import pytest
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command

from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.images import resize_services
from apps.images.models import ImageDeletion
from apps.images.storage import small_image_name
from apps.images.tasks import LOCK_KEY
from apps.images.tests.factories import image_bytes, stored_image
from apps.notifications.models import Notification
from apps.organizations.tests.factories import OrganizationFactory
from apps.profiles.models import Profile
from apps.profiles.tests.factories import ProfileFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]


@pytest.fixture(autouse=True)
def _free_lock() -> None:
    cache.delete(LOCK_KEY)


def _old_image(name: str, content: bytes | None = None) -> str:
    return default_storage.save(name, ContentFile(content or image_bytes()))


def _run(*args: str) -> str:
    output = StringIO()
    call_command("images_resize_existing", *args, stdout=output)
    return output.getvalue()


def test_it_resizes_what_is_old_and_reports_the_rest() -> None:
    old = _old_image("avatars/1_a.jpg")
    profile = ProfileFactory.create(avatar=old)
    done = stored_image(kind="avatar")
    ProfileFactory.create(avatar=done)
    ProfileFactory.create(avatar="")
    missing = ProfileFactory.create(avatar="avatars/gone.png")
    broken = OrganizationFactory.create(logo=_old_image("logos/b.png", b"no image"))
    event = EventFactory.create(cover_image=_old_image("events/covers/c.png"))
    EventBookmarkFactory.create(event=event)
    event.refresh_from_db()
    updated_at = event.updated_at

    output = _run()

    assert f"profiles.Profile.avatar #{missing.pk}: missing" in output
    assert f"organizations.Organization.logo #{broken.pk}: unreadable" in output
    assert "resized: 2, skipped: 1, missing: 1, unreadable: 1" in output
    profile.refresh_from_db()
    small = small_image_name(profile.avatar.name)
    assert small and default_storage.exists(small)
    assert default_storage.exists(profile.avatar.name)
    event.refresh_from_db()
    assert small_image_name(event.cover_image.name)
    assert event.updated_at == updated_at
    assert not Notification.objects.exists()
    rows = ImageDeletion.objects.order_by("pk").values_list("file_name", "reason")
    assert list(rows) == [(old, "resized"), ("events/covers/c.png", "resized")]
    assert default_storage.exists(old)

    again = _run()

    assert "resized: 0, skipped: 3, missing: 1, unreadable: 1" in again
    assert ImageDeletion.objects.count() == 2


def test_a_dry_run_changes_nothing() -> None:
    profile = ProfileFactory.create(avatar=_old_image("avatars/1_a.png"))
    broken = ProfileFactory.create(avatar=_old_image("avatars/2_a.png", b"no image"))

    output = _run("--dry-run")

    assert "nothing was changed" in output
    assert "resized: 1, skipped: 0, missing: 0, unreadable: 1" in output
    assert f"#{broken.pk}: unreadable" in output
    profile.refresh_from_db()
    assert profile.avatar.name == "avatars/1_a.png"
    assert not ImageDeletion.objects.exists()
    assert not default_storage.exists("images")


def test_the_limit_counts_only_images_that_need_it() -> None:
    ProfileFactory.create(avatar=stored_image(kind="avatar"))
    for number in range(3):
        ProfileFactory.create(avatar=_old_image(f"avatars/{number}.png"))

    assert "resized: 2, skipped: 1" in _run("--limit", "2")
    assert "resized: 1, skipped: 3" in _run("--limit", "2")


def test_an_image_that_was_changed_meanwhile_stays() -> None:
    profile = ProfileFactory.create(avatar=_old_image("avatars/1_a.png"))
    newer = stored_image(kind="avatar")

    def save_then_change(**kwargs: Any) -> None:
        resize_image_save(**kwargs)
        Profile.objects.filter(pk=profile.pk).update(avatar=newer)

    resize_image_save = resize_services.image_save
    with mock.patch.object(resize_services, "image_save", save_then_change):
        assert "changed meanwhile: 1" in _run()

    profile.refresh_from_db()
    assert profile.avatar.name == newer
    # The files that nobody needs are found by the cleanup.
    row = ImageDeletion.objects.get()
    assert row.reason == "unused_upload"
    assert default_storage.exists(row.file_name)


def test_files_of_a_command_that_stopped_are_listed() -> None:
    ProfileFactory.create(avatar=_old_image("avatars/1_a.png"))

    with (
        mock.patch.object(resize_services, "image_save", side_effect=KeyboardInterrupt),
        pytest.raises(KeyboardInterrupt),
    ):
        _run()

    assert ImageDeletion.objects.get().reason == "unused_upload"


def test_it_waits_for_the_worker() -> None:
    ProfileFactory.create(avatar=_old_image("avatars/1_a.png"))
    cache.set(LOCK_KEY, "worker", 90)

    with mock.patch.object(
        resize_services.time, "sleep", side_effect=lambda _: cache.delete(LOCK_KEY)
    ) as sleep:
        assert "resized: 1" in _run()

    assert sleep.call_count == 1
