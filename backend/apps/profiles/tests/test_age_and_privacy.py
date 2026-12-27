"""Age limits and the privacy in force (FR-55 to FR-58)."""

from __future__ import annotations

from datetime import date

import pytest
from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.test import Client
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.common.exceptions import Conflict
from apps.profiles.age import ADULT_AGE, MINIMUM_AGE, is_under, latest_birth_date
from apps.profiles.models import AgeVerificationStatus, Profile
from apps.profiles.selectors import (
    profile_is_locked_private,
    profile_is_private,
    with_privacy,
)
from apps.profiles.services import date_of_birth_set, profile_update
from apps.profiles.tests.dates import freeze_today
from apps.profiles.tests.factories import ProfileFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

User = get_user_model()

ORDINARY_DAY = date(2026, 12, 26)
LEAP_DAY = date(2028, 2, 29)
ADULT = date(1990, 1, 1)


@pytest.mark.parametrize(
    ("today", "born", "age"),
    [
        (ORDINARY_DAY, None, None),
        # The day before and the day of the 13th and 18th birthdays.
        (ORDINARY_DAY, date(2013, 12, 27), 12),
        (ORDINARY_DAY, date(2013, 12, 26), 13),
        (ORDINARY_DAY, date(2008, 12, 27), 17),
        (ORDINARY_DAY, date(2008, 12, 26), 18),
        # Born on 29 February: the birthday is 1 March in other years.
        (date(2026, 2, 28), date(2008, 2, 29), 17),
        (date(2026, 3, 1), date(2008, 2, 29), 18),
        (date(2025, 2, 28), date(2012, 2, 29), 12),
        (date(2025, 3, 1), date(2012, 2, 29), 13),
        # Today is 29 February, which did not exist 13 or 18 years ago.
        (LEAP_DAY, date(2010, 2, 28), 18),
        (LEAP_DAY, date(2010, 3, 1), 17),
        (LEAP_DAY, date(2015, 2, 28), 13),
        (LEAP_DAY, date(2015, 3, 1), 12),
        (LEAP_DAY, date(2008, 2, 29), 20),
    ],
)
@pytest.mark.parametrize("chosen", [True, False])
def test_the_rule_agrees_with_age_in_python_and_in_the_database(
    monkeypatch: pytest.MonkeyPatch,
    today: date,
    born: date | None,
    age: int | None,
    chosen: bool,
) -> None:
    freeze_today(monkeypatch, today)
    profile = ProfileFactory.create(date_of_birth=born, is_private=chosen)

    assert profile.age == age
    locked = age is None or age < ADULT_AGE
    assert profile_is_locked_private(profile) is locked
    assert profile_is_private(profile) is (locked or chosen)
    in_database = with_privacy(User.objects.all()).get(pk=profile.user_id)
    assert in_database.is_private_now is (locked or chosen)
    if born is not None:
        assert age is not None
        assert is_under(MINIMUM_AGE, born) is (age < MINIMUM_AGE)


def test_a_user_without_a_profile_is_private() -> None:
    user = UserFactory.create()
    assert with_privacy(User.objects.all()).get(pk=user.pk).is_private_now is True


def test_the_latest_birth_date_exists_on_29_february() -> None:
    assert latest_birth_date(18, LEAP_DAY) == date(2010, 2, 28)
    assert latest_birth_date(20, LEAP_DAY) == date(2008, 2, 29)


@pytest.mark.parametrize(
    ("born", "is_private"), [(ADULT, False), (date(2010, 1, 1), True)]
)
def test_a_new_profile_is_private_only_under_18(
    monkeypatch: pytest.MonkeyPatch, born: date, is_private: bool
) -> None:
    freeze_today(monkeypatch, ORDINARY_DAY)
    profile = Profile(user=UserFactory.create())
    date_of_birth_set(profile=profile, date_of_birth=born)
    profile.refresh_from_db()
    assert profile.is_private is is_private
    assert profile.age_verification_status == AgeVerificationStatus.SELF_DECLARED
    assert profile.age_verified_at is not None


@pytest.mark.parametrize(
    ("before", "after", "is_private"),
    [
        (None, ADULT, True),  # A missing date kept it private.
        (date(2010, 1, 1), ADULT, True),  # So did a wrong one.
        (ADULT, date(2010, 1, 1), True),
        (ADULT, date(1991, 1, 1), False),
        (ADULT, None, True),
    ],
)
def test_a_changed_date_never_opens_a_profile(
    monkeypatch: pytest.MonkeyPatch,
    before: date | None,
    after: date | None,
    is_private: bool,
) -> None:
    freeze_today(monkeypatch, ORDINARY_DAY)
    profile = ProfileFactory.create(date_of_birth=before, is_private=False)
    date_of_birth_set(profile=profile, date_of_birth=after)
    profile.refresh_from_db()
    assert (profile.date_of_birth, profile.is_private) == (after, is_private)


