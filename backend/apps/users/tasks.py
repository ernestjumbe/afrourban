"""Celery tasks for the users app."""

from __future__ import annotations

from celery import shared_task

from apps.users.services import (
    account_deletion_purge_due,
    password_reset_email_deliver,
)


@shared_task(name="users.purge_due_account_deletions")
def purge_due_account_deletions() -> int:
    """Permanently delete accounts whose deletion grace period has ended.

    Scheduled daily by ``CELERY_BEAT_SCHEDULE``. Returns how many accounts
    were purged.
    """
    return account_deletion_purge_due()


@shared_task(name="users.send_password_reset_email")
def send_password_reset_email(user_id: int) -> bool:
    """Send a password reset email. The token is created here, not queued."""
    return password_reset_email_deliver(user_id=user_id)
