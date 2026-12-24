"""Send one sample of every member email (DEBUG only)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.emails.samples import SAMPLE_EMAILS
from apps.emails.services import email_send


class Command(BaseCommand):
    """Send every member email with sample data, to look at in Mailpit.

    Nothing is saved, and the links hold made-up tokens.
    """

    help = "Send one sample of every member email to an address (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--to", required=True, help="Address to send to.")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("send_sample_emails only runs with DEBUG enabled.")

        for sample in SAMPLE_EMAILS:
            email_send(
                to=options["to"],
                subject=sample.subject,
                template=sample.template,
                context=sample.context,
            )
            self.stdout.write(f"Sent: {sample.subject}")
