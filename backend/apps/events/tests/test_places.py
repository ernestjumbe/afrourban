"""Tests for the town of an event, and for searching by words, place and date."""

import io
from datetime import UTC, date, datetime, timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.events.models import Event
from apps.events.selectors import event_list
from apps.events.services import event_create, event_update
from apps.events.tests.factories import EventFactory, OrganizationEventFactory
from apps.organizations.tests.factories import OrganizationFactory
from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/events/"


def _create(**location):
    start = timezone.now() + timedelta(days=1)
    return event_create(
        owner=UserFactory(),
        title="Night",
        description="Music.",
        start_at=start,
        end_at=start + timedelta(hours=2),
        location={"type": "physical", "postcode": "1", **location},
    )


# Saving


def test_the_standard_names_are_saved(copenhagen):
    event = _create(city="kobenhavn", country="dk", state="Hovedstaden")

    assert event.place == copenhagen
    assert (event.location_city, event.location_country) == ("Copenhagen", "Denmark")
    assert event.location_state == "Hovedstaden"


def test_an_unknown_town_is_refused():
    with pytest.raises(ValidationError) as error:
        _create(city="Atlantis", country="Denmark", state="Sea")

    assert "nearest larger town" in str(error.value.detail["location_city"])


def test_a_shared_name_needs_the_state_or_a_place_id():
    ohio = make_place("Springfield", "US", region="Ohio")
    illinois = make_place("Springfield", "US", region="Illinois")
    names = {"city": "Springfield", "country": "United States"}

    assert _create(**names, state="Ohio").place == ohio
    with pytest.raises(ValidationError) as error:
        _create(**names, state="Texas")
    assert "place_id" in str(error.value.detail["location_city"])

    event = _create(place_id=illinois.pk)
    assert event.place == illinois
    assert event.location_city == "Springfield"
    assert event.location_state == "Illinois"


def test_a_place_without_a_region_gives_its_name_as_the_state():
    assert _create(place_id=make_place("Singapore", "SG").pk).location_state == (
        "Singapore"
    )


def test_an_unknown_place_id_is_refused():
    with pytest.raises(ValidationError) as error:
        _create(place_id=987654)

    assert "place_id" in error.value.detail


def test_update_keeps_moves_and_clears_the_place(copenhagen):
    leeds = make_place("Leeds")
    event = _create(city="Copenhagen", country="Denmark", state="Capital Region")

    def update(**changes):
        event_update(event=event, actor=event.owner, **changes)
        event.refresh_from_db()
        return event.place

    assert update(title="New name") == copenhagen
    assert (
        update(location={"type": "physical", "place_id": leeds.pk, "postcode": "2"})
        == leeds
    )
    assert update(location={"type": "web", "web_url": "https://example.com"}) is None


def test_another_spelling_of_the_same_place_is_not_a_change():
    event = _create(city="Copenhagen", country="Denmark", state="Capital Region")

    event_update(
        event=event,
        actor=event.owner,
        location={
            "type": "physical",
            "city": "København",
            "country": "DK",
            "state": "Capital Region",
            "postcode": "1",
        },
    )

    assert not event.audit_entries.exists()


def test_links_older_events_and_lists_the_rest(copenhagen):
    match = EventFactory(location_city="Kobenhavn")
    other = EventFactory(location_city="Atlantis")
    EventFactory(
        location_type="web",
        location_web_url="https://example.com",
        location_city=None,
        location_country=None,
    )

    def run():
        out = io.StringIO()
        call_command("places_link", stdout=out)
        return out.getvalue()

    first, second = run(), run()

    match.refresh_from_db()
    assert match.place == copenhagen
    assert match.location_city == "Copenhagen"
    assert "Linked 1 events" in first and "Linked 0 events" in second
    assert f"event {other.pk}: Atlantis" in second
    assert second.count("No match") == 1


# Django admin


def _admin_data(event, **changes):
    start = timezone.localtime(event.start_at)
    end = timezone.localtime(event.end_at)
    data = {
        "owner": event.owner_id,
        "title": event.title,
        "description": event.description,
        "category": event.category,
        "start_at_0": start.date(),
        "start_at_1": start.strftime("%H:%M:%S"),
        "end_at_0": end.date(),
        "end_at_1": end.strftime("%H:%M:%S"),
        "location_type": event.location_type,
        "location_country": event.location_country,
        "location_state": event.location_state,
        "location_city": event.location_city,
        "location_postcode": event.location_postcode,
        "place": event.place_id or "",
    }
    return {**data, **changes}


