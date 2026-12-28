"""Tests for looking up places."""

import math

import pytest
from rest_framework.exceptions import ValidationError

from apps.places.selectors import (
    address_place_match,
    is_online,
    place_nearest,
    place_search,
    places_resolve,
)
from apps.places.services import place_for_event, place_get_active
from apps.places.tests.factories import make_country, make_place

pytestmark = pytest.mark.django_db


def test_other_spellings_find_the_same_place():
    place = make_place("Copenhagen", "DK", "København", "Kobenhavn")

    for text in ("Copenhagen", "københavn", " KOBENHAVN ", "Copenhagen, Denmark"):
        match = places_resolve(text)
        assert match is not None and match.place_ids == {place.pk}
        assert match.country_codes == set()


def test_accents_are_ignored():
    place = make_place("Århus", "DK")

    match = places_resolve("arhus")
    assert match is not None and match.place_ids == {place.pk}


def test_a_country_is_found_by_code_and_other_names():
    make_country("GB", "UK", "Great Britain")

    for text in ("United Kingdom", "uk", "GB", "Great Britain"):
        match = places_resolve(text)
        assert match is not None and match.country_codes == {"GB"}
        assert match.place_ids == set()


def test_towns_that_share_a_name_all_count_until_a_country_is_given():
    england = make_place("London", "GB")
    ontario = make_place("London", "CA")

    both = places_resolve("London")
    one = places_resolve("London, Canada")

    assert both is not None and both.place_ids == {england.pk, ontario.pk}
    assert one is not None and one.place_ids == {ontario.pk}


def test_the_whole_name_must_match():
    make_place("Londonderry")

    assert places_resolve("London") is None


def test_a_name_can_be_a_town_and_a_country():
    place = make_place("Singapore", "SG")

    match = places_resolve("Singapore")
    assert match is not None
    assert match.place_ids == {place.pk}
    assert match.country_codes == {"SG"}


def test_a_standard_name_wins_over_other_names():
    bristol = make_place("Bristol")
    yorkville = make_place("Yorkville", "US", "Bristol")

    everywhere = places_resolve("Bristol")
    in_the_us = places_resolve("Bristol, United States")

    assert everywhere is not None and everywhere.place_ids == {bristol.pk}
    assert in_the_us is not None and in_the_us.place_ids == {yorkville.pk}


def test_a_country_name_wins_over_other_names_of_towns_but_a_code_does_not():
    make_country("US", "USA")
    make_place("Concord", "US", "USA")
    coded = make_place("Somewhere", "GB", "US")

    named = places_resolve("USA")
    code = places_resolve("US")

    assert named is not None and named.place_ids == set()
    assert code is not None and code.place_ids == {coded.pk}


@pytest.mark.parametrize(
    "text", ["", ",", "Leeds,", ", Denmark", "Atlantis", "Leeds, England, UK", "??"]
)
def test_unknown_text(text):
    make_place("Leeds")
    make_country("DK")

    assert places_resolve(text) is None


def test_a_town_in_another_country_is_unknown():
    make_place("Leeds")
    make_country("DK")

    assert places_resolve("Leeds, Denmark") is None


def test_hidden_places_are_not_found():
    place = make_place("Leeds", is_active=False)

    assert places_resolve("Leeds") is None
    assert not place_search(search="Leeds")
    with pytest.raises(ValidationError):
        place_get_active(place_id=place.pk)


def test_is_online():
    assert is_online(" Online ")
    assert not is_online("Leeds")


def test_place_search_lists_whole_names_first_and_then_the_largest():
    small = make_place("Bo", population=10)
    middle = make_place("Bolton", population=200)
    large = make_place("Boston", "US", population=900)

    assert list(place_search(search="bo")) == [small, large, middle]


def test_place_search_lists_standard_names_before_other_names():
    other = make_place("Richmond", "US", "Manchester", population=900)
    standard = make_place("Manchester", population=100)

    assert list(place_search(search="manch")) == [standard, other]


def test_place_search_lists_a_place_once():
    place = make_place("Copenhagen", "DK", "Copenhague", "Copenaghen")

    assert list(place_search(search="cop")) == [place]


def test_place_search_narrows_by_country_or_region():
    make_place("Springfield", "US", region="Ohio")
    illinois = make_place("Springfield", "US", region="Illinois")
    canada = make_place("Springfield", "CA")

    assert list(place_search(search="Springfield, ill")) == [illinois]
    assert list(place_search(search="spring, Cana")) == [canada]


def test_place_search_needs_two_characters_and_stops_at_ten():
    for number in range(12):
        make_place(f"Town {number}")

    assert len(place_search(search="t")) == 0
    assert len(place_search(search="town")) == 10


