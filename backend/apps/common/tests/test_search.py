"""Tests for the shared search helpers."""

import pytest

from apps.common.search import label_has_word, search_words


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("barber in Leeds", ["barber", "Leeds"]),
        ("  Food & drink ", ["Food", "drink"]),
        ("the", ["the"]),
        ("", []),
        ("a b c d e f g h i j k l", list("abcdefghij")),
    ],
)
def test_search_words(search, expected):
    assert search_words(search) == expected


@pytest.mark.parametrize(
    ("label", "word", "expected"),
    [
        ("Hair Salon", "salons", True),
        ("Barber", "BARB", True),
        ("Bar", "art", False),
        ("Bar", "ba", False),
    ],
)
def test_label_has_word(label, word, expected):
    assert label_has_word(label, word) is expected
