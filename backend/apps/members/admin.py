"""Django admin for reports about profiles. Follows and blocks are not shown."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.core.files.storage import default_storage
from django.db.models import F, QuerySet
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.members.models import ProfileReport


class OpenReportFilter(admin.SimpleListFilter):
    """Filter reports by whether staff have handled them."""

    title = "state"
    parameter_name = "state"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        """Offer open and handled reports."""

        return [("open", "Open"), ("handled", "Handled")]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[ProfileReport]
    ) -> QuerySet[ProfileReport]:
        """Apply the chosen state."""

        if self.value() == "open":
            return queryset.filter(handled_at__isnull=True)
        if self.value() == "handled":
            return queryset.filter(handled_at__isnull=False)
        return queryset


@admin.register(ProfileReport)
class ProfileReportAdmin(admin.ModelAdmin):
    """Profiles that people reported. Staff can only mark them as handled."""

    actions = ("mark_as_handled",)
    fields = (
        "reason",
        "note",
        "reported_name",
        "reported_username",
        "reported_bio",
        "reported_picture",
        "reported_user",
        "profile",
        "reported_by",
        "created_at",
        "handled_at",
        "handled_by",
    )
    readonly_fields = fields
    list_display = (
        "id",
        "reason",
        "reported_name",
        "reported_username",
        "profile",
        "created_at",
        "handled_at",
        "handled_by",
    )
    list_filter = (OpenReportFilter, "reason", "created_at")
    search_fields = ("reported_name", "reported_username", "reported_user__email")
    list_select_related = ("reported_user", "handled_by")

    def get_ordering(self, request: HttpRequest) -> list[Any]:
        """Show open reports first, then the newest."""

        return [F("handled_at").desc(nulls_first=True), "-created_at", "-id"]

    @admin.display(description="Reported picture")
    def reported_picture(self, obj: ProfileReport) -> str:
        """Show the picture as it was. It stays until the report is handled."""

        name = obj.reported_avatar
        if not name:
            return "-"
        if not default_storage.exists(name):
            return "The picture is no longer stored."
        return format_html(
            '<img src="{}" alt="The reported picture" style="max-width: 400px">',
            default_storage.url(name),
        )

    @admin.display(description="Change the profile")
    def profile(self, obj: ProfileReport) -> str:
        """Link to the profile, where staff can change the name, bio and picture."""

        url = reverse("admin:profiles_profile_change", args=[obj.reported_user_id])
        return format_html('<a href="{}">Open the profile</a>', url)

    @admin.action(description="Mark as handled", permissions=["change"])
    def mark_as_handled(
        self, request: HttpRequest, queryset: QuerySet[ProfileReport]
    ) -> None:
        """Store who handled the open reports, and when."""

        count = queryset.filter(handled_at__isnull=True).update(
            handled_at=timezone.now(), handled_by=request.user
        )
        self.message_user(request, f"Reports marked as handled: {count}.")

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Reports are made on the profile page only."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Reports go only when the reported account is deleted."""

        return False
