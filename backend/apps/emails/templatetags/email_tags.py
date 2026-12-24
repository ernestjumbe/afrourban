"""Template tags for HTML emails.

Tags rather than context variables, because Wagtail renders its notification
templates with its own context.
"""

from __future__ import annotations

from django import template

from apps.users.conf import app_settings

register = template.Library()

LOGO_VARIANTS = ("ink", "white")


@register.simple_tag
def email_logo_url(variant: str) -> str:
    """Absolute URL of the email logo on the public site.

    Not a Django static file: those live on the admin hostname, which email
    apps cannot load from.
    """
    if variant not in LOGO_VARIANTS:
        raise ValueError(f"Unknown email logo variant: {variant!r}")
    base_url = app_settings.EMAIL_VERIFICATION_BASE_URL.rstrip("/")
    return f"{base_url}/brand/email-logo-{variant}.png"


@register.simple_tag
def email_site_name() -> str:
    """The site name shown in emails."""
    return app_settings.EMAIL_VERIFICATION_SITE_NAME


@register.simple_tag
def email_support_address() -> str:
    """The address readers can write to for help."""
    return app_settings.SUPPORT_EMAIL
