"""Everyone with CMS access changes their own details at /cms/account/."""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.test import Client

from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

ACCOUNT = "/cms/account/"
PASSWORD = "Str0ng-pass-phrase!"


@pytest.fixture
def editor() -> Any:
    user: Any = StaffUserFactory()
    user.set_password("the-old-pass-phrase")
    user.save()
    user.user_permissions.add(Permission.objects.get(codename="access_admin"))
    return user


@pytest.fixture
def client(editor: Any) -> Client:
    client = Client()
    client.force_login(editor)
    return client


def _form(client: Client, **changes: str) -> dict[str, Any]:
    """Return what a browser sends: the values shown on the page, and the changes."""
    form: dict[str, Any] = {}
    for panels in client.get(ACCOUNT).context["panels_by_tab"].values():
        for panel in panels:
            for field in panel.get_form():
                value = field.value()
                if value:  # Not an empty box, or the missing profile picture.
                    form[field.html_name] = value
    return {**form, **changes}


def test_the_page_asks_for_no_name(client: Client) -> None:
    content = client.get(ACCOUNT).content.decode()
    assert 'name="name_email-email"' in content
    assert "first_name" not in content
    assert "last_name" not in content
    assert "Name and Email" not in content


def test_staff_change_their_email_address(client: Client, editor: Any) -> None:
    form = _form(client, **{"name_email-email": "new@example.com"})
    assert client.post(ACCOUNT, form).status_code == 302
    editor.refresh_from_db()
    assert editor.email == "new@example.com"


def test_an_address_in_use_is_a_form_error(client: Client, editor: Any) -> None:
    other: Any = UserFactory()
    before = editor.email
    form = _form(client, **{"name_email-email": other.email})
    assert client.post(ACCOUNT, form).status_code == 200
    editor.refresh_from_db()
    assert editor.email == before


def test_staff_change_only_their_password(client: Client, editor: Any) -> None:
    changes = {
        "password-old_password": "the-old-pass-phrase",
        "password-new_password1": PASSWORD,
        "password-new_password2": PASSWORD,
    }
    assert client.post(ACCOUNT, _form(client, **changes)).status_code == 302
    editor.refresh_from_db()
    assert editor.check_password(PASSWORD)
    assert client.get(ACCOUNT).status_code == 200  # Still signed in.


def test_the_page_still_needs_cms_access() -> None:
    staff: Any = StaffUserFactory()
    staff.save()
    client = Client()
    assert "/cms/login/" in client.get(ACCOUNT)["Location"]
    client.force_login(staff)
    assert client.get(ACCOUNT).status_code == 302
