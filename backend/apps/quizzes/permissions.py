"""Staff permission helpers for quiz APIs."""

from __future__ import annotations

from typing import Any

from apps.users.permissions import HasPermission, IsStaffUser

# HasPermission allows requests when no permission is required, so unmapped
# HTTP methods must resolve to a permission that no user holds.
UNMAPPED_METHOD_PERMISSION = "quizzes.__unmapped__"

STAFF_PERMISSION_CLASSES = [IsStaffUser, HasPermission]


class StaffModelPermissionMixin:
    """Map HTTP methods to Django model permissions, failing closed."""

    request: Any
    required_permissions: dict[str, str] = {}

    @property
    def required_permission(self) -> str:
        """Return the permission required for the current request method."""

        return self.required_permissions.get(
            self.request.method, UNMAPPED_METHOD_PERMISSION
        )
