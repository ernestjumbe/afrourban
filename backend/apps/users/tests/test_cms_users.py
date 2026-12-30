"""Superusers add and edit users in the CMS at /cms/users/."""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth.models import Group
from django.test import Client

from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "Str0ng-pass-phrase!"
ADD = "/cms/users/new/"


@pytest.fixture
def client() -> Client:
    superuser: Any = StaffUserFactory(is_superuser=True)
    superuser.save()  # Stores the password set by the factory, for the session.
    client = Client()
    client.force_login(superuser)
    return client


def _new_user(**changes: Any) -> dict[str, Any]:
    form = {
        "email": "ama@example.com",
        "username": "ama_k",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    return {**form, **changes}


def test_a_superuser_adds_a_user(client: Client) -> None:
    role = Group.objects.create(name="Quiz editors")
    response = client.post(ADD, _new_user(groups=[role.pk]))

    assert response.status_code == 302
    user = CustomUser.objects.get(email="ama@example.com")
    assert user.username == "ama_k"
    assert user.check_password(PASSWORD)
    assert list(user.groups.all()) == [role]
    assert user.is_active
    assert not user.is_superuser


@pytest.mark.parametrize("username", ["", "ab", "ama@example.com", "TAKEN_name"])
def test_a_username_that_cannot_be_used_is_a_form_error(
    client: Client, username: str
) -> None:
    UserFactory(username="taken_name")
    response = client.post(ADD, _new_user(username=username))

    assert response.status_code == 200
    assert response.context["form"].errors.keys() == {"username"}
    assert not CustomUser.objects.filter(email="ama@example.com").exists()


def test_a_superuser_edits_a_user(client: Client) -> None:
    user: Any = UserFactory(username="before")
    url = f"/cms/users/edit/{user.pk}/"
    form = {"email": user.email, "username": "after", "is_active": "on"}

    assert client.post(url, {**form, "username": "no"}).status_code == 200
    assert client.post(url, form).status_code == 302
    user.refresh_from_db()
    assert user.username == "after"


def test_the_pages_ask_only_for_what_an_account_has(client: Client) -> None:
    """An account has a username, and no first or last name."""
    user: Any = UserFactory()
    for page in (ADD, f"/cms/users/edit/{user.pk}/"):
        content = client.get(page).content.decode()
        assert content.count('name="username"') == 1
        assert content.count('name="password1"') == 1
        assert 'name="first_name"' not in content
        assert 'name="last_name"' not in content
