"""API tests for finding quizzes with filters."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.places.models import Country
from apps.places.tests.factories import make_country, make_region
from apps.quizzes.models import AttemptStatus
from apps.quizzes.tests.factories import (
    PeriodFactory,
    QuizAttemptFactory,
    QuizFactory,
    TagFactory,
    TopicFactory,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

LIST_URL = "/api/v1/quizzes/"
FILTERS_URL = "/api/v1/quizzes/filters/"


@pytest.fixture
def user() -> Any:
    return UserFactory()


@pytest.fixture
def client(user: Any) -> APIClient:
    api_client = APIClient()
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def ghana_quiz() -> Any:
    africa = make_region("africa", "Africa")
    make_region("west-africa", "West Africa", africa)
    make_country("GH")
    Country.objects.update(region="west-africa")
    quiz = QuizFactory(title="Highlife", is_published=True, question_count=5)
    quiz.countries.add("GH")
    quiz.tags.add(
        TopicFactory(name="Music", slug="music", colour="music"),
        PeriodFactory(name="1800s", slug="x-1800s"),
        TagFactory(name="Football", slug="football"),
    )
    return quiz


def _titles(client: APIClient, **params: Any) -> list[str]:
    response = client.get(LIST_URL, params)
    assert response.status_code == 200, response.content
    return [item["title"] for item in response.json()["results"]]


def test_the_choices_have_the_documented_shape(client: APIClient, ghana_quiz: Any):
    response = client.get(FILTERS_URL)

    assert response.status_code == 200
    assert response.json() == {
        "topics": [{"name": "Music", "slug": "music", "colour": "music"}],
        "periods": [{"name": "1800s", "slug": "x-1800s"}],
        "tags": [{"name": "Football", "slug": "football"}],
        "regions": [
            {"code": "africa", "name": "Africa", "parent": None},
            {"code": "west-africa", "name": "West Africa", "parent": "africa"},
        ],
        "countries": [{"code": "GH", "name": "Ghana", "region": "west-africa"}],
    }


def test_the_choices_need_a_login():
    assert APIClient().get(FILTERS_URL).status_code == 401


def test_every_filter_reaches_the_list(client: APIClient, user: Any, ghana_quiz: Any):
    QuizFactory(title="Other", is_published=True, question_count=12)

    for params in (
        {"country": "GH"},
        {"region": "west-africa"},
        {"length": "short"},
        {"tags": "music,x-1800s,football"},
        {"search": "ghana"},
        {"country": "GH", "region": "africa", "length": "short", "tags": "music"},
    ):
        assert _titles(client, **params) == ["Highlife"], params
    assert _titles(client, country="XX") == []
    assert _titles(client, region="atlantis") == []
    assert _titles(client, country="", region="") == ["Other", "Highlife"]

    QuizAttemptFactory(
        quiz=ghana_quiz, user=user, status=AttemptStatus.COMPLETED, correct_count=1
    )
    assert _titles(client, not_played="true") == ["Other"]
    assert _titles(client, not_played="false") == ["Other", "Highlife"]


@pytest.mark.parametrize("params", [{"length": "huge"}, {"not_played": "maybe"}])
def test_a_wrong_value_is_refused(client: APIClient, params: dict[str, str]):
    assert client.get(LIST_URL, params).status_code == 400


def test_a_quiz_says_what_it_is_about(client: APIClient, ghana_quiz: Any):
    ghana_quiz.regions.add("africa")

    for data in (
        client.get(LIST_URL).json()["results"][0],
        APIClient().get(f"{LIST_URL}{ghana_quiz.pk}/").json(),
    ):
        assert data["countries"] == [{"code": "GH", "name": "Ghana"}]
        assert data["regions"] == [{"code": "africa", "name": "Africa"}]
        assert [(tag["kind"], tag["colour"]) for tag in data["tags"]] == [
            ("period", ""),
            ("other", ""),
            ("topic", "music"),
        ]
