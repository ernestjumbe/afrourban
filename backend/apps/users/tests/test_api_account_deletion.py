"""Self-service account deletion API tests."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from apps.organizations.tests.factories import OrganizationFactory
from apps.users.models import AccountDeletionRequest, AccountDeletionStatus
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/auth/account/deletion/"
CANCEL_URL = "/api/v1/auth/account/deletion/cancel/"
PASSWORD = "TestPass123!"


def _member(**kwargs):  # type: ignore[no-untyped-def]
    user = UserFactory(is_email_verified=True, **kwargs)
    user.save()  # Persist the post-generation password.
    return user


def _login(user) -> APIClient:  # type: ignore[no-untyped-def]
    """Authenticate with a real JWT so inactive-user rejection is exercised."""
    client = APIClient()
    response = client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert response.status_code == 200, response.content
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    return client


def _codes(response) -> str:  # type: ignore[no-untyped-def]
    return response.content.decode()


# --- GET --------------------------------------------------------------------


def test_member_can_delete():
    response = _login(_member()).get(URL)

    assert response.status_code == 200
    assert response.json() == {
        "can_delete": True,
        "blockers": [],
        "grace_days": 30,
        "status": None,
        "scheduled_purge_at": None,
    }


def test_owner_sees_organization_blockers_with_counts():
    user = _member()
    OrganizationFactory(owner=user, name="Zeta Crew")
    OrganizationFactory(owner=user, name="Alpha Kitchen")

    data = _login(user).get(URL).json()

    assert data["can_delete"] is False
    [blocker] = data["blockers"]
    assert blocker["code"] == "owns_organizations"
    assert [org["name"] for org in blocker["organizations"]] == [
        "Alpha Kitchen",
        "Zeta Crew",
    ]
    assert blocker["organizations"][0]["event_count"] == 0
    assert blocker["organizations"][0]["upcoming_event_count"] == 0


def test_staff_sees_admin_managed_blocker():
    staff = StaffUserFactory(is_email_verified=True)
    staff.save()

    data = _login(staff).get(URL).json()

    assert data["can_delete"] is False
    assert data["blockers"][0] == {"code": "admin_managed"}


def test_anonymous_get_returns_401():
    assert APIClient().get(URL).status_code == 401


# --- POST -------------------------------------------------------------------


def test_member_request_returns_202_and_revokes_access():
    user = _member()
    client = _login(user)

    response = client.post(
        URL, {"password": PASSWORD, "confirm": "DELETE"}, format="json"
    )

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "pending"
    assert data["scheduled_purge_at"]
    user.refresh_from_db()
    assert user.is_active is False

    # The same access token no longer works.
    assert client.get(URL).status_code == 401


def test_wrong_password_returns_400_on_password():
    response = _login(_member()).post(
        URL, {"password": "nope", "confirm": "DELETE"}, format="json"
    )

    assert response.status_code == 400
    assert "password" in _codes(response)


@pytest.mark.parametrize("confirm", ["delete", "DELETE ", "", "yes"])
def test_confirm_must_be_exactly_delete(confirm):
    user = _member()

    response = _login(user).post(
        URL, {"password": PASSWORD, "confirm": confirm}, format="json"
    )

    assert response.status_code == 400
    assert "confirm" in _codes(response)
    assert not AccountDeletionRequest.objects.filter(user=user).exists()


def test_owner_request_returns_deletion_blocked():
    user = _member()
    OrganizationFactory(owner=user)

    response = _login(user).post(
        URL, {"password": PASSWORD, "confirm": "DELETE"}, format="json"
    )

    assert response.status_code == 400
    assert "deletion_blocked" in _codes(response)


def test_staff_request_returns_403():
    staff = StaffUserFactory(is_email_verified=True)
    staff.save()

    response = _login(staff).post(
        URL, {"password": PASSWORD, "confirm": "DELETE"}, format="json"
    )

    assert response.status_code == 403


def test_anonymous_post_returns_401():
    response = APIClient().post(
        URL, {"password": PASSWORD, "confirm": "DELETE"}, format="json"
    )

    assert response.status_code == 401


# --- cancel -----------------------------------------------------------------


def test_cancel_with_valid_token_returns_200_and_login_works_again():
    user = _member()
    _login(user).post(URL, {"password": PASSWORD, "confirm": "DELETE"}, format="json")
    token = AccountDeletionRequest.objects.get(user=user).cancel_token

    response = APIClient().post(CANCEL_URL, {"token": token}, format="json")

    assert response.status_code == 200
    assert response.json() == {"status": "cancelled"}
    assert AccountDeletionRequest.objects.get(user=user).status == (
        AccountDeletionStatus.CANCELLED
    )
    _login(user)  # Asserts a 200 token response.


def test_cancel_with_bad_token_returns_generic_400():
    response = APIClient().post(CANCEL_URL, {"token": "bogus"}, format="json")

    assert response.status_code == 400
    assert "deletion_link_invalid" in _codes(response)


def test_cancel_ignores_stale_authorization_header():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")

    response = client.post(CANCEL_URL, {"token": "bogus"}, format="json")

    # Public endpoint: an invalid bearer token must not turn this into a 401.
    assert response.status_code == 400
