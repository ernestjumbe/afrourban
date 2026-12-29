"""Tests for the regions of the world and the countries in them."""

import gzip
import io
import json
from pathlib import Path

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps import places
from apps.places.models import Country, Region
from apps.places.selectors import region_codes_within
from apps.places.services import regions_load
from apps.places.tests.factories import make_country, make_region

pytestmark = pytest.mark.django_db

DATA = Path(places.__file__).parent / "data"


def _records():
    return json.loads((DATA / "regions.json").read_text(encoding="utf-8"))


def _state():
    return (
        set(Region.objects.values_list("code", "name", "parent_id")),
        set(Country.objects.values_list("code", "region_id")),
    )


def test_every_country_in_the_real_list_has_exactly_one_region():
    with gzip.open(DATA / "places.jsonl.gz", "rt", encoding="utf-8") as file:
        next(file)
        rows = (json.loads(line) for line in file)
        countries = sorted(row[1] for row in rows if row[0] == "country")

    listed = sorted(code for record in _records() for code in record["countries"])
    assert listed == countries


def test_every_parent_stands_before_its_parts():
    seen = set()
    for record in _records():
        assert record["parent"] is None or record["parent"] in seen, record["code"]
        assert record["code"] not in seen
        seen.add(record["code"])


def test_loading_twice_changes_nothing():
    call_command("places_load", stdout=io.StringIO())
    before = _state()

    regions_load()

    assert _state() == before
    assert not Country.objects.filter(region__isnull=True).exists()


def test_regions_load_when_places_are_already_up_to_date():
    call_command("places_load", stdout=io.StringIO())
    Country.objects.update(region=None)
    Region.objects.update(parent=None)
    Region.objects.all().delete()

    out = io.StringIO()
    call_command("places_load", stdout=out)

    assert "up to date" in out.getvalue()
    assert Country.objects.get(code="GH").region_id == "west-africa"


def test_loading_corrects_a_region_skips_missing_countries_and_deletes_nothing():
    make_region("africa", "Wrong")
    make_region("old-region", "Old region")
    make_country("GH")

    regions_load()

    assert Region.objects.get(code="africa").name == "Africa"
    assert Region.objects.filter(code="old-region").exists()
    assert list(Country.objects.values_list("code", "region_id")) == [
        ("GH", "west-africa")
    ]


def test_a_region_holds_everything_below_it():
    regions_load()

    africa = region_codes_within(code="africa")
    assert {"africa", "west-africa", "southern-africa"} <= africa
    assert "caribbean" not in africa
    assert "caribbean" in region_codes_within(code="americas")
    assert region_codes_within(code="west-africa") == {"west-africa"}
    assert region_codes_within(code="atlantis") == set()


def test_a_region_code_can_never_look_like_a_country_code():
    with pytest.raises(IntegrityError), transaction.atomic():
        make_region("gh", "Too short")


def test_staff_can_read_regions_but_not_change_them(admin_client):
    regions_load()
    make_country("GH")

    page = reverse("admin:places_region_change", args=["africa"])
    assert admin_client.get(page).status_code == 200
    assert admin_client.post(page, {"name": "X"}).status_code == 403
    assert admin_client.get(reverse("admin:places_region_add")).status_code == 403
    country = reverse("admin:places_country_change", args=["GH"])
    assert admin_client.get(country).status_code == 200
    assert admin_client.get(reverse("admin:places_country_changelist")).status_code == 200
