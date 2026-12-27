"""Model tests for event bookmarks."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.db import IntegrityError, transaction

from apps.events.models import EventBookmark
from apps.events.tests.factories import EventBookmarkFactory

pytestmark = pytest.mark.django_db


def test_a_user_has_one_bookmark_for_each_event():
    bookmark = EventBookmarkFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        EventBookmarkFactory(user=bookmark.user, event=bookmark.event)

    EventBookmarkFactory(user=bookmark.user)
    EventBookmarkFactory(event=bookmark.event)
    assert EventBookmark.objects.count() == 3


@pytest.mark.parametrize("related", ["user", "event"])
def test_a_bookmark_goes_with_its_user_or_event(related):
    bookmark = EventBookmarkFactory()
    other = EventBookmarkFactory()

    getattr(bookmark, related).delete()

    assert list(EventBookmark.objects.all()) == [other]


def test_the_text_of_a_bookmark_names_nobody():
    bookmark = EventBookmarkFactory()

    assert str(bookmark) == f"EventBookmark({bookmark.pk})"


def test_bookmarks_are_not_in_the_admin():
    assert not admin.site.is_registered(EventBookmark)
