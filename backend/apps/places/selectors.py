"""Selectors for the standard list of place names."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.db.models import (
    Case,
    Exists,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Value,
    When,
)

from rest_framework.exceptions import ValidationError

from apps.places.geoapify import address_autocomplete
from apps.places.models import Country, Place, PlaceName, Region
from apps.places.names import MAX_KEY_LENGTH, normalize_place_name

# What people type to find things that happen online. Not a place in the list, so
# list selectors check for it before they call `places_resolve`.
ONLINE = "online"
MIN_SEARCH_LENGTH = 2
SEARCH_LIMIT = 10
NEAREST_TOWN_KM = 50
EARTH_RADIUS_KM = 6371.0
UNKNOWN_FILTER_PLACE_ERROR = "We do not know a place with this name."


@dataclass(frozen=True)
class PlaceMatch:
    """The towns and countries that a typed place can mean."""

    place_ids: set[int] = field(default_factory=set)
    country_codes: set[str] = field(default_factory=set)
    # As typed, for matching old addresses that have no saved place.
    parts: list[str] = field(default_factory=list)


def is_online(text: str) -> bool:
    """Tell whether the typed place means "online"."""

    return normalize_place_name(text) == ONLINE


def region_codes_within(*, code: str) -> set[str]:
    """Return the region and every region inside it, or nothing for an unknown code."""

    parents = dict(Region.objects.values_list("code", "parent_id"))
    if code not in parents:
        return set()
    children: dict[str | None, list[str]] = {}
    for region_code, parent in parents.items():
        children.setdefault(parent, []).append(region_code)

    found: set[str] = set()
    waiting = [code]
    while waiting:
        current = waiting.pop()
        if current not in found:
            found.add(current)
            waiting += children.get(current, [])
    return found


def country_codes_named(name: str) -> set[str]:
    """Return the codes of the countries with this standard name, other name or code."""

    key = normalize_place_name(name)
    if not key:
        return set()
    return {
        code
        for code in PlaceName.objects.filter(
            key=key, country__isnull=False
        ).values_list("country_id", flat=True)
        if code
    }


def places_named(
    name: str,
    *,
    country_codes: set[str] | None = None,
    standard_only: bool = False,
) -> list[Place]:
    """Return the active places with this name, inside the countries when given.

    A standard name wins. GeoNames also lists "Bristol" as another name of three
    towns in the United States, so other names count only when no place has the
    text as its standard name.
    """

    key = normalize_place_name(name)
    if not key:
        return []

    rows = PlaceName.objects.filter(key=key, place__is_active=True)
    if country_codes is not None:
        rows = rows.filter(place__country_id__in=country_codes)

    standard: dict[int, Place] = {}
    other: dict[int, Place] = {}
    for row in rows.select_related("place__country"):
        if row.place is not None:
            (standard if row.is_standard else other)[row.place.pk] = row.place
    if standard or standard_only:
        return list(standard.values())
    return list(other.values())


def places_resolve(text: str) -> PlaceMatch | None:
    """Turn typed text into towns and countries, or ``None`` when it is unknown.

    "Leeds" or "Ghana" can be a town, a country or both. "London, Canada" is a town
    and its country. This is the only place that reads what a member typed.
    """

    parts = [part.strip() for part in text.split(",")]
    if not 1 <= len(parts) <= 2 or not all(
        normalize_place_name(part) for part in parts
    ):
        return None

    if len(parts) == 2:
        codes = country_codes_named(parts[1])
        places = places_named(parts[0], country_codes=codes) if codes else []
        # The country only narrows the town, so it is not a match of its own.
        match = PlaceMatch(place_ids={place.pk for place in places}, parts=parts)
        return match if match.place_ids else None

    codes = country_codes_named(parts[0])
    # "USA" is a country, not the Japanese town that also lists it as a name. A
    # two-letter code is less certain: "LA" can be Laos and Los Angeles.
    is_country = bool(codes) and len(parts[0]) > 2
    places = places_named(parts[0], standard_only=is_country)
    match = PlaceMatch(
        place_ids={place.pk for place in places}, country_codes=codes, parts=parts
    )
    return match if match.place_ids or match.country_codes else None


def places_resolve_or_error(text: str) -> PlaceMatch:
    """Resolve a list's ``place`` filter; an unknown place is a validation error."""

    match = places_resolve(text)
    if match is None:
        raise ValidationError({"place": [UNKNOWN_FILTER_PLACE_ERROR]})
    return match


def place_search(*, search: str, limit: int = SEARCH_LIMIT) -> QuerySet[Place]:
    """Return active places with a name that starts with the text.

    Whole-name matches come first, so a small town is not hidden by larger ones
    that start with the same letters. Then come places whose standard name starts
    with it, so "manch" lists every Manchester before Richmond, Virginia, which was
    once called that. The largest come first in each group. A second part narrows by
    country or region: "San Juan, Argentina".
    """

    first, _, second = search.partition(",")
    key = normalize_place_name(first)[:MAX_KEY_LENGTH]
    if len(key) < MIN_SEARCH_LENGTH:
        return Place.objects.none()

    names = PlaceName.objects.filter(place__isnull=False)
    queryset = Place.objects.filter(
        is_active=True, pk__in=names.filter(key__startswith=key).values("place_id")
    )
    if within := second.strip():
        within_key = normalize_place_name(within)
        condition = Q(region__istartswith=within)
        if within_key:
            condition |= Q(
                country_id__in=PlaceName.objects.filter(
                    country__isnull=False, key__startswith=within_key
                ).values("country_id")
            )
        queryset = queryset.filter(condition)

    own = names.filter(place_id=OuterRef("pk"))
    whole = own.filter(key=key)
    return (
        queryset.annotate(
            match_rank=Case(
                When(Exists(whole.filter(is_standard=True)), then=Value(0)),
                When(Exists(whole), then=Value(1)),
                When(
                    Exists(own.filter(is_standard=True, key__startswith=key)),
                    then=Value(2),
                ),
                default=Value(3),
                output_field=IntegerField(),
            )
        )
        .select_related("country")
        .order_by("match_rank", "-population", "name", "pk")[:limit]
    )


