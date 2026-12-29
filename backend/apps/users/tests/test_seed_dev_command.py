"""Tests for the DEBUG-only seed_dev management command."""

from __future__ import annotations

import io

import pytest
from django.core import mail
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.utils import timezone

from apps.events.models import Event, EventBookmark, EventCategory
from apps.events.selectors import bookmarked_event_list
from apps.legal.models import LegalPage, TermsAcceptance, TermsVersion
from apps.legal.selectors import user_terms_status
from apps.legal.tests.factories import make_legal_page
from apps.members.models import Follow, FollowStatus
from apps.members.selectors import PARTS, member_access, member_get
from apps.organizations.models import Organization, OrganizationType
from apps.quizzes.models import Question, Quiz, QuizBookmark, QuizDifficulty
from apps.quizzes.selectors import bookmarked_quiz_list, quiz_eligible_question_ids
from apps.users.models import CustomUser
from apps.users.seeds import DEFAULT_DEV_PASSWORD, SEED_USERS

pytestmark = pytest.mark.django_db


def _seed() -> str:
    out = io.StringIO()
    call_command("seed_dev", stdout=out)
    return out.getvalue()


def _counts() -> dict[str, int]:
    return {
        "users": CustomUser.objects.count(),
        "organizations": Organization.objects.count(),
        "follows": Follow.objects.count(),
        "events": Event.objects.count(),
        "bookmarks": EventBookmark.objects.count(),
        "quizzes": Quiz.objects.count(),
        "quiz_bookmarks": QuizBookmark.objects.count(),
        "questions": Question.objects.count(),
        "terms_versions": TermsVersion.objects.count(),
        "acceptances": TermsAcceptance.objects.count(),
    }


@override_settings(DEBUG=False)
def test_refuses_without_debug():
    with pytest.raises(CommandError, match="DEBUG"):
        _seed()

    assert not CustomUser.objects.exists()


@override_settings(
    DEBUG=True, EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend"
)
def test_seeds_every_domain(monkeypatch):
    monkeypatch.delenv("DEV_SEED_PASSWORD", raising=False)

    output = _seed()

    # Legal: every page live; Terms published as 0.9 then 1.1.
    assert dict(
        LegalPage.objects.filter(live=True).values_list("document_type", "version")
    ) == {"terms": "1.1", "privacy": "1.2", "cookies": "1.2"}
    assert list(
        TermsVersion.objects.order_by("published_at").values_list("version", flat=True)
    ) == [
        "0.9",
        "1.1",
    ]

    # Accounts: verified, can sign in, and only Zainab must re-accept the Terms.
    users = {user.email: user for user in CustomUser.objects.all()}
    assert set(users) == {spec.email for spec in SEED_USERS}
    for user in users.values():
        assert user.is_email_verified
        assert user.check_password(DEFAULT_DEV_PASSWORD)
        assert user.profile.bio
    assert (
        user_terms_status(user=users["zainab@afrourban.test"])["needs_acceptance"]
        is True
    )
    assert (
        user_terms_status(user=users["amara@afrourban.test"])["needs_acceptance"]
        is False
    )
    assert users["admin@afrourban.test"].is_superuser
    assert users["editor@afrourban.test"].groups.filter(name="Legal editors").exists()
    # Verification emails are captured in memory, never handed to the real backend.
    assert len(mail.outbox) == len(SEED_USERS)

    # Organizations and events: owned by the seeded users, covering every type and
    # category, online and in person, both upcoming and past.
    assert set(Organization.objects.values_list("owner__email", flat=True)) == {
        "amara@afrourban.test",
        "kwame@afrourban.test",
    }
    assert set(Organization.objects.values_list("organization_type", flat=True)) == set(
        OrganizationType.values
    )
    assert set(Organization.objects.values_list("is_online_only", flat=True)) == {
        True,
        False,
    }
    assert set(Event.objects.values_list("category", flat=True)) == set(
        EventCategory.values
    )
    # Every seeded organization runs at least one event.
    assert not Organization.objects.filter(events__isnull=True).exists()
    now = timezone.now()
    assert Event.objects.filter(start_at__gt=now).exists()
    assert Event.objects.filter(end_at__lt=now).exists()
    assert Event.objects.filter(organization__isnull=True, owner__isnull=False).exists()

    # Quizzes: every difficulty, published, each with a larger active pool than it
    # serves and four distinct choices per question.
    assert set(Quiz.objects.values_list("difficulty", flat=True)) == set(
        QuizDifficulty.values
    )
    for quiz in Quiz.objects.all():
        assert quiz.is_published
        assert len(quiz_eligible_question_ids(quiz=quiz)) > quiz.question_count
    for question in Question.objects.all():
        assert question.choices.filter(is_correct=True).count() == 1
        assert len(set(question.choices.values_list("text", flat=True))) == 4

    assert "admin@afrourban.test" in output
    assert DEFAULT_DEV_PASSWORD not in output


