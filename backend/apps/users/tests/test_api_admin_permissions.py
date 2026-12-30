"""Who may use the staff user and role API, and what they may hand out."""

from __future__ import annotations

import json
from typing import Any, NamedTuple

import pytest
from django.contrib.auth.models import Group, Permission
from rest_framework.test import APIClient

from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/admin/users/"


class Operation(NamedTuple):
    method: str
    path: str
    permission: str
    body: dict[str, Any] | None = None


OPERATIONS = [
    Operation("GET", "", "users.view_customuser"),
    Operation("GET", "{user}/", "users.view_customuser"),
    Operation("PATCH", "{user}/", "users.change_customuser", {"is_staff": True}),
    Operation("POST", "{user}/activate/", "users.change_customuser"),
    Operation("POST", "{user}/deactivate/", "users.change_customuser"),
    Operation("GET", "{user}/permissions/", "users.view_customuser"),
    Operation(
        "PUT",
        "{user}/permissions/",
        "users.change_customuser",
        {"permission_ids": []},
    ),
    Operation("GET", "roles/", "auth.view_group"),
    Operation("POST", "roles/", "auth.add_group", {"name": "New role"}),
    Operation("GET", "roles/{role}/", "auth.view_group"),
    Operation("PATCH", "roles/{role}/", "auth.change_group", {"name": "Renamed"}),
    Operation("DELETE", "roles/{role}/", "auth.delete_group"),
]
OPERATION_IDS = [f"{op.method} {op.path or '/'}" for op in OPERATIONS]
ALL_PERMISSIONS = sorted({op.permission for op in OPERATIONS})


def _permission(name: str) -> Permission:
    app_label, codename = name.split(".")
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def _member() -> Any:
    return UserFactory()


def _staff(*names: str, **kwargs: Any) -> Any:
    user: Any = StaffUserFactory(**kwargs)
    user.user_permissions.set([_permission(name) for name in names])
    return user


def _role(name: str, *names: str) -> Group:
    role = Group.objects.create(name=name)
    role.permissions.set([_permission(item) for item in names])
    return role


def _client(user: Any) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _call(user: Any, operation: Operation) -> Any:
    path = operation.path.format(
        user=_member().pk, role=Group.objects.create(name="Existing role").pk
    )
    return _client(user).generic(
        operation.method,
        f"{BASE}{path}",
        data=json.dumps(operation.body or {}),
        content_type="application/json",
    )


def _direct(user: Any) -> set[str]:
    return {
        f"{p.content_type.app_label}.{p.codename}"
        for p in user.user_permissions.select_related("content_type")
    }


# --- One model permission for each operation ---------------------------------


@pytest.mark.parametrize("operation", OPERATIONS, ids=OPERATION_IDS)
def test_staff_without_permissions_get_403(operation: Operation) -> None:
    assert _call(_staff(), operation).status_code == 403


@pytest.mark.parametrize("operation", OPERATIONS, ids=OPERATION_IDS)
def test_staff_with_only_the_other_permissions_get_403(operation: Operation) -> None:
    others = [name for name in ALL_PERMISSIONS if name != operation.permission]

    assert _call(_staff(*others), operation).status_code == 403


@pytest.mark.parametrize("operation", OPERATIONS, ids=OPERATION_IDS)
def test_staff_with_the_permission_are_allowed(operation: Operation) -> None:
    response = _call(_staff(operation.permission), operation)

    assert response.status_code in {200, 201, 204}, response.content.decode()


@pytest.mark.parametrize("operation", OPERATIONS, ids=OPERATION_IDS)
def test_superusers_are_allowed(operation: Operation) -> None:
    response = _call(_staff(is_superuser=True), operation)

    assert response.status_code in {200, 201, 204}, response.content.decode()


@pytest.mark.parametrize("operation", OPERATIONS, ids=OPERATION_IDS)
def test_permissions_do_not_replace_staff_status(operation: Operation) -> None:
    member = _staff(*ALL_PERMISSIONS, is_staff=False)

    assert _call(member, operation).status_code == 403


def test_a_permission_from_a_role_counts() -> None:
    staff = _staff()
    staff.groups.add(_role("Viewers", "users.view_customuser"))

    assert _client(staff).get(BASE).status_code == 200


# --- Nobody hands out what they do not hold ----------------------------------


def test_staff_without_permissions_cannot_escalate_themselves() -> None:
    staff = _staff()

    response = _client(staff).put(
        f"{BASE}{staff.pk}/permissions/",
        {"permission_ids": [_permission("users.change_customuser").pk]},
        format="json",
    )

    assert response.status_code == 403
    assert _direct(staff) == set()


