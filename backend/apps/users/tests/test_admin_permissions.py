"""Who may change accounts and roles in the Django admin, and what they may hand out.

The rules are those of the staff user and role API (test_api_admin_permissions.py).
"""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth.models import Group, Permission
from django.test import Client

from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

USERS = "/admin/users/customuser/"
ROLES = "/admin/auth/group/"
PASSWORD = "Str0ng-pass-phrase!"

PERMISSION_REFUSED = "You can only grant permissions that you hold."
ROLE_REFUSED = "You can only give roles that you have."


def _permission(name: str) -> Permission:
    app_label, codename = name.split(".")
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def _saved(user: Any) -> Any:
    user.save()  # Stores the password set by the factory, which the session needs.
    return user


def _staff(*names: str, **kwargs: Any) -> Any:
    user = _saved(StaffUserFactory(**kwargs))
    user.user_permissions.set([_permission(name) for name in names])
    return user


def _role(name: str, *names: str) -> Group:
    role = Group.objects.create(name=name)
    role.permissions.set([_permission(item) for item in names])
    return role


def _client(user: Any) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _account_form(user: Any, **changes: Any) -> dict[str, Any]:
    """Return what the browser sends for this account, with some changes."""

    form: dict[str, Any] = {
        "email": user.email,
        "username": user.username,
        "groups": [group.pk for group in user.groups.all()],
        "user_permissions": [item.pk for item in user.user_permissions.all()],
        "terms_acceptances-TOTAL_FORMS": "0",
        "terms_acceptances-INITIAL_FORMS": "0",
    }
    for name in ("is_active", "is_staff", "is_superuser"):
        if getattr(user, name):
            form[name] = "on"
    return {**form, **changes}


def _change(actor: Any, user: Any, **changes: Any) -> Any:
    return _client(actor).post(
        f"{USERS}{user.pk}/change/", _account_form(user, **changes)
    )


def _direct(holder: Any, field: str = "user_permissions") -> set[str]:
    return {
        f"{p.content_type.app_label}.{p.codename}"
        for p in getattr(holder, field).select_related("content_type")
    }


# --- Superuser status ---------------------------------------------------------


@pytest.mark.parametrize("own_account", [True, False])
def test_staff_cannot_make_a_superuser(own_account: bool) -> None:
    actor = _staff("users.change_customuser")
    user = actor if own_account else _saved(UserFactory())

    _change(actor, user, is_superuser="on")

    user.refresh_from_db()
    assert not user.is_superuser


def test_staff_cannot_add_a_superuser() -> None:
    actor = _staff("users.add_customuser", "users.change_customuser")

    response = _client(actor).post(
        f"{USERS}add/",
        {
            "email": "new@example.com",
            "username": "new_member",
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "is_active": "on",
            "is_staff": "on",
            "is_superuser": "on",
            "terms_acceptances-TOTAL_FORMS": "0",
            "terms_acceptances-INITIAL_FORMS": "0",
        },
    )

    assert response.status_code == 302, response.content.decode()
    assert not CustomUser.objects.get(email="new@example.com").is_superuser


def test_superusers_can_make_and_unmake_a_superuser() -> None:
    actor = _staff(is_superuser=True)
    user = _saved(UserFactory())

    assert _change(actor, user, is_superuser="on").status_code == 302
    user.refresh_from_db()
    assert user.is_superuser

    form = _account_form(user)
    del form["is_superuser"]
    response = _client(actor).post(f"{USERS}{user.pk}/change/", form)
    assert response.status_code == 302
    user.refresh_from_db()
    assert not user.is_superuser


# --- Changes to superusers ----------------------------------------------------


@pytest.mark.parametrize("is_active", [True, False])
def test_staff_cannot_change_a_superuser(is_active: bool) -> None:
    actor = _staff("users.change_customuser")
    superuser = _staff(is_superuser=True, is_active=is_active)

    response = _change(actor, superuser, email="taken-over@example.com")

    assert response.status_code == 403
    superuser.refresh_from_db()
    assert superuser.email != "taken-over@example.com"


