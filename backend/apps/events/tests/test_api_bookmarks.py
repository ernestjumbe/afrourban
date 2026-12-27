"""API tests for event bookmarks, which only their owner may see."""

from __future__ import annotations

from datetime import timedelta
from typing import cast

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.models import Event, EventBookmark
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
    OrganizationEventFactory,
    personal_event_payload,
)
from apps.members.tests.factories import MemberFactory
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

EVENTS = "/api/v1/events/"
BOOKMARKS = f"{EVENTS}bookmarks/"


@pytest.fixture
def user() -> CustomUser:
    return cast("CustomUser", UserFactory())


@pytest.fixture
def event() -> Event:
    soon = timezone.now() + timedelta(days=1)
    return cast("Event", EventFactory(start_at=soon))


def client_for(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def bookmark_url(event_id: int) -> str:
    return f"{EVENTS}{event_id}/bookmark/"


def test_every_method_requires_authentication(event):
    client = APIClient()

    assert client.get(BOOKMARKS).status_code == 401
    assert client.post(bookmark_url(event.pk)).status_code == 401
    assert client.delete(bookmark_url(event.pk)).status_code == 401
    assert not EventBookmark.objects.exists()


def test_adds_and_removes_a_bookmark_any_number_of_times(user, event):
    client = client_for(user)

    for _ in range(2):
        response = client.post(bookmark_url(event.pk))
        assert (response.status_code, response.json()) == (200, {"is_bookmarked": True})
    assert EventBookmark.objects.filter(user=user, event=event).count() == 1

    for _ in range(2):
        response = client.delete(bookmark_url(event.pk))
        assert (response.status_code, response.json()) == (
            200,
            {"is_bookmarked": False},
        )
    assert not EventBookmark.objects.exists()


@pytest.mark.parametrize("event_id", [404, 10**30])
def test_an_unknown_event(user, event_id):
    client = client_for(user)

    assert client.post(bookmark_url(event_id)).status_code == 404
    response = client.delete(bookmark_url(event_id))
    assert (response.status_code, response.json()) == (200, {"is_bookmarked": False})


def test_lists_upcoming_and_past_bookmarks_in_pages(user, event):
    client = client_for(user)
    later = EventFactory(start_at=event.start_at + timedelta(days=1))
    past = OrganizationEventFactory(start_at=timezone.now() - timedelta(days=3))
    for bookmarked in (event, later, past):
        EventBookmarkFactory(user=user, event=bookmarked)

    first = client.get(BOOKMARKS, {"page_size": 1}).json()
    second = client.get(first["next"]).json()
    ended = client.get(BOOKMARKS, {"when": "past"}).json()

    assert (first["count"], first["previous"]) == (2, None)
    assert [item["id"] for item in first["results"]] == [event.pk]
    assert [item["id"] for item in second["results"]] == [later.pk]
    assert second["next"] is None
    assert ended["count"] == 1
    # The same form as every other full event.
    assert ended["results"][0] == client.get(f"{EVENTS}{past.pk}/").json()
    assert ended["results"][0]["is_bookmarked"] is True


@pytest.mark.parametrize("params", [{"when": "someday"}, {"page": 0}])
def test_rejects_unknown_list_parameters(user, params):
    assert client_for(user).get(BOOKMARKS, params).status_code == 400


def test_list_detail_and_patch_say_that_an_event_is_bookmarked(event):
    owner = event.owner
    client = client_for(owner)
    EventBookmarkFactory(user=owner, event=event)

    assert client.get(EVENTS).json()["results"][0]["is_bookmarked"] is True
    assert client.get(f"{EVENTS}{event.pk}/").json()["is_bookmarked"] is True
    patched = client.patch(f"{EVENTS}{event.pk}/", {"title": "New"}, format="json")
    assert (patched.json()["title"], patched.json()["is_bookmarked"]) == ("New", True)


def test_a_new_event_is_not_bookmarked(user):
    response = client_for(user).post(EVENTS, personal_event_payload(), format="json")

    assert response.status_code == 201
    assert response.json()["is_bookmarked"] is False


def test_nobody_else_learns_of_a_bookmark(user, event):
    """Neither another user nor the event's organizer, whatever they ask for."""

    before = {
        viewer: client_for(viewer).get(f"{EVENTS}{event.pk}/").json()
        for viewer in (UserFactory(), event.owner)
    }
    EventBookmarkFactory(user=user, event=event)

    for viewer, detail in before.items():
        client = client_for(viewer)
        listed = client.get(BOOKMARKS, {"user": user.pk, "username": user.username})
        assert (listed.json()["count"], listed.json()["results"]) == (0, [])
        assert client.get(f"{EVENTS}{event.pk}/").json() == detail
        assert client.get(EVENTS).json()["results"] == [detail]
        assert detail["is_bookmarked"] is False
        # Removing one's own, which does not exist, leaves the other alone.
        client.delete(bookmark_url(event.pk))

    assert EventBookmark.objects.count() == 1


def test_the_summary_and_the_members_api_do_not_mention_bookmarks(event):
    member = MemberFactory.create()
    EventBookmarkFactory(user=member, event=event)
    client = client_for(member)

    summary = APIClient().get(f"{EVENTS}{event.pk}/summary/")
    profile = client.get(f"/api/v1/members/{member.username}/")

    assert (summary.status_code, profile.status_code) == (200, 200)
    assert "bookmark" not in summary.content.decode()
    assert "bookmark" not in profile.content.decode()


def test_query_count_does_not_grow_with_bookmarks(user):
    client = client_for(user)
    soon = timezone.now() + timedelta(days=1)

    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert client.get(BOOKMARKS).status_code == 200
        return len(captured)

    EventBookmarkFactory(user=user, event=OrganizationEventFactory(start_at=soon))
    one = queries()
    for event in OrganizationEventFactory.create_batch(19, start_at=soon):
        EventBookmarkFactory(user=user, event=event)

    assert client.get(BOOKMARKS).json()["count"] == 20
    assert queries() == one == 2