def test_admin_uses_the_typed_town_or_the_chosen_place(admin_client, copenhagen):
    leeds = make_place("Leeds", region="England")
    event = _create(city="Copenhagen", country="Denmark", state="Capital Region")
    url = reverse("admin:events_event_change", args=[event.pk])

    def save(**changes):
        response = admin_client.post(url, _admin_data(event, **changes))
        event.refresh_from_db()
        return response

    typed = {"location_city": "leeds", "location_country": "GB"}
    assert save(**typed).status_code == 302
    assert (event.place, event.location_city) == (leeds, "Leeds")

    assert save(place=copenhagen.pk).status_code == 302
    assert event.location_country == "Denmark"
    assert event.location_state == "Capital Region"

    response = save(location_city="Atlantis")
    assert response.status_code == 200
    assert b"nearest larger town" in response.content
    assert event.place == copenhagen


# Searching

DAY = datetime(2090, 6, 10, tzinfo=UTC)


def _event(title, start, hours=2, **fields):
    return EventFactory(
        title=title, start_at=start, end_at=start + timedelta(hours=hours), **fields
    )


def _titles(**filters):
    return [event.title for event in event_list(**filters)]


def test_filter_by_place(copenhagen):
    soon = timezone.now() + timedelta(days=1)
    leeds = make_place("Leeds")
    _event("A", soon, place=copenhagen)
    _event("B", soon, place=leeds)
    _event("C", soon, location_type="web", location_web_url="https://example.com")

    assert _titles(place="København") == ["A"]
    assert _titles(place="Denmark") == ["A"]
    assert _titles(place="Leeds, GB") == ["B"]
    assert _titles(place="online") == ["C"]


def test_both_days_of_a_range_are_included():
    _event("the day before", DAY - timedelta(hours=2))
    _event("first minute", DAY)
    _event("last minute", DAY + timedelta(hours=23, minutes=59))
    _event("the day after", DAY + timedelta(days=1))

    day = DAY.date()
    assert _titles(date_from=day, date_to=day) == ["first minute", "last minute"]
    assert _titles(date_from=day + timedelta(days=1)) == [
        "last minute",
        "the day after",
    ]
    assert _titles(date_to=day - timedelta(days=1)) == ["the day before"]


def test_an_event_over_several_days_matches_each_of_them():
    _event("Festival", DAY - timedelta(days=1), hours=72)

    for offset in (-1, 0, 1):
        day = DAY.date() + timedelta(days=offset)
        assert _titles(date_from=day, date_to=day) == ["Festival"]


def test_ended_events_are_never_in_a_date_search():
    now = timezone.now()
    _event("Ended", now - timedelta(hours=5))

    assert _titles(date_from=now.date() - timedelta(days=2)) == []


def test_the_last_possible_day_works():
    _event("A", DAY)

    assert _titles(date_from=date.min, date_to=date.max) == ["A"]


@pytest.mark.parametrize(
    ("search", "found"),
    [
        ("jollof night", True),
        ("NIGHT jollof", True),
        ("rice in hackney", True),
        ("collective", True),
        ("food", True),
        ("village kingdom", True),
        ("jollof salsa", False),
    ],
)
def test_every_word_must_match_somewhere(search, found):
    start = timezone.now() + timedelta(days=1)
    OrganizationEventFactory(
        organization=OrganizationFactory(name="Kitchen Collective"),
        title="Jollof night",
        description="All the rice.",
        category="food_drink",
        start_at=start,
        end_at=start + timedelta(hours=1),
        location_venue="Village Hall, Hackney",
        location_city="London",
        location_country="United Kingdom",
    )

    assert _titles(search=search) == (["Jollof night"] if found else [])


def test_all_filters_together_through_the_api(copenhagen):
    leeds = make_place("Leeds")
    _event("Jollof", DAY, place=copenhagen)
    _event("Jollof", DAY, place=leeds)
    _event("Jollof", DAY + timedelta(days=9), place=copenhagen)
    _event("Salsa", DAY, place=copenhagen)
    client = APIClient()
    client.force_authenticate(user=UserFactory())

    response = client.get(
        URL,
        {
            "search": "jollof",
            "place": "Copenhagen, Denmark",
            "date_from": "2090-06-10",
            "date_to": "2090-06-11",
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"place": "Atlantis"}, "place"),
        ({"date_from": "2090-06-11", "date_to": "2090-06-10"}, "date_to"),
        ({"date_from": "soon"}, "date_from"),
    ],
)
def test_bad_values_are_errors(params, field):
    client = APIClient()
    client.force_authenticate(user=UserFactory())

    response = client.get(URL, params)

    assert response.status_code == 400
    assert field in str(response.json())


def test_the_same_queries_for_any_number_of_events(
    copenhagen, django_assert_num_queries
):
    for number in range(4):
        _event(f"Event {number}", DAY, place=copenhagen)
    client = APIClient()
    client.force_authenticate(user=UserFactory())

    # Town, country, count and rows.
    with django_assert_num_queries(4):
        response = client.get(URL, {"place": "Copenhagen", "date_from": "2090-06-10"})
    assert response.json()["count"] == 4
    assert Event.objects.count() == 4
