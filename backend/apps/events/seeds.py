"""Development seed events (used by ``manage.py seed_dev``).

Dates are relative to the moment the seed runs, so there are always upcoming and
past events. Re-running the seed does not move existing events.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any

from django.utils import timezone

from apps.events.bookmark_services import event_bookmark_add
from apps.events.models import (
    Event,
    EventBookmark,
    EventCategory,
    EventLocationType,
)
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
TIB_STREET = {**MANCHESTER, "postcode": "M4 1LG"}
BRIXTON = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "London",
    "postcode": "SW9 8HY",
}
PECKHAM = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "London",
    "postcode": "SE15 5EX",
}
BRISTOL = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "Bristol",
    "postcode": "BS1 3PL",
}
BIRMINGHAM = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "Birmingham",
    "postcode": "B5 6DY",
}
LEEDS = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "Leeds",
    "postcode": "LS1 7BT",
}
CHAPELTOWN = {
    "type": str(EventLocationType.PHYSICAL),
    "country": "United Kingdom",
    "state": "England",
    "city": "Leeds",
    "postcode": "LS7 3DX",
}


def _at(place: dict[str, str], venue: str, street: str) -> dict[str, str]:
    return {**place, "venue": venue, "street": street}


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
        location=_at(LONDON, "Afro Kitchen Collective", "12 Mare Street"),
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
        location=_at(LONDON, "Afro Kitchen Collective", "12 Mare Street"),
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
        location=_at(MANCHESTER, "Mensah Barber Studio", "40 Oldham Street"),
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
        location={**MANCHESTER, "venue": "Astro pitch 2"},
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
        location=_at(MANCHESTER, "Upstairs café", "44 Oldham Street"),
    ),
    SeedEvent(
        title="Afro House All-Nighter",
        description="Two rooms, six DJs and a sunrise set. Over 18s only; bring photo ID.",
        owner="kwame",
        organization="club",
        category=str(EventCategory.MUSIC),
        days_from_now=2,
        start_hour=22,
        duration_hours=6,
        location=_at(BIRMINGHAM, "Club Sankofa", "22 Digbeth High Street"),
        tickets_url="https://example.com/tickets/afro-house-all-nighter",
    ),
    SeedEvent(
        title="Highlife on the Terrace",
        description="A live five-piece band playing highlife classics and requests.",
        owner="amara",
        organization="bar",
        category=str(EventCategory.MUSIC),
        days_from_now=11,
        start_hour=17,
        duration_hours=4,
        location=_at(BRISTOL, "Palmwine Social", "7 Stokes Croft"),
    ),
    SeedEvent(
        title="Palm Wine and Small Chops Tasting",
        description="Four pours paired with puff-puff, samosas and peppered snails. Alcohol-free pairing available.",
        owner="amara",
        organization="bar",
        category=str(EventCategory.FOOD_DRINK),
        days_from_now=20,
        start_hour=18,
        duration_hours=2,
        location=_at(BRISTOL, "Palmwine Social", "7 Stokes Croft"),
        tickets_url="https://example.com/tickets/palm-wine-tasting",
    ),
    SeedEvent(
        title="Afro Fusion for Beginners",
        description="Learn a full routine in 90 friendly minutes, then stay for open practice. No partner or experience needed.",
        owner="amara",
        organization="dance",
        category=str(EventCategory.SPORTS_FITNESS),
        days_from_now=3,
        start_hour=18,
        duration_hours=2,
        location=_at(PECKHAM, "Ankara Steps Crew studio", "31 Rye Lane"),
        tickets_url="https://example.com/tickets/afro-fusion-beginners",
    ),
    SeedEvent(
        title="Wash Day Workshop",
        description="Build a simple routine for coils and curls, with product samples to take home.",
        owner="amara",
        organization="salon",
        category=str(EventCategory.EDUCATION_WORKSHOP),
        days_from_now=13,
        start_hour=14,
        duration_hours=2,
        location=_at(BRIXTON, "Crown & Coil Hair Studio", "18 Atlantic Road"),
        tickets_url="https://example.com/tickets/wash-day-workshop",
    ),
    SeedEvent(
        title="Learn to Tie a Gele",
        description="A hands-on headwrap class. Fabric is provided, or bring your own.",
        owner="kwame",
        organization="shop",
        category=str(EventCategory.EDUCATION_WORKSHOP),
        days_from_now=24,
        start_hour=13,
        duration_hours=2,
        location=_at(TIB_STREET, "Kente & Co.", "64 Tib Street"),
    ),
    SeedEvent(
        title="Makers' Market: Cloth, Clay and Beads",
        description="Meet twenty independent makers, watch live weaving and shop small.",
        owner="kwame",
        organization="shop",
        category=str(EventCategory.ARTS_CULTURE),
        days_from_now=30,
        start_hour=10,
        duration_hours=7,
        location=_at(TIB_STREET, "Kente & Co.", "64 Tib Street"),
    ),
    SeedEvent(
        title="Griot Book Club: Things Fall Apart",
        description="We discuss Chinua Achebe's novel. Come along even if you have not finished it.",
        owner="amara",
        organization="books",
        category=str(EventCategory.ARTS_CULTURE),
        days_from_now=7,
        start_hour=19,
        duration_hours=1,
        location=_online("https://example.com/live/griot-book-club"),
    ),
    SeedEvent(
        title="Comedy Night: Auntie Said What?",
        description="Four stand-ups on family, food and growing up between cultures.",
        owner="kwame",
        organization="promoter",
        category=str(EventCategory.ARTS_CULTURE),
        days_from_now=18,
        start_hour=19,
        duration_hours=3,
        location=_at(LEEDS, "Baobab Live", "5 Call Lane"),
        tickets_url="https://example.com/tickets/auntie-said-what",
    ),
    SeedEvent(
        title="Community Supper and Open Table",
        description="A shared meal for neighbours of every background. Free, with vegetarian options.",
        owner="kwame",
        organization="hub",
        category=str(EventCategory.COMMUNITY),
        days_from_now=40,
        start_hour=18,
        duration_hours=3,
        location=_at(CHAPELTOWN, "Ubuntu Community Hub", "9 Chapeltown Road"),
    ),
    SeedEvent(
        title="Youth Club Open Day",
        description="Try music production, table tennis and coding. Under 12s need an adult with them.",
        owner="kwame",
        organization="hub",
        category=str(EventCategory.COMMUNITY),
        days_from_now=-5,
        start_hour=12,
        duration_hours=4,
        location=_at(CHAPELTOWN, "Ubuntu Community Hub", "9 Chapeltown Road"),
    ),
    SeedEvent(
        title="Selling Food Online: Q&A",
        description="Packaging, labelling and delivery questions answered by a small team that does it every week.",
        owner="kwame",
        organization="market",
        category=str(EventCategory.BUSINESS_NETWORKING),
        days_from_now=15,
        start_hour=12,
        duration_hours=1,
        location=_online("https://example.com/live/selling-food-online"),
    ),
    SeedEvent(
        title="Creative Freelancers Meetup",
        description="Swap leads, rates and advice over coffee. Pay for your own drinks.",
        owner="amara",
        organization=None,
        category=str(EventCategory.BUSINESS_NETWORKING),
        days_from_now=22,
        start_hour=18,
        duration_hours=2,
        location=BRIXTON,
    ),
    SeedEvent(
        title="Clothes Swap and Repair Table",
        description="Bring up to five clean items and swap them. Volunteers can help with small repairs.",
        owner="amara",
        organization=None,
        category=str(EventCategory.OTHER),
        days_from_now=27,
        start_hour=11,
        duration_hours=3,
        location=PECKHAM,
    ),
    SeedEvent(
        title="Baobab Live: Day Party",
        description="Food stalls, a dance floor and three live acts, all before bedtime.",
        owner="kwame",
        organization="promoter",
        category=str(EventCategory.MUSIC),
        days_from_now=-60,
        start_hour=13,
        duration_hours=8,
        location=_at(LEEDS, "Baobab Live", "5 Call Lane"),
    ),
]


# One that is coming up and one that is over, both run by someone else.
AMARAS_BOOKMARKS = ("Comedy Night: Auntie Said What?", "Youth Club Open Day")


def seed_events(*, users: dict[str, Any], organizations: dict[str, Any]) -> list[str]:
    """Create the seed events that do not exist yet. Idempotent by title."""
    today = timezone.localdate()
    created: list[str] = []
    for spec in SEED_EVENTS:
        existing = Event.objects.filter(title=spec.title)
        if existing.exists():
            # Events seeded before venues existed get theirs now.
            if spec.location.get("venue"):
                existing.filter(
                    location_venue=None,
                    location_street=None,
                    location_city=spec.location["city"],
                ).update(
                    location_venue=spec.location["venue"],
                    location_street=spec.location.get("street"),
                    location_postcode=spec.location["postcode"],
                )
            continue
        # What the clock at the event shows.
        start = datetime.combine(
            today + timedelta(days=spec.days_from_now), time(spec.start_hour)
        )
        organization = organizations[spec.organization] if spec.organization else None
        event_create(
            owner=users[spec.owner],
            organization_id=organization.pk if organization else None,
            title=spec.title,
            description=spec.description,
            start_local=start,
            end_local=start + timedelta(hours=spec.duration_hours),
            # For the online ones. The others take the one of their town.
            timezone="Europe/London",
            location=spec.location,
            category=str(spec.category),
            tickets_url=spec.tickets_url,
        )
        created.append(spec.title)
    return created


def seed_event_bookmarks(*, users: dict[str, Any]) -> list[str]:
    """Bookmark an upcoming and a past event for Amara.

    Does nothing once she has any bookmark, so changes made by hand stay.
    """
    amara = users["amara"]
    if EventBookmark.objects.filter(user=amara).exists():
        return []

    created: list[str] = []
    for title in AMARAS_BOOKMARKS:
        event = Event.objects.filter(title=title).order_by("pk").first()
        if event is not None:
            event_bookmark_add(user=amara, event=event)
            created.append(title)
    return created
