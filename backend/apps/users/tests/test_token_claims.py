"""Access-token claim tests for the profile-editing feature."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group, Permission
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.users.claims import build_token_claims
from apps.users.serializers import CustomTokenObtainPairSerializer
from apps.users.tests.factories import StaffUserFactory, UserFactory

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


# The frontend keeps both tokens in one encrypted cookie, and Node refuses request
# headers over 16 KB. A member's tokens are about 0.6 KB each.
MAX_TOKEN_LENGTH = 1_000


def _with_every_permission(kind):
    if kind == "superuser":
        return UserFactory(is_staff=True, is_superuser=True, is_email_verified=True)

    user = StaffUserFactory(is_email_verified=True)
    if kind == "direct":
        user.user_permissions.set(Permission.objects.all())
    else:
        group = Group.objects.create(name="Everything")
        group.permissions.set(Permission.objects.all())
        user.groups.add(group)
    return user


@pytest.mark.parametrize("kind", ["superuser", "direct", "group"])
def test_tokens_stay_small_with_every_permission(kind):
    user = _with_every_permission(kind)
    user.set_password("Str0ng-pass!")
    user.save()

    response = APIClient().post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "Str0ng-pass!"},
        format="json",
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["access"]) < MAX_TOKEN_LENGTH
    assert len(data["refresh"]) < MAX_TOKEN_LENGTH
    assert "permissions" not in AccessToken(data["access"])["policies"]
    # The body still lists them; only the tokens go into the cookie.
    assert len(data["user"]["policies"]["permissions"]) > 100


def test_tokens_from_the_previous_release_work_and_shrink_on_refresh():
    user = _with_every_permission("superuser")
    old = CustomTokenObtainPairSerializer.get_token(user)
    old["policies"] = {
        "roles": [],
        "permissions": list(Permission.objects.values_list("codename", flat=True)),
        "active_policies": [],
    }
    assert len(str(old)) > MAX_TOKEN_LENGTH

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {old.access_token}")
    assert client.get("/api/v1/admin/users/").status_code == 200

    response = APIClient().post(
        "/api/v1/auth/token/refresh/", {"refresh": str(old)}, format="json"
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["access"]) < MAX_TOKEN_LENGTH
    assert len(data["refresh"]) < MAX_TOKEN_LENGTH
    assert RefreshToken(data["refresh"])["policies"] == {
        "roles": [],
        "active_policies": [],
    }
