"""Development seed events (used by ``manage.py seed_dev``).

Dates are relative to the moment the seed runs, so there are always upcoming and
past events. Re-running the seed does not move existing events.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.utils import timezone

from apps.events.models import Event, EventCategory, EventLocationType
from apps.events.services import event_create

LONDON = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "London",
    "postcode": "E8 4RP",
}
MANCHESTER = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "Manchester",
    "postcode": "M1 1JN",
}


def _online(url: str) -> dict[str, str]:
    return {"type": str(EventLocationType.WEB), "web_url": url}


@dataclass(frozen=True)
class SeedEvent:
    title: str
    description: str
    owner: str
    organization: str | None
    category: str
    days_from_now: int
    start_hour: int
    duration_hours: int
    location: dict[str, str]
    tickets_url: str | None = None


SEED_EVENTS = [
    SeedEvent(
        title="Jollof Cook-Off",
        description="Five home cooks, one pot each. Tasting tickets include a drink.",
        owner="amara",
        organization="kitchen",
        category=str(EventCategory.FOOD_DRINK),
        days_from_now=9,
        start_hour=18,
        duration_hours=3,
        location=LONDON,
        tickets_url="https://example.com/tickets/jollof-cook-off",
    ),
    SeedEvent(
        title="Supper Club: Flavours of Lagos",
        description="A six-course dinner inspired by Lagos street food.",
        owner="amara",
        organization="kitchen",
        category=str(EventCategory.FOOD_DRINK),
        days_from_now=-12,
        start_hour=19,
        duration_hours=3,
        location=LONDON,
    ),
    SeedEvent(
        title="Amapiano Listening Session",
        description="New releases, played start to finish, with live chat.",
        owner="amara",
        organization="beats",
        category=str(EventCategory.MUSIC),
        days_from_now=4,
        start_hour=20,
        duration_hours=2,
        location=_online("https://example.com/live/amapiano-session"),
    ),
    SeedEvent(
        title="Fresh Cuts for Charity",
        description="Pay what you can for a cut; everything goes to a local youth club.",
        owner="kwame",
        organization="barber",
        category=str(EventCategory.COMMUNITY),
        days_from_now=16,
        start_hour=10,
        duration_hours=6,
        location=MANCHESTER,
    ),
    SeedEvent(
        title="Sunday Five-a-Side",
        description="Friendly football, all levels welcome. Bring both colours.",
        owner="kwame",
        organization=None,
        category=str(EventCategory.SPORTS_FITNESS),
        days_from_now=6,
        start_hour=11,
        duration_hours=2,
        location=MANCHESTER,
    ),
    SeedEvent(
        title="Black Founders Breakfast",
        description="Coffee and short talks from founders building in the North West.",
        owner="kwame",
        organization=None,
        category=str(EventCategory.BUSINESS_NETWORKING),
        days_from_now=-30,
        start_hour=8,
        duration_hours=2,
        location=MANCHESTER,
    ),
]


def seed_events(*, users: dict[str, Any], organizations: dict[str, Any]) -> list[str]:
    """Create the seed events that do not exist yet. Idempotent by title."""
    today = timezone.localtime().replace(minute=0, second=0, microsecond=0)
    created: list[str] = []
    for spec in SEED_EVENTS:
        if Event.objects.filter(title=spec.title).exists():
            continue
        start_at = (today + timedelta(days=spec.days_from_now)).replace(
            hour=spec.start_hour
        )
        organization = organizations[spec.organization] if spec.organization else None
        event_create(
            owner=users[spec.owner],
            organization_id=organization.pk if organization else None,
            title=spec.title,
            description=spec.description,
            start_at=start_at,
            end_at=start_at + timedelta(hours=spec.duration_hours),
            location=spec.location,
            category=str(spec.category),
            tickets_url=spec.tickets_url,
        )
        created.append(spec.title)
    return created
