"""The admin's delete pages say nothing about bookmarks (event change FR-26,
quiz bookmarks FR-24)."""

from __future__ import annotations

import re
from typing import Any

import pytest
from django.contrib import admin
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.test import Client, RequestFactory
from django.urls import reverse

from apps.common.admin import _without
from apps.events.models import Event, EventBookmark
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
    OrganizationEventFactory,
)
from apps.notifications.models import Notification, NotificationKind
from apps.organizations.models import Organization
from apps.quizzes.models import Quiz, QuizBookmark
from apps.quizzes.tests.factories import QuizBookmarkFactory
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


def _tell_somebody(event: Event) -> None:
    user = EventBookmarkFactory.create(event=event).user
    Notification.objects.create(
        recipient=user, kind=NotificationKind.EVENT_CHANGED, event=event
    )


@pytest.fixture
def business() -> Organization:
    event = OrganizationEventFactory.create(title="Afrobeats Night")
    _tell_somebody(event)
    return event.organization


@pytest.fixture
def user() -> CustomUser:
    """An organizer who also has a bookmark and a notification."""

    event = EventFactory.create(title="Jollof workshop")
    _tell_somebody(event)
    other = EventFactory.create(title="Not deleted")
    EventBookmarkFactory.create(user=event.owner, event=other)
    Notification.objects.create(
        recipient=event.owner, kind=NotificationKind.EVENT_CHANGED, event=other
    )
    return event.owner


@pytest.fixture
def quiz() -> Quiz:
    return QuizBookmarkFactory.create(quiz__title="Highlife legends").quiz


@pytest.fixture
def player() -> CustomUser:
    return QuizBookmarkFactory.create(user__email="player@example.com").user


def _page(client: Client, target: Any, *, selected: bool) -> str:
    name = f"admin:{target._meta.app_label}_{target._meta.model_name}"
    if selected:
        response = client.post(
            reverse(f"{name}_changelist"),
            {"action": "delete_selected", ACTION_CHECKBOX_NAME: [target.pk]},
        )
    else:
        response = client.get(reverse(f"{name}_delete", args=[target.pk]))
    assert response.status_code == 200
    page = response.content.decode()
    assert "Are you sure" in page
    return page


@pytest.mark.parametrize("selected", [False, True])
@pytest.mark.parametrize(
    ("target", "title"),
    [("business", "Afrobeats Night"), ("user", "Jollof workshop")],
)
def test_delete_pages_list_events_but_nothing_private(
    request: pytest.FixtureRequest,
    admin_client: Client,
    target: str,
    title: str,
    selected: bool,
) -> None:
    page = _page(admin_client, request.getfixturevalue(target), selected=selected)

    assert title in page
    assert re.search(r"<li>Events: 1</li>", page)
    assert "bookmark" not in page.lower()
    assert "notification" not in page.lower()
    assert "<ul></ul>" not in re.sub(r"\s", "", page)


@pytest.mark.parametrize("selected", [False, True])
@pytest.mark.parametrize(
    ("target", "title"),
    [("quiz", "Highlife legends"), ("player", "player@example.com")],
)
def test_delete_pages_do_not_mention_quiz_bookmarks(
    request: pytest.FixtureRequest,
    admin_client: Client,
    target: str,
    title: str,
    selected: bool,
) -> None:
    page = _page(admin_client, request.getfixturevalue(target), selected=selected)

    assert title in page
    assert "bookmark" not in page.lower()


def test_deleting_a_quiz_still_deletes_its_bookmarks(
    admin_client: Client, quiz: Quiz
) -> None:
    url = reverse("admin:quizzes_quiz_delete", args=[quiz.pk])

    assert admin_client.post(url, {"post": "yes"}).status_code == 302

    assert not Quiz.objects.exists()
    assert not QuizBookmark.objects.exists()


def test_deleting_still_deletes_the_private_rows(
    admin_client: Client, business: Organization
) -> None:
    url = reverse("admin:organizations_organization_delete", args=[business.pk])

    assert admin_client.post(url, {"post": "yes"}).status_code == 302

    assert not Organization.objects.exists()
    assert not EventBookmark.objects.exists()
    assert not Notification.objects.exists()


def test_missing_permissions_and_protected_rows_stay(
    monkeypatch: pytest.MonkeyPatch, rf: RequestFactory
) -> None:
    found = (["Brand Space: A"], {"organizations": 1}, {"event"}, ["Place: Leeds"])
    monkeypatch.setattr(
        admin.ModelAdmin, "get_deleted_objects", lambda *args: found, raising=True
    )

    model_admin = admin.site.get_model_admin(Organization)

    assert model_admin.get_deleted_objects([], rf.get("/")) == found


def test_rows_go_at_every_depth_without_leaving_empty_lists() -> None:
    hidden = "Event bookmark: EventBookmark(3)"
    title = "Event: Event bookmark: a workshop"
    rows = ["User: a", ["Brand Space: b", [title, [hidden]], hidden], "User: c", [hidden]]

    assert _without(rows, ("Event bookmark: ",)) == [
        "User: a",
        ["Brand Space: b", [title]],
        "User: c",
    ]
