"""Images in the CMS follow the same rules as every other image."""

from __future__ import annotations

from typing import Any

import pytest
from wagtail.images import get_image_model
from wagtail.images.forms import get_image_form

from apps.images.models import ImageDeletion
from apps.images.tests.factories import image_bytes, image_file

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

Image = get_image_model()


def _form(file: Any) -> Any:
    return get_image_form(Image)({"title": "Photo"}, {"file": file})


def test_the_field_says_the_limits() -> None:
    text = str(get_image_form(Image)().fields["file"].help_text)
    assert "10.0" in text and "GIF" not in text
    for name in ("JPG", "JPEG", "PNG", "WEBP"):
        assert name in text


def test_what_is_refused() -> None:
    gif = image_file(name="a.gif", content_type="image/gif", content=image_bytes("GIF"))
    assert "file" in _form(gif).errors
    large = image_file(content=image_bytes() + b"0" * (10 * 1024 * 1024))
    assert "file" in _form(large).errors
    # 25,010,000 pixels.
    many = image_file(content=image_bytes(size=(5002, 5000), mode="1", colour=1))
    assert "file" in _form(many).errors
    assert "file" not in _form(image_file()).errors


def test_replaced_and_deleted_images_are_listed() -> None:
    image = Image.objects.create(title="Photo", file=image_file())
    first = image.file.name
    image.file = image_file()
    image.save()
    second = image.file.name
    assert second != first

    image.delete()

    rows = ImageDeletion.objects.order_by("pk").values_list("file_name", "reason")
    assert list(rows) == [(first, "replaced"), (second, "owner_deleted")]
