"""The deletion list in Django admin (FR-27, FR-28)."""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib import admin
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.images.models import DeletionReason, ImageDeletion, ImageUpload
from apps.images.services import image_deletion_list
from apps.images.tests.factories import stored_image
from apps.members.models import ProfileReport
from apps.users.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

LIST = "admin:images_imagedeletion_changelist"


@pytest.fixture
def row() -> ImageDeletion:
    name = stored_image(kind="avatar")
    image_deletion_list(
        name=name, reason=DeletionReason.REPLACED, source="profiles.Profile.avatar #7"
    )
    return ImageDeletion.objects.get()


def test_the_list_shows_the_picture_and_why(
    admin_client: Client, row: ImageDeletion
) -> None:
    page = admin_client.get(reverse(LIST)).content.decode()
    assert f'src="/media/{row.file_name.replace("-large", "-small")}"' in page
    assert "Replaced" in page and "profiles.Profile.avatar #7" in page
    assert "icon-no" in page and "icon-yes" not in page

    ProfileReport.objects.create(
        reported_user=UserFactory.create(),
        reason="other",
        reported_avatar=row.file_name,
    )
    assert "icon-yes" in admin_client.get(reverse(LIST)).content.decode()


def test_an_image_can_go_sooner(admin_client: Client, row: ImageDeletion) -> None:
    assert row.delete_after > timezone.now()
    admin_client.post(
        reverse(LIST),
        {"action": "delete_at_next_cleanup", "_selected_action": [row.pk]},
    )
    row.refresh_from_db()
    assert row.delete_after <= timezone.now()


def test_rows_cannot_be_added_changed_or_deleted(
    admin_client: Client, row: ImageDeletion
) -> None:
    def url(name: str, *args: Any) -> str:
        return reverse(f"admin:images_imagedeletion_{name}", args=args)

    assert admin_client.get(url("add")).status_code == 403
    assert admin_client.post(url("delete", row.pk), {"post": "yes"}).status_code == 403
    page = admin_client.get(url("change", row.pk)).content.decode()
    assert 'type="file"' not in page and 'name="reason"' not in page
    actions = admin_client.get(reverse(LIST)).content.decode()
    assert "delete_selected" not in actions


def test_uploads_are_not_in_the_admin() -> None:
    assert not admin.site.is_registered(ImageUpload)
