"""How every list reads the words that a member searches for."""

from __future__ import annotations

# Words that say nothing about what is searched for, as in "barber in Leeds".
_SKIPPED_WORDS = {"&", "and", "in", "of", "the"}
_MAX_WORDS = 10
_MIN_LABEL_WORD_LENGTH = 3


def search_words(search: str) -> list[str]:
    """Split a search into the words that must all match, at most ten.

    A search made only of skipped words still uses them.
    """

    words = search.split()
    kept = [word for word in words if word.casefold() not in _SKIPPED_WORDS]
    return (kept or words)[:_MAX_WORDS]


def label_has_word(label: str, word: str) -> bool:
    """Tell whether a word of the label starts with the searched word.

    So "art" is not a "Bar". A final "s" does not count: "barbers" finds "Barber".
    """

    stem = word.casefold().removesuffix("s")
    if len(stem) < _MIN_LABEL_WORD_LENGTH:
        return False
    return any(part.startswith(stem) for part in label.casefold().split())
