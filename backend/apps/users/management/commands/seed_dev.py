"""Fill a local database with development seed data (DEBUG only)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test.utils import override_settings

from apps.events.seeds import seed_event_bookmarks, seed_events
from apps.legal.seeds import seed_legal_pages
from apps.members.seeds import seed_members
from apps.organizations.seeds import seed_organizations
from apps.quizzes.seeds import seed_quiz_bookmarks, seed_quizzes
from apps.users.seeds import SEED_USERS, seed_users


class Command(BaseCommand):
    """Create sample legal pages, accounts, follows, organizations, events,
    bookmarks and quizzes.

    Safe to run again: anything that already exists (matched by email, name or
    title) is left alone, and live legal pages with real content are never
    overwritten. Each domain's data lives in that app's ``seeds.py`` and is created
    through its services, so it passes the same validation as the API.
    """

    help = (
        "Seed a local database with legal pages, users, follows, organizations, "
        "events, bookmarks and quizzes (DEBUG only; idempotent)."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_dev only runs with DEBUG enabled.")

        # Seeding must not send verification emails, even to .test addresses.
        with (
            override_settings(
                EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
            ),
            transaction.atomic(),
        ):
            legal = seed_legal_pages()
            users, created_users = seed_users(
                current_terms=legal.current_terms,
                previous_terms=legal.previous_terms,
            )
            created_follows = seed_members(users=users)
            # Businesses and events need their towns to exist.
            call_command("places_load", stdout=self.stdout)
            organizations, created_orgs = seed_organizations(users=users)
            created_events = seed_events(users=users, organizations=organizations)
            created_bookmarks = seed_event_bookmarks(users=users)
            # Events seeded before towns had standard names get theirs now.
            call_command("places_link", stdout=self.stdout)
            created_quizzes = seed_quizzes(author=users["admin"])
            created_quiz_bookmarks = seed_quiz_bookmarks(users=users)

        self._report("Legal pages published", legal.published)
        self._report("Accounts created", created_users)
        self._report("Follows created", created_follows)
        self._report("Organizations created", created_orgs)
        self._report("Events created", created_events)
        self._report("Events bookmarked for Amara", created_bookmarks)
        self._report("Quizzes published", created_quizzes)
        self._report("Quizzes bookmarked for Amara", created_quiz_bookmarks)

        self.stdout.write("")
        self.stdout.write("Seed accounts (email-verified):")
        for spec in SEED_USERS:
            self.stdout.write(f"  {spec.email:<26} {spec.username:<14} {spec.bio}")
        self.stdout.write(
            "Password: DEV_SEED_PASSWORD if set, otherwise DEFAULT_DEV_PASSWORD in "
            "apps/users/seeds.py."
        )

    def _report(self, label: str, items: list[str]) -> None:
        if items:
            self.stdout.write(self.style.SUCCESS(f"{label}: {len(items)}"))
            for item in items:
                self.stdout.write(f"  - {item}")
        else:
            self.stdout.write(f"{label}: none (already seeded)")