def test_turning_18_changes_nothing_by_itself(monkeypatch: pytest.MonkeyPatch) -> None:
    freeze_today(monkeypatch, date(2026, 12, 25))
    profile = Profile(user=UserFactory.create())
    date_of_birth_set(profile=profile, date_of_birth=date(2008, 12, 26))
    freeze_today(monkeypatch, ORDINARY_DAY)
    assert not profile_is_locked_private(profile)
    assert profile_is_private(profile)


def test_under_13_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    freeze_today(monkeypatch, ORDINARY_DAY)
    profile = ProfileFactory.create()
    with pytest.raises(ValidationError) as error:
        date_of_birth_set(profile=profile, date_of_birth=date(2013, 12, 27))
    assert error.value.detail == {
        "date_of_birth": ["You must be at least 13 to have an account."]
    }
    profile.refresh_from_db()
    assert profile.date_of_birth is None


def test_a_member_sets_the_date_once() -> None:
    profile = ProfileFactory.create()
    profile_update(profile=profile, date_of_birth=ADULT)
    profile_update(profile=profile, date_of_birth=ADULT, bio="Same date again")
    for other in (date(1991, 1, 1), None):
        with pytest.raises(Conflict) as error:
            profile_update(profile=profile, date_of_birth=other, bio="Not saved")
        assert error.value.get_codes() == "date_of_birth_locked"
    profile.refresh_from_db()
    assert (profile.date_of_birth, profile.bio) == (ADULT, "Same date again")


def test_the_date_is_locked_in_the_api() -> None:
    profile = ProfileFactory.create()
    client = APIClient()
    client.force_authenticate(profile.user)
    url = "/api/v1/profiles/me/"

    assert client.patch(url, {"date_of_birth": None}, format="json").status_code == 200
    too_young = client.patch(
        url, {"date_of_birth": date.today().isoformat()}, format="json"
    )
    assert too_young.status_code == 400
    assert too_young.json()["errors"] == {
        "date_of_birth": ["You must be at least 13 to have an account."]
    }
    saved = client.patch(url, {"date_of_birth": "1990-01-01"}, format="json")
    assert saved.status_code == 200
    assert saved.json()["date_of_birth"] == "1990-01-01"
    for value in ("1991-01-01", None):
        refused = client.patch(url, {"date_of_birth": value}, format="json")
        assert refused.status_code == 409
        assert refused.json()["code"] == "date_of_birth_locked"
    assert (
        client.patch(url, {"date_of_birth": "1990-01-01"}, format="json").status_code
        == 200
    )


def _admin() -> Client:
    client = Client()
    staff = UserFactory.create(is_staff=True, is_superuser=True)
    staff.save()  # Stores the password set by the factory, which the session needs.
    client.force_login(staff)
    return client


def _admin_form(profile: Profile, **changes: str) -> dict[str, str]:
    return {
        "display_name": profile.display_name,
        "bio": profile.bio,
        "phone_number": profile.phone_number,
        "date_of_birth": profile.date_of_birth.isoformat()
        if profile.date_of_birth
        else "",
        "age_verification_status": profile.age_verification_status,
        "preferences": "{}",
        **changes,
    }


def test_staff_correct_a_date_without_opening_the_profile() -> None:
    young = date(date.today().year - 16, 1, 1)
    profile = ProfileFactory.create(date_of_birth=young, is_private=False)
    url = f"/admin/profiles/profile/{profile.pk}/change/"
    client = _admin()

    response = client.post(
        url, _admin_form(profile, date_of_birth="1990-01-01", bio="Corrected")
    )
    assert response.status_code == 302, response.content.decode()
    profile.refresh_from_db()
    assert (profile.date_of_birth, profile.bio) == (ADULT, "Corrected")
    assert profile.is_private is True
    assert profile.age_verification_status == AgeVerificationStatus.SELF_DECLARED

    refused = client.post(
        url, _admin_form(profile, date_of_birth=date.today().isoformat())
    )
    assert refused.status_code == 200
    assert "at least 13" in refused.content.decode()
    profile.refresh_from_db()
    assert profile.date_of_birth == ADULT


def test_staff_cannot_change_what_a_member_shows() -> None:
    readonly = site.get_model_admin(Profile).readonly_fields
    assert {"is_private", "show_solo_quizzes", "show_followers"} <= set(readonly)