def _distance_km(
    *, latitude: float, longitude: float, place_latitude: float, place_longitude: float
) -> float:
    """Measure along the surface of the earth (haversine)."""

    lat, place_lat = math.radians(latitude), math.radians(place_latitude)
    half_lat = (place_lat - lat) / 2
    half_lng = math.radians(place_longitude - longitude) / 2
    share = (
        math.sin(half_lat) ** 2
        + math.cos(lat) * math.cos(place_lat) * math.sin(half_lng) ** 2
    )
    # Rounding can give a little more than 1 for the far side of the earth.
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, share)))


def _closest(
    places: Iterable[Place], *, latitude: float, longitude: float
) -> tuple[Place, float] | None:
    """Return the closest place that has coordinates, and how far it is."""

    distances = [
        (
            place,
            _distance_km(
                latitude=latitude,
                longitude=longitude,
                place_latitude=float(place.latitude),
                place_longitude=float(place.longitude),
            ),
        )
        for place in places
        if place.latitude is not None and place.longitude is not None
    ]
    # The larger town wins when two are equally far.
    return min(
        distances, key=lambda item: (item[1], -item[0].population), default=None
    )


def _near(*, latitude: float, longitude: float, max_km: float) -> Q:
    """Build a box that holds everything within the distance, and a little more."""

    margin = 0.001
    reach = max_km / EARTH_RADIUS_KM
    lat_reach = math.degrees(reach) + margin
    south, north = latitude - lat_reach, latitude + lat_reach
    box = Q(latitude__gte=max(south, -90.0), latitude__lte=min(north, 90.0))
    if south <= -90 or north >= 90:
        # The box holds a pole, where all longitudes meet.
        return box

    lng_reach = (
        math.degrees(math.asin(math.sin(reach) / math.cos(math.radians(latitude))))
        + margin
    )
    west, east = longitude - lng_reach, longitude + lng_reach
    # Longitude 180 and -180 are the same line, so the box can continue on the other side.
    if west < -180:
        return box & (Q(longitude__gte=west + 360) | Q(longitude__lte=east))
    if east > 180:
        return box & (Q(longitude__gte=west) | Q(longitude__lte=east - 360))
    return box & Q(longitude__gte=west, longitude__lte=east)


def place_nearest(
    *,
    country_code: str,
    latitude: float,
    longitude: float,
    max_km: float = NEAREST_TOWN_KM,
) -> Place | None:
    """Return the closest active town in the country, if one is near enough."""

    places = Place.objects.select_related("country").filter(
        _near(latitude=latitude, longitude=longitude, max_km=max_km),
        country_id=country_code,
        is_active=True,
    )
    closest = _closest(places, latitude=latitude, longitude=longitude)
    if closest is None or closest[1] > max_km:
        return None
    return closest[0]


def address_place_match(
    *, country_code: str, city: str | None, latitude: float, longitude: float
) -> tuple[Place | None, bool]:
    """Find the town of an address, always inside its country.

    Returns the town, and whether it is only the nearest one in the list. A town with
    the name of the address is not, also when several have it and the closest counts.
    """

    named = places_named(city, country_codes={country_code}) if city else []
    if len(named) == 1:
        return named[0], False
    closest = _closest(named, latitude=latitude, longitude=longitude)
    if closest is not None:
        return closest[0], False
    nearest = place_nearest(
        country_code=country_code, latitude=latitude, longitude=longitude
    )
    return nearest, nearest is not None


@dataclass(frozen=True)
class Address:
    """An address that a form can offer."""

    label: str
    venue: str | None
    street: str | None
    postcode: str | None
    state: str | None
    place: Place | None
    place_is_nearest: bool
    latitude: float | None
    longitude: float | None


def address_label(
    *, street: str | None, town: str | None, postcode: str | None, country: str | None
) -> str:
    """Write an address on one line, without the parts that are missing."""

    return ", ".join(part for part in (street, town, postcode, country) if part)


def address_search(*, text: str) -> list[Address]:
    """Find addresses for what somebody typed, each with its town in our list.

    Raises ``AddressSearchUnavailable`` when they cannot be searched now.
    """

    found = address_autocomplete(text=text)
    countries = dict(
        Country.objects.filter(
            code__in={address.country_code for address in found}
        ).values_list("code", "name")
    )
    results = []
    for address in found:
        place, is_nearest = address_place_match(
            country_code=address.country_code,
            city=address.city,
            latitude=address.latitude,
            longitude=address.longitude,
        )
        results.append(
            Address(
                label=address_label(
                    street=address.street,
                    # The real one, also when only a nearby town is in our list.
                    town=address.city or (place.name if place else None),
                    postcode=address.postcode,
                    country=countries.get(address.country_code),
                ),
                venue=address.venue,
                street=address.street,
                postcode=address.postcode,
                state=address.state,
                place=place,
                place_is_nearest=is_nearest,
                latitude=address.latitude,
                longitude=address.longitude,
            )
        )
    return results
