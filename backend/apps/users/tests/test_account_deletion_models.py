"""Model tests for account deletion requests."""

from __future__ import annotations

import pytest
from django.db import IntegrityError, transaction

from apps.users.models import AccountDeletionRequest, AccountDeletionStatus
from apps.users.tests.factories import AccountDeletionRequestFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_factory_creates_pending_request_for_inactive_user():
    request_obj = AccountDeletionRequestFactory()

    assert request_obj.status == AccountDeletionStatus.PENDING
    assert request_obj.user is not None
    assert request_obj.user.is_active is False
    assert request_obj.user_id_snapshot == request_obj.user.pk
    assert request_obj.scheduled_purge_at > request_obj.requested_at
    assert len(request_obj.cancel_token) <= AccountDeletionRequest.CANCEL_TOKEN_MAX_LENGTH


def test_user_can_have_only_one_deletion_request():
    request_obj = AccountDeletionRequestFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        AccountDeletionRequestFactory(user=request_obj.user)


def test_request_row_survives_user_deletion_with_null_user():
    request_obj = AccountDeletionRequestFactory()
    user_id = request_obj.user.pk

    request_obj.user.delete()
    request_obj.refresh_from_db()

    assert request_obj.user is None
    assert request_obj.requested_by is None
    assert request_obj.user_id_snapshot == user_id


def test_cleared_cancel_tokens_do_not_collide():
    first = AccountDeletionRequestFactory(cancel_token=None)
    second = AccountDeletionRequestFactory(cancel_token=None)

    assert first.cancel_token is None
    assert second.cancel_token is None


def test_string_representation_uses_snapshot_and_status():
    user = UserFactory()
    request_obj = AccountDeletionRequestFactory(user=user, requested_by=user)

    assert str(request_obj) == (
        f"AccountDeletionRequest(user={user.pk}, status=pending)"
    )