@pytest.mark.parametrize("target_is_self", [True, False])
def test_staff_cannot_grant_a_permission_they_do_not_hold(target_is_self: bool) -> None:
    staff = _staff("users.change_customuser")
    target = staff if target_is_self else _member()
    before = _direct(target)

    response = _client(staff).put(
        f"{BASE}{target.pk}/permissions/",
        {
            "permission_ids": [
                _permission("users.change_customuser").pk,
                _permission("users.delete_customuser").pk,
            ]
        },
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["code"] == "permission_not_held"
    assert _direct(target) == before


def test_staff_grant_permissions_they_hold_directly_or_through_a_role() -> None:
    staff = _staff("users.change_customuser")
    staff.groups.add(_role("Viewers", "users.view_customuser"))
    target = _member()
    names = {"users.change_customuser", "users.view_customuser"}

    response = _client(staff).put(
        f"{BASE}{target.pk}/permissions/",
        {"permission_ids": [_permission(name).pk for name in names]},
        format="json",
    )

    assert response.status_code == 200
    assert _direct(target) == names


def test_permissions_the_target_already_has_may_stay_or_go() -> None:
    staff = _staff("users.change_customuser")
    target = _staff("users.delete_customuser", "users.view_customuser")

    response = _client(staff).put(
        f"{BASE}{target.pk}/permissions/",
        {"permission_ids": [_permission("users.delete_customuser").pk]},
        format="json",
    )

    assert response.status_code == 200
    assert _direct(target) == {"users.delete_customuser"}


@pytest.mark.parametrize("target_is_self", [True, False])
def test_staff_cannot_give_a_role_they_do_not_have(target_is_self: bool) -> None:
    staff = _staff("users.change_customuser")
    target = staff if target_is_self else _member()
    role = _role("Admins", "users.delete_customuser")

    response = _client(staff).patch(
        f"{BASE}{target.pk}/", {"is_staff": True, "roles": [role.pk]}, format="json"
    )

    assert response.status_code == 403
    assert response.json()["code"] == "role_not_held"
    target.refresh_from_db()
    assert not target.groups.exists()
    assert target.is_staff is target_is_self


def test_staff_give_a_role_they_have_and_keep_the_ones_already_there() -> None:
    staff = _staff("users.change_customuser")
    shared = _role("Viewers", "users.view_customuser")
    staff.groups.add(shared)
    target = _member()
    existing = _role("Admins", "users.delete_customuser")
    target.groups.add(existing)

    response = _client(staff).patch(
        f"{BASE}{target.pk}/", {"roles": [shared.pk, existing.pk]}, format="json"
    )

    assert response.status_code == 200
    assert set(target.groups.all()) == {shared, existing}


def test_staff_cannot_create_a_role_with_a_permission_they_do_not_hold() -> None:
    staff = _staff("auth.add_group")

    response = _client(staff).post(
        f"{BASE}roles/",
        {
            "name": "Admins",
            "permission_ids": [_permission("users.delete_customuser").pk],
        },
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["code"] == "permission_not_held"
    assert not Group.objects.filter(name="Admins").exists()


def test_staff_cannot_add_a_permission_they_do_not_hold_to_their_own_role() -> None:
    staff = _staff()
    role = _role("Role editors", "auth.change_group")
    staff.groups.add(role)
    ids = [
        _permission("auth.change_group").pk,
        _permission("users.delete_customuser").pk,
    ]

    response = _client(staff).patch(
        f"{BASE}roles/{role.pk}/",
        {"name": "Renamed", "permission_ids": ids},
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["code"] == "permission_not_held"
    role.refresh_from_db()
    assert role.name == "Role editors"
    assert role.permissions.count() == 1


def test_staff_may_put_a_permission_they_hold_in_a_role() -> None:
    staff = _staff("auth.add_group", "auth.change_group")
    ids = [_permission("auth.add_group").pk]

    created = _client(staff).post(
        f"{BASE}roles/", {"name": "Helpers", "permission_ids": ids}, format="json"
    )
    changed = _client(staff).patch(
        f"{BASE}roles/{created.json()['id']}/",
        {"permission_ids": [*ids, _permission("auth.change_group").pk]},
        format="json",
    )

    assert created.status_code == 201
    assert changed.status_code == 200
    assert len(changed.json()["permissions"]) == 2


# --- Superusers --------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("patch", "", {"is_staff": False}),
        ("post", "activate/", {}),
        ("post", "deactivate/", {}),
        ("put", "permissions/", {"permission_ids": []}),
    ],
)
def test_only_a_superuser_changes_a_superuser(
    method: str, path: str, body: dict[str, Any]
) -> None:
    target = _staff(is_superuser=True)
    url = f"{BASE}{target.pk}/{path}"

    refused = getattr(_client(_staff(*ALL_PERMISSIONS)), method)(
        url, body, format="json"
    )

    assert refused.status_code == 403
    assert refused.json()["code"] == "superuser_protected"
    target.refresh_from_db()
    assert target.is_staff
    assert target.is_active

    other_superuser = _staff(is_superuser=True)
    allowed = getattr(_client(other_superuser), method)(url, body, format="json")
    assert allowed.status_code == 200


def test_a_superuser_grants_any_permission_and_role() -> None:
    client = _client(_staff(is_superuser=True))
    target = _member()
    role = _role("Admins", "users.delete_customuser")

    permissions = client.put(
        f"{BASE}{target.pk}/permissions/",
        {"permission_ids": [_permission("users.delete_customuser").pk]},
        format="json",
    )
    roles = client.patch(f"{BASE}{target.pk}/", {"roles": [role.pk]}, format="json")

    assert permissions.status_code == 200
    assert roles.status_code == 200
    assert _direct(target) == {"users.delete_customuser"}
    assert list(target.groups.all()) == [role]
