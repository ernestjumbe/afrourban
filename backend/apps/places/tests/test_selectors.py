"""Tests for looking up places."""

import pytest
from rest_framework.exceptions import ValidationError

from apps.places.selectors import is_online, place_search, places_resolve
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
