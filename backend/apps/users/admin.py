"""Admin configuration for users app."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.core.exceptions import ValidationError
from rest_framework.exceptions import ValidationError as ApiValidationError

from apps.common.admin import HidePrivateRelationsMixin
from apps.legal.admin import TermsAcceptanceInline
from apps.users.models import (
    AccountDeletionRequest,
    CustomUser,
    WebAuthnCredential,
)
from apps.users.services import username_is_taken, validate_username_format


def _clean_username(username: str, *, user_id: int | None) -> str:
    """Apply the rules of registration to a username typed in the admin."""
    try:
        username = validate_username_format(username=username)
    except ApiValidationError as error:
        raise ValidationError(
            [str(message) for message in error.detail["username"]]  # type: ignore[call-overload,index]
        ) from error
    if username_is_taken(username=username, exclude_user_id=user_id):
        raise ValidationError("This username is already in use.")
    return username


class CustomUserCreationForm(AdminUserCreationForm):
    def clean_username(self) -> str:
        return _clean_username(self.cleaned_data["username"], user_id=None)


class CustomUserChangeForm(UserChangeForm):
    def clean_username(self) -> str:
        return _clean_username(self.cleaned_data["username"], user_id=self.instance.pk)


@admin.register(CustomUser)
class CustomUserAdmin(HidePrivateRelationsMixin, BaseUserAdmin):
    """Admin interface for CustomUser model.

    Customizes the default UserAdmin to work with email-based
    authentication instead of username-based.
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


@admin.register(WebAuthnCredential)
class WebAuthnCredentialAdmin(admin.ModelAdmin):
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
        "credential_id",
        "public_key",
        "sign_count",
        "webauthn_user_id",
        "created_at",
    )
    raw_id_fields = ("user",)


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
