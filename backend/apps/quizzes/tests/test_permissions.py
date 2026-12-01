"""Tests for quiz staff permission helpers."""

from __future__ import annotations

import pytest
from rest_framework.test import APIRequestFactory

from apps.quizzes.permissions import (
    STAFF_PERMISSION_CLASSES,
    UNMAPPED_METHOD_PERMISSION,
    StaffModelPermissionMixin,
)
from apps.users.permissions import HasPermission
from apps.users.tests.factories import StaffUserFactory


class _View(StaffModelPermissionMixin):
    required_permissions = {"GET": "quizzes.view_quiz"}

    def __init__(self, request):
        self.request = request


def _view(method: str) -> _View:
    request = getattr(APIRequestFactory(), method.lower())("/")
    return _View(request)


def test_mapped_method_returns_its_permission():
    assert _view("GET").required_permission == "quizzes.view_quiz"


def test_unmapped_method_returns_truthy_sentinel():
    permission = _view("DELETE").required_permission

    assert permission == UNMAPPED_METHOD_PERMISSION
    assert permission


def test_staff_permission_classes_include_staff_and_model_checks():
    assert HasPermission in STAFF_PERMISSION_CLASSES
    assert len(STAFF_PERMISSION_CLASSES) == 2


@pytest.mark.django_db
def test_unmapped_method_denies_staff_without_permission():
    staff = StaffUserFactory()
    view = _view("DELETE")
    view.request.user = staff

    assert HasPermission().has_permission(view.request, view) is False
