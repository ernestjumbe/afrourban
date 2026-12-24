"""Password reset: the request, the email and setting the new password."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from structlog.testing import capture_logs

from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

REQUEST_URL = "/api/v1/auth/password/reset/"
CONFIRM_URL = "/api/v1/auth/password/reset/confirm/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
EMAIL = "kwame@example.com"
NEW_PASSWORD = "Fresh-Loom-4821"


@pytest.fixture(autouse=True)
def _setup(settings):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = "https://afrourban.test"
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user():
    return UserFactory(username="kwame_test", email=EMAIL)


@pytest.fixture
def ask(django_capture_on_commit_callbacks):
    def _ask(email: str = EMAIL):  # type: ignore[no-untyped-def]
        with django_capture_on_commit_callbacks(execute=True):
            return APIClient().post(REQUEST_URL, {"email": email}, format="json")

    return _ask


def _emailed_token(message) -> str:  # type: ignore[no-untyped-def]
    pattern = r"https://afrourban\.test/password-reset/confirm\?token=([\w%-]+)"
    match = re.search(pattern, message.body)
    assert match
    assert match.group(0) in message.alternatives[0][0]
    return unquote(match.group(1))


def _confirm(token: str, password: str = NEW_PASSWORD, confirm: str | None = None):  # type: ignore[no-untyped-def]
    return APIClient().post(
        CONFIRM_URL,
        {
            "token": token,
            "password": password,
            "password_confirm": password if confirm is None else confirm,
        },
        format="json",
    )


def test_response_is_the_same_for_every_address(user, ask, mailoutbox):
    UserFactory(email="inactive@example.com", is_active=False)

    responses = [
        ask(email) for email in (EMAIL, "nobody@example.com", "inactive@example.com")
    ]

    assert {response.status_code for response in responses} == {200}
    assert responses[0].json() == responses[1].json() == responses[2].json()
    assert set(responses[0].json()) == {"detail"}
    assert [message.to for message in mailoutbox] == [[EMAIL]]


def test_email_has_both_versions_and_expiry(user, ask, mailoutbox):
    ask(EMAIL.upper())

    [message] = mailoutbox
    assert message.subject == "Set a new password \u2013 AfroUrban"
    [(html, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    for version in (message.body, html):
        assert "This link works for 3 days" in version
    assert _emailed_token(message)


def test_one_email_a_minute_for_each_account(user, ask, mailoutbox):
    UserFactory(email="ama@example.com")

    ask()
    ask()
    ask("ama@example.com")

    assert [message.to for message in mailoutbox] == [[EMAIL], ["ama@example.com"]]


def test_web_processes_use_the_project_celery_app():
    # Checked in a fresh interpreter: another test may have imported config.celery.
    code = (
        "import django; django.setup(); "
        "from apps.users.tasks import send_password_reset_email as task; "
        "print(task.app.main)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"},
        cwd=Path(__file__).resolve().parents[3],
    )

    assert result.stdout.split()[-1] == "afrourban"


def test_failed_send_can_be_tried_again(user, ask, mailoutbox):
    with mock.patch("apps.users.services.email_send", side_effect=OSError("smtp down")):
        assert ask().status_code == 200

    ask()

    assert len(mailoutbox) == 1


def test_broken_queue_does_not_change_the_response(user, ask):
    with mock.patch(
        "apps.users.tasks.send_password_reset_email.apply_async",
        side_effect=ConnectionError,
    ):
        response = ask()

    assert response.status_code == 200
    assert response.json() == ask("nobody@example.com").json()


def test_link_sets_a_new_password_once(user, ask, mailoutbox):
    ask()
    token = _emailed_token(mailoutbox[0])

    assert _confirm(token).status_code == 200
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)

    second = _confirm(token, "Another-Loom-9917")
    assert second.status_code == 400
    assert "token" in second.json()["errors"]


@pytest.mark.parametrize(
    ("password", "confirm", "field"),
    [
        ("password", "password", "password"),
        (NEW_PASSWORD, "Different-9917", "password_confirm"),
    ],
)
def test_bad_password_keeps_the_link_working(
    user, ask, mailoutbox, password, confirm, field
):
    ask()
    token = _emailed_token(mailoutbox[0])

    response = _confirm(token, password, confirm)

    assert response.status_code == 400
    assert field in response.json()["errors"]
    assert _confirm(token).status_code == 200


def test_account_made_inactive_after_the_email_is_refused(user, ask, mailoutbox):
    ask()
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = _confirm(_emailed_token(mailoutbox[0]))

    assert response.status_code == 400
    assert "token" in response.json()["errors"]
    user.refresh_from_db()
    assert not user.check_password(NEW_PASSWORD)


@pytest.mark.parametrize("token", ["nonsense", "MQ:nope", "!!:x", "OTk5OTk5:abc-def"])
def test_bad_tokens_are_refused(token):
    response = _confirm(token)

    assert response.status_code == 400
    assert "token" in response.json()["errors"]


def test_reset_signs_out_other_devices(user, ask, mailoutbox):
    refresh = str(RefreshToken.for_user(user))
    ask()

    _confirm(_emailed_token(mailoutbox[0]))

    response = APIClient().post(REFRESH_URL, {"refresh": refresh}, format="json")
    assert response.status_code == 401


def test_logs_hold_no_token_or_address(user, ask, mailoutbox):
    with capture_logs() as logs:
        ask()
        ask("nobody@example.com")
        token = _emailed_token(mailoutbox[0])
        _confirm(token)
        _confirm(token)
        cache.clear()
        with mock.patch(
            "apps.users.services.email_send", side_effect=OSError(f"bad {token}")
        ):
            ask()

    text = repr(logs)
    assert "password_reset_email_sent" in text
    assert "password_reset_email_failed" in text
    assert token not in text
    assert EMAIL not in text
    assert "nobody@example.com" not in text
