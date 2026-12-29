"""Factories for places."""

from __future__ import annotations

from apps.places.models import Country, Place, PlaceName, Region

# Name of each country that tests use, by its two-letter code.
COUNTRIES = {
    "AO": "Angola",
    "CA": "Canada",
    "DK": "Denmark",
    "FJ": "Fiji",
    "GB": "United Kingdom",
    "GH": "Ghana",
    "NG": "Nigeria",
    "SG": "Singapore",
    "US": "United States",
}


def make_region(code: str, name: str, parent: Region | None = None) -> Region:
    """Return the region, creating it when needed."""

    region, _ = Region.objects.get_or_create(
        code=code, defaults={"name": name, "parent": parent}
    )
    return region


def make_country(code: str, *names: str) -> Country:
    """Return the country, with its standard name, code and the given names."""

    country, _ = Country.objects.get_or_create(
        code=code, defaults={"name": COUNTRIES[code]}
    )
    for name in (country.name, code, *names):
        PlaceName.objects.get_or_create(
            country=country,
            name=name,
            defaults={"is_standard": name == country.name, "is_custom": False},
        )
    return country


def make_place(
    name: str,
    country: str = "GB",
    *names: str,
    region: str = "",
    population: int = 100_000,
    is_active: bool = True,
    timezone: str = "Europe/London",
    latitude: float | None = None,
    longitude: float | None = None,
) -> Place:
    """Create a place with its standard name and other names."""

    place = Place.objects.create(
        name=name,
        region=region,
        country=make_country(country),
        population=population,
        is_active=is_active,
        timezone=timezone,
        latitude=latitude,
        longitude=longitude,
    )
    for other in (name, *names):
        PlaceName.objects.create(
            place=place, name=other, is_standard=other == name, is_custom=False
        )
    return place
