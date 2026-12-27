"""Create a verified user for local end-to-end tests (DEBUG only)."""

from __future__ import annotations

import json
import sys
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test.utils import override_settings

from apps.users.services import user_create


class Command(BaseCommand):
    """Create an email-verified user with a profile, for browser test runs.

    The password is read from standard input so it never appears in the
    process list or shell history. Verification email is not sent. The
    command refuses to run unless ``DEBUG`` is on.
    """

    help = "Create an email-verified test user (DEBUG only). Reads the password from stdin."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--email", required=True, help="Email address for the new user.")
        parser.add_argument("--username", required=True, help="Username for the new user.")
        parser.add_argument(
            "--date-of-birth",
            type=date.fromisoformat,
            default=date(1990, 1, 1),
            help="Date of birth (YYYY-MM-DD). An adult by default.",
        )

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError("create_test_user only runs with DEBUG enabled.")

        password = sys.stdin.readline().rstrip("\n")
        if not password:
            raise CommandError("Provide the password on standard input.")

        with (
            override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"),
            transaction.atomic(),
        ):
            user = user_create(
                email=options["email"],
                password=password,
                username=options["username"],
                date_of_birth=options["date_of_birth"],
            )
            user.is_email_verified = True
            user.save(update_fields=["is_email_verified"])

        self.stdout.write(json.dumps({"id": user.pk, "email": user.email, "username": user.username}))
