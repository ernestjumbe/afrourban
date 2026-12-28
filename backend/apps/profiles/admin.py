"""Admin configuration for profiles app."""

from datetime import date
from typing import Any

from django import forms
from django.contrib import admin
from django.http import HttpRequest

from apps.images.forms import ProcessedImagesMixin
from apps.images.kinds import ImageKind
from apps.profiles.age import MINIMUM_AGE, UNDER_MINIMUM_AGE_MESSAGE, is_under
from apps.profiles.models import GroupPolicy, Policy, Profile
from apps.profiles.services import date_of_birth_set


class ProfileAdminForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = "__all__"

    def clean_date_of_birth(self) -> date | None:
        value: date | None = self.cleaned_data["date_of_birth"]
        if value is not None and is_under(MINIMUM_AGE, value):
            raise forms.ValidationError(UNDER_MINIMUM_AGE_MESSAGE)
        return value


@admin.register(Profile)
class ProfileAdmin(ProcessedImagesMixin, admin.ModelAdmin):
    """Admin interface for Profile model.

    Staff correct a wrong date of birth here (FR-56). What a member shows on their
    profile page is their own choice, so those settings can only be read.
    """

    form = ProfileAdminForm
    image_kinds = {"avatar": ImageKind.AVATAR}
    list_display = (
        "user",
        "display_name",
        "phone_number",
        "date_of_birth",
        "age_verification_status",
        "age_verified_at",
        "created_at",
    )
    list_filter = ("age_verification_status", "created_at", "updated_at")
    search_fields = (
        "user__email",
        "user__username",
        "display_name",
        "phone_number",
    )
    ordering = ("-created_at",)
    readonly_fields = (
        "user",
        "age_verified_at",
        "is_private",
        "show_solo_quizzes",
        "show_group_quizzes",
        "show_following",
        "show_followers",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (None, {"fields": ("user", "display_name", "bio")}),
        ("Contact", {"fields": ("phone_number",)}),
        ("Personal", {"fields": ("date_of_birth", "avatar")}),
        (
            "Age Verification",
            {"fields": ("age_verification_status", "age_verified_at")},
        ),
        (
            "Profile page",
            {
                "fields": (
                    "is_private",
                    "show_solo_quizzes",
                    "show_group_quizzes",
                    "show_following",
                    "show_followers",
                )
            },
        ),
        ("Settings", {"fields": ("preferences",)}),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )

    def save_model(
        self, request: HttpRequest, obj: Profile, form: forms.ModelForm, change: bool
    ) -> None:
        """Save a changed date of birth through the service, never directly."""
        if change and "date_of_birth" in form.changed_data:
            corrected = obj.date_of_birth
            obj.date_of_birth = form.initial["date_of_birth"]
            super().save_model(request, obj, form, change)
            date_of_birth_set(profile=obj, date_of_birth=corrected)
            return
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Profiles are created with their account, never by hand."""
        return False


class GroupPolicyInline(admin.TabularInline):
    """Inline admin for GroupPolicy in Policy admin."""

    model = GroupPolicy
    extra = 1
    autocomplete_fields = ["group"]


@admin.register(Policy)
class PolicyAdmin(admin.ModelAdmin):
    """Admin interface for Policy model."""

    list_display = (
        "name",
        "is_active",
        "description_preview",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "description")
    ordering = ("name",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [GroupPolicyInline]

    fieldsets = (
        (None, {"fields": ("name", "description", "is_active")}),
        (
            "Conditions",
            {
                "fields": ("conditions",),
                "description": (
                    "JSON conditions: time_window, ip_whitelist, require_mfa, "
                    "max_requests_per_hour"
                ),
            },
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )

    @admin.display(description="Description")
    def description_preview(self, obj: Policy) -> str:
        """Return truncated description for list display."""
        if obj.description and len(obj.description) > 50:
            return f"{obj.description[:50]}..."
        return obj.description or "-"


@admin.register(GroupPolicy)
class GroupPolicyAdmin(admin.ModelAdmin):
    """Admin interface for GroupPolicy model."""

    list_display = ("group", "policy", "created_at")
    list_filter = ("group", "policy", "created_at")
    search_fields = ("group__name", "policy__name")
    ordering = ("-created_at",)
    autocomplete_fields = ["group", "policy"]
    readonly_fields = ("created_at",)
