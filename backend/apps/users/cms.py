"""Accounts in the CMS at /cms/: user and role management, for superusers only.

Wagtail checks only the add, change and delete permissions of the model. It does not
know our rule that nobody hands out more than they hold. Other staff manage users and
roles in the Django admin, which follows that rule (``apps/users/admin.py``).
"""

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib.auth import get_user_model
from wagtail.admin.forms.account import NameEmailForm
from wagtail.permission_policies import ModelPermissionPolicy
from wagtail.users.forms import UserCreationForm, UserEditForm
from wagtail.users.views.bulk_actions import (
    AssignRoleBulkAction,
    DeleteBulkAction,
    SetActiveStateBulkAction,
)
from wagtail.users.views.groups import GroupViewSet
from wagtail.users.views.users import UserViewSet

from apps.users.forms import username_clean


class SuperuserPermissionPolicy(ModelPermissionPolicy):
    """Allow every action to active superusers, and none to anyone else."""

    def user_has_permission(self, user: Any, action: str) -> bool:
        return bool(user.is_active and user.is_superuser)

    def users_with_any_permission(self, actions: Any) -> Any:
        return get_user_model().objects.filter(is_active=True, is_superuser=True)


class CmsUserCreationForm(UserCreationForm):
    """Ask for a username, and not for the names that Wagtail expects.

    Our accounts have no first or last name, so Wagtail's fields would save nothing.
    """

    first_name = None
    last_name = None

    class Meta(UserCreationForm.Meta):
        fields = ("email", "username", "is_superuser", "groups")

    def clean_username(self) -> str:
        return username_clean(self.cleaned_data["username"], user_id=None)


class CmsUserEditForm(UserEditForm):
    """The same fields, for an account that exists."""

    first_name = None
    last_name = None

    class Meta(UserEditForm.Meta):
        fields = ("email", "username", "is_active", "is_superuser", "groups")

    def clean_username(self) -> str:
        return username_clean(self.cleaned_data["username"], user_id=self.instance.pk)


class CmsEmailForm(NameEmailForm):
    """Ask people for their email address only, on their own account page."""

    first_name = None
    last_name = None

    class Meta(NameEmailForm.Meta):
        fields = ("email",)


class SuperuserUserViewSet(UserViewSet):
    """The user pages."""

    create_template_name = "users/cms/create.html"
    edit_template_name = "users/cms/edit.html"

    def get_form_class(self, for_update: bool = False) -> type[forms.ModelForm]:
        return CmsUserEditForm if for_update else CmsUserCreationForm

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