def test_place_for_event_uses_the_state_only_when_it_has_to():
    ohio = make_place("Springfield", "US", region="Ohio")
    make_place("Springfield", "US", region="Illinois")
    leeds = make_place("Leeds", region="England")

    def find(city, country, state):
        return place_for_event(city=city, country=country, state=state)

    assert find("springfield", "US", "ohio") == ohio
    assert find("Leeds", "United Kingdom", "West Yorkshire") == leeds
    assert find("Leeds", "United Kingdom", None) == leeds


@pytest.mark.parametrize(
    ("city", "country", "field", "message"),
    [
        ("Springfield", "United States", "location_city", "place_id"),
        ("Atlantis", "United States", "location_city", "nearest larger town"),
        ("Springfield", "Narnia", "location_country", "do not know a country"),
    ],
)
def test_place_for_event_says_what_is_wrong(city, country, field, message):
    make_place("Springfield", "US", region="Ohio")
    make_place("Springfield", "US", region="Illinois")

    with pytest.raises(ValidationError) as error:
        place_for_event(city=city, country=country, state="Texas")

    assert message in str(error.value.detail[field][0])


# One degree of latitude is 111.19 km.
KM = 1 / 111.195


def _nearest(latitude, longitude, country_code="GB", **options):
    return place_nearest(
        country_code=country_code, latitude=latitude, longitude=longitude, **options
    )


def _match(city, latitude=51.5, longitude=0.0, country_code="GB"):
    return address_place_match(
        country_code=country_code, city=city, latitude=latitude, longitude=longitude
    )


def test_the_nearest_town_wins():
    make_place("Far", latitude=51.3, longitude=0, population=9_000_000)
    near = make_place("Near", latitude=51.4, longitude=0)

    assert _nearest(51.5, 0) == near


@pytest.mark.parametrize(("km", "found"), [(49, True), (51, False)])
@pytest.mark.parametrize("latitude", [0.0, 51.5, -51.5, 70.0])
def test_a_town_counts_up_to_50_km_away(km, found, latitude):
    town = make_place("Town", latitude=latitude, longitude=10)

    north = _nearest(latitude + km * KM, 10)
    # A degree of longitude gets shorter towards the poles.
    east = _nearest(latitude, 10 + km * KM / math.cos(math.radians(latitude)))

    assert (north, east) == ((town, town) if found else (None, None))


@pytest.mark.parametrize(("town", "address"), [(179.9, -179.9), (-179.9, 179.9)])
def test_longitude_180_does_not_part_neighbours(town, address):
    taveuni = make_place("Taveuni", "FJ", latitude=-16.8, longitude=town)

    assert _nearest(-16.8, address, "FJ") == taveuni


@pytest.mark.parametrize("pole", [90, -90])
def test_every_longitude_is_near_a_pole(pole):
    station = make_place("Station", latitude=pole * 0.999, longitude=170)

    assert _nearest(pole, 0) == station
    assert _nearest(pole * 0.999, -10) == station


def test_towns_that_do_not_count_as_nearest():
    make_place("Hidden", latitude=51.5, longitude=0, is_active=False)
    make_place("Without coordinates")
    make_place("Across the border", "DK", latitude=51.5, longitude=0)
    own = make_place("Own country", latitude=51.2, longitude=0)

    assert _nearest(51.5, 0) == own
    assert _nearest(51.5, 0, max_km=10) is None


def test_the_one_town_with_the_name_wins_over_a_nearer_one():
    leeds = make_place("Leeds", "GB", "Loidis", latitude=53.8, longitude=-1.55)
    make_place("Nearer", latitude=51.5, longitude=0)

    assert _match("leeds") == (leeds, False)
    assert _match("Loidis") == (leeds, False)


def test_the_nearest_of_several_towns_with_the_name():
    make_place("Newport", latitude=51.58, longitude=-3.0, population=150_000)
    island = make_place("Newport", latitude=50.7, longitude=-1.29, population=25_000)
    make_place("Newport", "US", latitude=50.7, longitude=-1.3)
    make_place("Nearer", latitude=50.71, longitude=-1.3)

    assert _match("Newport", 50.71, -1.3) == (island, False)


def test_a_village_gets_the_nearest_town_and_says_so():
    town = make_place("Town", latitude=51.4, longitude=0)

    assert _match("Little Village") == (town, True)
    assert _match(None) == (town, True)


def test_a_hidden_town_is_not_matched_by_name():
    make_place("Leeds", latitude=51.5, longitude=0, is_active=False)

    assert _match("Leeds") == (None, False)


def test_no_town_when_the_country_is_not_known_or_nothing_is_near():
    make_place("Leeds", latitude=53.8, longitude=-1.55)

    assert _match("Little Village") == (None, False)
    assert _match("Leeds", country_code="") == (None, False)
    assert _match("Leeds", country_code="XX") == (None, False)
