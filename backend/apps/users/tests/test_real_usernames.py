"""Every account needs a real username (FR-59)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client
from rest_framework.exceptions import ValidationError

from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

User = get_user_model()

PASSWORD = "Str0ng-pass-phrase!"


@pytest.mark.parametrize("extra", [{}, {"username": None}, {"username": "  "}])
def test_create_user_needs_a_username(extra: dict[str, str | None]) -> None:
    with pytest.raises(ValueError, match="Username"):
        User.objects.create_user(email="a@example.com", password=PASSWORD, **extra)


def test_create_user_checks_and_tidies_the_username() -> None:
    with pytest.raises(ValidationError):
        User.objects.create_user(
            email="a@example.com", password=PASSWORD, username="a@example.com"
        )
    user = User.objects.create_user(
        email="a@example.com", password=PASSWORD, username=" amara "
    )
    assert user.username == "amara"


def test_the_database_refuses_an_email_address_as_username() -> None:
    user = UserFactory.create()
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(username="a@example.com")


def test_the_superuser_command_takes_a_username(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", PASSWORD)
    call_command(
        "createsuperuser",
        interactive=False,
        email="root@example.com",
        username="root_user",
        verbosity=0,
    )
    assert User.objects.get(email="root@example.com").username == "root_user"


@pytest.fixture
def admin_client() -> Client:
    client = Client()
    staff = UserFactory.create(is_staff=True, is_superuser=True)
    staff.save()  # Stores the password set by the factory, which the session needs.
    client.force_login(staff)
    return client


def _add(client: Client, username: str):  # type: ignore[no-untyped-def]
    return client.post(
        "/admin/users/customuser/add/",
        {
            "email": "new@example.com",
            "username": username,
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "is_active": "on",
            "terms_acceptances-TOTAL_FORMS": "0",
            "terms_acceptances-INITIAL_FORMS": "0",
        },
    )


@pytest.mark.parametrize(
    ("username", "message"),
    [
        ("", "This field is required."),
        ("new@example.com", "Username must be 3-30 characters"),
        ("TAKEN", "already in use"),
    ],
)
def test_the_admin_refuses_a_wrong_username(
    admin_client: Client, username: str, message: str
) -> None:
    UserFactory.create(username="taken")
    response = _add(admin_client, username)
    assert response.status_code == 200
    assert message in response.content.decode()
    assert not User.objects.filter(email="new@example.com").exists()


def test_the_admin_adds_and_changes_a_username(admin_client: Client) -> None:
    response = _add(admin_client, "new_member")
    assert response.status_code == 302, response.content.decode()
    user = User.objects.get(email="new@example.com")
    assert user.username == "new_member"

    url = f"/admin/users/customuser/{user.pk}/change/"
    form = {
        "email": user.email,
        "is_active": "on",
        "terms_acceptances-TOTAL_FORMS": "0",
        "terms_acceptances-INITIAL_FORMS": "0",
    }
    refused = admin_client.post(url, {**form, "username": "a@b"})
    assert refused.status_code == 200
    saved = admin_client.post(url, {**form, "username": "newer_member"})
    assert saved.status_code == 302, saved.content.decode()
    user.refresh_from_db()
    assert user.username == "newer_member"
    found = admin_client.get("/admin/users/customuser/?q=newer_mem")
    assert "newer_member" in found.content.decode()
