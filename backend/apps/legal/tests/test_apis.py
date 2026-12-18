"""Legal API endpoints."""

import pytest
from rest_framework.test import APIClient

from apps.legal.models import TermsAcceptance
from apps.legal.tests.factories import make_legal_page, publish_new_version
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

PAGES = "/api/v1/legal/pages/"
STATUS = "/api/v1/legal/terms/status/"
ACCEPT = "/api/v1/legal/terms/accept/"


@pytest.fixture
def user_client():
    user = UserFactory()
    client = APIClient()
    client.force_authenticate(user=user)
    return user, client


class TestLegalPageApi:
    def test_returns_published_page(self):
        make_legal_page(
            document_type="privacy", version="3", summary_of_changes="Clarified."
        )
        response = APIClient().get(f"{PAGES}privacy/")
        assert response.status_code == 200
        data = response.json()
        assert data["document_type"] == "privacy"
        assert data["version"] == "3"
        assert data["effective_date"] == "2026-12-01"
        assert data["summary_of_changes"] == "Clarified."
        assert data["last_published_at"]
        types = [block["type"] for block in data["body"]]
        assert types == ["heading", "paragraph", "section"]
        assert data["body"][0]["value"] == "Introduction"
        assert "<b>Bold</b>" in data["body"][1]["value"]
        assert data["body"][2]["value"]["anchor"] == "your-data"
        assert "<p>" in data["body"][2]["value"]["body"]

    def test_draft_is_not_exposed(self):
        make_legal_page(document_type="terms", publish=False)
        assert APIClient().get(f"{PAGES}terms/").status_code == 404

    def test_unknown_document_type_is_404(self):
        assert APIClient().get(f"{PAGES}refunds/").status_code == 404

    def test_invalid_token_does_not_block_public_page(self):
        make_legal_page(document_type="cookies")
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        assert client.get(f"{PAGES}cookies/").status_code == 200


class TestTermsStatusApi:
    def test_requires_auth(self):
        assert APIClient().get(STATUS).status_code == 401

    def test_reports_status(self, user_client):
        _, client = user_client
        make_legal_page(version="1.0")
        data = client.get(STATUS).json()
        assert data == {
            "current_version": "1.0",
            "accepted_version": None,
            "accepted_at": None,
            "needs_acceptance": True,
        }


class TestTermsAcceptApi:
    def test_requires_auth(self):
        assert APIClient().post(ACCEPT, {"version": "1"}, format="json").status_code == 401

    def test_accepts_current_version(self, user_client):
        user, client = user_client
        make_legal_page(version="1.0")
        response = client.post(
            ACCEPT,
            {"version": "1.0"},
            format="json",
            HTTP_USER_AGENT="browser/1",
            REMOTE_ADDR="198.51.100.9",
        )
        assert response.status_code == 201
        assert response.json()["version"] == "1.0"
        acceptance = TermsAcceptance.objects.get(user=user)
        assert acceptance.source == "reaccept"
        assert acceptance.user_agent == "browser/1"
        assert acceptance.ip_address == "198.51.100.9"
        assert client.get(STATUS).json()["needs_acceptance"] is False

    def test_outdated_version_is_409(self, user_client):
        _, client = user_client
        page = make_legal_page(version="1.0")
        publish_new_version(page, version="2.0")
        response = client.post(ACCEPT, {"version": "1.0"}, format="json")
        assert response.status_code == 409
        assert response.json()["code"] == "terms_version_outdated"
        assert not TermsAcceptance.objects.exists()

    def test_no_published_version_is_400(self, user_client):
        _, client = user_client
        response = client.post(ACCEPT, {"version": "1.0"}, format="json")
        assert response.status_code == 400
