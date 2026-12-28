"""The image field of staff forms (design 7.5)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from celery.exceptions import TimeoutError as CeleryTimeoutError
from django import forms
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.forms.models import modelform_factory

from apps.images import forms as image_forms
from apps.images.forms import ProcessedImageField, shared_wait
from apps.images.kinds import ImageKind
from apps.images.models import ImageDeletion, ImageUpload
from apps.images.storage import ImageStorageError
from apps.images.tasks import LOCK_KEY, process_original
from apps.images.tests.factories import image_bytes, image_file, stored_image
from apps.organizations.models import Organization
from apps.organizations.tests.factories import OrganizationFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

NOT_FINISHED = "The upload did not finish. Try again."


@pytest.fixture(autouse=True)
def _free_lock() -> None:
    cache.delete(LOCK_KEY)


class _LogoForm(forms.ModelForm):
    logo = ProcessedImageField(kind=ImageKind.ORGANIZATION_LOGO, required=False)

    class Meta:
        model = Organization
        fields = ["logo"]


def _form(
    business: Any, file: Any = None, data: dict[str, str] | None = None
) -> forms.ModelForm:
    return _LogoForm(data or {}, {"logo": file} if file else {}, instance=business)


def _error(form: forms.ModelForm) -> str:
    assert not form.is_valid()
    return form.errors["logo"][0]


def test_the_field_says_what_it_takes() -> None:
    html = _LogoForm().as_p()
    assert "JPEG, PNG or WebP, up to 10 MB." in html
    assert 'accept="image/jpeg,image/png,image/webp"' in html


def test_a_new_image_is_resized_and_saved_once(image_folders: Path) -> None:
    business = OrganizationFactory.create(logo=None)
    form = _form(business, image_file(content=image_bytes(size=(1000, 500))))
    assert form.is_valid(), form.errors
    form.save()

    business.refresh_from_db()
    assert business.logo.name == ImageUpload.objects.get().file_name
    assert (business.logo.width, business.logo.height) == (800, 400)
    files = [path for path in image_folders.rglob("*") if path.is_file()]
    assert len(files) == 2
    assert not ImageDeletion.objects.exists()


def test_replacing_clearing_and_leaving_alone() -> None:
    old = stored_image(kind="organization_logo")
    business = OrganizationFactory.create(logo=old)

    unchanged = _form(business)
    assert unchanged.is_valid() and not unchanged.has_changed()
    unchanged.save()
    business.refresh_from_db()
    assert business.logo.name == old
    assert not ImageDeletion.objects.exists()

    _form(business, image_file()).save()
    business.refresh_from_db()
    new = business.logo.name
    assert new != old and default_storage.exists(new)
    assert list(ImageDeletion.objects.values_list("file_name", "reason")) == [
        (old, "replaced")
    ]

    _form(business, data={"logo-clear": "on"}).save()
    business.refresh_from_db()
    assert not business.logo
    assert ImageDeletion.objects.get(file_name=new).reason == "removed"


@pytest.mark.parametrize(
    ("file", "message"),
    [
        ({"content": b"x" * 10_485_761}, "Images must be 10 MB or smaller."),
        ({"content_type": "image/gif"}, "Use a JPEG, PNG or WebP image."),
        ({"content": b"just text"}, "Use a JPEG, PNG or WebP image."),
        (
            {"content": image_bytes()[:40]},
            "We could not read this image. Try another one.",
        ),
    ],
)
def test_refused_images(
    file: dict[str, Any], message: str, image_folders: Path
) -> None:
    assert _error(_form(OrganizationFactory.create(), image_file(**file))) == message
    assert [path for path in image_folders.rglob("*") if path.is_file()] == []


@pytest.mark.parametrize("state", ["timeout", "revoked", "storage"])
def test_when_the_worker_does_not_answer(state: str, image_folders: Path) -> None:
    result = mock.Mock()
    result.successful.return_value = False
    if state == "timeout":
        result.get.side_effect = CeleryTimeoutError
    with mock.patch.object(process_original, "apply_async", return_value=result):
        with mock.patch.object(
            image_forms,
            "original_save",
            wraps=image_forms.original_save,
            side_effect=ImageStorageError if state == "storage" else None,
        ):
            assert _error(_form(OrganizationFactory.create(), image_file())) == (
                NOT_FINISHED
            )
    # The original does not stay behind.
    assert [path for path in image_folders.rglob("*") if path.is_file()] == []


def test_all_images_of_a_page_share_the_time() -> None:
    waits: list[float] = []

    def slow(args: Any, expires: float) -> Any:
        waits.append(expires)
        # 12 seconds pass.
        clock.return_value += 12
        return mock.Mock(
            get=lambda **_: {"file_name": "x", "failure_code": ""},
            successful=lambda: True,
        )

    field = ProcessedImageField(kind=ImageKind.AVATAR)
    with (
        mock.patch.object(process_original, "apply_async", slow),
        mock.patch.object(image_forms, "time") as fake,
    ):
        clock = fake.monotonic
        clock.return_value = time.monotonic()
        with shared_wait():
            assert field.clean(image_file()) == field.clean(image_file()) == "x"
            with pytest.raises(forms.ValidationError, match="did not finish"):
                field.clean(image_file())
        # Another page starts again.
        assert field.clean(image_file()) == "x"
    assert [round(wait) for wait in waits] == [20, 8, 20]


def test_the_admin_mixin_replaces_only_the_named_fields(rf: Any) -> None:
    from django.contrib import admin

    class LogoAdmin(image_forms.ProcessedImagesMixin, admin.ModelAdmin):
        image_kinds = {"logo": ImageKind.ORGANIZATION_LOGO}

    model_admin = LogoAdmin(Organization, admin.site)
    form = modelform_factory(
        Organization,
        fields=["logo", "name"],
        formfield_callback=lambda field, **kwargs: model_admin.formfield_for_dbfield(
            field, rf.get("/"), **kwargs
        ),
    )()
    assert isinstance(form.fields["logo"], ProcessedImageField)
    assert not form.fields["logo"].required
    assert form.fields["logo"].label == "Logo"
    assert not isinstance(form.fields["name"], ProcessedImageField)
