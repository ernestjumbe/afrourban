"""The words that staff see in the event list."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from apps.events.models import Event
from apps.events.tests.factories import EventFactory, OrganizationEventFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_the_list_says_brand_space_or_person(admin_client: Client) -> None:
    hosted = OrganizationEventFactory.create()
    personal = EventFactory.create()

    page = admin_client.get(reverse("admin:events_event_changelist"))

    model_admin = admin.site.get_model_admin(Event)
    assert model_admin.organizer(hosted) == "Brand Space"  # type: ignore[attr-defined]
    assert model_admin.organizer(personal) == "Person"  # type: ignore[attr-defined]
    for word in ("Brand Space", "Person"):
        assert f'<td class="field-organizer">{word}</td>' in page.content.decode()


def test_the_api_value_stays_the_same() -> None:
    event = OrganizationEventFactory.create()
    client = APIClient()
    client.force_authenticate(UserFactory.create())

    response = client.get(f"/api/v1/events/{event.pk}/")

    assert response.json()["organizer_type"] == "organization"
