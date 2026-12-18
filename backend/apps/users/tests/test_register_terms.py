"""Registration requires accepting the current Terms of Service."""

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient

from apps.legal.models import TermsAcceptance
from apps.legal.tests.factories import make_legal_page, publish_new_version
from apps.users.tests.factories import registration_payload

pytestmark = pytest.mark.django_db

User = get_user_model()
REGISTER = "/api/v1/auth/register/"


def _post(payload, **extra):
    return APIClient().post(REGISTER, payload, format="json", **extra)


def test_registration_without_published_terms_needs_no_acceptance():
    response = _post(registration_payload(email="no-terms@example.com"))
    assert response.status_code == 201
    assert not TermsAcceptance.objects.exists()


def test_missing_accept_terms_is_400():
    make_legal_page(version="1.0")
    response = _post(registration_payload(email="no-accept@example.com"))
    assert response.status_code == 400
    assert response.json()["errors"] == {
        "accept_terms": ["You must accept the Terms of Service."]
    }
    assert not User.objects.filter(email="no-accept@example.com").exists()


def test_missing_terms_version_is_400():
    make_legal_page(version="1.0")
    payload = registration_payload(email="no-version@example.com") | {"accept_terms": True}
    response = _post(payload)
    assert response.status_code == 400
    assert "terms_version" in response.json()["errors"]


def test_outdated_terms_version_is_409():
    page = make_legal_page(version="1.0")
    publish_new_version(page, version="2.0")
    payload = registration_payload(email="old@example.com") | {
        "accept_terms": True,
        "terms_version": "1.0",
    }
    response = _post(payload)
    assert response.status_code == 409
    assert response.json()["code"] == "terms_version_outdated"
    assert not User.objects.filter(email="old@example.com").exists()


def test_success_records_acceptance():
    make_legal_page(version="1.0")
    payload = registration_payload(email="agrees@example.com") | {
        "accept_terms": True,
        "terms_version": "1.0",
    }
    response = _post(payload, HTTP_USER_AGENT="signup-browser", REMOTE_ADDR="192.0.2.4")
    assert response.status_code == 201
    acceptance = TermsAcceptance.objects.get(user__email="agrees@example.com")
    assert acceptance.terms_version.version == "1.0"
    assert acceptance.source == "registration"
    assert acceptance.user_agent == "signup-browser"
    assert acceptance.ip_address == "192.0.2.4"


@override_settings(LEGAL_REQUIRE_TERMS_ON_REGISTRATION=False)
def test_setting_can_turn_the_requirement_off():
    make_legal_page(version="1.0")
    response = _post(registration_payload(email="off@example.com"))
    assert response.status_code == 201
    assert not TermsAcceptance.objects.exists()
