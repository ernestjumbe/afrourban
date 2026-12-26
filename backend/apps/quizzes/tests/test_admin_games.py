"""Tests for the admin pages of games and name reports (FR-48)."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.profiles.models import Profile
from apps.quizzes.models import QuizNameReport
from apps.quizzes.tests.factories import make_game_finished
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

REPORTS_URL = reverse("admin:quizzes_quiznamereport_changelist")


@pytest.fixture
def report() -> QuizNameReport:
    game = make_game_finished()
    user = game.players.get(seat=2).user
    assert user is not None
    Profile.objects.get_or_create(user=user)
    return QuizNameReport.objects.create(
        game=game, reported_user=user, reported_by=game.host, reported_name="Rude name"
    )


@pytest.fixture
def staff_client(client):
    user = UserFactory(is_staff=True, is_superuser=True)
    user.save()
    client.force_login(user)
    client.staff = user
    return client


def test_game_pages_are_read_only(staff_client, report) -> None:
    listing = staff_client.get(reverse("admin:quizzes_quizgame_changelist"))
    assert listing.status_code == 200
    url = reverse("admin:quizzes_quizgame_change", args=[report.game_id])
    page = staff_client.get(url)
    assert page.status_code == 200
    assert b'name="_save"' not in page.content
    assert staff_client.post(url, {}).status_code == 403
    add = staff_client.get(reverse("admin:quizzes_quizgame_add"))
    assert add.status_code == 403


def test_attempts_show_their_game(staff_client, report) -> None:
    page = staff_client.get(reverse("admin:quizzes_quizattempt_changelist"))
    assert f"QuizGame(id={report.game_id}" in page.content.decode()


def test_reports_link_to_the_profile_and_filter(staff_client, report) -> None:
    page = staff_client.get(REPORTS_URL, {"state": "open"}).content.decode()
    assert "Rude name" in page
    profile_url = reverse(
        "admin:profiles_profile_change", args=[report.reported_user_id]
    )
    assert profile_url in page
    assert staff_client.get(profile_url).status_code == 200
    handled = staff_client.get(REPORTS_URL, {"state": "handled"}).content.decode()
    assert "Rude name" not in handled


def test_mark_as_handled_stores_who_and_when(staff_client, report) -> None:
    data = {"action": "mark_as_handled", "_selected_action": [report.pk]}
    staff_client.post(REPORTS_URL, data)
    report.refresh_from_db()
    assert report.handled_by == staff_client.staff
    first = report.handled_at
    assert first is not None

    staff_client.post(REPORTS_URL, data)
    report.refresh_from_db()
    assert report.handled_at == first


def test_a_report_cannot_be_edited_or_deleted(staff_client, report) -> None:
    url = reverse("admin:quizzes_quiznamereport_change", args=[report.pk])
    assert staff_client.get(url).status_code == 200
    staff_client.post(url, {"reported_name": "Changed"})
    report.refresh_from_db()
    assert report.reported_name == "Rude name"
    delete = reverse("admin:quizzes_quiznamereport_delete", args=[report.pk])
    assert staff_client.post(delete, {"post": "yes"}).status_code == 403


def test_view_permission_alone_cannot_handle_reports(client, report) -> None:
    user = UserFactory.create(is_staff=True)
    user.save()
    user.user_permissions.add(Permission.objects.get(codename="view_quiznamereport"))
    client.force_login(user)
    data = {"action": "mark_as_handled", "_selected_action": [report.pk]}
    client.post(REPORTS_URL, data)
    report.refresh_from_db()
    assert report.handled_at is None
