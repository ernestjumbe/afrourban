"""Selector tests for event bookmarks."""

from __future__ import annotations

from datetime import timedelta
from typing import cast

import pytest
from django.utils import timezone

from apps.events.models import Event
from apps.events.selectors import (
    bookmarked_event_list,
    event_get_by_id,
    with_bookmarked,
)
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _bookmarked(user, **event_fields) -> Event:
    event = cast("Event", EventFactory(**event_fields))
    EventBookmarkFactory(user=user, event=event)
    return event


def test_splits_at_the_end_of_the_event_and_sorts(monkeypatch):
    user = UserFactory()
    now = timezone.now()
    monkeypatch.setattr("apps.events.selectors.timezone.now", lambda: now)
    hour = timedelta(hours=1)
    later = _bookmarked(user, start_at=now + 48 * hour)
    on_now = _bookmarked(user, start_at=now - hour, end_at=now + hour)
    sooner = _bookmarked(user, start_at=now + 24 * hour)
    long_ago = _bookmarked(user, start_at=now - 72 * hour)
    just_ended = _bookmarked(user, start_at=now - hour, end_at=now)

    assert list(bookmarked_event_list(user=user)) == [on_now, sooner, later]
    assert list(bookmarked_event_list(user=user, past=True)) == [just_ended, long_ago]


def test_lists_only_the_users_own_bookmarks():
    user, other = UserFactory(), UserFactory()
    soon = timezone.now() + timedelta(days=1)
    mine = _bookmarked(user, start_at=soon)
    shared = _bookmarked(user, start_at=soon + timedelta(days=1))
    EventBookmarkFactory(user=other, event=shared)
    _bookmarked(other, start_at=soon)
    EventFactory(start_at=soon)

    events = list(bookmarked_event_list(user=user))

    assert events == [mine, shared]
    assert [event.is_bookmarked for event in events] == [True, True]


def test_with_bookmarked_is_about_the_viewer():
    user, other = UserFactory(), UserFactory()
    mine, theirs = _bookmarked(user), _bookmarked(other)

    marks = {
        event.pk: event.is_bookmarked
        for event in with_bookmarked(Event.objects.all(), viewer=user)
    }

    assert marks == {mine.pk: True, theirs.pk: False}


def test_event_get_by_id_knows_the_viewer():
    user = UserFactory()
    event = _bookmarked(user)

    assert event_get_by_id(event_id=event.pk, viewer=user).is_bookmarked is True
    assert (
        event_get_by_id(event_id=event.pk, viewer=event.owner).is_bookmarked is False
    )
    assert not hasattr(event_get_by_id(event_id=event.pk), "is_bookmarked")
