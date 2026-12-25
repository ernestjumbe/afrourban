"""Tests for the town of an organization: saving it and searching by it."""

import pytest
from rest_framework.test import APIClient

from apps.organizations.models import Organization
from apps.organizations.selectors import organization_list
from apps.organizations.tests.factories import (
    OrganizationFactory,
    organization_payload,
)
from apps.places.tests.factories import make_country, make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/organizations/"


@pytest.fixture
def user():
    return UserFactory()


@pytest.fixture
def client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _names(**filters):
    return {organization.name for organization in organization_list(**filters)}


# Saving


def test_create_with_a_place(client):
    place = make_place("Leeds", region="England")

    response = client.post(
        URL, {**organization_payload(), "place_id": place.pk}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["place"] == {
        "id": place.pk,
        "name": "Leeds",
        "region": "England",
        "country": "United Kingdom",
    }


def test_create_without_a_place_still_works(client):
    response = client.post(URL, organization_payload(), format="json")

    assert response.status_code == 201
    assert response.json()["place"] is None


@pytest.mark.parametrize("hidden", [True, False])
def test_an_unknown_or_hidden_place_is_refused(client, hidden):
    place_id = make_place("Leeds", is_active=False).pk if hidden else 987654

    response = client.post(
        URL, {**organization_payload(), "place_id": place_id}, format="json"
    )

    assert response.status_code == 400
    assert "place_id" in str(response.json())
    assert not Organization.objects.exists()


def test_an_online_only_organization_has_no_place(client, user):
    place = make_place("Leeds")
    created = client.post(
        URL,
        {
            **organization_payload(is_online_only=True, physical_address=None),
            "place_id": place.pk,
        },
        format="json",
    )
    moved = OrganizationFactory(owner=user, place=place)
    updated = client.patch(f"{URL}{moved.pk}/", {"is_online_only": True}, format="json")

    assert created.json()["place"] is None
    assert updated.json()["place"] is None
    moved.refresh_from_db()
    assert moved.place is None


def test_update_changes_clears_or_keeps_the_place(client, user):
    leeds, york = make_place("Leeds"), make_place("York")
    organization = OrganizationFactory(owner=user, place=leeds)

    def patch(data):
        response = client.patch(f"{URL}{organization.pk}/", data, format="json")
        assert response.status_code == 200
        organization.refresh_from_db()
        return organization.place

    assert patch({"description": "New"}) == leeds
    assert patch({"place_id": york.pk}) == york
    assert patch({"place_id": None}) is None


def test_a_place_that_was_hidden_later_stays(client, user):
    place = make_place("Leeds")
    organization = OrganizationFactory(owner=user, place=place)
    place.is_active = False
    place.save()

    response = client.patch(
        f"{URL}{organization.pk}/",
        {"description": "New", "place_id": place.pk},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["place"]["id"] == place.pk


def test_the_public_summary_does_not_show_the_place():
    organization = OrganizationFactory(place=make_place("Leeds"))

    data = APIClient().get(f"{URL}{organization.pk}/summary/").json()

    assert "place" not in data


# Searching


def test_filter_by_town_country_or_both():
    leeds, accra = make_place("Leeds", "GB"), make_place("Accra", "GH")
    OrganizationFactory(name="A", place=leeds)
    OrganizationFactory(name="B", place=accra)

    assert _names(place="Leeds") == {"A"}
    assert _names(place="ghana") == {"B"}
    assert _names(place="Accra, Ghana") == {"B"}
    assert _names(place="") == {"A", "B"}


@pytest.mark.parametrize(
    ("address", "found"),
    [
        ("5 Call Lane, Bristol BS1 3PL", True),
        ("BRISTOL", True),
        ("Call Lane (Bristol)", True),
        ("5 Bristolton Lane, York", False),
        ("5 Call Lane, York", False),
    ],
)
def test_an_organization_with_no_place_matches_whole_words_in_its_address(
    address, found
):
    make_place("Bristol")
    OrganizationFactory(name="A", physical_address=address)

    assert _names(place="bristol") == ({"A"} if found else set())


def test_every_typed_part_must_be_in_the_address():
    make_place("London", "CA")
    OrganizationFactory(name="A", physical_address="1 High St, London, Canada")
    OrganizationFactory(name="B", physical_address="1 High St, London E1")

    assert _names(place="London, Canada") == {"A"}


def test_the_address_is_ignored_once_a_place_is_saved():
    make_place("Bristol")
    birmingham = make_place("Birmingham")
    OrganizationFactory(physical_address="1 Bristol Road", place=birmingham)

    assert _names(place="Bristol") == set()


def test_punctuation_in_a_place_name_is_not_a_pattern():
    make_place("St. Louis", "US")
    OrganizationFactory(name="A", physical_address="1 Main St, St. Louis")
    OrganizationFactory(name="B", physical_address="1 Main St, StX Louis")

    assert _names(place="St. Louis") == {"A"}


def test_online_finds_online_only_organizations():
    OrganizationFactory(name="A", is_online_only=True, physical_address=None)
    OrganizationFactory(name="B")

    assert _names(place="Online") == {"A"}


def test_words_match_the_saved_town_and_country():
    OrganizationFactory(name="Barbers", place=make_place("Accra", "GH"))
    OrganizationFactory(name="Barbers too", place=make_place("Leeds"))

    assert _names(search="barbers in accra") == {"Barbers"}
    assert _names(search="kingdom") == {"Barbers too"}


def test_an_unknown_place_is_an_error(client):
    response = client.get(URL, {"place": "Atlantis"})

    assert response.status_code == 400
    assert "place" in str(response.json())


def test_the_list_takes_the_same_queries_for_any_number(
    client, django_assert_num_queries
):
    make_country("GB")
    for number in range(4):
        OrganizationFactory(place=make_place(f"Town {number}"))

    # Town, country, count and rows.
    with django_assert_num_queries(4):
        response = client.get(URL, {"place": "GB"})
    assert response.json()["count"] == 4


def test_the_places_list(client):
    leeds = make_place("Leeds")
    OrganizationFactory(place=leeds)
    OrganizationFactory(place=leeds)
    OrganizationFactory(place=make_place("Accra", "GH"))
    make_place("York")

    response = client.get(f"{URL}places/")

    assert response.json() == {
        "results": [
            {"country": "Ghana", "city": "Accra"},
            {"country": "United Kingdom", "city": "Leeds"},
        ]
    }
    assert APIClient().get(f"{URL}places/").status_code == 401
