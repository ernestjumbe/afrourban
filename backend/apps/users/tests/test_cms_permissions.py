"""Only superusers manage users and roles in the CMS at /cms/."""

from __future__ import annotations

import re
from typing import Any

import pytest
from django.contrib.auth.models import Group, Permission
from django.test import Client
from django.urls import URLPattern, get_resolver
from django.urls.resolvers import URLResolver

from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

USERS = "/cms/users/"
ROLES = "/cms/groups/"
BULK = "/cms/bulk/users/customuser/"
PASSWORD = "Str0ng-pass-phrase!"
BULK_ACTIONS = {
    "assign_role": {},
    "delete": {},
    "set_active_state": {"mark_as_active": "False"},
}


def _saved(user: Any) -> Any:
    user.save()  # Stores the password set by the factory, which the session needs.
    return user


def _editor() -> Any:
    """Staff with CMS access and every permission for users and roles."""

    user = _saved(StaffUserFactory())
    user.user_permissions.set(
        [
            *Permission.objects.filter(codename="access_admin"),
            *Permission.objects.filter(content_type__model__in=["customuser", "group"]),
        ]
    )
    return user


def _superuser() -> Any:
    return _saved(StaffUserFactory(is_superuser=True))


def _client(user: Any) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _account_form(user: Any, **changes: Any) -> dict[str, Any]:
    form = {
        "email": user.email,
        "first_name": "First",
        "last_name": "Last",
        "is_active": "on",
        "groups": [group.pk for group in user.groups.all()],
    }
    return {**form, **changes}


def _role_form(name: str, **changes: Any) -> dict[str, Any]:
    form: dict[str, Any] = {"name": name}
    for prefix in (
        "page_permissions",
        "collection_permissions",
        "image_permissions",
        "document_permissions",
        "site_permissions",
    ):
        form[f"{prefix}-TOTAL_FORMS"] = "0"
        form[f"{prefix}-INITIAL_FORMS"] = "0"
    return {**form, **changes}


def _is_refused(response: Any) -> bool:
    """The CMS sends people back to its first page with an error message."""

    return response.status_code == 302 and response["Location"].endswith("/cms/")


def _account_pages(user: Any, role: Group) -> list[str]:
    """Return every address of the CMS for users and roles, from its own URL list."""

    def patterns(resolver: Any, prefix: str = "") -> Any:
        for item in resolver.url_patterns:
            path = prefix + str(item.pattern)
            if isinstance(item, URLResolver):
                yield from patterns(item, path)
            elif isinstance(item, URLPattern):
                yield path

    pages = []
    for path in patterns(get_resolver("wagtail.admin.urls")):
        for start, target in (("users/", user), ("groups/", role)):
            if path.startswith(start):
                pages.append(f"/cms/{re.sub('<[a-z]+:pk>', str(target.pk), path)}")
    return pages


def test_every_user_and_role_page_is_refused() -> None:
    user = _saved(UserFactory())
    pages = _account_pages(user, Group.objects.create(name="Quiz editors"))
    client = _client(_editor())

    assert {USERS, ROLES, f"{USERS}edit/{user.pk}/"} <= set(pages)
    assert not [page for page in pages if "<" in page]
    opened = [page for page in pages if not _is_refused(client.get(page))]
    assert opened == []


def test_the_menu_and_search_do_not_offer_them() -> None:
    page = _client(_editor()).get("/cms/").content.decode()
    assert USERS not in page
    assert ROLES not in page


def test_staff_cannot_make_a_superuser() -> None:
    user = _saved(UserFactory())
    response = _client(_editor()).post(
        f"{USERS}edit/{user.pk}/", _account_form(user, is_superuser="on")
    )
    user.refresh_from_db()
    assert not user.is_superuser
    assert _is_refused(response)


def test_staff_cannot_add_a_superuser() -> None:
    response = _client(_editor()).post(
        f"{USERS}new/",
        {
            "email": "new@example.com",
            "first_name": "First",
            "last_name": "Last",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "is_superuser": "on",
        },
    )
    assert not CustomUser.objects.filter(email="new@example.com").exists()
    assert _is_refused(response)


def test_staff_cannot_set_the_password_of_a_superuser() -> None:
    superuser = _superuser()
    before = superuser.password
    response = _client(_editor()).post(
        f"{USERS}edit/{superuser.pk}/",
        _account_form(
            superuser, is_superuser="on", password1=PASSWORD, password2=PASSWORD
        ),
    )
    superuser.refresh_from_db()
    assert superuser.password == before
    assert _is_refused(response)


def test_staff_cannot_give_themselves_a_role() -> None:
    editor = _editor()
    role = Group.objects.create(name="Everything")
    response = _client(editor).post(
        f"{USERS}edit/{editor.pk}/", _account_form(editor, groups=[role.pk])
    )
    assert not editor.groups.exists()
    assert _is_refused(response)


def test_staff_cannot_change_a_role() -> None:
    role = Group.objects.create(name="Quiz editors")
    wanted = Permission.objects.get(
        content_type__app_label="wagtailadmin", codename="access_admin"
    )
    response = _client(_editor()).post(
        f"{ROLES}edit/{role.pk}/",
        _role_form("Renamed", permissions=[wanted.pk]),
    )
    role.refresh_from_db()
    assert (role.name, role.permissions.count()) == ("Quiz editors", 0)
    assert _is_refused(response)


@pytest.mark.parametrize("action", BULK_ACTIONS)
@pytest.mark.parametrize("on_a_superuser", [True, False])
def test_staff_cannot_use_the_list_actions(action: str, on_a_superuser: bool) -> None:
    target = _superuser() if on_a_superuser else _saved(UserFactory())
    role = Group.objects.create(name="Everything")
    response = _client(_editor()).post(
        f"{BULK}{action}/?id={target.pk}", {"role": role.pk, **BULK_ACTIONS[action]}
    )
    target.refresh_from_db()
    assert target.is_active
    assert not target.groups.exists()
    assert _is_refused(response)


def test_every_list_action_is_covered() -> None:
    from wagtail.admin.views.bulk_action.registry import bulk_action_registry

    actions = bulk_action_registry.get_bulk_actions_for_model("users", "customuser")
    assert {action.action_type for action in actions} == set(BULK_ACTIONS)


def test_staff_can_still_use_the_rest_of_the_cms() -> None:
    client = _client(_editor())
    assert client.get("/cms/").status_code == 200
    assert client.get("/cms/account/").status_code == 200


def test_superusers_manage_users_and_roles() -> None:
    client = _client(_superuser())
    user = _saved(UserFactory())
    role = Group.objects.create(name="Quiz editors")

    for page in (USERS, ROLES, f"{USERS}new/", f"{ROLES}new/"):
        assert client.get(page).status_code == 200

    response = client.post(
        f"{USERS}edit/{user.pk}/", _account_form(user, is_superuser="on")
    )
    assert response["Location"].endswith(USERS)
    user.refresh_from_db()
    assert user.is_superuser

    response = client.post(f"{ROLES}edit/{role.pk}/", _role_form("Renamed"))
    assert response["Location"].endswith(ROLES)
    role.refresh_from_db()
    assert role.name == "Renamed"

    client.post(f"{BULK}assign_role/?id={user.pk}", {"role": role.pk})
    assert list(user.groups.all()) == [role]
