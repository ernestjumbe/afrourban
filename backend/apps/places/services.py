"""Services that turn what people save into places from the standard list."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.places.models import Country, Place, Region
from apps.places.names import normalize_place_name
from apps.places.selectors import country_codes_named, places_named

REGIONS_FILE = Path(__file__).parent / "data" / "regions.json"

UNKNOWN_PLACE_ERROR = "This place is not in our list."
UNKNOWN_COUNTRY_ERROR = "We do not know a country with this name."
UNKNOWN_TOWN_ERROR = (
    "This town is not in our list. Use the nearest larger town; the venue and "
    "street keep the exact address."
)
AMBIGUOUS_TOWN_ERROR = (
    "Several towns in this country have this name. Send the place_id of the right one."
)
COORDINATES_PAIR_ERROR = "Send both the latitude and the longitude, or neither."
COORDINATES_RANGE_ERROR = "This is not a place on earth."


@transaction.atomic
def regions_load() -> None:
    """Add and update the committed regions, and put each country in its region.

    Never deletes a region, because quizzes may use it.
    """

    records = json.loads(REGIONS_FILE.read_text(encoding="utf-8"))
    # A parent stands before its parts in the file.
    Region.objects.bulk_create(
        [
            Region(
                code=record["code"], name=record["name"], parent_id=record["parent"]
            )
            for record in records
        ],
        update_conflicts=True,
        unique_fields=["code"],
        update_fields=["name", "parent"],
    )
    for record in records:
        Country.objects.filter(code__in=record["countries"]).update(
            region_id=record["code"]
        )


def coordinates_validate(
    *, latitude: float | None, longitude: float | None
) -> tuple[Decimal | None, Decimal | None]:
    """Return the coordinates of an address as they are stored, or two empty ones."""

    if latitude is None and longitude is None:
        return None, None
    if latitude is None or longitude is None:
        missing = "latitude" if latitude is None else "longitude"
        raise ValidationError({missing: [COORDINATES_PAIR_ERROR]})
    for name, value, limit in (("latitude", latitude, 90), ("longitude", longitude, 180)):
        # Also true for NaN, which a string in a request can become.
        if not abs(value) <= limit:
            raise ValidationError({name: [COORDINATES_RANGE_ERROR]})
    exact = Decimal("0.000001")
    return (
        Decimal(str(latitude)).quantize(exact),
        Decimal(str(longitude)).quantize(exact),
    )


def place_get_active(*, place_id: int, error_field: str = "place_id") -> Place:
    """Return a place that content may use, or raise a validation error."""

    place = (
        Place.objects.select_related("country")
        .filter(pk=place_id, is_active=True)
        .first()
    )
    if place is None:
        raise ValidationError({error_field: [UNKNOWN_PLACE_ERROR]})
    return place


def place_for_event(*, city: str, country: str, state: str | None) -> Place:
    """Find the one place an event's address means.

    The state decides only when several towns in the country share the name.
    """

    codes = country_codes_named(country)
    if not codes:
        raise ValidationError({"location_country": [UNKNOWN_COUNTRY_ERROR]})

    places = places_named(city, country_codes=codes)
    if not places:
        raise ValidationError({"location_city": [UNKNOWN_TOWN_ERROR]})

    if len(places) > 1 and state:
        region = normalize_place_name(state)
        places = [
            place for place in places if normalize_place_name(place.region) == region
        ]
    if len(places) != 1:
        raise ValidationError({"location_city": [AMBIGUOUS_TOWN_ERROR]})
    return places[0]
