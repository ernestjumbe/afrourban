"""API tests for organization deletion."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.tests.factories import OrganizationEventFactory
from apps.organizations.models import Organization
from apps.organizations.tests.factories import OrganizationFactory
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db


def _detail_url(organization_id: int) -> str:
    return f"/api/v1/organizations/{organization_id}/"


def _summary_url(organization_id: int) -> str:
    return f"/api/v1/organizations/{organization_id}/deletion-summary/"


def _client(user=None) -> APIClient:  # type: ignore[no-untyped-def]
    client = APIClient()
    if user is not None:
        client.force_authenticate(user=user)
    return client


def test_owner_deletes_organization_with_204():
    organization = OrganizationFactory(name="Gone Soon")

    response = _client(organization.owner).delete(
        _detail_url(organization.pk), {"confirm_name": "gone soon"}, format="json"
    )

    assert response.status_code == 204
    assert not Organization.objects.filter(pk=organization.pk).exists()


def test_superuser_deletes_organization_with_204():
    organization = OrganizationFactory(name="Gone Soon")
    superuser = StaffUserFactory(is_superuser=True)

    response = _client(superuser).delete(
        _detail_url(organization.pk), {"confirm_name": "Gone Soon"}, format="json"
    )

    assert response.status_code == 204


def test_name_mismatch_returns_400_on_confirm_name():
    organization = OrganizationFactory(name="Kept")

    response = _client(organization.owner).delete(
        _detail_url(organization.pk), {"confirm_name": "Other"}, format="json"
    )

    assert response.status_code == 400
    assert "confirm_name" in response.content.decode()
    assert Organization.objects.filter(pk=organization.pk).exists()


def test_missing_confirm_name_returns_400():
    organization = OrganizationFactory(name="Kept")

    response = _client(organization.owner).delete(
        _detail_url(organization.pk), {}, format="json"
    )

    assert response.status_code == 400


@pytest.mark.parametrize("actor_kind", ["staff", "stranger"])
def test_staff_and_non_owner_get_403(actor_kind):
    organization = OrganizationFactory(name="Kept")
    actor = StaffUserFactory() if actor_kind == "staff" else UserFactory()

    response = _client(actor).delete(
        _detail_url(organization.pk), {"confirm_name": "Kept"}, format="json"
    )

    assert response.status_code == 403
    assert Organization.objects.filter(pk=organization.pk).exists()


def test_missing_organization_returns_404():
    response = _client(UserFactory()).delete(
        _detail_url(999999), {"confirm_name": "Anything"}, format="json"
    )

    assert response.status_code == 404


def test_anonymous_delete_returns_401():
    organization = OrganizationFactory(name="Kept")

    response = _client().delete(
        _detail_url(organization.pk), {"confirm_name": "Kept"}, format="json"
    )

    assert response.status_code == 401


def test_owner_reads_deletion_summary():
    organization = OrganizationFactory()
    now = timezone.now()
    OrganizationEventFactory(organization=organization, start_at=now - timedelta(days=1))
    OrganizationEventFactory(organization=organization, start_at=now + timedelta(days=1))

    response = _client(organization.owner).get(_summary_url(organization.pk))

    assert response.status_code == 200
    assert response.json() == {"event_count": 2, "upcoming_event_count": 1}


def test_superuser_reads_deletion_summary():
    organization = OrganizationFactory()

    response = _client(StaffUserFactory(is_superuser=True)).get(
        _summary_url(organization.pk)
    )

    assert response.status_code == 200


@pytest.mark.parametrize("actor_kind", ["staff", "stranger"])
def test_others_cannot_read_deletion_summary(actor_kind):
    organization = OrganizationFactory()
    actor = StaffUserFactory() if actor_kind == "staff" else UserFactory()

    response = _client(actor).get(_summary_url(organization.pk))

    assert response.status_code == 403


def test_deletion_summary_for_missing_organization_returns_404():
    response = _client(UserFactory()).get(_summary_url(999999))

    assert response.status_code == 404


def test_anonymous_deletion_summary_returns_401():
    organization = OrganizationFactory()

    response = _client().get(_summary_url(organization.pk))

    assert response.status_code == 401
