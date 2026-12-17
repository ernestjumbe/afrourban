"""Superuser account deletion API and schema scope tests."""

from __future__ import annotations

import pytest
import yaml
from rest_framework.test import APIClient

from apps.organizations.tests.factories import OrganizationFactory
from apps.users.models import AccountDeletionStatus
from apps.users.services import account_deletion_request
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db


def _url(user_id: int) -> str:
    return f"/api/v1/admin/users/{user_id}/deletion/"


def _client(user) -> APIClient:  # type: ignore[no-untyped-def]
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _superuser():  # type: ignore[no-untyped-def]
    return StaffUserFactory(is_superuser=True)


@pytest.mark.parametrize("kind", ["member", "staff", "superuser"])
def test_superuser_schedules_deletion(kind):
    target = {
        "member": UserFactory,
        "staff": StaffUserFactory,
        "superuser": _superuser,
    }[kind]()

    response = _client(_superuser()).post(_url(target.pk))

    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    target.refresh_from_db()
    assert target.is_active is False


def test_staff_cannot_use_admin_deletion():
    target = UserFactory()

    assert _client(StaffUserFactory()).post(_url(target.pk)).status_code == 403
    assert _client(StaffUserFactory()).delete(_url(target.pk)).status_code == 403


def test_superuser_cannot_target_themself():
    superuser = _superuser()
    _superuser()

    response = _client(superuser).post(_url(superuser.pk))

    assert response.status_code == 403


def test_blocked_target_returns_400():
    target = UserFactory()
    OrganizationFactory(owner=target)

    response = _client(_superuser()).post(_url(target.pk))

    assert response.status_code == 400
    assert "deletion_blocked" in response.content.decode()


def test_unknown_user_returns_404():
    assert _client(_superuser()).post(_url(999999)).status_code == 404


def test_superuser_cancels_pending_deletion():
    target = UserFactory()
    superuser = _superuser()
    account_deletion_request(user=target, requested_by=superuser, password=None)

    response = _client(superuser).delete(_url(target.pk))

    assert response.status_code == 200
    assert response.json() == {"status": "cancelled"}
    target.refresh_from_db()
    assert target.is_active is True
    assert target.deletion_request.status == AccountDeletionStatus.CANCELLED


def test_cancel_without_pending_returns_400():
    response = _client(_superuser()).delete(_url(UserFactory().pk))

    assert response.status_code == 400
    assert "deletion_not_pending" in response.content.decode()


def test_admin_detail_shows_deletion_status():
    target = UserFactory()
    superuser = _superuser()
    detail_url = f"/api/v1/admin/users/{target.pk}/"

    before = _client(superuser).get(detail_url).json()
    assert before["deletion_status"] is None
    assert before["scheduled_purge_at"] is None

    account_deletion_request(user=target, requested_by=superuser, password=None)

    after = _client(superuser).get(detail_url).json()
    assert after["deletion_status"] == "pending"
    assert after["scheduled_purge_at"]


def _schema(client: APIClient, path: str) -> dict:
    response = client.get(path)
    assert response.status_code == 200
    return yaml.safe_load(response.content.decode("utf-8"))


def test_only_cancel_endpoint_is_public():
    public = _schema(APIClient(), "/api/v1/docs/public/schema/")["paths"]

    assert "/api/v1/auth/account/deletion/cancel/" in public
    assert "/api/v1/auth/account/deletion/" not in public
    assert "/api/v1/admin/users/{user_id}/deletion/" not in public


def test_internal_schema_scopes():
    paths = _schema(_client(UserFactory()), "/api/v1/docs/internal/schema/")["paths"]

    scopes = {
        path: {op.get("x-access-scope") for op in paths[path].values()}
        for path in (
            "/api/v1/auth/account/deletion/",
            "/api/v1/auth/account/deletion/cancel/",
            "/api/v1/admin/users/{user_id}/deletion/",
        )
    }
    assert scopes == {
        "/api/v1/auth/account/deletion/": {"authenticated"},
        "/api/v1/auth/account/deletion/cancel/": {"public"},
        "/api/v1/admin/users/{user_id}/deletion/": {"staff"},
    }
