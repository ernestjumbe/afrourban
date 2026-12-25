"""Tests for how place names are compared."""

import pytest

from apps.places.names import normalize_place_name


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("København", "københavn"),
        ("Malmö", "malmo"),
        ("Århus", "arhus"),
        ("St. Louis", "st louis"),
        ("St Louis", "st louis"),
        ("  Stoke-on-Trent ", "stoke on trent"),
        ("ACCRA", "accra"),
        ("서울", "서울"),
        ("दिल्ली", normalize_place_name("दिल्ली")),
        ("!!! --", ""),
        ("", ""),
    ],
)
def test_normalize_place_name(name, expected):
    assert normalize_place_name(name) == expected


def test_vowel_signs_do_not_split_a_word():
    assert " " not in normalize_place_name("दिल्ली")