@override_settings(DEBUG=True)
def test_running_twice_creates_nothing_new():
    _seed()
    before = _counts()

    output = _seed()

    assert _counts() == before
    assert "Accounts created: none (already seeded)" in output


@override_settings(DEBUG=True)
def test_uses_password_from_environment(monkeypatch):
    monkeypatch.setenv("DEV_SEED_PASSWORD", "another-local-pass")

    _seed()

    assert CustomUser.objects.get(email="amara@afrourban.test").check_password(
        "another-local-pass"
    )


@override_settings(DEBUG=True)
def test_keeps_legal_pages_that_already_have_real_content():
    make_legal_page(document_type="privacy", version="2026-03")
    make_legal_page(document_type="terms", version="3.2")

    _seed()

    assert LegalPage.objects.get(document_type="privacy").version == "2026-03"
    assert list(TermsVersion.objects.values_list("version", flat=True)) == ["3.2"]
    # With no seeded older version, Zainab has accepted nothing and is still gated.
    zainab = CustomUser.objects.get(email="zainab@afrourban.test")
    amara = CustomUser.objects.get(email="amara@afrourban.test")
    assert user_terms_status(user=amara)["accepted_version"] == "3.2"
    assert user_terms_status(user=zainab)["accepted_version"] is None


@override_settings(DEBUG=True)
def test_seeded_events_and_businesses_have_a_town_from_the_standard_list():
    """Also when they were seeded before the list existed."""

    _seed()
    Event.objects.update(place=None)
    Organization.objects.update(place=None)

    _seed()

    assert not Event.objects.filter(location_type="physical", place=None).exists()
    assert not Organization.objects.filter(is_online_only=False, place=None).exists()
    assert not Organization.objects.filter(is_online_only=True).exclude(place=None)


@override_settings(DEBUG=True)
def test_seeded_members_have_ages_and_missing_dates_are_filled_in():
    _seed()
    nia = CustomUser.objects.get(username="nia.w").profile
    amara = CustomUser.objects.get(username="amara").profile
    assert (nia.age, nia.is_private) == (16, True)
    assert (amara.age_verified, amara.is_private) == (True, False)

    amara.date_of_birth = None
    amara.save()
    _seed()
    amara.refresh_from_db()
    assert amara.date_of_birth is not None
    assert amara.is_private is False


@override_settings(DEBUG=True)
def test_seeds_follows_requests_and_a_full_profile():
    _seed()

    amara, kwame, zainab = (
        CustomUser.objects.get(username=name)
        for name in ("amara", "kwame.mensah", "zainab")
    )
    seen = member_get(viewer=kwame, username="amara")
    assert member_access(viewer=kwame, member=seen).parts == set(PARTS)
    assert Follow.objects.filter(follower=kwame, followed=amara).exists()
    assert zainab.profile.is_private
    waiting = Follow.objects.get(status=FollowStatus.REQUESTED)
    assert (waiting.follower, waiting.followed) == (kwame, zainab)

    # Someone who unfollows by hand is not made to follow again.
    Follow.objects.filter(follower=kwame, followed=amara).delete()
    _seed()
    assert not Follow.objects.filter(follower=kwame, followed=amara).exists()


@override_settings(DEBUG=True)
def test_seeds_an_upcoming_and_a_past_bookmark_and_keeps_manual_changes():
    _seed()
    amara = CustomUser.objects.get(username="amara")
    past = bookmarked_event_list(user=amara, past=True)
    assert bookmarked_event_list(user=amara).count() == 1
    assert past.count() == 1
    assert EventBookmark.objects.count() == 2

    EventBookmark.objects.filter(event=past.get()).delete()
    _seed()
    assert EventBookmark.objects.count() == 1


@override_settings(DEBUG=True)
def test_seeds_two_quiz_bookmarks_and_keeps_manual_changes():
    _seed()
    amara = CustomUser.objects.get(username="amara")
    saved = bookmarked_quiz_list(user=amara)
    assert {quiz.title for quiz in saved} == {
        "African Music Legends",
        "Empires and Independence",
    }
    assert QuizBookmark.objects.count() == 2

    QuizBookmark.objects.filter(quiz__title="African Music Legends").delete()
    _seed()
    assert [quiz.title for quiz in saved.all()] == ["Empires and Independence"]