def test_staff_can_look_at_a_superuser_without_a_save_button() -> None:
    actor = _staff("users.change_customuser")
    superuser = _staff(is_superuser=True)

    response = _client(actor).get(f"{USERS}{superuser.pk}/change/")

    page = response.content.decode()
    assert response.status_code == 200
    assert superuser.email in page
    assert 'name="_save"' not in page
    assert superuser.password not in page


@pytest.mark.parametrize("method", ["get", "post"])
def test_staff_cannot_set_the_password_of_a_superuser(method: str) -> None:
    actor = _staff("users.change_customuser")
    superuser = _staff(is_superuser=True)
    before = superuser.password

    response = getattr(_client(actor), method)(
        f"{USERS}{superuser.pk}/password/",
        {"usable_password": "true", "password1": PASSWORD, "password2": PASSWORD},
    )

    assert response.status_code == 403
    superuser.refresh_from_db()
    assert superuser.password == before


def test_staff_cannot_delete_a_superuser() -> None:
    actor = _staff("users.view_customuser", "users.delete_customuser")
    superuser = _staff(is_superuser=True)
    client = _client(actor)

    alone = client.post(f"{USERS}{superuser.pk}/delete/", {"post": "yes"})
    in_a_list = client.post(
        USERS,
        {
            "action": "delete_selected",
            "_selected_action": [superuser.pk],
            "post": "yes",
        },
    )

    assert (alone.status_code, in_a_list.status_code) == (403, 403)
    assert CustomUser.objects.filter(pk=superuser.pk).exists()


def test_superusers_can_change_a_superuser_and_their_password() -> None:
    actor = _staff(is_superuser=True)
    superuser = _staff(is_superuser=True)

    response = _change(actor, superuser, email="renamed@example.com")
    assert response.status_code == 302
    response = _client(actor).post(
        f"{USERS}{superuser.pk}/password/",
        {"usable_password": "true", "password1": PASSWORD, "password2": PASSWORD},
    )
    assert response.status_code == 302

    superuser.refresh_from_db()
    assert superuser.email == "renamed@example.com"
    assert superuser.check_password(PASSWORD)


# --- Permissions and roles of an account --------------------------------------


@pytest.mark.parametrize("own_account", [True, False])
def test_staff_cannot_add_a_permission_they_do_not_hold(own_account: bool) -> None:
    actor = _staff("users.change_customuser")
    user = actor if own_account else _saved(UserFactory())
    before = _direct(user)
    wanted = [_permission("quizzes.add_quiz").pk]
    kept = [item.pk for item in user.user_permissions.all()]

    response = _change(actor, user, user_permissions=kept + wanted)

    assert _direct(user) == before
    assert response.status_code == 200
    assert PERMISSION_REFUSED in response.content.decode()


@pytest.mark.parametrize("own_account", [True, False])
def test_staff_cannot_add_a_role_they_do_not_have(own_account: bool) -> None:
    actor = _staff("users.change_customuser")
    user = actor if own_account else _saved(UserFactory())
    # Holding the same permissions is not enough: a role also carries policies.
    role = _role("Quiz editors", "users.change_customuser")

    response = _change(actor, user, groups=[role.pk])

    assert not user.groups.exists()
    assert response.status_code == 200
    assert ROLE_REFUSED in response.content.decode()


def test_staff_can_add_what_they_hold() -> None:
    actor = _staff("users.change_customuser")
    role = _role("Quiz editors", "quizzes.add_quiz")
    actor.groups.add(role)
    user = _saved(UserFactory())

    # One permission is their own and the other comes from their role.
    response = _change(
        actor,
        user,
        groups=[role.pk],
        user_permissions=[
            _permission("users.change_customuser").pk,
            _permission("quizzes.add_quiz").pk,
        ],
    )

    assert response.status_code == 302, response.content.decode()
    assert _direct(user) == {"users.change_customuser", "quizzes.add_quiz"}
    assert list(user.groups.all()) == [role]


