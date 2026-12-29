"""What is left of the API while events and Brand Spaces are switched off."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from datetime import date

import pytest
from django.conf import settings
from django.urls import clear_url_caches, set_urlconf
from rest_framework.test import APIClient

import config.urls
from apps.legal.models import LegalPage, TermsVersion
from apps.legal.seeds import (
    CURRENT_TERMS_VERSION,
    OTHER_PAGES_SUMMARY,
    SAMPLE_NOTICE,
    seed_legal_pages,
)
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.selectors import (
    notification_list_for,
    notification_unread_count,
)
from apps.organizations.models import Organization
from apps.organizations.tests.factories import OrganizationFactory
from apps.quizzes.tests.factories import QuizFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _reload_urls() -> None:
    importlib.reload(config.urls)
    clear_url_caches()
    set_urlconf(None)


@pytest.fixture
def quizzes_only() -> Iterator[None]:
    """Switch both features off. The routes are chosen when the URLs are loaded."""

    before = settings.EVENTS_AND_BRAND_SPACES_ENABLED
    settings.EVENTS_AND_BRAND_SPACES_ENABLED = False
    _reload_urls()
    yield
    settings.EVENTS_AND_BRAND_SPACES_ENABLED = before
    _reload_urls()


@pytest.fixture
def client() -> APIClient:
    client = APIClient()
    client.force_authenticate(UserFactory())
    return client


@pytest.mark.parametrize(
    "path",
    [
        "events/",
        "events/1/",
        "events/1/summary/",
        "events/mine/",
        "events/bookmarks/",
        "events/places/",
        "organizations/",
        "organizations/places/",
        "organizations/1/summary/",
        "organizations/1/logo/",
        "places/",
        "places/addresses/",
    ],
)
def test_routes_are_gone(quizzes_only: None, client: APIClient, path: str) -> None:
    assert client.get(f"/api/v1/{path}").status_code == 404
    assert client.post(f"/api/v1/{path}", {}).status_code == 404


def test_quizzes_still_work(quizzes_only: None, client: APIClient) -> None:
    assert client.get("/api/v1/quizzes/").status_code == 200


def test_quizzes_can_be_bookmarked(quizzes_only: None, client: APIClient) -> None:
    quiz = QuizFactory.create(is_published=True)
    url = f"/api/v1/quizzes/{quiz.pk}/bookmark/"

    assert client.post(url).json() == {"is_bookmarked": True}
    [listed] = client.get("/api/v1/quizzes/bookmarks/").json()["results"]
    assert listed["id"] == quiz.pk
    assert client.delete(url).json() == {"is_bookmarked": False}
    assert client.get("/api/v1/quizzes/bookmarks/").json()["count"] == 0


def test_schema_leaves_them_out(quizzes_only: None, client: APIClient) -> None:
    schema = client.get("/api/v1/docs/public/schema/").content.decode()

    assert "/api/v1/quizzes/" in schema
    assert "/api/v1/events/" not in schema
    assert "/api/v1/organizations/" not in schema


def test_an_owner_can_only_delete_a_brand_space(quizzes_only):
    organization = OrganizationFactory()
    path = f"/api/v1/organizations/{organization.pk}/"
    client = APIClient()
    client.force_authenticate(organization.owner)

    assert client.get(path).status_code == 405
    assert client.patch(path, {"name": "New"}, format="json").status_code == 405

    body = {"confirm_name": organization.name}
    stranger = APIClient()
    stranger.force_authenticate(UserFactory())
    assert stranger.delete(path, body, format="json").status_code == 403
    assert client.delete(path, body, format="json").status_code == 204
    assert not Organization.objects.exists()


def test_news_about_events_is_hidden(quizzes_only):
    user = UserFactory()
    Notification.objects.create(recipient=user, kind=NotificationKind.EVENT_REMOVED)

    assert not notification_list_for(user=user).exists()
    assert notification_unread_count(user=user) == 0


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("organization_logo", 400),
        ("organization_cover", 400),
        ("event_cover", 400),
        ("avatar", 201),
    ],
)
def test_only_pictures_in_use_can_be_uploaded(
    quizzes_only: None, client: APIClient, kind: str, status: int
) -> None:
    body = {"kind": kind, "content_type": "image/png", "size": 100}

    assert client.post("/api/v1/images/uploads/", body).status_code == status


def test_sample_legal_pages_do_not_name_them() -> None:
    seed_legal_pages()

    for page in LegalPage.objects.live():
        text = str(page.body).lower()
        assert "brand space" not in text
        assert "event" not in text


def test_older_sample_pages_are_updated_and_other_text_is_kept() -> None:
    seed_legal_pages()
    old_text = [("paragraph", SAMPLE_NOTICE), ("paragraph", "<p>An old text.</p>")]
    terms, privacy, cookies = (
        LegalPage.objects.get(document_type=kind)
        for kind in ("terms", "privacy", "cookies")
    )
    # As they were before: an older label, which the Terms recorded too.
    TermsVersion.objects.filter(version=CURRENT_TERMS_VERSION).update(version="1.0")
    for page, body in (
        (terms, old_text),
        (privacy, old_text),
        (cookies, [("paragraph", "<p>Reviewed text.</p>")]),
    ):
        page.version, page.body = "1.0", body
        page.effective_date = date(2026, 12, 1)
        page.save_revision().publish()

    published = seed_legal_pages().published

    assert len(published) == 2
    assert TermsVersion.objects.filter(version=CURRENT_TERMS_VERSION).exists()
    for page in (terms, privacy, cookies):
        page.refresh_from_db()
    assert "An old text" not in str(terms.body) + str(privacy.body)
    assert "quizzes you bookmark" in str(privacy.body)
    assert privacy.summary_of_changes == OTHER_PAGES_SUMMARY
    assert "bookmark" not in terms.summary_of_changes
    assert "Reviewed text" in str(cookies.body)
    assert seed_legal_pages().published == []
