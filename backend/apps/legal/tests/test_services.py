"""Services, selectors and request helpers."""

import pytest
from django.test import RequestFactory, override_settings

from apps.legal.models import TermsAcceptance
from apps.legal.selectors import legal_page_get_live, terms_version_current, user_terms_status
from apps.legal.services import terms_accept, terms_version_create_from_page
from apps.legal.tests.factories import make_legal_page, publish_new_version
from apps.legal.utils import get_client_ip, get_user_agent
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _accept(user, terms_version, source="reaccept"):
    return terms_accept(
        user=user,
        terms_version=terms_version,
        ip_address="203.0.113.5",
        user_agent="pytest",
        source=source,
    )


class TestUserTermsStatus:
    def test_no_version_published(self):
        status = user_terms_status(user=UserFactory())
        assert status == {
            "current_version": None,
            "accepted_version": None,
            "accepted_at": None,
            "needs_acceptance": False,
        }

    def test_never_accepted(self):
        make_legal_page(version="1.0")
        status = user_terms_status(user=UserFactory())
        assert status["current_version"] == "1.0"
        assert status["needs_acceptance"] is True

    def test_accepted_old_version(self):
        page = make_legal_page(version="1.0")
        user = UserFactory()
        _accept(user, terms_version_current())
        publish_new_version(page, version="2.0")
        status = user_terms_status(user=user)
        assert status["current_version"] == "2.0"
        assert status["accepted_version"] == "1.0"
        assert status["needs_acceptance"] is True

    def test_accepted_current_version(self):
        make_legal_page(version="1.0")
        user = UserFactory()
        acceptance = _accept(user, terms_version_current())
        status = user_terms_status(user=user)
        assert status["accepted_version"] == "1.0"
        assert status["accepted_at"] == acceptance.accepted_at
        assert status["needs_acceptance"] is False


def test_terms_accept_is_idempotent():
    make_legal_page()
    user = UserFactory()
    first = _accept(user, terms_version_current(), source="registration")
    second = _accept(user, terms_version_current())
    assert first.pk == second.pk
    assert second.source == "registration"
    assert TermsAcceptance.objects.count() == 1


def test_create_from_page_ignores_non_terms_pages():
    page = make_legal_page(document_type="cookies")
    assert terms_version_create_from_page(page=page, revision=page.live_revision) is None


def test_legal_page_get_live_ignores_drafts():
    make_legal_page(document_type="privacy", publish=False)
    assert legal_page_get_live(document_type="privacy") is None
    make_legal_page(document_type="cookies")
    assert legal_page_get_live(document_type="cookies") is not None


class TestRequestHelpers:
    def test_ip_uses_remote_addr_by_default(self):
        request = RequestFactory().get(
            "/", REMOTE_ADDR="198.51.100.1", HTTP_X_FORWARDED_FOR="10.0.0.1"
        )
        assert get_client_ip(request) == "198.51.100.1"

    @override_settings(LEGAL_TRUST_X_FORWARDED_FOR=True)
    def test_ip_uses_forwarded_for_when_trusted(self):
        request = RequestFactory().get(
            "/", REMOTE_ADDR="198.51.100.1", HTTP_X_FORWARDED_FOR="10.0.0.1, 10.0.0.2"
        )
        assert get_client_ip(request) == "10.0.0.1"

    def test_user_agent_is_truncated(self):
        request = RequestFactory().get("/", HTTP_USER_AGENT="a" * 600)
        assert len(get_user_agent(request)) == 512
