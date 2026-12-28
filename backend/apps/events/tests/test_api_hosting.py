"""API tests for what a host needs: their events, `is_mine` and earlier addresses."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, cast

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.models import Event
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
    OrganizationEventFactory,
    personal_event_payload,
)
from apps.organizations.models import Organization
from apps.organizations.tests.factories import OrganizationFactory
from apps.places.models import Place
from apps.places.tests.factories import make_place
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

EVENTS = "/api/v1/events/"
MINE = f"{EVENTS}mine/"
ADDRESSES = f"{EVENTS}addresses/"


@pytest.fixture
def user() -> CustomUser:
    return cast("CustomUser", UserFactory())


def client_for(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def client(user: CustomUser) -> APIClient:
    return client_for(user)


def make_event(
    user: CustomUser, place: Place, street: str | None, **fields: Any
) -> Event:
    return cast(
        "Event",
        EventFactory(owner=user, place=place, location_street=street, **fields),
    )


def updated(item: Event | Organization, days_ago: int) -> None:
    """Change when it was saved last. `save()` always says now."""

    type(item).objects.filter(pk=item.pk).update(  # type: ignore[attr-defined]
        updated_at=timezone.now() - timedelta(days=days_ago)
    )


def addresses(client: APIClient) -> list[dict[str, Any]]:
    response = client.get(ADDRESSES)
    assert response.status_code == 200
    assert response.json()["available"] is True
    return cast("list[dict[str, Any]]", response.json()["results"])


@pytest.mark.parametrize("url", [MINE, ADDRESSES])
def test_requires_authentication(url):
    assert APIClient().get(url).status_code == 401


# The events that somebody hosts


def test_lists_own_events_and_those_of_own_businesses(client, user):
    soon = timezone.now() + timedelta(days=1)
    business = OrganizationFactory(owner=user)
    second = OrganizationEventFactory(
        organization=business, start_at=soon + timedelta(days=1)
    )
    first = EventFactory(owner=user, start_at=soon)
    past = EventFactory(owner=user, start_at=soon - timedelta(days=9))
    EventFactory(start_at=soon)
    OrganizationEventFactory(start_at=soon)
    EventBookmarkFactory(user=user, event=first)

    page = client.get(MINE, {"page_size": 1}).json()
    after = client.get(page["next"]).json()
    ended = client.get(MINE, {"when": "past"}).json()

    assert (page["count"], page["previous"], after["next"]) == (2, None, None)
    assert [item["id"] for item in page["results"]] == [first.pk]
    assert [item["id"] for item in after["results"]] == [second.pk]
    assert [item["id"] for item in ended["results"]] == [past.pk]
    # The same form as every other full event.
    assert page["results"][0] == client.get(f"{EVENTS}{first.pk}/").json()
    assert page["results"][0]["is_bookmarked"] is True


def test_staff_see_only_the_events_they_host(user):
    EventFactory(start_at=timezone.now() + timedelta(days=1))

    assert client_for(UserFactory(is_staff=True)).get(MINE).json()["count"] == 0


@pytest.mark.parametrize("params", [{"when": "someday"}, {"page": 0}])
def test_rejects_unknown_list_parameters(client, params):
    assert client.get(MINE, params).status_code == 400


# Whose event it is


def test_is_mine_for_the_owner_and_the_owner_of_the_business_only(user):
    soon = timezone.now() + timedelta(days=1)
    personal = EventFactory(owner=user, start_at=soon)
    business = OrganizationEventFactory(
        organization=OrganizationFactory(owner=user), start_at=soon
    )
    viewers = {
        user: True,
        UserFactory(): False,
        UserFactory(is_staff=True): False,
        UserFactory(is_staff=True, is_superuser=True): False,
    }

    for viewer, expected in viewers.items():
        client = client_for(viewer)
        for event in (personal, business):
            detail = client.get(f"{EVENTS}{event.pk}/").json()
            assert detail["is_mine"] is expected
        listed = client.get(EVENTS).json()["results"]
        assert [item["is_mine"] for item in listed] == [expected, expected]


def test_is_mine_after_creating_and_changing(client, user):
    created = client.post(EVENTS, personal_event_payload(), format="json").json()
    url = f"{EVENTS}{created['id']}/"
    staff = client_for(UserFactory(is_staff=True))

    assert created["is_mine"] is True
    assert client.patch(url, {"title": "New"}, format="json").json()["is_mine"] is True
    # Staff may change it, but it is still not theirs.
    assert staff.patch(url, {"title": "Old"}, format="json").json()["is_mine"] is False


def test_is_mine_in_bookmarks(client, user):
    soon = timezone.now() + timedelta(days=1)
    for event in (EventFactory(owner=user, start_at=soon), EventFactory(start_at=soon)):
        EventBookmarkFactory(user=user, event=event)

    results = client.get(f"{EVENTS}bookmarks/").json()["results"]

    assert [item["is_mine"] for item in results] == [True, False]


# Addresses from before


def test_address_of_an_event_and_of_a_business(client, user, copenhagen):
    event = make_event(
        user,
        copenhagen,
        "Istedgade 12",
        location_venue="Vega",
        location_postcode="1650",
        latitude="55.670000",
        longitude="12.550000",
    )
    business = OrganizationFactory(
        owner=user,
        name="Mama Put",
        place=copenhagen,
        address_street="Nørrebrogade 1",
        address_postcode="2200",
    )
    updated(business, 1)

    place = client.get(f"{EVENTS}{event.pk}/").json()["location"]["place"]
    assert addresses(client) == [
        {
            "label": "Istedgade 12, Copenhagen, 1650, Denmark",
            "venue": "Vega",
            "street": "Istedgade 12",
            "postcode": "1650",
            "state": "Capital Region",
            "place": place,
            "place_is_nearest": False,
            "latitude": 55.67,
            "longitude": 12.55,
        },
        {
            "label": "Nørrebrogade 1, Copenhagen, 2200, Denmark",
            "venue": "Mama Put",
            "street": "Nørrebrogade 1",
            "postcode": "2200",
            "state": None,
            "place": place,
            "place_is_nearest": False,
            "latitude": None,
            "longitude": None,
        },
    ]


def test_a_business_without_a_separate_street_uses_its_old_address(
    client, user, copenhagen
):
    OrganizationFactory(
        owner=user,
        place=copenhagen,
        address_street="",
        physical_address=" 1 Long Road \r\n\r\nBuilding B\n" + "x" * 300,
    )

    street = addresses(client)[0]["street"]

    assert street.startswith("1 Long Road, Building B, xxx")
    assert len(street) == 200


def test_nobody_gets_the_addresses_of_somebody_else(copenhagen):
    owner = UserFactory()
    make_event(owner, copenhagen, "Secret Street 1")
    business = OrganizationFactory(owner=owner, place=copenhagen)
    OrganizationEventFactory(organization=business, place=copenhagen)

    for viewer in (
        UserFactory(),
        UserFactory(is_staff=True),
        UserFactory(is_staff=True, is_superuser=True),
    ):
        assert addresses(client_for(viewer)) == []


def test_leaves_out_what_is_online_or_cannot_be_saved_again(client, user, copenhagen):
    hidden = make_place("Old Town", "GB", is_active=False)
    make_event(user, hidden, "Hidden Street 1")
    OrganizationFactory(owner=user, place=hidden)
    OrganizationFactory(owner=user, is_online_only=True, place=copenhagen)
    OrganizationFactory(owner=user, place=None)
    EventFactory(owner=user, place=None)
    EventFactory(
        owner=user,
        location_type="web",
        location_web_url="https://example.com/live",
        location_country=None,
        location_state=None,
        location_city=None,
        location_postcode=None,
    )

    assert addresses(client) == []


def test_the_same_address_appears_once_and_coordinates_win(client, user, copenhagen):
    newest = make_event(user, copenhagen, "Istedgade  12", location_venue="VEGA")
    same = make_event(
        user,
        copenhagen,
        " istedgade 12",
        location_venue="Vega",
        latitude="55.670000",
        longitude="12.550000",
    )
    between = make_event(user, copenhagen, "Vesterbrogade 3")
    leeds = make_place("Leeds", "GB")
    other_town = make_event(user, leeds, "Istedgade 12", location_venue="Vega")
    for days, event in enumerate((newest, between, same, other_town)):
        updated(event, days)

    found = addresses(client)

    # In the place of the latest one, with the coordinates of the other.
    assert [(item["venue"], item["latitude"]) for item in found] == [
        ("Vega", 55.67),
        (None, None),
        ("Vega", None),
    ]
    assert found[2]["place"]["name"] == "Leeds"


def test_latest_first_and_five_at_most(client, user, copenhagen):
    for number in range(12):
        updated(make_event(user, copenhagen, f"Street {number}"), number)
    business = OrganizationFactory(
        owner=user, place=copenhagen, address_street="Between 1"
    )
    Organization.objects.filter(pk=business.pk).update(
        updated_at=timezone.now() - timedelta(days=1, hours=12)
    )

    streets = [item["street"] for item in addresses(client)]

    assert streets == ["Street 0", "Street 1", "Between 1", "Street 2", "Street 3"]


def test_leaves_out_events_with_only_a_town_or_postcode(client, user, copenhagen):
    make_event(user, copenhagen, None, location_venue=None)
    make_event(user, copenhagen, None, location_venue=None, location_postcode="1650")
    make_event(user, copenhagen, None, location_venue="Vega")

    assert [item["venue"] for item in addresses(client)] == ["Vega"]


@pytest.mark.parametrize("url", [MINE, ADDRESSES])
def test_query_count_does_not_grow(client, user, copenhagen, url):
    soon = timezone.now() + timedelta(days=1)

    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert client.get(url).status_code == 200
        return len(captured)

    business = OrganizationFactory(owner=user, place=copenhagen)
    make_event(user, copenhagen, "Street", start_at=soon)
    before = queries()
    for number in range(25):
        make_event(user, copenhagen, f"Street {number}", start_at=soon)
        OrganizationEventFactory(
            organization=business, place=copenhagen, start_at=soon
        )

    assert queries() == before == 2
