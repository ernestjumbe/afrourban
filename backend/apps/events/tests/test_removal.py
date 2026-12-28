"""Telling bookmark holders that an event was removed (event change FR-11 to FR-14)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.db import transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
    OrganizationEventFactory,
)
from apps.notifications.models import Notification, NotificationKind
from apps.organizations.services import organization_delete
from apps.users.models import CustomUser
from apps.users.services import account_deletion_purge
from apps.users.tests.factories import AccountDeletionRequestFactory, UserFactory

pytestmark = pytest.mark.django_db

SOON = timedelta(days=7)
OnCommit = Callable[..., Any]


def _event(factory: Any = EventFactory, **fields: Any) -> Event:
    fields.setdefault("start_at", timezone.now() + SOON)
    return factory.create(title="Afrobeats Night", **fields)


def _told() -> list[CustomUser]:
    rows = Notification.objects.order_by("pk")
    assert {row.kind for row in rows} <= {"event_removed"}
    return [row.recipient for row in rows]


def test_a_removal_keeps_only_the_title_and_the_times(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    event = _event()
    user = EventBookmarkFactory.create(event=event).user
    Notification.objects.create(
        recipient=user, kind=NotificationKind.EVENT_CHANGED, event=event
    )
    facts = {
        "title": "Afrobeats Night",
        "start_at": event.start_at.isoformat(),
        "end_at": event.end_at.isoformat(),
        "timezone": "UTC",
    }

    with django_capture_on_commit_callbacks(execute=True):
        event.delete()

    # The earlier news about the event is gone too.
    row = Notification.objects.get()
    assert (row.recipient, row.kind) == (user, "event_removed")
    assert (row.actor, row.event, row.event_old, row.event_new) == (
        None,
        None,
        facts,
        None,
    )


def test_with_its_business_but_not_the_owner_of_it(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    event = _event(OrganizationEventFactory)
    user = EventBookmarkFactory.create(event=event).user
    business = event.organization
    assert business is not None
    EventBookmarkFactory.create(event=event, user=business.owner)

    with django_capture_on_commit_callbacks(execute=True):
        organization_delete(
            organization=business, actor=business.owner, confirm_name=business.name
        )

    assert _told() == [user]


def test_with_the_account_of_its_owner(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    event = _event(owner=UserFactory.create(is_active=False))
    user = EventBookmarkFactory.create(event=event).user
    past = timezone.now() - timedelta(days=31)
    request = AccountDeletionRequestFactory.create(
        user=event.owner,
        requested_by=event.owner,
        requested_at=past,
        scheduled_purge_at=past + timedelta(days=30),
    )

    with django_capture_on_commit_callbacks(execute=True):
        assert account_deletion_purge(request_id=request.pk) == "purged"

    assert _told() == [user]


def test_the_owner_is_not_told_when_staff_delete_it(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    event = _event()
    EventBookmarkFactory.create(event=event, user=event.owner)

    with django_capture_on_commit_callbacks(execute=True):
        event.delete()

    assert _told() == []


def test_deleting_selected_events_in_the_admin(
    admin_client: Client, django_capture_on_commit_callbacks: OnCommit
) -> None:
    events = [_event(), _event()]
    users = [EventBookmarkFactory.create(event=event).user for event in events]
    data = {
        "action": "delete_selected",
        ACTION_CHECKBOX_NAME: [event.pk for event in events],
    }
    url = reverse("admin:events_event_changelist")

    page = admin_client.post(url, data).content.decode().lower()
    assert "afrobeats night" in page
    assert "bookmark" not in page and "notification" not in page

    with django_capture_on_commit_callbacks(execute=True):
        assert admin_client.post(url, {**data, "post": "yes"}).status_code == 302

    assert not Event.objects.exists()
    assert set(_told()) == set(users)


def test_the_delete_page_of_an_event_hides_its_bookmarks(admin_client: Client) -> None:
    event = _event()
    EventBookmarkFactory.create(event=event)

    response = admin_client.get(reverse("admin:events_event_delete", args=[event.pk]))

    page = response.content.decode().lower()
    assert "afrobeats night" in page
    assert "bookmark" not in page and "notification" not in page


def test_an_event_that_is_over_tells_nobody(
    django_capture_on_commit_callbacks: OnCommit,
) -> None:
    event = _event(start_at=timezone.now() - SOON)
    EventBookmarkFactory.create(event=event)

    with django_capture_on_commit_callbacks(execute=True):
        event.delete()

    assert _told() == []


@pytest.mark.django_db(transaction=True)
def test_a_deletion_that_is_rolled_back_tells_nobody() -> None:
    event = _event()
    EventBookmarkFactory.create(event=event)

    with pytest.raises(RuntimeError), transaction.atomic():
        event.delete()
        raise RuntimeError

    assert Event.objects.exists()
    assert _told() == []


@pytest.mark.django_db(transaction=True)
def test_the_event_is_deleted_even_when_telling_fails() -> None:
    event = _event()
    EventBookmarkFactory.create(event=event)

    with (
        mock.patch(
            "apps.events.announcements.event_removal_notify",
            side_effect=RuntimeError("no news"),
        ),
        mock.patch("django.db.backends.base.base.logger") as logger,
    ):
        event.delete()

    assert not Event.objects.exists()
    assert _told() == []
    assert "no news" in str(logger.error.call_args)


@pytest.mark.django_db(transaction=True)
def test_two_users_deleted_together_where_one_bookmarked_the_others_event() -> None:
    """The foreign keys are only checked for real with `transaction=True`."""

    event = _event()
    other = EventBookmarkFactory.create(event=event).user
    stays = EventBookmarkFactory.create(event=event).user

    CustomUser.objects.filter(pk__in=[event.owner_id, other.pk]).delete()

    assert not Event.objects.exists()
    assert _told() == [stays]
