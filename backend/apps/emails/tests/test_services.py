"""email_send: both versions, subject, and missing templates."""

from __future__ import annotations

import pytest
from django.template import TemplateDoesNotExist

from apps.emails.services import email_send

TEMPLATES_WITH = "django.template.loaders.locmem.Loader"


def _use_templates(settings, templates: dict[str, str]) -> None:  # type: ignore[no-untyped-def]
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "OPTIONS": {"loaders": [(TEMPLATES_WITH, templates)]},
        }
    ]


def _send() -> None:
    email_send(
        to="ama@example.com", subject="Hello", template="demo/hi", context={"n": 3}
    )


def test_sends_text_and_html(settings, mailoutbox):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = "https://afrourban.test"
    settings.USERS_EMAIL_VERIFICATION_FROM_EMAIL = "AfroUrban <hi@afrourban.test>"
    body = "{{ n }} {{ site_name }} {{ base_url }}"
    _use_templates(
        settings, {"demo/hi.txt": f"T {body}", "demo/hi.html": f"<p>{body}</p>"}
    )

    _send()

    [message] = mailoutbox
    assert message.to == ["ama@example.com"]
    assert message.from_email == "AfroUrban <hi@afrourban.test>"
    assert message.subject == "Hello \u2013 AfroUrban"
    assert message.body == "T 3 AfroUrban https://afrourban.test"
    [(html, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    assert html == "<p>3 AfroUrban https://afrourban.test</p>"


@pytest.mark.parametrize("only", ["demo/hi.txt", "demo/hi.html"])
def test_missing_version_raises_and_sends_nothing(settings, mailoutbox, only):
    _use_templates(settings, {only: "hi"})

    with pytest.raises(TemplateDoesNotExist):
        _send()

    assert mailoutbox == []
