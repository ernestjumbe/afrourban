"""Admin registration for organizations models."""

from typing import Any

from django import forms
from django.contrib import admin

from apps.common.admin import HidePrivateRelationsMixin
from apps.images.forms import ProcessedImagesMixin
from apps.images.kinds import ImageKind
from apps.organizations.models import Organization, build_physical_address
from apps.organizations.services import ONE_ADDRESS_ERROR, STREET_REQUIRED_ERROR


class OrganizationAdminForm(forms.ModelForm):
    """Keeps the parts of an address in step, as the API does."""

    class Meta:
        model = Organization
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        """Build the address from its parts, or remove them for a new whole one."""

        super().clean()
        data = self.cleaned_data
        changed = set(self.changed_data)
        # Browsers send other line breaks than the saved ones, which is no change.
        whole = "\n".join((data.get("physical_address") or "").split("\r\n"))
        whole_changed = whole != (self.initial.get("physical_address") or "")
        data["physical_address"] = whole
        parts_changed = bool(changed & {"address_street", "address_postcode"})
        if data.get("is_online_only") or self.errors:
            return data

        street = (data.get("address_street") or "").strip()
        postcode = (data.get("address_postcode") or "").strip()
        if parts_changed and (street or postcode):
            if whole_changed and whole:
                self.add_error("physical_address", ONE_ADDRESS_ERROR)
                return data
            if not street:
                self.add_error("address_street", STREET_REQUIRED_ERROR)
                return data
            data["physical_address"] = build_physical_address(
                street=street, postcode=postcode
            )
        elif whole_changed:
            street = postcode = ""

        # No blank text beside null, which means the same.
        data["address_street"] = street or None
        data["address_postcode"] = postcode or None
        if parts_changed or whole_changed or "place" in changed:
            # They are of the old address.
            self.instance.latitude = self.instance.longitude = None
        return data


@admin.register(Organization)
class OrganizationAdmin(ProcessedImagesMixin, HidePrivateRelationsMixin, admin.ModelAdmin):
    """Admin interface for organization records."""

    form = OrganizationAdminForm
    image_kinds = {
        "logo": ImageKind.ORGANIZATION_LOGO,
        "cover_image": ImageKind.ORGANIZATION_COVER,
    }
    list_display = (
        "name",
        "owner",
        "organization_type",
        "is_online_only",
        "created_at",
        "updated_at",
    )
    list_filter = ("organization_type", "is_online_only", "created_at", "updated_at")
    search_fields = ("name", "description", "owner__email")
    ordering = ("-created_at", "name")
    raw_id_fields = ("owner",)
    autocomplete_fields = ("place",)
    readonly_fields = ("latitude", "longitude", "created_at", "updated_at")

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "owner",
                    "name",
                    "description",
                    "organization_type",
                )
            },
        ),
        (
            "Presence",
            {
                "fields": (
                    "is_online_only",
                    "physical_address",
                    "address_street",
                    "address_postcode",
                    "place",
                    "latitude",
                    "longitude",
                )
            },
        ),
        (
            "Contact",
            {
                "fields": (
                    "website_url",
                    "contact_email",
                    "contact_phone",
                )
            },
        ),
        (
            "Branding",
            {
                "fields": (
                    "logo",
                    "cover_image",
                )
            },
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )
