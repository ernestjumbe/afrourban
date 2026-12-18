"""Celery task, beat schedule and management command for the purge."""

from __future__ import annotations

from datetime import timedelta
from io import StringIO
from unittest import mock

import pytest
from django.conf import settings
from django.core.management import call_command
from django.utils import timezone

from apps.users.models import AccountDeletionStatus
from apps.users.tasks import purge_due_account_deletions
from apps.users.tests.factories import AccountDeletionRequestFactory

pytestmark = pytest.mark.django_db


def _due_request():  # type: ignore[no-untyped-def]
    past = timezone.now() - timedelta(days=31)
    return AccountDeletionRequestFactory(
        requested_at=past, scheduled_purge_at=past + timedelta(days=30)
    )


def test_task_calls_service_and_returns_count():
    with mock.patch(
        "apps.users.tasks.account_deletion_purge_due", return_value=3
    ) as purge:
        assert purge_due_account_deletions() == 3

    purge.assert_called_once_with()


def test_task_purges_due_request():
    request_obj = _due_request()

    assert purge_due_account_deletions() == 1

    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.PURGED


def test_beat_schedule_runs_daily_purge():
    entry = settings.CELERY_BEAT_SCHEDULE["users-purge-due-account-deletions"]

    assert entry["task"] == "users.purge_due_account_deletions"
    assert entry["schedule"].hour == {3}
    assert entry["schedule"].minute == {0}


def test_command_purges_and_reports():
    _due_request()
    out = StringIO()

    call_command("purge_account_deletions", stdout=out)

    assert "Purged 1 account(s)." in out.getvalue()


def test_command_dry_run_reports_without_deleting():
    request_obj = _due_request()
    out = StringIO()

    call_command("purge_account_deletions", "--dry-run", stdout=out)

    assert "Would purge 1 account(s)." in out.getvalue()
    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.PENDING
