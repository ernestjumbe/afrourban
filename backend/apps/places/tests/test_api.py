"""Tests for GET /api/v1/places/."""

import pytest
import yaml
from rest_framework.test import APIClient

from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/places/"


@pytest.fixture
def client():
    client = APIClient()
    client.force_authenticate(user=UserFactory())
    return client


def test_signed_out_callers_are_refused():
    assert APIClient().get(URL, {"search": "Leeds"}).status_code == 401


def test_find_a_place(client):
    place = make_place("Leeds", region="England")

    response = client.get(URL, {"search": "lee"})

    assert response.status_code == 200
    assert response.json() == {
        "results": [
            {
                "id": place.pk,
                "name": "Leeds",
                "region": "England",
                "country": "United Kingdom",
            }
        ]
    }


@pytest.mark.parametrize("params", [{}, {"search": ""}, {"search": "l"}])
def test_short_text_finds_nothing(client, params):
    make_place("Leeds")

    response = client.get(URL, params)

    assert response.status_code == 200
    assert response.json() == {"results": []}


def test_one_query_for_any_number_of_places(client, django_assert_num_queries):
    for number in range(5):
        make_place(f"Town {number}", "GB" if number % 2 else "DK")

    with django_assert_num_queries(1):
        assert len(client.get(URL, {"search": "town"}).json()["results"]) == 5


def test_the_endpoint_is_in_the_internal_docs_only(client):
    internal = yaml.safe_load(client.get("/api/v1/docs/internal/schema/").content)
    public = yaml.safe_load(client.get("/api/v1/docs/public/schema/").content)

    assert internal["paths"][URL]["get"]["x-access-scope"] == "authenticated"
    assert URL not in public["paths"]
