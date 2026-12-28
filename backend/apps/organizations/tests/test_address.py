"""Tests for the parts of an organization's address."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction
from django.forms.models import model_to_dict
from django.urls import reverse
from rest_framework.test import APIClient

from apps.organizations.models import Organization
from apps.organizations.seeds import SEED_ORGANIZATIONS, seed_organizations
from apps.organizations.tests.factories import (
    OrganizationFactory,
    organization_payload,
)
from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/organizations/"
FIELDS = ("address_street", "address_postcode", "latitude", "longitude")


@pytest.fixture
def owner() -> Any:
    return UserFactory()


@pytest.fixture
def client(owner: Any) -> APIClient:
    client = APIClient()
    client.force_authenticate(owner)
    return client


@pytest.fixture
def london() -> Any:
    return make_place("London")


@pytest.fixture
def organization(owner: Any, london: Any) -> Organization:
    return OrganizationFactory.create(
        owner=owner,
        place=london,
        physical_address="12 Mare Street\nE8 4RP",
        address_street="12 Mare Street",
        address_postcode="E8 4RP",
        latitude=Decimal("51.5361"),
        longitude=Decimal("-0.0573"),
    )


def _patch(client: APIClient, organization: Organization, **data: Any) -> Any:
    return client.patch(f"{URL}{organization.pk}/", data, format="json")


def _parts(data: Any) -> tuple[Any, ...]:
    return tuple(data[field] for field in ("physical_address", *FIELDS))


SAVED = ("12 Mare Street\nE8 4RP", "12 Mare Street", "E8 4RP", 51.5361, -0.0573)


def test_create_with_the_parts(client: APIClient, london: Any) -> None:
    payload = organization_payload()
    del payload["physical_address"]

    response = client.post(
        URL,
        {
            **payload,
            "place_id": london.pk,
            "address_street": " 12 Mare Street ",
            "address_postcode": "E8 4RP",
            "latitude": 51.5361,
            "longitude": -0.0573,
        },
        format="json",
    )

    assert response.status_code == 201, response.json()
    assert _parts(response.json()) == SAVED
    organization = Organization.objects.get()
    assert client.get(f"{URL}{organization.pk}/").json() == response.json()


def test_a_street_without_a_postcode(client: APIClient) -> None:
    payload = organization_payload(physical_address=None)

    response = client.post(
        URL, {**payload, "address_street": "Oxford Street"}, format="json"
    )

    assert _parts(response.json()) == ("Oxford Street", "Oxford Street", None, None, None)


def test_a_client_that_knows_only_the_whole_address(
    client: APIClient, organization: Organization
) -> None:
    """What the pages of the previous release send."""

    response = _patch(client, organization, physical_address="1 New Road, London")

    assert response.status_code == 200
    assert _parts(response.json()) == ("1 New Road, London", None, None, None, None)

    blank = _patch(client, organization, physical_address="")
    assert list(blank.json()["errors"]) == ["physical_address"]


def test_a_blank_whole_address_does_not_keep_the_old_parts(
    client: APIClient, organization: Organization
) -> None:
    response = _patch(client, organization, physical_address=None)

    assert list(response.json()["errors"]) == ["physical_address"]


def test_both_kinds_of_address_are_refused(
    client: APIClient, organization: Organization
) -> None:
    for part in ({"address_street": "1 New Road"}, {"address_postcode": "N1"}):
        response = _patch(client, organization, physical_address="1 New Road", **part)
        assert response.status_code == 400
        assert list(response.json()["errors"]) == ["physical_address"]


@pytest.mark.parametrize(
    ("change", "text"),
    [
        ({"address_street": "14 Mare Street"}, "14 Mare Street\nE8 4RP"),
        ({"address_postcode": "E8 1AA"}, "12 Mare Street\nE8 1AA"),
        ({"address_postcode": ""}, "12 Mare Street"),
    ],
)
def test_a_changed_part_removes_the_coordinates(
    client: APIClient, organization: Organization, change: Any, text: str
) -> None:
    data = _patch(client, organization, **change).json()

    assert data["physical_address"] == text
    assert (data["latitude"], data["longitude"]) == (None, None)


def test_a_new_town_removes_the_coordinates(
    client: APIClient, organization: Organization
) -> None:
    data = _patch(client, organization, place_id=make_place("Leeds").pk).json()

    assert _parts(data) == (*SAVED[:3], None, None)


def test_other_changes_keep_the_coordinates(
    client: APIClient, organization: Organization, london: Any
) -> None:
    data = _patch(
        client,
        organization,
        name="Another name",
        address_street="12 Mare Street ",
        address_postcode="E8 4RP",
        place_id=london.pk,
    ).json()

    assert _parts(data) == SAVED


def test_new_coordinates_come_with_the_new_address(
    client: APIClient, organization: Organization
) -> None:
    data = _patch(
        client,
        organization,
        address_street="14 Mare Street",
        latitude=51.12345678,
        longitude=0,
    ).json()

    assert (data["latitude"], data["longitude"]) == (51.123457, 0.0)

    removed = _patch(client, organization, latitude=None, longitude=None).json()
    assert (removed["latitude"], removed["longitude"]) == (None, None)


@pytest.mark.parametrize(
    ("coordinates", "field"),
    [
        ({"latitude": 51.5}, "longitude"),
        ({"longitude": 0}, "latitude"),
        ({"latitude": 91, "longitude": 0}, "latitude"),
        ({"latitude": 0, "longitude": -181}, "longitude"),
        ({"latitude": "nan", "longitude": 0}, "latitude"),
        ({"latitude": 0, "longitude": "nan"}, "longitude"),
        ({"latitude": "north", "longitude": 0}, "latitude"),
    ],
)
def test_wrong_coordinates(
    client: APIClient, organization: Organization, coordinates: Any, field: str
) -> None:
    response = _patch(client, organization, **coordinates)

    assert response.status_code == 400
    assert list(response.json()["errors"]) == [field]


@pytest.mark.parametrize(
    "change", [{"address_street": ""}, {"address_street": None, "address_postcode": ""}]
)
def test_the_street_is_required(
    client: APIClient, organization: Organization, change: Any
) -> None:
    response = _patch(client, organization, **change)

    assert list(response.json()["errors"]) == ["address_street"]


def test_a_postcode_needs_a_street(client: APIClient, owner: Any) -> None:
    old = OrganizationFactory.create(owner=owner, physical_address="1 Old Road, London")

    response = _patch(client, old, address_postcode="N1")
    assert list(response.json()["errors"]) == ["address_street"]

    # An older business keeps its one text until somebody changes it.
    data = _patch(client, old, name="Another name").json()
    assert _parts(data) == ("1 Old Road, London", None, None, None, None)


def test_online_only_has_no_address(
    client: APIClient, organization: Organization
) -> None:
    data = _patch(
        client,
        organization,
        is_online_only=True,
        address_street="1 New Road",
        latitude=1,
        longitude=1,
    ).json()

    assert _parts(data) == (None, None, None, None, None)
    assert data["place"] is None


def test_too_long_parts(client: APIClient, organization: Organization) -> None:
    response = _patch(
        client, organization, address_street="S" * 201, address_postcode="P" * 33
    )

    assert set(response.json()["errors"]) == {"address_street", "address_postcode"}


def test_lists_and_the_public_answer_do_not_have_the_parts(
    client: APIClient, organization: Organization
) -> None:
    [listed] = client.get(URL).json()["results"]
    public = APIClient().get(f"{URL}{organization.pk}/summary/").json()

    assert public["name"] == organization.name
    assert not set(FIELDS) & set(listed)
    assert not {"physical_address", *FIELDS} & set(public)


def test_the_database_refuses_half_a_position(organization: Organization) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.filter(pk=organization.pk).update(latitude=None)


def _admin_save(admin_client: Any, organization: Organization, **changes: Any) -> Any:
    data = {
        name: "" if value is None else value
        for name, value in model_to_dict(organization).items()
        if name not in ("id", "logo", "cover_image", "latitude", "longitude")
    }
    # As a browser sends it.
    data["physical_address"] = str(data["physical_address"]).replace("\n", "\r\n")
    # An empty box is not sent at all.
    del data["is_online_only"]
    response = admin_client.post(
        reverse("admin:organizations_organization_change", args=[organization.pk]),
        {**data, **changes},
    )
    organization.refresh_from_db()
    return response


def _saved(organization: Organization) -> tuple[Any, ...]:
    return tuple(
        float(value) if isinstance(value, Decimal) else value
        for value in _parts(vars(organization))
    )


def test_admin_keeps_the_address_when_something_else_changes(
    admin_client: Any, organization: Organization
) -> None:
    response = _admin_save(admin_client, organization, name="Another name")

    assert response.status_code == 302
    assert organization.name == "Another name"
    assert _saved(organization) == SAVED


def test_admin_changes_a_part_or_the_whole_address(
    admin_client: Any, organization: Organization
) -> None:
    _admin_save(admin_client, organization, address_street="14 Mare Street")
    assert _saved(organization) == (
        "14 Mare Street\nE8 4RP",
        "14 Mare Street",
        "E8 4RP",
        None,
        None,
    )

    _admin_save(admin_client, organization, physical_address="1 New Road, London")
    assert _saved(organization) == ("1 New Road, London", None, None, None, None)


def test_admin_new_town_and_online_only(
    admin_client: Any, organization: Organization
) -> None:
    _admin_save(admin_client, organization, place=make_place("Leeds").pk)
    assert _saved(organization) == (*SAVED[:3], None, None)

    _admin_save(admin_client, organization, is_online_only="on")
    assert _saved(organization) == (None, None, None, None, None)


def test_admin_refuses_two_addresses_and_a_postcode_alone(
    admin_client: Any, organization: Organization
) -> None:
    both = _admin_save(
        admin_client,
        organization,
        physical_address="1 New Road",
        address_street="2 New Road",
    )
    assert "physical_address" in both.context["adminform"].form.errors

    alone = _admin_save(admin_client, organization, address_street="")
    assert "address_street" in alone.context["adminform"].form.errors
    assert _saved(organization) == SAVED


def test_seeds_split_an_address_from_before() -> None:
    for town in ("London", "Manchester", "Bristol", "Birmingham", "Leeds"):
        make_place(town)
    users: Any = {spec.owner: UserFactory() for spec in SEED_ORGANIZATIONS}
    seed_organizations(users=users)
    kitchen = Organization.objects.get(name="Afro Kitchen Collective")
    parts = ("12 Mare Street\nE8 4RP", "12 Mare Street", "E8 4RP", None, None)
    assert _saved(kitchen) == parts

    Organization.objects.filter(pk=kitchen.pk).update(
        physical_address="12 Mare Street, London E8 4RP, United Kingdom",
        address_street=None,
        address_postcode=None,
    )
    seed_organizations(users=users)
    kitchen.refresh_from_db()
    assert _saved(kitchen) == parts
