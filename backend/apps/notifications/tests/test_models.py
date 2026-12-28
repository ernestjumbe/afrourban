"""What the database accepts as a notification (event change design 7.1)."""

from __future__ import annotations

import pytest
from django.db import IntegrityError

from apps.events.tests.factories import EventFactory
from apps.members.tests.factories import MemberFactory
from apps.notifications.models import EVENT_KINDS, Notification, NotificationKind

pytestmark = pytest.mark.django_db

PEOPLE_KINDS = [kind for kind in NotificationKind.values if kind not in EVENT_KINDS]


@pytest.mark.parametrize("kind", EVENT_KINDS)
def test_news_about_an_event_has_no_actor(kind: str) -> None:
    user = MemberFactory.create()
    Notification.objects.create(recipient=user, kind=kind)

    with pytest.raises(IntegrityError, match="notifications_actor_unless_event"):
        Notification.objects.create(
            recipient=user, kind=kind, actor=MemberFactory.create()
        )


@pytest.mark.parametrize("kind", PEOPLE_KINDS)
def test_news_about_people_needs_an_actor(kind: str) -> None:
    with pytest.raises(IntegrityError, match="notifications_actor_unless_event"):
        Notification.objects.create(recipient=MemberFactory.create(), kind=kind)


def test_the_changes_of_an_event_go_with_it() -> None:
    user = MemberFactory.create()
    event, other = EventFactory.create(), EventFactory.create()
    for changed in (event, other):
        Notification.objects.create(
            recipient=user, kind=NotificationKind.EVENT_CHANGED, event=changed
        )

    event.delete()

    assert Notification.objects.get().event == other


def test_the_text_of_a_notification_names_nothing() -> None:
    notification = Notification.objects.create(
        recipient=MemberFactory.create(),
        kind=NotificationKind.EVENT_CHANGED,
        event=EventFactory.create(title="Afrobeats Night"),
    )

    assert str(notification) == (
        f"Notification(id={notification.pk}, kind=event_changed)"
    )
