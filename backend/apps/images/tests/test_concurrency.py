"""Changes to images at the same moment.

SQLite ignores row locks, so these only run on PostgreSQL. See `docs/testing.md`.
"""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest
from django.core.files.storage import default_storage
from django.db import connection
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.images.models import ImageDeletion, ImageUpload
from apps.images.services import images_cleanup
from apps.images.tests.factories import ready_upload, stored_image
from apps.organizations.models import Organization
from apps.organizations.services import organization_branding_set
from apps.organizations.tests.factories import OrganizationFactory
from apps.quizzes.tests.test_game_concurrency import run_together

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.usefixtures("image_folders"),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Needs PostgreSQL row locks."
    ),
]

# A race shows only sometimes, so each one is run several times.
ROUNDS = range(8)
KIND = "organization_logo"


def _attach(business_id: int, upload: ImageUpload, refused: list[Any]) -> None:
    business = Organization.objects.get(pk=business_id)
    try:
        organization_branding_set(
            organization=business,
            actor=business.owner,
            asset_kind="logo",
            upload_id=upload.pk,
        )
    except APIException as error:
        refused.append(error.get_codes())


@pytest.mark.parametrize("_round", ROUNDS)
def test_an_upload_is_used_only_once(_round: int) -> None:
    first = OrganizationFactory.create(logo=None)
    second = OrganizationFactory.create(owner=first.owner, logo=None)
    upload = ready_upload(owner=first.owner, kind=KIND)
    refused: list[Any] = []

    run_together([partial(_attach, row.pk, upload, refused) for row in (first, second)])

    assert refused == [["upload_not_usable"]]
    assert Organization.objects.filter(logo=upload.file_name).count() == 1


@pytest.mark.parametrize("_round", ROUNDS)
def test_every_replaced_image_is_listed(_round: int) -> None:
    old = stored_image(kind=KIND)
    business = OrganizationFactory.create(logo=old)
    uploads = [ready_upload(owner=business.owner, kind=KIND) for _ in range(3)]

    run_together([partial(_attach, business.pk, upload, []) for upload in uploads])

    business.refresh_from_db()
    names = {old, *(upload.file_name for upload in uploads)}
    listed = set(ImageDeletion.objects.values_list("file_name", flat=True))
    assert listed == names - {business.logo.name}


@pytest.mark.parametrize("_round", ROUNDS)
def test_the_cleanup_never_deletes_an_upload_that_is_being_used(_round: int) -> None:
    business = OrganizationFactory.create(logo=None)
    upload = ready_upload(owner=business.owner, kind=KIND)
    old = timezone.now() - timezone.timedelta(days=2)
    ImageUpload.objects.update(created_at=old)
    refused: list[Any] = []

    run_together(
        [
            partial(_attach, business.pk, upload, refused),
            partial(images_cleanup, now=timezone.now()),
        ]
    )

    business.refresh_from_db()
    assert bool(business.logo) != bool(refused)
    if business.logo:
        assert default_storage.exists(business.logo.name)
        assert not ImageDeletion.objects.exists()
