"""The users services send their emails with the right recipient, link and versions.

The templates themselves are covered by ``apps/emails/tests/test_templates.py``.
"""

import pytest

from apps.users.services import (
    account_deletion_cancelled_email_send,
    account_deletion_requested_email_send,
    email_verification_send,
    email_verification_token_create,
)
from apps.users.tests.factories import AccountDeletionRequestFactory, UserFactory

pytestmark = pytest.mark.django_db

BASE_URL = "https://afrourban.test"


@pytest.fixture
def user(settings):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = BASE_URL
    return UserFactory(username="kwame_test", email="kwame@example.com")


def _assert_sent(mailoutbox, *, subject: str, link: str) -> None:
    [message] = mailoutbox
    assert message.to == ["kwame@example.com"]
    assert message.subject == f"{subject} \u2013 AfroUrban"
    [(html, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    for version in (message.body, html):
        assert link in version
        assert "kwame_test" in version


def test_verification_email(user, mailoutbox):
    token_obj = email_verification_token_create(user=user)

    email_verification_send(user=user, token_obj=token_obj)

    _assert_sent(
        mailoutbox,
        subject="Verify your email address",
        link=f"{BASE_URL}/registration/email-verification?token={token_obj.token}",
    )


def test_deletion_requested_email(user, mailoutbox):
    request_obj = AccountDeletionRequestFactory(user=user)

    account_deletion_requested_email_send(user=user, request_obj=request_obj)

    _assert_sent(
        mailoutbox,
        subject="Your account is scheduled for deletion",
        link=f"{BASE_URL}/account-deletion/cancel?token={request_obj.cancel_token}",
    )


def test_deletion_cancelled_email(user, mailoutbox):
    account_deletion_cancelled_email_send(user=user)

    _assert_sent(
        mailoutbox, subject="Your account is staying", link=f"{BASE_URL}/login"
    )
