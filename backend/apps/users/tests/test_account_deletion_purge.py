"""Service tests for purging accounts after the grace period."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, cast
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.events.models import Event, EventAuditEntry
from apps.events.tests.factories import EventFactory
from apps.images.models import DeletionReason, ImageDeletion
from apps.images.services import image_deletion_list, images_cleanup
from apps.images.tests.factories import ready_upload, stored_image
from apps.members.models import ProfileReport
from apps.organizations.tests.factories import OrganizationFactory
from apps.profiles.models import Profile
from apps.profiles.tests.factories import ProfileFactory
from apps.quizzes.models import Quiz, QuizAttempt
from apps.quizzes.tests.factories import QuizAttemptFactory, QuizFactory
from apps.users import services as user_services
from apps.users.models import AccountDeletionRequest, AccountDeletionStatus, WebAuthnCredential
from apps.users.services import account_deletion_purge, account_deletion_purge_due
from apps.users.tests.factories import (
    AccountDeletionRequestFactory,
    StaffUserFactory,
    UserFactory,
    WebAuthnCredentialFactory,
)

pytestmark = pytest.mark.django_db
User = get_user_model()


def _due_request(user=None, **kwargs) -> AccountDeletionRequest:  # type: ignore[no-untyped-def]
    past = timezone.now() - timedelta(days=31)
    user = user or UserFactory(is_active=False)
    request_obj = AccountDeletionRequestFactory(
        user=user,
        requested_by=user,
        requested_at=past,
        scheduled_purge_at=past + timedelta(days=30),
        **kwargs,
    )
    return cast(AccountDeletionRequest, request_obj)


def test_due_request_purges_user_and_personal_data():
    user = UserFactory(is_active=False)
    ProfileFactory(user=user)
    personal_event = EventFactory(owner=user)
    attempt = QuizAttemptFactory(user=user)
    WebAuthnCredentialFactory(user=user)
    request_obj = _due_request(user)

    result = account_deletion_purge(request_id=request_obj.pk)

    assert result == AccountDeletionStatus.PURGED
    assert not User.objects.filter(pk=user.pk).exists()
    assert not Profile.objects.filter(user_id=user.pk).exists()
    assert not Event.objects.filter(pk=personal_event.pk).exists()
    assert not QuizAttempt.objects.filter(pk=attempt.pk).exists()
    assert not WebAuthnCredential.objects.filter(user_id=user.pk).exists()

    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.PURGED
    assert request_obj.user is None
    assert request_obj.requested_by is None
    assert request_obj.purged_at is not None
    assert request_obj.cancel_token is None
    assert request_obj.user_id_snapshot == user.pk


def test_request_not_yet_due_is_skipped():
    request_obj = AccountDeletionRequestFactory()

    assert account_deletion_purge(request_id=request_obj.pk) is None
    assert User.objects.filter(pk=request_obj.user_id_snapshot).exists()


@pytest.mark.parametrize(
    "status", [AccountDeletionStatus.CANCELLED, AccountDeletionStatus.FAILED]
)
def test_non_pending_request_is_skipped(status):
    request_obj = _due_request(status=status)

    assert account_deletion_purge(request_id=request_obj.pk) is None
    assert User.objects.filter(pk=request_obj.user_id_snapshot).exists()


def test_missing_request_is_skipped():
    assert account_deletion_purge(request_id=987654) is None


def test_blocker_found_at_purge_marks_failed_and_keeps_user():
    user = UserFactory(is_active=False)
    OrganizationFactory(owner=user)
    request_obj = _due_request(user)

    result = account_deletion_purge(request_id=request_obj.pk)

    assert result == AccountDeletionStatus.FAILED
    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.FAILED
    assert request_obj.failure_reason == "owns_organizations"
    assert User.objects.filter(pk=user.pk).exists()


def test_staff_authored_quiz_is_kept_with_null_author():
    staff = StaffUserFactory(is_active=False)
    quiz = QuizFactory(created_by=staff)
    request_obj = _due_request(staff, initiator="admin")

    account_deletion_purge(request_id=request_obj.pk)

    quiz.refresh_from_db()
    assert Quiz.objects.filter(pk=quiz.pk).exists()
    assert quiz.created_by is None


def test_audit_entries_on_other_peoples_events_are_kept():
    staff = StaffUserFactory(is_active=False)
    someone_elses_event = EventFactory()
    entry = EventAuditEntry.objects.create(
        event=someone_elses_event,
        field_name="title",
        old_value="Before",
        new_value="After",
        actor=staff,
    )
    request_obj = _due_request(staff, initiator="admin")

    account_deletion_purge(request_id=request_obj.pk)

    entry.refresh_from_db()
    assert entry.actor is None
    assert Event.objects.filter(pk=someone_elses_event.pk).exists()


def _account_with_images() -> tuple[Any, set[str]]:
    user = UserFactory(is_active=False)
    avatar = stored_image(kind="avatar")
    ProfileFactory(user=user, avatar=avatar)
    cover = stored_image(kind="event_cover")
    EventFactory(owner=user, cover_image=cover)
    unused = ready_upload(owner=user, kind="avatar")
    return user, {avatar, cover, unused.file_name}


def test_images_go_in_the_next_cleanup(image_folders):
    user, names = _account_with_images()
    other = stored_image(kind="avatar")
    image_deletion_list(name=other, reason=DeletionReason.REPLACED, source="")

    account_deletion_purge(request_id=_due_request(user).pk)

    now = timezone.now()
    due = ImageDeletion.objects.filter(delete_after__lte=now)
    assert {row.file_name for row in due} == names
    images_cleanup(now=now)
    assert not any(default_storage.exists(name) for name in names)
    assert default_storage.exists(other)


def test_a_failed_purge_lists_no_images(image_folders):
    user, names = _account_with_images()

    with (
        mock.patch(
            "apps.users.services.image_deletions_expedite", side_effect=RuntimeError
        ),
        pytest.raises(RuntimeError),
    ):
        account_deletion_purge(request_id=_due_request(user).pk)

    assert not ImageDeletion.objects.exists()
    assert all(default_storage.exists(name) for name in names)


def test_the_reported_picture_goes_with_the_reported_account(image_folders):
    user, names = _account_with_images()
    ProfileReport.objects.create(
        reported_user=user, reason="other", reported_avatar=user.profile.avatar.name
    )

    account_deletion_purge(request_id=_due_request(user).pk)
    images_cleanup(now=timezone.now())

    assert not any(default_storage.exists(name) for name in names)


def test_purge_due_purges_only_due_requests():
    due_one = _due_request()
    due_two = _due_request()
    not_due = AccountDeletionRequestFactory()

    assert account_deletion_purge_due() == 2

    statuses = dict(
        AccountDeletionRequest.objects.values_list("pk", "status")
    )
    assert statuses[due_one.pk] == AccountDeletionStatus.PURGED
    assert statuses[due_two.pk] == AccountDeletionStatus.PURGED
    assert statuses[not_due.pk] == AccountDeletionStatus.PENDING


def test_purge_due_continues_after_one_failure():
    failing = _due_request()
    healthy = _due_request()
    real_purge = user_services.account_deletion_purge

    def flaky_purge(*, request_id, now=None):  # type: ignore[no-untyped-def]
        if request_id == failing.pk:
            raise RuntimeError("storage unavailable")
        return real_purge(request_id=request_id, now=now)

    with mock.patch.object(user_services, "account_deletion_purge", flaky_purge):
        assert account_deletion_purge_due() == 1

    failing.refresh_from_db()
    healthy.refresh_from_db()
    assert failing.status == AccountDeletionStatus.PENDING
    assert healthy.status == AccountDeletionStatus.PURGED


def test_purge_due_dry_run_deletes_nothing():
    request_obj = _due_request()

    assert account_deletion_purge_due(dry_run=True) == 1

    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.PENDING
    assert User.objects.filter(pk=request_obj.user_id_snapshot).exists()


def test_purge_due_with_explicit_now_in_future():
    request_obj = AccountDeletionRequestFactory()

    purged = account_deletion_purge_due(now=timezone.now() + timedelta(days=31))

    assert purged == 1
    request_obj.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.PURGED
