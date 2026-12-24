"""Sample data for every member email, used by tests and ``send_sample_emails``."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from django.contrib.auth import get_user_model

SAMPLE_BASE_URL = "https://afrourban.test"


@dataclass(frozen=True)
class SampleEmail:
    """Arguments for ``email_send``, plus the link both versions must show."""

    template: str
    subject: str
    link: str
    context: dict[str, Any]


def _sample(
    *, template: str, subject: str, link_name: str, path: str, **context: Any
) -> SampleEmail:
    # Never saved: the samples need no database.
    user = get_user_model()(username="ama_k", email="ama.private@example.com")
    link = f"{SAMPLE_BASE_URL}{path}"
    return SampleEmail(
        template=f"users/emails/{template}",
        subject=subject,
        link=link,
        context={"user": user, link_name: link, **context},
    )


SAMPLE_EMAILS: tuple[SampleEmail, ...] = (
    _sample(
        template="email_verification",
        subject="Verify your email address",
        link_name="verification_url",
        path="/registration/email-verification?token=sample-token",
        expiry_days=7,
    ),
    _sample(
        template="account_deletion_requested",
        subject="Your account is scheduled for deletion",
        link_name="cancel_url",
        path="/account-deletion/cancel?token=sample-token",
        scheduled_purge_at=datetime(2027, 1, 12, 9, 0, tzinfo=timezone.utc),
    ),
    _sample(
        template="account_deletion_cancelled",
        subject="Your account is staying",
        link_name="login_url",
        path="/login",
    ),
    _sample(
        template="password_reset",
        subject="Set a new password",
        link_name="reset_url",
        path="/password-reset/confirm?token=MQ%3Asample-token",
        expiry_days=3,
    ),
)
