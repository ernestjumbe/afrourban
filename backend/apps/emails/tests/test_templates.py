"""Every member email has two versions, uses the shared design, and is sampled."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from apps.emails.samples import SAMPLE_BASE_URL, SAMPLE_EMAILS, SampleEmail
from apps.emails.services import email_send

BACKEND_DIR = Path(__file__).resolve().parents[3]
OLD_DESIGN = ("georgia", "border-radius", "text-transform", "v:roundrect")
MAIL_NAMES = {"send_mail", "send_mass_mail", "EmailMessage", "EmailMultiAlternatives"}


def _email_templates(extension: str) -> set[str]:
    """Names (without extension) of templates in any app's ``emails`` folder."""
    names = set()
    for root in BACKEND_DIR.glob("apps/*/templates"):
        for path in root.rglob(f"emails/*.{extension}"):
            if not path.name.startswith("_"):
                names.add(path.relative_to(root).with_suffix("").as_posix())
    return names


def test_every_email_has_html_and_text():
    html = _email_templates("html")

    assert html, "no email templates found"
    assert html == _email_templates("txt")


def test_every_email_has_a_sample():
    assert {sample.template for sample in SAMPLE_EMAILS} == _email_templates("html")


@pytest.mark.parametrize("sample", SAMPLE_EMAILS, ids=lambda sample: sample.template)
def test_email_content_and_design(settings, mailoutbox, sample: SampleEmail):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = SAMPLE_BASE_URL
    settings.USERS_SUPPORT_EMAIL = "help@afrourban.test"

    email_send(
        to="reader@example.com",
        subject=sample.subject,
        template=sample.template,
        context=sample.context,
    )

    [message] = mailoutbox
    [(html, mimetype)] = message.alternatives
    user = sample.context["user"]
    assert mimetype == "text/html"

    for version in (message.body, html):
        assert sample.link in version
        assert sample.subject in version
        assert f"Hi {user.username}," in version
        assert user.email not in version
        assert "Need help? Write to" in version
        assert "help@afrourban.test" in version

    for expected in (
        f'src="{SAMPLE_BASE_URL}/brand/email-logo-ink.png"',
        f'src="{SAMPLE_BASE_URL}/brand/email-logo-white.png"',
        'href="mailto:help@afrourban.test"',
        "prefers-color-scheme: dark",
        "#f3efe8",
        "#0e0e0e",
        "#d4a017",
        "v:rect",
    ):
        assert expected in html
    for old in OLD_DESIGN:
        assert old not in html.lower()


def _imports_django_mail(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names = {alias.name for alias in node.names}
            if node.module.startswith("django.core.mail") and names & MAIL_NAMES:
                return True
            if node.module == "django.core" and "mail" in names:
                return True
        if isinstance(node, ast.Import) and any(
            alias.name.startswith("django.core.mail") for alias in node.names
        ):
            return True
    return False


def test_only_the_emails_app_sends_mail():
    offenders = [
        path.relative_to(BACKEND_DIR).as_posix()
        for folder in ("apps", "config")
        for path in (BACKEND_DIR / folder).rglob("*.py")
        if not {"tests", "migrations"} & set(path.parts)
        and BACKEND_DIR / "apps" / "emails" not in path.parents
        and _imports_django_mail(path)
    ]

    assert offenders == [], "send email with apps.emails.services.email_send"
