"""Serializers for organization API input and output."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers
from rest_framework.exceptions import ValidationError as DRFValidationError

from apps.organizations.models import Organization, OrganizationKind, OrganizationType
from apps.organizations.services import validate_organization_image
from apps.places.serializers import CoordinatesInputSerializer, PlaceSerializer


class OrganizationOptionalInputSerializer(CoordinatesInputSerializer):
    """Optional address parts and contact details, for create and patch requests."""

    address_street = serializers.CharField(
        max_length=Organization.STREET_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Street and number. Send it in place of `physical_address`.",
    )
    address_postcode = serializers.CharField(
        max_length=Organization.POSTCODE_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Postcode or zipcode, if the address has one. Goes with a street.",
    )

    place_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        help_text=(
            "Town or city, from `GET /api/v1/places/`. Cleared when the "
            "organization is online-only."
        ),
    )

    website_url = serializers.URLField(
        max_length=Organization.WEBSITE_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Website or social media page. Only http and https.",
    )
    contact_email = serializers.EmailField(
        max_length=254,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Email address people can write to.",
    )
    contact_phone = serializers.CharField(
        max_length=Organization.PHONE_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Phone number people can call.",
    )


class OrganizationCreateInputSerializer(OrganizationOptionalInputSerializer):
    """Input serializer for organization create requests."""

    name = serializers.CharField(
        max_length=Organization.NAME_MAX_LENGTH,
        trim_whitespace=True,
        help_text="Public organization name.",
    )
    description = serializers.CharField(
        trim_whitespace=True,
        help_text="Public organization description or bio.",
    )
    organization_type = serializers.ChoiceField(
        choices=OrganizationType.choices,
        help_text="Primary organization category.",
    )
    is_online_only = serializers.BooleanField(
        help_text="Whether the organization operates exclusively online.",
    )
    physical_address = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        trim_whitespace=True,
        help_text=(
            "Whole address when the organization is not online-only. Send this or "
            "`address_street`, not both."
        ),
    )


class OrganizationListQuerySerializer(serializers.Serializer):
    """Query serializer for organization collection reads."""

    owner_scope = serializers.ChoiceField(
        choices=(("all", "all"), ("mine", "mine")),
        required=False,
        default="all",
        help_text="Whether to show all organizations or only the viewer's own.",
    )
    organization_type = serializers.ChoiceField(
        choices=OrganizationType.choices,
        required=False,
        allow_null=True,
        help_text="Filter to one organization type.",
    )
    kind = serializers.ChoiceField(
        choices=OrganizationKind.choices,
        required=False,
        help_text="Filter to a group of organization types that belong together.",
    )
    # allow_null: DRF reads a boolean missing from a query string as False otherwise,
    # which would hide online-only organizations from the unfiltered list.
    is_online_only = serializers.BooleanField(
        required=False,
        allow_null=True,
        help_text="Filter by online-only presence mode.",
    )
    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text=(
            "Case-insensitive search. Every word has to be in the name, "
            "description, address, town or country, or name the type or kind of "
            "organization."
        ),
    )
    place = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        help_text=(
            "Town, country, or both separated by a comma, in any spelling in the "
            "standard list. `online`: only online-only organizations. An unknown "
            "place is an error."
        ),
    )
    ordering = serializers.CharField(
        required=False,
        default="-created_at",
        help_text="Requested ordering. Unsupported values fall back to -created_at.",
    )
    page = serializers.IntegerField(
        required=False,
        default=1,
        min_value=1,
        help_text="Requested page number.",
    )
    page_size = serializers.IntegerField(
        required=False,
        default=20,
        min_value=1,
        help_text="Requested page size. Values above 100 are clamped.",
    )

    def validate_page_size(self, value: int) -> int:
        """Clamp page size to the documented maximum."""

        return min(value, 100)


class OrganizationSummarySerializer(serializers.Serializer):
    """Output serializer for organization collection and detail payloads."""

    id = serializers.IntegerField(read_only=True)
    owner_id = serializers.IntegerField(source="owner.id", read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    organization_type = serializers.CharField(read_only=True)
    is_online_only = serializers.BooleanField(read_only=True)
    physical_address = serializers.CharField(read_only=True, allow_null=True)
    place = PlaceSerializer(read_only=True, allow_null=True)
    logo_url = serializers.SerializerMethodField()
    cover_image_url = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_logo_url(self, obj: Organization) -> str | None:
        """Return the absolute logo URL when available."""

        return _build_media_url(self.context.get("request"), obj.logo)

    def get_cover_image_url(self, obj: Organization) -> str | None:
        """Return the absolute cover-image URL when available."""

        return _build_media_url(self.context.get("request"), obj.cover_image)


class OrganizationDetailSerializer(OrganizationSummarySerializer):
    """Output serializer for organization detail and mutation responses."""

    address_street = serializers.CharField(read_only=True, allow_null=True)
    address_postcode = serializers.CharField(read_only=True, allow_null=True)
    latitude = serializers.FloatField(read_only=True, allow_null=True)
    longitude = serializers.FloatField(read_only=True, allow_null=True)
    website_url = serializers.CharField(read_only=True, allow_null=True)
    contact_email = serializers.CharField(read_only=True, allow_null=True)
    contact_phone = serializers.CharField(read_only=True, allow_null=True)


class OrganizationPublicSerializer(serializers.Serializer):
    """What anyone may see of an organization: no owner, address or contact details."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    organization_type = serializers.CharField(read_only=True)