def test_staff_can_change_an_account_that_holds_more_and_take_from_it() -> None:
    actor = _staff("users.change_customuser")
    user = _staff("quizzes.add_quiz")
    user.groups.add(_role("Quiz editors"))

    # What is already there may stay.
    response = _change(actor, user, username="renamed_user")
    assert response.status_code == 302, response.content.decode()
    user.refresh_from_db()
    assert user.username == "renamed_user"
    assert _direct(user) == {"quizzes.add_quiz"}
    assert user.groups.count() == 1

    response = _change(actor, user, groups=[], user_permissions=[])
    assert response.status_code == 302, response.content.decode()
    assert _direct(user) == set()
    assert not user.groups.exists()


def test_staff_can_set_the_password_of_a_member() -> None:
    actor = _staff("users.change_customuser")
    user = _saved(UserFactory())

    response = _client(actor).post(
        f"{USERS}{user.pk}/password/",
        {"usable_password": "true", "password1": PASSWORD, "password2": PASSWORD},
    )

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_staff_can_delete_a_member() -> None:
    actor = _staff("users.view_customuser", "users.delete_customuser")
    actor.user_permissions.add(
        *Permission.objects.filter(codename__startswith="delete_")
    )
    user = _saved(UserFactory())

    response = _client(actor).post(f"{USERS}{user.pk}/delete/", {"post": "yes"})

    assert response.status_code == 302
    assert not CustomUser.objects.filter(pk=user.pk).exists()


def test_superusers_can_add_any_permission_and_role() -> None:
    user = _saved(UserFactory())
    role = _role("Quiz editors")

    response = _change(
        _staff(is_superuser=True),
        user,
        groups=[role.pk],
        user_permissions=[_permission("quizzes.add_quiz").pk],
    )

    assert response.status_code == 302, response.content.decode()
    assert _direct(user) == {"quizzes.add_quiz"}
    assert list(user.groups.all()) == [role]


# --- Permissions of a role ----------------------------------------------------


def test_staff_cannot_add_a_permission_they_do_not_hold_to_their_role() -> None:
    actor = _staff("auth.change_group")
    role = _role("Quiz editors", "quizzes.view_quiz")
    actor.groups.add(role)

    response = _client(actor).post(
        f"{ROLES}{role.pk}/change/",
        {
            "name": role.name,
            "permissions": [
                _permission("quizzes.view_quiz").pk,
                _permission("users.change_customuser").pk,
            ],
        },
    )

    assert _direct(role, "permissions") == {"quizzes.view_quiz"}
    assert response.status_code == 200
    assert PERMISSION_REFUSED in response.content.decode()


def test_staff_cannot_create_a_role_with_a_permission_they_do_not_hold() -> None:
    response = _client(_staff("auth.add_group")).post(
        f"{ROLES}add/",
        {"name": "New role", "permissions": [_permission("quizzes.add_quiz").pk]},
    )

    assert not Group.objects.filter(name="New role").exists()
    assert response.status_code == 200
    assert PERMISSION_REFUSED in response.content.decode()


def test_staff_can_create_and_change_a_role_with_what_they_hold() -> None:
    actor = _staff("auth.add_group", "auth.change_group", "quizzes.add_quiz")
    client = _client(actor)

    response = client.post(
        f"{ROLES}add/",
        {"name": "New role", "permissions": [_permission("quizzes.add_quiz").pk]},
    )
    assert response.status_code == 302, response.content.decode()
    role = Group.objects.get(name="New role")
    assert _direct(role, "permissions") == {"quizzes.add_quiz"}

    # A permission that is already there may stay, whoever holds it.
    role.permissions.add(_permission("quizzes.delete_quiz"))
    kept = [item.pk for item in role.permissions.all()]
    response = client.post(
        f"{ROLES}{role.pk}/change/", {"name": "Renamed", "permissions": kept}
    )
    assert response.status_code == 302, response.content.decode()
    role.refresh_from_db()
    assert role.name == "Renamed"
    assert _direct(role, "permissions") == {"quizzes.add_quiz", "quizzes.delete_quiz"}


def test_superusers_can_add_any_permission_to_a_role() -> None:
    role = _role("Quiz editors")

    response = _client(_staff(is_superuser=True)).post(
        f"{ROLES}{role.pk}/change/",
        {"name": role.name, "permissions": [_permission("quizzes.add_quiz").pk]},
    )

    assert response.status_code == 302
    assert _direct(role, "permissions") == {"quizzes.add_quiz"}
