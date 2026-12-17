"""Access-token claim tests for the profile-editing feature."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.users.claims import build_token_claims
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_build_token_claims_includes_username():
    user = UserFactory(username="claim_name")

    assert build_token_claims(user)["username"] == "claim_name"


def test_issued_access_token_carries_username():
    user = UserFactory(username="token_name", is_email_verified=True)
    user.set_password("Str0ng-pass!")
    user.save()

    response = APIClient().post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "Str0ng-pass!"},
        format="json",
    )

    assert response.status_code == 200
    assert AccessToken(response.json()["access"])["username"] == "token_name"