class OrganizationPlaceSerializer(serializers.Serializer):
    """A town with at least one organization."""

    country = serializers.CharField(read_only=True)
    city = serializers.CharField(read_only=True)


class OrganizationPlaceListSerializer(serializers.Serializer):
    """Every town with an organization."""

    results = OrganizationPlaceSerializer(many=True, read_only=True)


class OrganizationListResponseSerializer(serializers.Serializer):
    """Pagination envelope serializer for organization collection responses."""

    count = serializers.IntegerField(read_only=True)
    next = serializers.CharField(read_only=True, allow_null=True)
    previous = serializers.CharField(read_only=True, allow_null=True)
    results = OrganizationSummarySerializer(many=True, read_only=True)


class OrganizationUpdateInputSerializer(OrganizationOptionalInputSerializer):
    """Input serializer for organization patch requests."""

    name = serializers.CharField(
        max_length=Organization.NAME_MAX_LENGTH,
        required=False,
        trim_whitespace=True,
        help_text="Updated public organization name.",
    )
    description = serializers.CharField(
        required=False,
        trim_whitespace=True,
        help_text="Updated public organization description or bio.",
    )
    organization_type = serializers.ChoiceField(
        choices=OrganizationType.choices,
        required=False,
        help_text="Updated primary organization category.",
    )
    is_online_only = serializers.BooleanField(
        required=False,
        help_text="Whether the organization operates exclusively online.",
    )
    physical_address = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        trim_whitespace=True,
        help_text=(
            "Updated whole address. Removes the saved street, postcode and coordinates. "
            "Send this or `address_street`, not both."
        ),
    )


class OrganizationLogoUploadSerializer(serializers.Serializer):
    """Input serializer for logo uploads."""

    logo = serializers.FileField(
        required=True,
        help_text="Organization logo (JPEG, PNG, or WebP, max 5MB).",
    )

    def validate_logo(self, value: Any) -> Any:
        """Validate logo uploads against shared image rules."""

        return _validate_branding_image(value)


class OrganizationCoverUploadSerializer(serializers.Serializer):
    """Input serializer for cover-image uploads."""

    cover_image = serializers.FileField(
        required=True,
        help_text="Organization cover image (JPEG, PNG, or WebP, max 5MB).",
    )

    def validate_cover_image(self, value: Any) -> Any:
        """Validate cover-image uploads against shared image rules."""

        return _validate_branding_image(value)


class OrganizationBrandingOutputSerializer(serializers.Serializer):
    """Output serializer for branding upload responses."""

    asset_url = serializers.URLField(read_only=True)
    message = serializers.CharField(read_only=True)


def _build_media_url(request, file_field) -> str | None:
    """Build an absolute media URL when a file exists."""

    if not file_field:
        return None

    if request is None:
        return file_field.url

    return request.build_absolute_uri(file_field.url)


def _validate_branding_image(value: Any) -> Any:
    """Normalize service-level image errors to serializer field errors."""

    try:
        return validate_organization_image(uploaded_file=value)
    except DRFValidationError as exc:
        detail = exc.detail
        if isinstance(detail, dict) and "file" in detail:
            messages = detail["file"]
            if isinstance(messages, list):
                raise serializers.ValidationError(
                    [str(message) for message in messages]
                ) from exc
            raise serializers.ValidationError([str(messages)]) from exc

        raise serializers.ValidationError([str(detail)]) from exc


class OrganizationDeleteInputSerializer(serializers.Serializer):
    """Validate the typed confirmation for deleting an organization."""

    confirm_name = serializers.CharField(
        max_length=255,
        trim_whitespace=True,
        help_text="The organization name, typed to confirm deletion.",
    )


class OrganizationDeletionSummarySerializer(serializers.Serializer):
    """What deleting the organization would remove."""

    event_count = serializers.IntegerField(min_value=0)
    upcoming_event_count = serializers.IntegerField(min_value=0)
