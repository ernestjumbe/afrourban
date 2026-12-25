"""Selectors for the standard list of place names."""

from __future__ import annotations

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

from apps.places.models import Place, PlaceName
from apps.places.names import MAX_KEY_LENGTH, normalize_place_name

# What people type to find things that happen online. Not a place in the list, so
# list selectors check for it before they call `places_resolve`.
ONLINE = "online"
MIN_SEARCH_LENGTH = 2
SEARCH_LIMIT = 10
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
