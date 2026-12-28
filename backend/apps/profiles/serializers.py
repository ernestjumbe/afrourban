"""Profile serializers for input and output data."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

from rest_framework import serializers

from apps.images.selectors import small_image_url
from apps.profiles.models import Profile
from apps.users.serializers import redact_user_email_in_payload


class ProfileEmailVisibilityMixin:
    """Apply ownership-aware email visibility to profile payloads."""

    email_visibility_allow_staff_non_owned = False

    def _apply_email_visibility(
        self,
        *,
        obj: Profile,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        serializer_self = cast(serializers.Serializer, self)
        request = serializer_self.context.get("request")
        if request is None:
            return payload

        return redact_user_email_in_payload(
            payload=payload,
            viewer=getattr(request, "user", None),
            subject_user_id=obj.user_id,
            allow_staff_non_owned=self.email_visibility_allow_staff_non_owned,
        )


class ProfileInputSerializer(serializers.Serializer):
    """Input serializer for profile updates.

    All fields are optional for PATCH operations.
    Preferences are partially merged with existing values.
    """

    display_name = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        help_text="Public display name (max 100 characters)",
    )
    bio = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        help_text="Short biography (max 500 characters)",
    )
    phone_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        help_text="Contact phone number",
    )
    date_of_birth = serializers.DateField(
        required=False,
        allow_null=True,
        help_text="Birth date (YYYY-MM-DD format)",
    )
    preferences = serializers.JSONField(
        required=False,
        help_text="User preferences (partial update merged with existing)",
    )

    def validate_date_of_birth(self, value: date | None) -> date | None:
        """Validate date of birth constraints.

        Args:
            value: Date to validate.

        Returns:
            Validated date or None.

        Raises:
            serializers.ValidationError: If date is invalid.
        """
        if value is None:
            return value

        if value > date.today():
            raise serializers.ValidationError("Date of birth cannot be in the future.")

        min_date = date.today() - timedelta(days=120 * 365)
        if value < min_date:
            raise serializers.ValidationError(
                "Date of birth cannot be more than 120 years ago."
            )

        return value


class ProfileOutputSerializer(ProfileEmailVisibilityMixin, serializers.Serializer):
    """Full profile output serializer for owner view.

    Includes all profile fields plus user email.
    Used for GET /api/profiles/me/ and PATCH response.
    """

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    display_name = serializers.CharField(allow_blank=True, read_only=True)
    bio = serializers.CharField(allow_blank=True, read_only=True)
    avatar = serializers.SerializerMethodField()
    avatar_small = serializers.SerializerMethodField()
    phone_number = serializers.CharField(allow_blank=True, read_only=True)
    date_of_birth = serializers.DateField(allow_null=True, read_only=True)
    age = serializers.IntegerField(read_only=True, allow_null=True)
    age_verification_status = serializers.CharField(read_only=True)
    age_verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    preferences = serializers.JSONField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_avatar(self, obj: Profile) -> str | None:
        """Return full avatar URL or None.

        Args:
            obj: Profile instance.

        Returns:
            Absolute URL to avatar or None if no avatar.
        """
        if obj.avatar:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.avatar.url)
            return obj.avatar.url
        return None

    def get_avatar_small(self, obj: Profile) -> str | None:
        """Return the small picture, or None when there is none."""
        return small_image_url(file=obj.avatar, request=self.context.get("request"))

    def to_representation(self, instance: Profile) -> dict[str, Any]:
        payload = super().to_representation(instance)
        return self._apply_email_visibility(obj=instance, payload=payload)


class ProfilePublicOutputSerializer(
    ProfileEmailVisibilityMixin, serializers.Serializer
):
    """Public profile output serializer.

    Limited fields for viewing user profiles.
    Used for GET /api/profiles/{user_id}/.

    Email is included only when the profile is owned by the requester.
    Date of birth is not included. For everyone but the owner, age is null and
    age_verified false, and the bio is empty when `can_see_details` is false.
    """

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    display_name = serializers.CharField(allow_blank=True, read_only=True)
    bio = serializers.CharField(allow_blank=True, read_only=True)
    avatar = serializers.SerializerMethodField()
    avatar_small = serializers.SerializerMethodField()
    age = serializers.IntegerField(read_only=True, allow_null=True)
    age_verified = serializers.BooleanField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)

    def get_avatar(self, obj: Profile) -> str | None:
        """Return full avatar URL or None.

        Args:
            obj: Profile instance.

        Returns:
            Absolute URL to avatar or None if no avatar.
        """
        if obj.avatar:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.avatar.url)
            return obj.avatar.url
        return None

    def get_avatar_small(self, obj: Profile) -> str | None:
        """Return the small picture, or None when there is none."""
        return small_image_url(file=obj.avatar, request=self.context.get("request"))

    def to_representation(self, instance: Profile) -> dict[str, Any]:
        payload = super().to_representation(instance)
        viewer = getattr(self.context.get("request"), "user", None)
        if getattr(viewer, "pk", None) != instance.user_id:
            payload |= {"age": None, "age_verified": False}
            if not self.context.get("can_see_details", False):
                payload["bio"] = ""
        return self._apply_email_visibility(obj=instance, payload=payload)



class PolicyOutputSerializer(serializers.Serializer):
    """Output serializer for Policy model.

    Used in role detail and user policy listings.
    """

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True, allow_blank=True)
    conditions = serializers.JSONField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class PolicySummarySerializer(serializers.Serializer):
    """Summary serializer for Policy in role listings.

    Minimal fields for embedding in role responses.
    """

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)


class PolicyCheckOutputSerializer(serializers.Serializer):
    """Output serializer for policy check response.

    Returns whether the authenticated user passes a specific policy,
    with reason and message on failure.
    """

    policy_id = serializers.IntegerField(read_only=True)
    policy_name = serializers.CharField(read_only=True)
    passed = serializers.BooleanField(read_only=True)
    reason = serializers.CharField(read_only=True, allow_null=True, default=None)
    message = serializers.CharField(read_only=True, allow_null=True, default=None)
    evaluated_at = serializers.DateTimeField(read_only=True)


class AvatarOutputSerializer(serializers.Serializer):
    """Output serializer for avatar upload response."""

    avatar = serializers.URLField(read_only=True)
    message = serializers.CharField(read_only=True)
