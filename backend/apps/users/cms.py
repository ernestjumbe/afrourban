"""User and role management in the CMS at /cms/, for superusers only.

Wagtail checks only the add, change and delete permissions of the model. It does not
know our rule that nobody hands out more than they hold. Other staff manage users and
roles in the Django admin, which follows that rule (``apps/users/admin.py``).
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model
from wagtail.permission_policies import ModelPermissionPolicy
from wagtail.users.views.bulk_actions import (
    AssignRoleBulkAction,
    DeleteBulkAction,
    SetActiveStateBulkAction,
)
from wagtail.users.views.groups import GroupViewSet
from wagtail.users.views.users import UserViewSet


class SuperuserPermissionPolicy(ModelPermissionPolicy):
    """Allow every action to active superusers, and none to anyone else."""

    def user_has_permission(self, user: Any, action: str) -> bool:
        return bool(user.is_active and user.is_superuser)

    def users_with_any_permission(self, actions: Any) -> Any:
        return get_user_model().objects.filter(is_active=True, is_superuser=True)


class SuperuserUserViewSet(UserViewSet):
    """The user pages."""

    @property
    def permission_policy(self) -> SuperuserPermissionPolicy:
        return SuperuserPermissionPolicy(self.model)


class SuperuserGroupViewSet(GroupViewSet):
    """The role pages."""

    @property
    def permission_policy(self) -> SuperuserPermissionPolicy:
        return SuperuserPermissionPolicy(self.model)


class SuperuserAssignRole(AssignRoleBulkAction):
    """Give a role to the users selected in the list."""

    permission_policy = SuperuserPermissionPolicy(get_user_model())


class SuperuserDelete(DeleteBulkAction):
    """Delete the users selected in the list."""

    permission_policy = SuperuserPermissionPolicy(get_user_model())


class SuperuserSetActiveState(SetActiveStateBulkAction):
    """Activate or deactivate the users selected in the list."""

    permission_policy = SuperuserPermissionPolicy(get_user_model())
