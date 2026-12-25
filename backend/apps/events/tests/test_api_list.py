"""Collection API tests for events."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.tests.factories import EventFactory, OrganizationEventFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/events/"


@pytest.fixture
def client() -> APIClient:
    api_client = APIClient()
    api_client.force_authenticate(user=UserFactory())
    return api_client


def test_requires_authentication():
    assert APIClient().get(URL).status_code == 401


def test_lists_events_that_have_not_ended_soonest_first(client):
    now = timezone.now()
    later = EventFactory(start_at=now + timedelta(days=5))
    under_way = EventFactory(start_at=now - timedelta(hours=1))
    sooner = OrganizationEventFactory(start_at=now + timedelta(days=1))
    EventFactory(start_at=now - timedelta(days=2))

    data = client.get(URL).json()

    assert data["count"] == 3
    assert [item["id"] for item in data["results"]] == [
        under_way.pk,
        sooner.pk,
        later.pk,
    ]
    assert [item["organization_name"] for item in data["results"]] == [
        None,
        sooner.organization.name,
        None,
    ]


def test_paginates(client):
    start = timezone.now() + timedelta(days=1)
    events = [EventFactory(start_at=start + timedelta(hours=n)) for n in range(3)]

    first = client.get(URL, {"page_size": 2}).json()
    second = client.get(URL, {"page_size": 2, "page": 2}).json()

    assert first["previous"] is None
    assert "page=2" in first["next"]
    assert [item["id"] for item in second["results"]] == [events[2].pk]
    assert second["next"] is None
    assert "page=1" in second["previous"]


def test_rejects_an_invalid_page(client):
    assert client.get(URL, {"page": 0}).status_code == 400


def test_query_count_does_not_grow_with_events(client, django_assert_num_queries):
    start = timezone.now() + timedelta(days=1)
    OrganizationEventFactory.create_batch(4, start_at=start)

    with django_assert_num_queries(2):
        client.get(URL)


def test_lists_past_events_of_one_organization_latest_first(client):
    now = timezone.now()
    older = OrganizationEventFactory(start_at=now - timedelta(days=9))
    organization = older.organization
    newer = OrganizationEventFactory(
        start_at=now - timedelta(days=3), organization=organization
    )
    upcoming = OrganizationEventFactory(
        start_at=now + timedelta(days=3), organization=organization
    )
    OrganizationEventFactory(start_at=now - timedelta(days=3))

    past = client.get(URL, {"organization_id": organization.pk, "when": "past"}).json()
    coming = client.get(URL, {"organization_id": organization.pk}).json()

    assert [item["id"] for item in past["results"]] == [newer.pk, older.pk]
    assert [item["id"] for item in coming["results"]] == [upcoming.pk]


def test_rejects_an_unknown_period(client):
    assert client.get(URL, {"when": "someday"}).status_code == 400


def test_detail_names_the_host(client):
    hosted = OrganizationEventFactory()
    personal = EventFactory()

    assert (
        client.get(f"{URL}{hosted.pk}/").json()["organization_name"]
        == hosted.organization.name
    )
    assert client.get(f"{URL}{personal.pk}/").json()["organization_name"] is None
