"""Service and selector tests for organization deletion."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.files.storage import default_storage
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.events.models import Event, EventAuditEntry
from apps.events.tests.factories import EventFactory, OrganizationEventFactory
from apps.images.models import ImageDeletion
from apps.images.tests.factories import stored_image
from apps.organizations.models import Organization
from apps.organizations.selectors import organization_deletion_summary
from apps.organizations.services import organization_delete
from apps.organizations.tests.factories import (
    OrganizationFactory,
)
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db


def _audit_entry(*, event: Event, actor) -> EventAuditEntry:  # type: ignore[no-untyped-def]
    return EventAuditEntry.objects.create(
        event=event,
        field_name="title",
        old_value="before",
        new_value="after",
        actor=actor,
    )


def test_owner_deletes_organization_events_and_audit_entries(
    django_capture_on_commit_callbacks,
):
    owner = UserFactory()
    organization = OrganizationFactory(owner=owner, name="Night Owls")
    event = OrganizationEventFactory(organization=organization)
    _audit_entry(event=event, actor=owner)
    unrelated_event = EventFactory()

    with django_capture_on_commit_callbacks(execute=True):
        organization_delete(
            organization=organization, actor=owner, confirm_name="Night Owls"
        )

    assert not Organization.objects.filter(pk=organization.pk).exists()
    assert not Event.objects.filter(pk=event.pk).exists()
    assert not EventAuditEntry.objects.filter(event_id=event.pk).exists()
    assert Event.objects.filter(pk=unrelated_event.pk).exists()
    owner.refresh_from_db()
    assert owner.is_active


def test_superuser_can_delete_any_organization():
    superuser = StaffUserFactory(is_superuser=True)
    organization = OrganizationFactory(name="Dance Crew")

    organization_delete(
        organization=organization, actor=superuser, confirm_name="Dance Crew"
    )

    assert not Organization.objects.filter(pk=organization.pk).exists()


@pytest.mark.parametrize("actor_kind", ["staff", "stranger"])
def test_staff_and_non_owners_cannot_delete(actor_kind):
    organization = OrganizationFactory(name="Kept Org")
    actor = StaffUserFactory() if actor_kind == "staff" else UserFactory()

    with pytest.raises(PermissionDenied):
        organization_delete(
            organization=organization, actor=actor, confirm_name="Kept Org"
        )

    assert Organization.objects.filter(pk=organization.pk).exists()


def test_name_mismatch_is_rejected():
    organization = OrganizationFactory(name="Kept Org")

    with pytest.raises(ValidationError) as exc_info:
        organization_delete(
            organization=organization,
            actor=organization.owner,
            confirm_name="Kept Organisation",
        )

    assert "confirm_name" in exc_info.value.detail
    assert Organization.objects.filter(pk=organization.pk).exists()


def test_case_and_surrounding_whitespace_are_ignored():
    organization = OrganizationFactory(name="Afro Beats Collective")

    organization_delete(
        organization=organization,
        actor=organization.owner,
        confirm_name="  afro BEATS collective ",
    )

    assert not Organization.objects.filter(pk=organization.pk).exists()


def test_images_of_the_business_and_its_events_are_listed(image_folders):
    owner = UserFactory()
    names = [stored_image(kind="organization_logo") for _ in range(3)]
    organization = OrganizationFactory(
        owner=owner, name="Files Org", logo=names[0], cover_image=names[1]
    )
    OrganizationEventFactory(organization=organization, cover_image=names[2])

    organization_delete(
        organization=organization, actor=owner, confirm_name="Files Org"
    )

    rows = ImageDeletion.objects.all()
    assert {row.file_name for row in rows} == set(names)
    assert {row.reason for row in rows} == {"owner_deleted"}
    assert all(row.delete_after > timezone.now() for row in rows)
    assert all(default_storage.exists(name) for name in names)


def test_deletion_summary_counts_all_and_upcoming_events():
    organization = OrganizationFactory()
    now = timezone.now()
    OrganizationEventFactory(organization=organization, start_at=now - timedelta(days=3))
    OrganizationEventFactory(organization=organization, start_at=now + timedelta(days=1))
    OrganizationEventFactory(organization=organization, start_at=now + timedelta(days=9))
    EventFactory(start_at=now + timedelta(days=1))

    assert organization_deletion_summary(organization=organization) == {
        "event_count": 3,
        "upcoming_event_count": 2,
    }


def test_deletion_summary_for_organization_without_events():
    organization = OrganizationFactory()

    assert organization_deletion_summary(organization=organization) == {
        "event_count": 0,
        "upcoming_event_count": 0,
    }
