"""Fixtures for the events tests."""

import pytest

from apps.places.models import Place
from apps.places.tests.factories import make_place


@pytest.fixture(autouse=True)
def copenhagen(db) -> Place:
    """The town in the test payloads: an event's town must be in the standard list."""

    return make_place(
        "Copenhagen",
        "DK",
        "København",
        "Kobenhavn",
        region="Capital Region",
        timezone="Europe/Copenhagen",
    )
