"""Admin configuration for users app."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied as ApiPermissionDenied

from apps.common.admin import HidePrivateRelationsMixin
from apps.legal.admin import TermsAcceptanceInline
from apps.users.forms import username_clean
from apps.users.models import (
    AccountDeletionRequest,
    CustomUser,
    WebAuthnCredential,
)
from apps.users.services import (
    permissions_grant_check,
    roles_grant_check,
    user_change_check,
)


@contextmanager
def _refusal_as_form_error() -> Iterator[None]:
    """Show a refusal of the services next to the field."""
    try:
        yield
    except ApiPermissionDenied as error:
        raise ValidationError(str(error.detail)) from error


def _may_change_account(request: Any, user: Any) -> bool:
    """Return whether the signed-in person may change this account."""
    try:
        user_change_check(actor=request.user, user=user)
    except ApiPermissionDenied:
        return False
    return True


class CustomUserCreationForm(AdminUserCreationForm):
    def clean_username(self) -> str:
        return username_clean(self.cleaned_data["username"], user_id=None)


class CustomUserChangeForm(UserChangeForm):
    actor: CustomUser  # Set by CustomUserAdmin.get_form.

    def clean_username(self) -> str:
        return username_clean(self.cleaned_data["username"], user_id=self.instance.pk)

    def clean_groups(self) -> Any:
        roles = self.cleaned_data["groups"]
        with _refusal_as_form_error():
            roles_grant_check(
                actor=self.actor, roles=roles, current=self.instance.groups.all()
            )
        return roles

    def clean_user_permissions(self) -> Any:
        permissions = self.cleaned_data["user_permissions"]
        with _refusal_as_form_error():
            permissions_grant_check(
                actor=self.actor,
                permissions=permissions,
                current=self.instance.user_permissions.all(),
            )
        return permissions


class RoleForm(forms.ModelForm):
    actor: CustomUser  # Set by RoleAdmin.get_form.

    def clean_permissions(self) -> Any:
        permissions = self.cleaned_data["permissions"]
        with _refusal_as_form_error():
            permissions_grant_check(
                actor=self.actor,
                permissions=permissions,
                current=self.instance.permissions.all() if self.instance.pk else (),
            )
        return permissions


@admin.register(CustomUser)
class CustomUserAdmin(HidePrivateRelationsMixin, BaseUserAdmin):
    """Admin interface for CustomUser model.

    Customizes the default UserAdmin to work with email-based
    authentication instead of username-based. Staff who are not superusers follow
    the rules of the staff API: they cannot change a superuser or make one, and can
    add only permissions they hold and roles they have.
    """

    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    list_display = (
        "email",
        "username",
        "is_active",
        "is_staff",
        "is_superuser",
        "date_joined",
        "last_login",
    )
    list_filter = ("is_active", "is_staff", "is_superuser", "date_joined")
    search_fields = ("email", "username")
    ordering = ("-date_joined",)
    filter_horizontal = ("groups", "user_permissions")

    # Fieldsets for the change form
    fieldsets = (
        (None, {"fields": ("email", "username", "password")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    # Fieldsets for the add form (creating new users)
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "username",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )

    readonly_fields = ("date_joined", "last_login")
    inlines = [TermsAcceptanceInline]

    def get_form(self, request: Any, obj: Any = None, **kwargs: Any) -> Any:
        form = super().get_form(request, obj, **kwargs)
        form.actor = request.user  # Django makes a new form class for each request.
        return form

    def get_readonly_fields(self, request: Any, obj: Any = None) -> Any:
        fields = super().get_readonly_fields(request, obj)
        return fields if request.user.is_superuser else (*fields, "is_superuser")

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        """Also decides who may set the password."""
        return super().has_change_permission(request, obj) and self._may_change(
            request, obj
        )

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return super().has_delete_permission(request, obj) and self._may_change(
            request, obj
        )

    @staticmethod
    def _may_change(request: Any, obj: Any) -> bool:
        return obj is None or _may_change_account(request, obj)


admin.site.unregister(Group)


@admin.register(Group)
class RoleAdmin(BaseGroupAdmin):
    """Django's admin for roles, where staff can add only permissions they hold."""

    form = RoleForm

    def get_form(self, request: Any, obj: Any = None, **kwargs: Any) -> Any:
        form = super().get_form(request, obj, **kwargs)
        form.actor = request.user  # Django makes a new form class for each request.
        return form


@admin.register(WebAuthnCredential)
class WebAuthnCredentialAdmin(admin.ModelAdmin):
    """Admin for passkeys, which sign in the account they belong to.

    Nobody can add one or give it to another account: only the person who holds the
    device can register it. The passkeys of a superuser follow the rules of their
    account, so other staff can only look at them.
    """

    list_display = (
        "id",
        "user",
        "device_label",
        "is_enabled",
        "sign_count",
        "created_at",
    )
    list_filter = ("is_enabled", "created_at")
    search_fields = ("user__email", "device_label")
    readonly_fields = (
        "user",
        "credential_id",
        "public_key",
        "sign_count",
        "webauthn_user_id",
        "created_at",
    )

    def has_add_permission(self, request: Any) -> bool:
        return False

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        return super().has_change_permission(request, obj) and self._may_change(
            request, obj
        )

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return super().has_delete_permission(request, obj) and self._may_change(
            request, obj
        )

    @staticmethod
    def _may_change(request: Any, obj: Any) -> bool:
        return obj is None or _may_change_account(request, obj.user)


@admin.register(AccountDeletionRequest)
class AccountDeletionRequestAdmin(admin.ModelAdmin):
    """Read-only admin view of account deletion requests.

    Requests are created and changed only through the users services, so
    the admin cannot add, edit or delete them. The cancel token is never shown.
    """

    list_display = (
        "user_id_snapshot",
        "status",
        "initiator",
        "requested_at",
        "scheduled_purge_at",
    )
    list_filter = ("status", "initiator")
    search_fields = ("user_id_snapshot",)
    ordering = ("-requested_at", "-id")
    exclude = ("cancel_token",)
    readonly_fields = (
        "user",
        "requested_by",
        "initiator",
        "status",
        "requested_at",
        "scheduled_purge_at",
        "cancelled_at",
        "purged_at",
        "failure_reason",
        "user_id_snapshot",
    )

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_change_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False
