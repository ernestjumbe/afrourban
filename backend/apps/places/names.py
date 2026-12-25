"""How place names are compared."""

from __future__ import annotations

import unicodedata

MAX_KEY_LENGTH = 200


def normalize_place_name(name: str) -> str:
    """Return the form of a name that lookups compare.

    Lower case, no accents, and one space for anything that is not part of a word,
    so "St. Louis" and "st louis" are equal. This runs in Python for stored and for
    typed names, so SQLite and PostgreSQL give the same answers.
    """

    characters = []
    for character in unicodedata.normalize("NFKD", name).casefold():
        if unicodedata.combining(character):
            continue
        # Vowel signs in scripts such as Devanagari and Thai are marks, not letters.
        is_part_of_word = character.isalnum() or unicodedata.category(
            character
        ).startswith("M")
        characters.append(character if is_part_of_word else " ")
    # Put decomposed letters, such as Korean syllables, back together.
    return " ".join(unicodedata.normalize("NFKC", "".join(characters)).split())
