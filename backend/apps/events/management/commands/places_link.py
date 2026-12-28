"""Link events saved before the standard list of places existed (idempotent)."""

from __future__ import annotations

from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand
from rest_framework.exceptions import ValidationError

from apps.events.models import Event, EventLocationType
from apps.places.services import place_for_event


class Command(BaseCommand):
    """Look up each unlinked event's town, and list those that do not match."""

    help = "Link physical events without a place to the standard list of places."

    def handle(self, *args: Any, **options: Any) -> None:
        """Link what matches and report the rest for staff to fix in the admin."""

        linked = 0
        unmatched = []
        events = Event.objects.filter(
            place__isnull=True, location_type=EventLocationType.PHYSICAL
        ).order_by("pk")
        for event in events:
            try:
                place = place_for_event(
                    city=event.location_city or "",
                    country=event.location_country or "",
                    state=event.location_state,
                )
            except ValidationError:
                unmatched.append(event)
                continue
            # Not an edit by a person, so there is no audit entry.
            Event.objects.filter(pk=event.pk).update(
                place=place,
                location_city=place.name,
                location_country=place.country.name,
            )
            linked += 1

        self.stdout.write(f"Linked {linked} events to places.")
        for event in unmatched:
            self.stdout.write(
                f"No match for event {event.pk}: {event.location_city}, "
                f"{event.location_state}, {event.location_country}"
            )
        # The towns that were found bring their time zone.
        call_command("events_set_local_days", stdout=self.stdout)
