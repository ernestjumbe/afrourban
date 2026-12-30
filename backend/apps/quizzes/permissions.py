"""Staff permission helpers for quiz APIs, shared with the users app."""

from apps.users.permissions import (
    STAFF_PERMISSION_CLASSES,
    UNMAPPED_METHOD_PERMISSION,
    StaffModelPermissionMixin,
)

__all__ = [
    "STAFF_PERMISSION_CLASSES",
    "UNMAPPED_METHOD_PERMISSION",
    "StaffModelPermissionMixin",
]
