"""Service tests for requesting and cancelling account deletion."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.organizations.tests.factories import OrganizationFactory
from apps.users.models import (
    AccountDeletionInitiator,
    AccountDeletionRequest,
    AccountDeletionStatus,
)
from apps.users.services import (
    account_deletion_admin_cancel,
    account_deletion_cancel,
    account_deletion_request,
)
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = "TestPass123!"


def _saved(user):  # type: ignore[no-untyped-def]
    # UserFactory sets the password after create without saving it, so persist
    # it here; otherwise refresh_from_db() would drop the password hash.
    user.save()
    return user


def _member(**kwargs):  # type: ignore[no-untyped-def]
    return _saved(UserFactory(is_email_verified=True, **kwargs))


def _superuser(**kwargs):  # type: ignore[no-untyped-def]
    return _saved(StaffUserFactory(is_superuser=True, is_email_verified=True, **kwargs))


def _code(exc_info) -> str:  # type: ignore[no-untyped-def]
    return exc_info.value.get_codes()


# --- self-service -----------------------------------------------------------


def test_member_request_deactivates_revokes_tokens_and_emails(
    settings, mailoutbox, django_capture_on_commit_callbacks
):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = "https://afrourban.test"
    settings.USERS_ACCOUNT_DELETION_GRACE_DAYS = 30
    user = _member()
    RefreshToken.for_user(user)
    RefreshToken.for_user(user)

    with django_capture_on_commit_callbacks(execute=True):
        request_obj = account_deletion_request(
            user=user, requested_by=user, password=PASSWORD
        )

    user.refresh_from_db()
    assert user.is_active is False
    assert request_obj.status == AccountDeletionStatus.PENDING
    assert request_obj.initiator == AccountDeletionInitiator.SELF
    assert request_obj.requested_by == user
    assert request_obj.user_id_snapshot == user.pk
    expected_purge = request_obj.requested_at + timedelta(days=30)
    assert request_obj.scheduled_purge_at == expected_purge
    assert request_obj.cancel_token
    assert BlacklistedToken.objects.filter(token__user=user).count() == 2

    assert len(mailoutbox) == 1
    message = mailoutbox[0]
    assert message.to == [user.email]
    assert (
        f"https://afrourban.test/account-deletion/cancel?token={request_obj.cancel_token}"
        in message.body
    )


def test_email_is_not_sent_before_commit(mailoutbox):
    user = _member()

    account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    assert mailoutbox == []


@pytest.mark.parametrize("password", ["wrong-password", "", None])
def test_wrong_or_missing_password_is_rejected(password):
    user = _member()

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_request(user=user, requested_by=user, password=password)

    assert "password" in exc_info.value.detail
    user.refresh_from_db()
    assert user.is_active is True
    assert not AccountDeletionRequest.objects.filter(user=user).exists()


@pytest.mark.parametrize("kind", ["staff", "superuser"])
def test_staff_and_superusers_cannot_self_delete(kind):
    user = StaffUserFactory(is_email_verified=True) if kind == "staff" else _superuser()
    _superuser()  # Another superuser exists, so this is not a blocker case.

    with pytest.raises(PermissionDenied):
        account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    user.refresh_from_db()
    assert user.is_active is True


def test_organization_owner_is_blocked():
    user = _member()
    OrganizationFactory(owner=user)

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    assert _code(exc_info) == ["deletion_blocked"]
    user.refresh_from_db()
    assert user.is_active is True


def test_double_request_is_rejected():
    user = _member()
    account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    assert _code(exc_info) == ["deletion_already_pending"]


# --- admin-initiated --------------------------------------------------------


@pytest.mark.parametrize("kind", ["member", "staff"])
def test_superuser_can_schedule_member_and_staff(kind):
    target = _member() if kind == "member" else StaffUserFactory()
    superuser = _superuser()

    request_obj = account_deletion_request(
        user=target, requested_by=superuser, password=None
    )

    target.refresh_from_db()
    assert target.is_active is False
    assert request_obj.initiator == AccountDeletionInitiator.ADMIN
    assert request_obj.requested_by == superuser


def test_non_superuser_cannot_delete_another_account():
    target = _member()
    staff = StaffUserFactory()

    with pytest.raises(PermissionDenied):
        account_deletion_request(user=target, requested_by=staff, password=None)


def test_inactive_superuser_cannot_delete_another_account():
    target = _member()
    superuser = _superuser(is_active=False)

    with pytest.raises(PermissionDenied):
        account_deletion_request(user=target, requested_by=superuser, password=None)


def test_superuser_cannot_target_themself():
    superuser = _superuser()
    _superuser()

    with pytest.raises(PermissionDenied):
        account_deletion_request(user=superuser, requested_by=superuser, password=PASSWORD)


def test_last_superuser_is_blocked():
    # A requester can only be another active superuser, so the last-superuser
    # blocker is reached when the permission check sees an active superuser
    # but no *other* active superuser remains (e.g. the requester was
    # deactivated concurrently). Simulate that by checking with the requester
    # already inactive in the database.
    target = _superuser()
    requester = _superuser()
    type(requester).objects.filter(pk=requester.pk).update(is_active=False)
    _superuser(is_active=False)  # Inactive superusers never count.

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_request(user=target, requested_by=requester, password=None)

    assert _code(exc_info) == ["deletion_blocked"]
    target.refresh_from_db()
    assert target.is_active is True


def test_superuser_target_with_another_active_superuser_is_allowed():
    target = _superuser()
    requester = _superuser()

    request_obj = account_deletion_request(
        user=target, requested_by=requester, password=None
    )

    assert request_obj.status == AccountDeletionStatus.PENDING


def test_staff_owner_is_blocked_for_admin_request():
    target = StaffUserFactory()
    OrganizationFactory(owner=target)

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_request(user=target, requested_by=_superuser(), password=None)

    assert _code(exc_info) == ["deletion_blocked"]


# --- cancel -----------------------------------------------------------------


def test_valid_token_cancels_and_reactivates(mailoutbox, django_capture_on_commit_callbacks):
    user = _member()
    request_obj = account_deletion_request(user=user, requested_by=user, password=PASSWORD)
    token = request_obj.cancel_token

    with django_capture_on_commit_callbacks(execute=True):
        returned_user = account_deletion_cancel(token=token)

    request_obj.refresh_from_db()
    user.refresh_from_db()
    assert returned_user == user
    assert user.is_active is True
    assert request_obj.status == AccountDeletionStatus.CANCELLED
    assert request_obj.cancelled_at is not None
    assert request_obj.cancel_token is None
    assert [m.subject for m in mailoutbox][-1].startswith("Your account is staying")


def test_used_token_is_rejected():
    user = _member()
    request_obj = account_deletion_request(user=user, requested_by=user, password=PASSWORD)
    token = request_obj.cancel_token
    account_deletion_cancel(token=token)

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_cancel(token=token)

    assert _code(exc_info) == ["deletion_link_invalid"]


@pytest.mark.parametrize("token", ["not-a-real-token", ""])
def test_unknown_or_empty_token_is_rejected(token):
    with pytest.raises(ValidationError) as exc_info:
        account_deletion_cancel(token=token)

    assert _code(exc_info) == ["deletion_link_invalid"]


def test_expired_token_is_rejected():
    user = _member()
    request_obj = account_deletion_request(user=user, requested_by=user, password=PASSWORD)
    request_obj.scheduled_purge_at = timezone.now() - timedelta(minutes=1)
    request_obj.save(update_fields=["scheduled_purge_at"])

    with pytest.raises(ValidationError) as exc_info:
        account_deletion_cancel(token=request_obj.cancel_token)

    assert _code(exc_info) == ["deletion_link_invalid"]
    user.refresh_from_db()
    assert user.is_active is False


def test_superuser_admin_cancel():
    user = _member()
    account_deletion_request(user=user, requested_by=user, password=PASSWORD)
    superuser = _superuser()

    request_obj = account_deletion_admin_cancel(user=user, cancelled_by=superuser)

    user.refresh_from_db()
    assert request_obj.status == AccountDeletionStatus.CANCELLED
    assert user.is_active is True


def test_admin_cancel_requires_superuser():
    user = _member()
    account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    with pytest.raises(PermissionDenied):
        account_deletion_admin_cancel(user=user, cancelled_by=StaffUserFactory())


def test_admin_cancel_without_pending_request():
    with pytest.raises(ValidationError) as exc_info:
        account_deletion_admin_cancel(user=_member(), cancelled_by=_superuser())

    assert _code(exc_info) == ["deletion_not_pending"]


def test_new_request_after_cancel_reuses_row_with_new_token():
    user = _member()
    first = account_deletion_request(user=user, requested_by=user, password=PASSWORD)
    first_token = first.cancel_token
    account_deletion_cancel(token=first_token)
    user.refresh_from_db()

    second = account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    assert second.pk == first.pk
    assert second.status == AccountDeletionStatus.PENDING
    assert second.cancel_token not in (None, first_token)
    assert second.cancelled_at is None
    assert AccountDeletionRequest.objects.filter(user=user).count() == 1
