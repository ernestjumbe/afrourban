"""Celery tasks for the notifications app."""

from __future__ import annotations

from celery import shared_task
from django.utils import timezone

from apps.notifications.services import notifications_delete_old


@shared_task(name="notifications.delete_old")
def delete_old_notifications() -> int:
    """Delete notifications older than 90 days. Returns how many."""

    return notifications_delete_old(now=timezone.now())
