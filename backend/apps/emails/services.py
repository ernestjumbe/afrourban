"""Email services: the one place the project sends member email from."""

from __future__ import annotations

from typing import Any

from django.core.mail import send_mail
from django.template.loader import render_to_string

from apps.users.conf import app_settings


def email_send(
    *, to: str, subject: str, template: str, context: dict[str, Any]
) -> None:
    """Send one email with a plain-text and an HTML version.

    Both versions are rendered before anything is sent, so a missing template
    raises ``TemplateDoesNotExist`` and nothing goes out half-finished.

    Args:
        to: Recipient address.
        subject: Subject line; the site name is appended.
        template: Template path without extension, for example
            ``users/emails/email_verification``.
        context: Template variables. ``site_name`` and ``base_url`` are added.
    """
    site_name = app_settings.EMAIL_VERIFICATION_SITE_NAME
    full_context = {
        **context,
        "site_name": site_name,
        "base_url": app_settings.EMAIL_VERIFICATION_BASE_URL,
    }
    text_body = render_to_string(f"{template}.txt", full_context)
    html_body = render_to_string(f"{template}.html", full_context)

    send_mail(
        subject=f"{subject} \u2013 {site_name}",
        message=text_body,
        from_email=app_settings.EMAIL_VERIFICATION_FROM_EMAIL,
        recipient_list=[to],
        html_message=html_body,
    )
