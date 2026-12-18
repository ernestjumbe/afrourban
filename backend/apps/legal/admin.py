"""Django admin for Terms of Service records (read-only audit trail).

Legal page content is edited in the Wagtail admin at /cms/, not here.
"""

from typing import Any

from django.contrib import admin

from apps.legal.models import TermsAcceptance, TermsVersion


class ReadOnlyAdminMixin:
    """Disallow add, change and delete: these records are an audit trail."""

    def has_add_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False


@admin.register(TermsVersion)
class TermsVersionAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("version", "effective_date", "published_at", "page")
    ordering = ("-published_at",)


@admin.register(TermsAcceptance)
class TermsAcceptanceAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("user", "terms_version", "source", "accepted_at", "ip_address")
    list_filter = ("terms_version", "source")
    search_fields = ("user__email",)
    list_select_related = ("user", "terms_version")
    ordering = ("-accepted_at",)


class TermsAcceptanceInline(ReadOnlyAdminMixin, admin.TabularInline):
    """Acceptance history shown on the user admin page."""

    model = TermsAcceptance
    fk_name = "user"
    extra = 0
    fields = ("terms_version", "source", "accepted_at", "ip_address", "user_agent")
    readonly_fields = fields
    ordering = ("-accepted_at",)
