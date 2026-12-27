"""The date of birth at registration, by password and by passkey (FR-54, FR-55)."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient
from structlog.testing import capture_logs

from apps.profiles.age import latest_birth_date
from apps.users.services import store_challenge
from apps.users.tests.factories import UserFactory, registration_payload

pytestmark = pytest.mark.django_db

User = get_user_model()

REGISTER = "/api/v1/auth/register/"
PASSKEY_OPTIONS = "/api/v1/auth/passkey/register/options/"
PASSKEY_COMPLETE = "/api/v1/auth/passkey/register/complete/"
TOO_YOUNG = {"date_of_birth": ["You must be at least 13 to have an account."]}


def _born(age: int) -> str:
    return latest_birth_date(age, date.today()).isoformat()


def _post(url: str, data: dict[str, Any]):  # type: ignore[no-untyped-def]
    return APIClient().post(url, data, format="json")


@pytest.mark.parametrize(("age", "is_private"), [(18, False), (17, True), (13, True)])
def test_registration_saves_the_date_and_privacy(age: int, is_private: bool) -> None:
    response = _post(REGISTER, registration_payload(date_of_birth=_born(age)))
    assert response.status_code == 201
    profile = User.objects.get(username="candidate_1").profile
    assert profile.date_of_birth.isoformat() == _born(age)
    assert profile.age == age
    assert profile.is_private is is_private
    assert profile.age_verified
    assert not (profile.show_solo_quizzes or profile.show_followers)


@pytest.mark.parametrize("url", [REGISTER, PASSKEY_OPTIONS])
def test_the_date_is_required(url: str) -> None:
    payload = registration_payload()
    del payload["date_of_birth"]
    response = _post(url, payload)
    assert response.status_code == 400
    assert response.json()["errors"] == {"date_of_birth": ["This field is required."]}


@pytest.mark.parametrize("url", [REGISTER, PASSKEY_OPTIONS])
def test_under_13_nothing_is_saved_or_logged(url: str) -> None:
    waiting = UserFactory(email="candidate@example.com", is_email_verified=False)
    with capture_logs() as logs:
        response = _post(url, registration_payload(date_of_birth=_born(12)))
    assert response.status_code == 400
    assert response.json()["errors"] == TOO_YOUNG
    assert User.objects.get() == waiting
    text = json.dumps(logs, default=str)
    for secret in ("candidate", "Candidate", _born(12)):
        assert secret not in text


def _verified(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "webauthn.verify_registration_response",
        lambda **kwargs: SimpleNamespace(
            credential_id=b"id", credential_public_key=b"key", sign_count=0
        ),
    )


def _options(**changes: str) -> str:
    response = _post(PASSKEY_OPTIONS, registration_payload(**changes))
    assert response.status_code == 200, response.json()
    return str(response.json()["challenge_id"])


def _complete(challenge_id: str):  # type: ignore[no-untyped-def]
    return _post(PASSKEY_COMPLETE, {"challenge_id": challenge_id, "credential": {}})


def test_a_passkey_account_gets_its_username_and_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _verified(monkeypatch)
    response = _complete(_options(date_of_birth=_born(16)))
    assert response.status_code == 201
    user = User.objects.get(email="candidate@example.com")
    assert user.username == "candidate_1"
    assert user.profile.age == 16
    assert user.profile.is_private is True


def test_passkey_options_check_the_username() -> None:
    UserFactory(username="Candidate_1")
    taken = _post(PASSKEY_OPTIONS, registration_payload())
    wrong = _post(PASSKEY_OPTIONS, registration_payload(username="a@example.com"))
    assert taken.status_code == wrong.status_code == 400
    assert taken.json()["errors"] == {"username": ["This username is already in use."]}
    assert "username" in wrong.json()["errors"]


def test_passkey_completion_checks_username_and_age_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _verified(monkeypatch)
    challenge = _options()
    UserFactory(username="CANDIDATE_1")
    response = _complete(challenge)
    assert response.json()["errors"] == {
        "username": ["This username is already in use."]
    }

    too_young = store_challenge(
        challenge=b"x",
        ceremony="registration",
        email="child@example.com",
        username="child_1",
        date_of_birth=date.fromisoformat(_born(12)),
        webauthn_user_id=b"y",
    )
    response = _complete(too_young)
    assert response.status_code == 400
    assert response.json()["errors"] == TOO_YOUNG
    assert not User.objects.filter(email="child@example.com").exists()


def test_a_challenge_from_the_previous_release_has_expired() -> None:
    cache.clear()
    old = store_challenge(
        challenge=b"x",
        ceremony="registration",
        email="old@example.com",
        webauthn_user_id=b"y",
    )
    assert _complete(old).status_code == 400
    assert not User.objects.filter(email="old@example.com").exists()
