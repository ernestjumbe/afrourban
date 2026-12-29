"""The terms_needs_acceptance and age JWT claims on login and refresh."""

from datetime import date

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.legal.selectors import terms_version_current
from apps.legal.services import terms_accept
from apps.legal.tests.factories import make_legal_page, publish_new_version
from apps.profiles.age import latest_birth_date
from apps.profiles.models import Profile
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "TestPass123!"


def _login(user):
    response = APIClient().post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert response.status_code == 200, response.json()
    return response.json()


def _refresh(refresh):
    response = APIClient().post(
        "/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json"
    )
    assert response.status_code == 200, response.json()
    return response.json()


def _claim(access):
    return AccessToken(access)["terms_needs_acceptance"]


def _accept(user):
    terms_accept(
        user=user,
        terms_version=terms_version_current(),
        ip_address=None,
        user_agent="",
        source="reaccept",
    )


@pytest.fixture
def user():
    user = UserFactory(is_email_verified=True)
    # The factory's post-generation password is not saved; set it explicitly.
    user.set_password(PASSWORD)
    user.save()
    return user


def test_claim_false_when_no_terms_published(user):
    assert _claim(_login(user)["access"]) is False


def test_claim_tracks_publish_and_accept_on_login(user):
    page = make_legal_page(version="1.0")
    assert _claim(_login(user)["access"]) is True

    _accept(user)
    assert _claim(_login(user)["access"]) is False

    publish_new_version(page, version="2.0")
    assert _claim(_login(user)["access"]) is True


def test_refresh_recomputes_claim_after_accepting(user):
    make_legal_page(version="1.0")
    tokens = _login(user)
    assert _claim(tokens["access"]) is True

    _accept(user)
    refreshed = _refresh(tokens["refresh"])
    assert _claim(refreshed["access"]) is False

    # The rotated refresh token carries the new value too.
    if "refresh" in refreshed:
        assert _claim(_refresh(refreshed["refresh"])["access"]) is False


def test_refresh_recomputes_age(user):
    """The frontend keeps marketing cookies off for everyone who is not 18."""
    today = date.today()
    profile = Profile.objects.create(
        user=user, date_of_birth=latest_birth_date(30, today)
    )
    tokens = _login(user)
    assert AccessToken(tokens["access"])["age_verification"]["age"] == 30

    # Staff correct the date of birth, then remove it.
    profile.date_of_birth = latest_birth_date(16, today)
    profile.save()
    tokens = _refresh(tokens["refresh"])
    assert AccessToken(tokens["access"])["age_verification"]["age"] == 16

    profile.date_of_birth = None
    profile.save()
    tokens = _refresh(tokens["refresh"])
    assert "age_verification" not in AccessToken(tokens["access"])

    # The rotated refresh token carries the new value too.
    assert "age_verification" not in RefreshToken(tokens["refresh"])
