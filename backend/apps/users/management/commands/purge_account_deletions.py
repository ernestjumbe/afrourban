"""Purge accounts whose deletion grace period has ended."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.users.services import account_deletion_purge_due


class Command(BaseCommand):
    """Run the account deletion purge once, outside Celery beat."""

    help = (
        "Permanently delete accounts whose deletion grace period has ended. "
        "Use --dry-run to only count them."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count due accounts without deleting anything.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dry_run = bool(options["dry_run"])
        count = account_deletion_purge_due(dry_run=dry_run)
        if dry_run:
            self.stdout.write(f"Would purge {count} account(s).")
        else:
            self.stdout.write(self.style.SUCCESS(f"Purged {count} account(s)."))
