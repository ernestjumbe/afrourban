"""Selectors for event read operations."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, cast

from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from apps.common.search import label_has_word, search_words
from apps.events.models import (
    Event,
    EventBookmark,
    EventCategory,
    EventLocationType,
)
from apps.organizations.models import Organization
from apps.places.selectors import (
    Address,
    address_label,
    is_online,
    places_resolve_or_error,
)

if TYPE_CHECKING:
    from decimal import Decimal

    from apps.places.models import Place
    from apps.users.models import CustomUser

# How many events, and how many businesses, are looked at for earlier addresses.
_ADDRESS_SOURCES = 200
_ADDRESS_RESULTS = 5


def with_bookmarked(
    queryset: QuerySet[Event], *, viewer: CustomUser
) -> QuerySet[Event]:
    """Add ``is_bookmarked``: whether the viewer bookmarked the event."""

    return queryset.annotate(
        is_bookmarked=Exists(
            EventBookmark.objects.filter(user=viewer, event=OuterRef("pk"))
        )
    )


def event_get_by_id(*, event_id: int, viewer: CustomUser | None = None) -> Event:
    """Return one event with its organizer relations loaded.

    Pass the viewer whenever the answer says ``is_bookmarked``. Without one, the
    serializer falls back to ``False``.
    """

    queryset = Event.objects.select_related(
        "owner",
        "organization",
        "organization__owner",
        "place__country",
    ).prefetch_related(
        "audit_entries",
    )
    if viewer is not None:
        queryset = with_bookmarked(queryset, viewer=viewer)
    return queryset.get(pk=event_id)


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


def _on_or_after(day: date) -> Q:
    """Match events that are still on that day, by the calendar where they are."""

    return Q(ends_on__gte=day) | Q(
        # Saved by a release that did not know local days: use the day in UTC.
        ends_on__isnull=True,
        end_at__gt=_start_of_day(day),
    )


def _on_or_before(day: date) -> Q:
    """Match events that have begun by that day, by the calendar where they are."""

    if day == date.max:  # Nothing starts after the last day that Python knows.
        return Q()
    return Q(starts_on__lte=day) | Q(
        starts_on__isnull=True, start_at__lt=_start_of_day(day + timedelta(days=1))
    )


def _hosted_by(user: CustomUser) -> Q:
    """Match the user's own events and those of the businesses they own."""

    return Q(owner=user) | Q(organization__owner=user)


def event_list(
    *,
    past: bool = False,
    host: CustomUser | None = None,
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

    ``host`` keeps only the events of this user and of the businesses they own.
    ``country`` and ``city`` match whole names in any letter case. ``place`` is a
    town, a country, both separated by a comma, or "online". The dates are days
    where the event is, both included, and match events that are on during any part of
    them. Whether an event has ended, and the order, go by the exact moment.
    """

    queryset = Event.objects.select_related("organization", "place__country")
    if host is not None:
        queryset = queryset.filter(_hosted_by(host))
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
        queryset = queryset.filter(_on_or_after(date_from))
    if date_to:
        queryset = queryset.filter(_on_or_before(date_to))

    now = timezone.now()
    if past:
        return queryset.filter(end_at__lte=now).order_by("-start_at", "-pk")
    return queryset.filter(end_at__gt=now).order_by("start_at", "pk")


def bookmarked_event_list(*, user: CustomUser, past: bool = False) -> QuerySet[Event]:
    """Return the events this user bookmarked, split and sorted as ``event_list``."""

    return with_bookmarked(event_list(past=past), viewer=user).filter(
        is_bookmarked=True
    )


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


def _saved_address(
    *,
    venue: str | None,
    street: str | None,
    postcode: str | None,
    state: str | None,
    place: Place,
    latitude: Decimal | None,
    longitude: Decimal | None,
) -> Address:
    """Write an address that is already in the database the way a search does."""

    return Address(
        label=address_label(
            street=street,
            town=place.name,
            postcode=postcode,
            country=place.country.name,
        ),
        venue=venue or None,
        street=street or None,
        postcode=postcode or None,
        state=state or None,
        place=place,
        place_is_nearest=False,
        latitude=None if latitude is None else float(latitude),
        longitude=None if longitude is None else float(longitude),
    )


def _address_key(address: Address) -> tuple[object, ...]:
    """Return what makes two addresses the same, whatever their letters and spaces."""

    texts = (address.venue, address.street, address.postcode)
    place_id = address.place.pk if address.place else None
    return (*(" ".join((text or "").split()).casefold() for text in texts), place_id)


def event_address_list(*, user: CustomUser) -> list[Address]:
    """Return the addresses this user used before, latest first, at most 5.

    They come from the user's own events, those of the businesses they own, and those
    businesses. Nobody gets another account's addresses here, staff neither. Addresses
    in a town that staff have hidden are left out, because they cannot be saved again.
    So are events with only a town or postcode, because the town field finds those.
    """

    events = (
        Event.objects.filter(
            _hosted_by(user),
            location_type=EventLocationType.PHYSICAL,
            place__is_active=True,
        )
        .select_related("place__country")
        .order_by("-updated_at", "-pk")[:_ADDRESS_SOURCES]
    )
    organizations = (
        Organization.objects.filter(
            owner=user, is_online_only=False, place__is_active=True
        )
        .select_related("place__country")
        .order_by("-updated_at", "-pk")[:_ADDRESS_SOURCES]
    )

    used = [
        (
            event.updated_at,
            _saved_address(
                venue=event.location_venue,
                street=event.location_street,
                postcode=event.location_postcode,
                state=event.location_state,
                place=cast("Place", event.place),
                latitude=event.latitude,
                longitude=event.longitude,
            ),
        )
        for event in events
        if event.location_venue or event.location_street
    ]
    used += [
        (
            organization.updated_at,
            _saved_address(
                venue=organization.name[: Event.VENUE_MAX_LENGTH],
                street=organization.address_street
                or _street_from_lines(organization.physical_address),
                postcode=organization.address_postcode,
                state=None,
                place=cast("Place", organization.place),
                latitude=organization.latitude,
                longitude=organization.longitude,
            ),
        )
        for organization in organizations
    ]
    used.sort(key=lambda item: item[0], reverse=True)

    addresses: dict[tuple[object, ...], Address] = {}
    for _, address in used:
        kept = addresses.setdefault(_address_key(address), address)
        if kept.latitude is None and address.latitude is not None:
            # The same address, but this one also says where it is.
            addresses[_address_key(address)] = address
    return list(addresses.values())[:_ADDRESS_RESULTS]


def _street_from_lines(address: str | None) -> str:
    """Put an address from before the separate street on one line."""

    lines = (line.strip() for line in (address or "").splitlines())
    return ", ".join(line for line in lines if line)[: Event.STREET_MAX_LENGTH]
