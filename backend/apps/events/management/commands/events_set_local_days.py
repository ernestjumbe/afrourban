"""Give events the time zone of their town, and their local days (idempotent)."""

from __future__ import annotations

from itertools import batched
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.common.timezones import DEFAULT_TIMEZONE
from apps.events.models import Event, EventLocationType

BATCH_SIZE = 500
FIELDS = ["timezone", "starts_on", "ends_on"]


class Command(BaseCommand):
    """Correct every event that differs. Run it after `places_load`.

    Every release runs it, for new time zones in the list of places and for events
    that the previous release saved during a deploy. The times stay the same moments,
    so nobody is told and there is no audit entry.
    """

    help = "Set the time zone and the local days of events that do not have them."

    def handle(self, *args: Any, **options: Any) -> None:
        """Go through all events in batches."""

        ids = Event.objects.order_by("pk").values_list("pk", flat=True)
        updated = sum(
            self._update(batch) for batch in batched(ids.iterator(), BATCH_SIZE)
        )
        self.stdout.write(f"Set the time zone or local days of {updated} events.")

    @staticmethod
    @transaction.atomic
    def _update(ids: tuple[int, ...]) -> int:
        # The lock keeps an edit from being overwritten with days from before it.
        events = (
            Event.objects.select_for_update(of=("self",))
            .select_related("place")
            .filter(pk__in=ids)
            .order_by("pk")
        )
        changed = []
        for event in events:
            before = [getattr(event, field) for field in FIELDS]
            if event.location_type == EventLocationType.PHYSICAL and event.place:
                event.timezone = event.place.timezone or DEFAULT_TIMEZONE
            event.set_local_days()
            if before != [getattr(event, field) for field in FIELDS]:
                changed.append(event)
        # Leaves `updated_at` alone, unlike `save()`.
        Event.objects.bulk_update(changed, FIELDS)
        return len(changed)
