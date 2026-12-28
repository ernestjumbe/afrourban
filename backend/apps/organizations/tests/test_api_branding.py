"""Branding API tests for organizations.

How an upload is used, replaced, removed and refused is tested for every image field in
`backend/tests/test_image_attachment.py`.
"""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from apps.images.tests.factories import ready_upload
from apps.organizations.tests.factories import OrganizationFactory
from apps.users.tests.factories import UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]

ASSETS = [
    ("logo", "organization_logo", "Logo updated successfully."),
    ("cover", "organization_cover", "Cover image updated successfully."),
]


@pytest.mark.parametrize(("path", "kind", "message"), ASSETS)
def test_owner_can_set_the_image(path, kind, message):
    """The answer has the address of the image and a message."""

    owner = UserFactory.create()
    row = OrganizationFactory.create(owner=owner)
    client = APIClient()
    client.force_authenticate(user=owner)

    response = client.post(
        f"/api/v1/organizations/{row.pk}/{path}/",
        {"upload_id": ready_upload(owner=owner, kind=kind).pk},
        format="json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == message
    assert data["asset_url"].startswith(f"http://testserver/media/images/{kind}/")


@pytest.mark.parametrize(("path", "kind", "message"), ASSETS)
def test_non_owner_gets_403(path, kind, message):
    """Non-owners cannot change the image."""

    viewer = UserFactory.create()
    row = OrganizationFactory.create()
    client = APIClient()
    client.force_authenticate(user=viewer)

    response = client.post(
        f"/api/v1/organizations/{row.pk}/{path}/",
        {"upload_id": ready_upload(owner=viewer, kind=kind).pk},
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "You do not have permission to modify this Brand Space."
