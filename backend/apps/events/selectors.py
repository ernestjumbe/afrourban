"""Selectors for event read operations."""

from django.db.models import QuerySet
from django.utils import timezone

from apps.events.models import Event, EventLocationType


def event_get_by_id(*, event_id: int) -> Event:
    """Return one event with its organizer relations loaded."""

    return Event.objects.select_related(
        "owner",
        "organization",
        "organization__owner",
    ).prefetch_related(
        "audit_entries",
    ).get(pk=event_id)


def event_list(
    *,
    past: bool = False,
    organization_id: int | None = None,
    category: str | None = None,
    location_type: str | None = None,
    country: str | None = None,
    city: str | None = None,
) -> QuerySet[Event]:
    """Return events that have not ended, soonest first, or past ones, latest first.

    ``country`` and ``city`` match whole names in any letter case.
    """

    queryset = Event.objects.select_related("organization")
    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)
    if category:
        queryset = queryset.filter(category=category)
    if location_type:
        queryset = queryset.filter(location_type=location_type)
    if country:
        queryset = queryset.filter(location_country__iexact=country)
    if city:
        queryset = queryset.filter(location_city__iexact=city)

    now = timezone.now()
    if past:
        return queryset.filter(end_at__lte=now).order_by("-start_at", "-pk")
    return queryset.filter(end_at__gt=now).order_by("start_at", "pk")


def event_place_list() -> list[dict[str, str]]:
    """Return each country and city with an event that has not ended, from A to Z.

    People type places by hand, so names that differ only in letter case count
    as one place.
    """

    rows = (
        Event.objects.filter(
            end_at__gt=timezone.now(), location_type=EventLocationType.PHYSICAL
        )
        .order_by("location_country", "location_city")
        .values_list("location_country", "location_city")
        .distinct()
    )
    places: dict[tuple[str, str], dict[str, str]] = {}
    for country, city in rows:
        if country and city:
            key = (country.casefold(), city.casefold())
            places.setdefault(key, {"country": country, "city": city})

    return [places[key] for key in sorted(places)]
