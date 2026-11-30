"""Tests for email template rendering — Design 4 visual language.

Feature 012: Frontend Registration Flow — US3 branded emails.
"""

import pytest
from django.template.loader import render_to_string

from apps.users.tests.factories import UserFactory

# ---------------------------------------------------------------------------
# HTML email template tests (T029)
# ---------------------------------------------------------------------------


class TestHtmlEmailTemplate:
    """Verify the HTML verification email follows Design 4 branding."""

    @pytest.fixture
    def context(self):
        user = UserFactory.build(username="kwame_test", email="kwame@example.com")
        return {
            "user": user,
            "verification_url": (
                "http://localhost:3030/registration/email-verification"
                "?token=test-token-abc123"
            ),
            "base_url": "http://localhost:3030",
            "site_name": "AfroUrban",
            "expiry_days": 7,
        }

    def test_renders_without_error(self, context):
        """Template should render successfully with all context variables."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert html
        assert len(html) > 0

    def test_contains_verification_url(self, context):
        """The verification URL must be present for the user to click."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert context["verification_url"] in html

    def test_contains_site_name(self, context):
        """The AfroUrban wordmark / site name must be present."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert context["site_name"] in html

    def test_contains_username(self, context):
        """Greeting should address the user by username (not email)."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert context["user"].username in html

    def test_contains_expiry_days(self, context):
        """Expiry notice must inform the user how long the link is valid."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert str(context["expiry_days"]) in html

    def test_uses_dark_background(self, context):
        """Design 4: dark background color (#1a1a1a or near-black)."""
        html = render_to_string("users/emails/email_verification.html", context)
        # Either inline style or CSS class with dark bg
        assert "#1a1a1a" in html.lower() or "#1A1A1A" in html

    def test_uses_gold_cta_button(self, context):
        """Design 4: gold (#d4a017) primary action button."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert "#d4a017" in html.lower()

    def test_uses_serif_heading(self, context):
        """Design 4: serif typography for the main heading."""
        html = render_to_string("users/emails/email_verification.html", context)
        assert "serif" in html.lower() and "georgia" in html.lower()


# ---------------------------------------------------------------------------
# Plain-text email template tests (T030)
# ---------------------------------------------------------------------------


class TestTextEmailTemplate:
    """Verify the plain-text verification email contains required content."""

    @pytest.fixture
    def context(self):
        user = UserFactory.build(username="kwame_test", email="kwame@example.com")
        return {
            "user": user,
            "verification_url": (
                "http://localhost:3030/registration/email-verification"
                "?token=test-token-abc123"
            ),
            "base_url": "http://localhost:3030",
            "site_name": "AfroUrban",
            "expiry_days": 7,
        }

    def test_renders_without_error(self, context):
        """Template should render successfully."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert text
        assert len(text) > 0

    def test_contains_verification_url(self, context):
        """The plain-text version must include the full verification URL."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert context["verification_url"] in text

    def test_contains_site_name(self, context):
        """Site name must be present."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert context["site_name"] in text

    def test_contains_username(self, context):
        """Greeting should address user by username."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert context["user"].username in text

    def test_contains_expiry_days(self, context):
        """Expiry notice must be present."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert str(context["expiry_days"]) in text

    def test_contains_wordmark(self, context):
        """The plain-text version should include the AfroUrban wordmark."""
        text = render_to_string("users/emails/email_verification.txt", context)
        assert context["site_name"] in text


# ---------------------------------------------------------------------------
# Service context tests (T031)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestEmailVerificationSendService:
    """Verify email_verification_send passes correct context to templates."""

    def test_service_passes_correct_context(self, mailoutbox):
        from apps.users.services import (
            email_verification_token_create,
            email_verification_send,
        )

        user = UserFactory(username="kwame_test", email="kwame@example.com")
        token_obj = email_verification_token_create(user=user)
        email_verification_send(user=user, token_obj=token_obj)

        assert len(mailoutbox) == 1

        mail = mailoutbox[0]
        # Verify recipient
        assert "kwame@example.com" in mail.to

        # Verify subject includes site name (default is "Afrourban")
        assert "Afrourban" in mail.subject

        # Verify HTML body exists and contains Design 4 elements
        if mail.alternatives:
            html_body, content_type = mail.alternatives[0]
            assert content_type == "text/html"
            assert user.username in html_body
            assert "#d4a017" in html_body.lower()

        # Verify plain-text body contains the verification URL
        assert "registration/email-verification?token=" in mail.body
        assert "kwame_test" in mail.body
