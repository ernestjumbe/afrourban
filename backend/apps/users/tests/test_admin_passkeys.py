"""What staff may do with passkeys in the Django admin.

A passkey signs in the account it belongs to, so its owner never changes there.
"""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.test import Client

from apps.users.models import WebAuthnCredential
from apps.users.tests.factories import (
    StaffUserFactory,
    UserFactory,
    WebAuthnCredentialFactory,
)

pytestmark = pytest.mark.django_db

PASSKEYS = "/admin/users/webauthncredential/"


def _account(factory: Any = StaffUserFactory, **kwargs: Any) -> Any:
    user = factory(**kwargs)
    user.save()  # Stores the password set by the factory, which the session needs.
    return user


def _staff() -> Any:
    """Staff with every permission for passkeys and accounts."""

    user = _account()
    user.user_permissions.set(
        Permission.objects.filter(
            content_type__app_label="users",
            content_type__model__in=["webauthncredential", "customuser"],
        )
    )
    return user


def _superuser() -> Any:
    return _account(is_superuser=True)


def _passkey(user: Any, **kwargs: Any) -> Any:
    return WebAuthnCredentialFactory(user=user, **kwargs)


def _client(user: Any) -> Client:
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.parametrize("actor_is_superuser", [True, False])
def test_nobody_moves_a_passkey_to_another_account(actor_is_superuser: bool) -> None:
    actor = _superuser() if actor_is_superuser else _staff()
    passkey = _passkey(actor)
    target = _superuser()

    response = _client(actor).post(
        f"{PASSKEYS}{passkey.pk}/change/",
        {"user": target.pk, "device_label": "Moved", "is_enabled": "on"},
    )

    passkey.refresh_from_db()
    assert passkey.user_id == actor.pk
    assert response.status_code == 302
    assert passkey.device_label == "Moved"  # The form was saved, without the owner.


@pytest.mark.parametrize("actor_is_superuser", [True, False])
def test_nobody_adds_a_passkey_by_hand(actor_is_superuser: bool) -> None:
    actor = _superuser() if actor_is_superuser else _staff()
    client = _client(actor)

    assert client.get(f"{PASSKEYS}add/").status_code == 403
    form = {"user": actor.pk, "device_label": "By hand", "is_enabled": "on"}
    assert client.post(f"{PASSKEYS}add/", form).status_code == 403
    assert not WebAuthnCredential.objects.exists()


def test_staff_cannot_change_the_passkey_of_a_superuser() -> None:
    """Such as enabling one that was disabled because it may have been copied."""

    passkey = _passkey(_superuser(), is_enabled=False)
    client = _client(_staff())
    url = f"{PASSKEYS}{passkey.pk}/change/"

    assert client.get(url).status_code == 200  # They may look at it.
    response = client.post(
        url,
        {"user": passkey.user_id, "device_label": "Changed", "is_enabled": "on"},
    )

    passkey.refresh_from_db()
    assert not passkey.is_enabled
    assert response.status_code == 403


@pytest.mark.parametrize("from_the_list", [True, False])
def test_staff_cannot_delete_the_passkey_of_a_superuser(from_the_list: bool) -> None:
    passkey = _passkey(_superuser())
    client = _client(_staff())

    if from_the_list:
        client.post(
            PASSKEYS,
            {
                "action": "delete_selected",
                "_selected_action": [passkey.pk],
                "post": "yes",
            },
        )
    else:
        client.post(f"{PASSKEYS}{passkey.pk}/delete/", {"post": "yes"})

    assert WebAuthnCredential.objects.filter(pk=passkey.pk).exists()


@pytest.mark.parametrize("actor_is_superuser", [True, False])
def test_staff_still_manage_the_passkeys_of_other_accounts(
    actor_is_superuser: bool,
) -> None:
    client = _client(_superuser() if actor_is_superuser else _staff())
    passkey = _passkey(_account(UserFactory))
    url = f"{PASSKEYS}{passkey.pk}/"

    assert client.get(PASSKEYS).status_code == 200
    assert client.get(f"{url}change/").status_code == 200
    # A box that is not ticked is not sent, so this also disables the passkey.
    client.post(f"{url}change/", {"user": passkey.user_id, "device_label": "Old phone"})
    passkey.refresh_from_db()
    assert (passkey.device_label, passkey.is_enabled) == ("Old phone", False)

    client.post(f"{url}delete/", {"post": "yes"})
    assert not WebAuthnCredential.objects.filter(pk=passkey.pk).exists()


def test_superusers_manage_the_passkeys_of_superusers() -> None:
    client = _client(_superuser())
    passkey = _passkey(_superuser())
    url = f"{PASSKEYS}{passkey.pk}/"

    client.post(f"{url}change/", {"user": passkey.user_id, "device_label": "Lost"})
    passkey.refresh_from_db()
    assert not passkey.is_enabled

    client.post(f"{url}delete/", {"post": "yes"})
    assert not WebAuthnCredential.objects.filter(pk=passkey.pk).exists()
