"""Selectors for event read operations."""

from datetime import UTC, date, datetime, time, timedelta

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.common.search import label_has_word, search_words
from apps.events.models import Event, EventCategory, EventLocationType
from apps.places.selectors import is_online, places_resolve_or_error


def event_get_by_id(*, event_id: int) -> Event:
    """Return one event with its organizer relations loaded."""

    return Event.objects.select_related(
        "owner",
        "organization",
        "organization__owner",
    ).prefetch_related(
        "audit_entries",
    ).get(pk=event_id)


def _search_filter(search: str) -> Q:
    """Match every word against what the event, its host and its place are called."""

    condition = Q()
    for word in search_words(search):
        categories = [
            value
            for value, label in EventCategory.choices
            if value != EventCategory.OTHER and label_has_word(str(label), word)
        ]
        condition &= (
            Q(title__icontains=word)
            | Q(description__icontains=word)
            | Q(organization__name__icontains=word)
            | Q(location_venue__icontains=word)
            | Q(location_city__icontains=word)
            | Q(location_country__icontains=word)
            | Q(category__in=categories)
        )
    return condition


def _place_filter(place: str) -> Q:
    """Match the town or country, or online events."""

    if is_online(place):
        return Q(location_type=EventLocationType.WEB)

    match = places_resolve_or_error(place)
    return Q(place_id__in=match.place_ids) | Q(
        place__country_id__in=match.country_codes
    )


def _start_of_day(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def event_list(
    *,
    past: bool = False,
    organization_id: int | None = None,
    category: str | None = None,
    location_type: str | None = None,
    country: str | None = None,
    city: str | None = None,
    search: str | None = None,
    place: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> QuerySet[Event]:
    """Return events that have not ended, soonest first, or past ones, latest first.

    ``country`` and ``city`` match whole names in any letter case. ``place`` is a
    town, a country, both separated by a comma, or "online". The dates are UTC days,
    both included, and match events that are on during any part of them.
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
    if search:
        queryset = queryset.filter(_search_filter(search))
    if place:
        queryset = queryset.filter(_place_filter(place))
    if date_from:
        queryset = queryset.filter(end_at__gt=_start_of_day(date_from))
    # Nothing starts after the last day that Python knows.
    if date_to and date_to < date.max:
        queryset = queryset.filter(
            start_at__lt=_start_of_day(date_to + timedelta(days=1))
        )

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
