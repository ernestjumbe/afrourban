"""Images can be added, edited, replaced, found and deleted in the CMS at /cms/images/."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image as PillowImage
from wagtail.images import get_image_model

pytestmark = pytest.mark.django_db

Image = get_image_model()


@pytest.fixture(autouse=True)
def media_folder(settings: Any, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def cms_client() -> Client:
    user = get_user_model().objects.create_superuser(
        email="editor@example.com", password="TestPass123!", username="editor"
    )
    client = Client()
    client.force_login(user)
    return client


def _png(name: str = "photo.png") -> SimpleUploadedFile:
    content = BytesIO()
    PillowImage.new("RGB", (20, 10), "red").save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type="image/png")


def _add_image(client: Client, title: str = "Market day") -> Any:
    response = client.post(
        "/cms/images/add/", {"title": title, "file": _png(), "tags": ""}
    )
    assert response.status_code == 302, response.context["form"].errors
    return Image.objects.get(title=title)


def test_add_image(cms_client: Client) -> None:
    image = _add_image(cms_client)

    assert (image.width, image.height) == (20, 10)
    assert image.file.storage.exists(image.file.name)


def test_edit_image_and_replace_its_file(cms_client: Client) -> None:
    image = _add_image(cms_client)
    url = f"/cms/images/{image.pk}/"
    assert cms_client.get(url).status_code == 200

    response = cms_client.post(
        url, {"title": "Night market", "file": _png("night.png"), "tags": ""}
    )

    assert response.status_code == 302
    first_file = image.file.name
    image.refresh_from_db()
    assert image.title == "Night market"
    assert image.file.name != first_file


def test_delete_image(cms_client: Client) -> None:
    image = _add_image(cms_client)

    response = cms_client.post(f"/cms/images/{image.pk}/delete/")

    assert response.status_code == 302
    assert not Image.objects.filter(pk=image.pk).exists()


def test_search_finds_images_by_title(cms_client: Client) -> None:
    market = _add_image(cms_client, "Market day")
    _add_image(cms_client, "Harbour")

    response = cms_client.get("/cms/images/", {"q": "market"})

    assert response.status_code == 200
    assert [image.pk for image in response.context["object_list"]] == [market.pk]
