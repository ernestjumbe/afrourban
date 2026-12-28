"""Tests for adding places and names in Django admin."""

import pytest
from django.urls import reverse

from apps.places.models import Place
from apps.places.selectors import places_resolve
from apps.places.tests.factories import make_country, make_place

pytestmark = pytest.mark.django_db


def _names(*names):
    """Form data for the inline that adds names."""

    data = {
        "names-TOTAL_FORMS": str(len(names)),
        "names-INITIAL_FORMS": "0",
        "names-MIN_NUM_FORMS": "0",
        "names-MAX_NUM_FORMS": "1000",
    }
    for index, name in enumerate(names):
        data[f"names-{index}-name"] = name
    return data


def _place_data(name, *names):
    return {
        "name": name,
        "region": "",
        "country": "GB",
        "timezone": "Europe/London",
        "population": "5",
        "is_active": "on",
        **_names(*names),
    }


def test_staff_can_add_a_place_with_other_names(admin_client):
    make_country("GB")

    response = admin_client.post(
        reverse("admin:places_place_add"), _place_data("Otley", "Othelai")
    )

    assert response.status_code == 302
    place = Place.objects.get(name="Otley")
    for text in ("otley", "Othelai"):
        match = places_resolve(text)
        assert match is not None and match.place_ids == {place.pk}


@pytest.mark.parametrize("name", ["", "Europe/Otley", "europe/london"])
def test_a_place_needs_a_time_zone_that_we_know(admin_client, name):
    make_country("GB")

    response = admin_client.post(
        reverse("admin:places_place_add"), {**_place_data("Otley"), "timezone": name}
    )

    assert response.status_code == 200
    assert not Place.objects.exists()


def test_renaming_a_staff_place_moves_its_standard_name(admin_client):
    make_country("GB")
    admin_client.post(reverse("admin:places_place_add"), _place_data("Otly"))
    place = Place.objects.get(name="Otly")

    response = admin_client.post(
        reverse("admin:places_place_change", args=[place.pk]), _place_data("Otley")
    )

    assert response.status_code == 302
    assert places_resolve("Otly") is None
    assert places_resolve("Otley") is not None


@pytest.mark.parametrize(
    ("name", "names"), [("!!", []), ("Otley", ["??"]), ("Otley", ["Ötly", "otly"])]
)
def test_names_that_cannot_work_are_refused(admin_client, name, names):
    make_country("GB")

    response = admin_client.post(
        reverse("admin:places_place_add"), _place_data(name, *names)
    )

    assert response.status_code == 200
    assert not Place.objects.exists()


def test_a_loaded_place_can_only_be_hidden_or_given_names(admin_client):
    place = make_place("Leeds")
    Place.objects.filter(pk=place.pk).update(geoname_id=1)

    response = admin_client.post(
        reverse("admin:places_place_change", args=[place.pk]),
        {"name": "Changed", "timezone": "UTC", "is_active": "on", **_names("Loidis")},
    )

    assert response.status_code == 302
    place.refresh_from_db()
    assert (place.name, place.timezone) == ("Leeds", "Europe/London")
    assert places_resolve("Loidis") is not None


def test_staff_can_add_a_name_to_a_country(admin_client):
    make_country("GB")

    response = admin_client.post(
        reverse("admin:places_country_change", args=["GB"]), _names("Blighty")
    )

    assert response.status_code == 302
    match = places_resolve("blighty")
    assert match is not None and match.country_codes == {"GB"}


@pytest.mark.parametrize("model", ["place", "country"])
def test_the_lists_open_and_search(admin_client, model):
    make_place("Leeds")

    response = admin_client.get(
        reverse(f"admin:places_{model}_changelist"), {"q": "united"}
    )

    assert response.status_code == 200
