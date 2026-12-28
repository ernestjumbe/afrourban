"""Tests for building and loading the list of places."""

import gzip
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command

from apps import places
from apps.common.timezones import known_timezones
from apps.places.management.commands.places_build_data import (
    build_records,
    write_records,
)
from apps.places.models import Country, Place, PlaceName
from apps.places.selectors import places_resolve

pytestmark = pytest.mark.django_db

UK = ["country", "GB", "GBR", "United Kingdom", ["GB", "UK"]]
UK_SPOT = ["Europe/London", 53.79648, -1.54785]
LEEDS = ["place", 1, "Leeds", "England", "GB", 500, *UK_SPOT, ["Loidis"]]
YORK = ["place", 2, "York", "England", "GB", 200, *UK_SPOT, []]


@pytest.fixture
def load(tmp_path, settings):
    settings.PLACES_DATA_FILE = tmp_path / "places.jsonl.gz"

    def _load(version, *records):
        write_records(settings.PLACES_DATA_FILE, version=version, records=list(records))
        out = io.StringIO()
        call_command("places_load", stdout=out)
        return out.getvalue()

    return _load


def test_the_sample_loads_and_covers_the_towns_that_tests_use():
    call_command("places_load", stdout=io.StringIO())

    for text in ("London, UK", "Manchester", "København", "Aarhus", "Accra, Ghana"):
        assert places_resolve(text) is not None, text


def test_the_same_version_is_loaded_once(load):
    load("1", UK, LEEDS)
    PlaceName.objects.all().delete()

    assert "up to date" in load("1", UK, LEEDS)
    assert not PlaceName.objects.exists()


def test_a_newer_version_updates_adds_and_hides(load):
    load("1", UK, LEEDS, YORK)
    ids = set(Place.objects.values_list("pk", flat=True))

    leeds = ["place", 1, "Leeds", "Yorkshire", "GB", 501, *UK_SPOT, ["Leodis"]]
    hull = ["place", 3, "Hull", "England", "GB", 300, *UK_SPOT, []]
    assert "1 are no longer" in load("2", UK, leeds, hull)

    place = Place.objects.get(geoname_id=1)
    assert (place.region, place.population, place.pk in ids) == ("Yorkshire", 501, True)
    assert places_resolve("Loidis") is None
    assert places_resolve("Leodis") is not None
    assert places_resolve("Hull") is not None
    assert not Place.objects.get(geoname_id=2).is_active
    assert places_resolve("York") is None


def test_the_time_zone_and_coordinates_are_loaded_and_updated(load):
    load("1", UK, LEEDS)
    lagos = [*LEEDS[:6], "Africa/Lagos", 6.45407, 3.39467, []]

    leeds = Place.objects.get()
    assert (leeds.timezone, leeds.latitude, leeds.longitude) == (
        "Europe/London",
        Decimal("53.79648"),
        Decimal("-1.54785"),
    )

    load("2", UK, lagos)

    leeds.refresh_from_db()
    assert (leeds.timezone, leeds.latitude) == ("Africa/Lagos", Decimal("6.45407"))


def test_every_town_in_the_real_list_has_a_time_zone_that_we_know():
    path = Path(places.__file__).parent / "data" / "places.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as file:
        next(file)
        records = [json.loads(line) for line in file]

    towns = [record for record in records if record[0] == "place"]
    assert {town[6] for town in towns} <= known_timezones()
    assert all(-90 <= town[7] <= 90 and -180 <= town[8] <= 180 for town in towns)


def test_what_staff_did_is_kept(load):
    load("1", UK, LEEDS, YORK)
    Place.objects.filter(geoname_id=2).update(is_active=False)
    leeds = Place.objects.get(geoname_id=1)
    PlaceName.objects.create(place=leeds, name="Leodis")
    PlaceName.objects.create(country_id="GB", name="Blighty")
    otley = Place.objects.create(
        name="Otley", country_id="GB", timezone="Europe/London"
    )
    PlaceName.objects.create(place=otley, name="Otley", is_standard=True)

    # The newer list now has the name that staff added.
    load("2", UK, [*LEEDS[:-1], ["Leodis"]], YORK)

    assert not Place.objects.get(geoname_id=2).is_active
    leodis = places_resolve("Leodis")
    assert leodis is not None and leodis.place_ids == {leeds.pk}
    assert places_resolve("Blighty") is not None
    assert places_resolve("Otley") is not None
    otley.refresh_from_db()
    assert otley.timezone == "Europe/London"


def _city(geoname_id, name, code, country, first, second, names=""):
    row = [str(geoname_id), name, name, names, "51.5", "-0.12574", "P", code, country, ""]
    return "\t".join([*row, first, second, "", "", "1000", "", "", "Europe/London", ""])


def test_building_drops_districts_old_countries_and_repeated_names():
    cities = "\n".join(
        [
            _city(2643743, "London", "PPLC", "GB", "ENG", "GLA", "LONDON,Londres"),
            _city(10, "Islington", "PPLA3", "GB", "ENG", "GLA"),
            _city(11, "Brixton", "PPLX", "GB", "ENG", "XXX"),
            _city(12, "Leeds", "PPL", "GB", "ENG", "D3", "x" * 201),
            _city(13, "Belgrade", "PPLC", "CS", "00", ""),
        ]
    )
    countries = "\n".join(
        [
            "#ISO\tISO3",
            "GB\tGBR\t826\tUK\tUnited Kingdom",
            "CS\tSCG\t891\tYI\tSerbia and Montenegro",
        ]
    )

    records = build_records(
        cities=cities,
        countries=countries,
        regions="GB.ENG\tEngland\tEngland\t1",
        country_names={"GB": ["UK"]},
    )

    assert records == [
        ["country", "GB", "GBR", "United Kingdom", ["GB", "GBR", "UK"]],
        ["place", 12, "Leeds", "England", "GB", 1000, "Europe/London", 51.5, -0.12574, []],
        [
            *["place", 2643743, "London", "England", "GB", 1000],
            *["Europe/London", 51.5, -0.12574, ["Londres"]],
        ],
    ]


def test_the_same_input_gives_the_same_file(tmp_path):
    first, second = tmp_path / "a.gz", tmp_path / "b.gz"
    write_records(first, version="1", records=[LEEDS])
    write_records(second, version="1", records=[LEEDS])

    assert first.read_bytes() == second.read_bytes()


def test_the_extra_country_names_belong_to_countries_in_the_list():
    call_command("places_load", stdout=io.StringIO())
    path = settings.PLACES_DATA_FILE.parents[2] / "data" / "country_names.json"

    codes = set(json.loads(path.read_text()))
    assert codes <= set(Country.objects.values_list("code", flat=True))
