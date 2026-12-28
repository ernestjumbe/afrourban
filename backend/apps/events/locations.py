"""The one stored form of an event's location, for the audit and for notifications."""

from __future__ import annotations

import json

from apps.events.models import Event


def serialize_location_for_audit(
    *,
    location_type: str,
    location_web_url: str | None,
    location_country: str | None,
    location_state: str | None,
    location_city: str | None,
    location_postcode: str | None,
    location_venue: str | None,
    location_street: str | None,
) -> str:
    """Serialize the normalized event location state for audit persistence."""

    return json.dumps(
        {
            "type": location_type,
            "web_url": location_web_url,
            "country": location_country,
            "state": location_state,
            "city": location_city,
            "postcode": location_postcode,
            "venue": location_venue,
            "street": location_street,
        },
        sort_keys=True,
    )


def serialize_event_location(*, event: Event) -> str:
    """Serialize the current event location into the audit representation."""

    return serialize_location_for_audit(
        location_type=event.location_type,
        location_web_url=event.location_web_url,
        location_country=event.location_country,
        location_state=event.location_state,
        location_city=event.location_city,
        location_postcode=event.location_postcode,
        location_venue=event.location_venue,
        location_street=event.location_street,
    )
