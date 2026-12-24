"""The sample email command sends every email, and only in DEBUG."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.emails.samples import SAMPLE_EMAILS


def test_sends_every_sample(settings, mailoutbox):
    settings.DEBUG = True
    out = StringIO()

    call_command("send_sample_emails", to="test@example.com", stdout=out)

    assert len(mailoutbox) == len(SAMPLE_EMAILS)
    assert {tuple(message.to) for message in mailoutbox} == {("test@example.com",)}
    for sample in SAMPLE_EMAILS:
        assert f"Sent: {sample.subject}" in out.getvalue()


def test_refuses_without_debug(settings, mailoutbox):
    settings.DEBUG = False

    with pytest.raises(CommandError, match="DEBUG"):
        call_command("send_sample_emails", to="test@example.com")

    assert mailoutbox == []
