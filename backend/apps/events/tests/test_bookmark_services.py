"""Service tests for event bookmarks."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.bookmark_services import event_bookmark_add, event_bookmark_remove
from apps.events.models import EventBookmark
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_adding_twice_leaves_one_bookmark():
    user = UserFactory()
    event = EventFactory()

    event_bookmark_add(user=user, event=event)
    event_bookmark_add(user=user, event=event)

    bookmark = EventBookmark.objects.get()
    assert (bookmark.user, bookmark.event) == (user, event)


def test_past_and_own_events_can_be_bookmarked():
    event = EventFactory(start_at=timezone.now() - timedelta(days=30))

    event_bookmark_add(user=event.owner, event=event)

    assert EventBookmark.objects.filter(user=event.owner, event=event).exists()


def test_removing_twice_succeeds():
    bookmark = EventBookmarkFactory()

    event_bookmark_remove(user=bookmark.user, event_id=bookmark.event_id)
    event_bookmark_remove(user=bookmark.user, event_id=bookmark.event_id)

    assert not EventBookmark.objects.exists()


def test_removing_leaves_other_bookmarks_alone():
    bookmark = EventBookmarkFactory()
    same_event = EventBookmarkFactory(event=bookmark.event)
    same_user = EventBookmarkFactory(user=bookmark.user)

    event_bookmark_remove(user=bookmark.user, event_id=bookmark.event_id)

    assert set(EventBookmark.objects.all()) == {same_event, same_user}
