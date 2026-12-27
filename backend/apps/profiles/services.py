"""Profile services for write operations.

Following HackSoftware Django Styleguide - services
are used for all write operations (mutations).
"""

from __future__ import annotations

import os
import uuid
from types import EllipsisType
from typing import TYPE_CHECKING, Any

import structlog
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.profiles.age import MINIMUM_AGE, UNDER_MINIMUM_AGE_MESSAGE, is_under
from apps.profiles.exceptions import date_of_birth_locked
from apps.profiles.models import AgeVerificationStatus, Profile
from apps.profiles.selectors import profile_is_private

logger = structlog.get_logger(__name__)

if TYPE_CHECKING:
    from datetime import date

    from apps.profiles.models import Policy


@transaction.atomic
def date_of_birth_set(*, profile: Profile, date_of_birth: date | None) -> None:
    """Save a date of birth. This is the only place that sets one.

    Never opens a profile: it stays private when it was private in force before the
    change, or is afterwards. A profile that is not saved yet has no "before", so a new
    adult member starts public.

    Raises:
        ValidationError: If the date makes the person younger than 13.
    """
    if date_of_birth is not None and is_under(MINIMUM_AGE, date_of_birth):
        raise ValidationError({"date_of_birth": [UNDER_MINIMUM_AGE_MESSAGE]})

    is_new = profile._state.adding
    was_private = not is_new and profile_is_private(profile)
    profile.date_of_birth = date_of_birth
    profile.is_private = was_private or profile_is_private(profile)

    old_status = profile.age_verification_status
    if date_of_birth is None:
        profile.age_verification_status = AgeVerificationStatus.UNVERIFIED
    elif old_status == AgeVerificationStatus.UNVERIFIED:
        profile.age_verification_status = AgeVerificationStatus.SELF_DECLARED
    profile.age_verified_at = timezone.now() if date_of_birth else None

    if is_new:
        profile.save()
    else:
        profile.save(
            update_fields=[
                "date_of_birth",
                "is_private",
                "age_verification_status",
                "age_verified_at",
                "updated_at",
            ]
        )

    if profile.age_verification_status != old_status:
        logger.info(
            "age_verification_status_changed",
            user_id=profile.user_id,
            old_status=old_status,
            new_status=profile.age_verification_status,
        )


@transaction.atomic
def profile_update(
    *,
    profile: Profile,
    display_name: str | None = None,
    bio: str | None = None,
    phone_number: str | None = None,
    date_of_birth: date | None | EllipsisType = ...,
    preferences: dict[str, Any] | None = None,
) -> Profile:
    """Update profile fields.

    Only updates fields that are explicitly provided (not None). The date of birth can
    be given once: afterwards only staff can change it (FR-56).
    Preferences are partially merged with existing values.

    Args:
        profile: The profile to update.
        display_name: New display name (optional).
        bio: New biography (optional).
        phone_number: New phone number (optional).
        date_of_birth: Birth date (optional). None asks to clear it.
        preferences: Preferences dict to merge (optional).

    Returns:
        Updated profile instance.

    Raises:
        Conflict: If a date of birth is already set and this one differs.
    """
    if date_of_birth is not ...:
        stored = (
            Profile.objects.select_for_update()
            .values_list("date_of_birth", flat=True)
            .get(pk=profile.pk)
        )
        if stored is not None and date_of_birth != stored:
            raise date_of_birth_locked()
        if stored is None and date_of_birth is not None:
            date_of_birth_set(profile=profile, date_of_birth=date_of_birth)

    fields_to_update: list[str] = []

    if display_name is not None:
        profile.display_name = display_name
        fields_to_update.append("display_name")

    if bio is not None:
        profile.bio = bio
        fields_to_update.append("bio")

    if phone_number is not None:
        profile.phone_number = phone_number
        fields_to_update.append("phone_number")

    if preferences is not None:
        # Merge with existing preferences (shallow merge)
        current_preferences = profile.preferences or {}
        current_preferences.update(preferences)
        profile.preferences = current_preferences
        fields_to_update.append("preferences")

    if fields_to_update:
        # Always update updated_at
        fields_to_update.append("updated_at")
        profile.save(update_fields=fields_to_update)

    return profile


def _generate_avatar_filename(original_name: str, user_id: int) -> str:
    """Generate unique filename for avatar.

    Args:
        original_name: Original uploaded filename.
        user_id: User ID for filename prefix.

    Returns:
        Unique filename with user ID and UUID.
    """
    ext = os.path.splitext(original_name)[1].lower()
    unique_id = uuid.uuid4().hex[:8]
    return f"{user_id}_{unique_id}{ext}"


@transaction.atomic
def avatar_upload(*, profile: Profile, avatar_file: UploadedFile) -> str:
    """Upload new avatar image.

    Deletes existing avatar if present before saving new one.

    Args:
        profile: The profile to update.
        avatar_file: The uploaded image file.

    Returns:
        URL of the uploaded avatar.
    """
    # Delete existing avatar if present
    if profile.avatar:
        profile.avatar.delete(save=False)

    # Generate unique filename
    filename = _generate_avatar_filename(avatar_file.name, profile.user_id)
    profile.avatar.save(filename, avatar_file, save=True)

    return profile.avatar.url


@transaction.atomic
def avatar_delete(*, profile: Profile) -> None:
    """Delete avatar image from profile.

    Args:
        profile: The profile to update.
    """
    if profile.avatar:
        profile.avatar.delete(save=False)
        profile.avatar = None
        profile.save(update_fields=["avatar", "updated_at"])


# =============================================================================
# Policy Services (Phase 7: User Story 5)
# =============================================================================


def evaluate_minimum_age(
    *,
    profile: Profile,
    minimum_age: int,
) -> tuple[bool, str | None]:
    """Evaluate minimum age condition against a profile.

    Args:
        profile: The Profile instance to check.
        minimum_age: The minimum age required.

    Returns:
        Tuple of (passes: bool, reason: str | None).
        Reason codes: None (passes), 'minimum_age_not_met', 'age_unknown'.
    """
    if profile.age is None:
        return False, "age_unknown"

    if profile.age < minimum_age:
        return False, "minimum_age_not_met"

    return True, None


def policy_evaluate(
    *,
    policy: Policy,
    context: dict[str, Any] | None = None,
    profile: Profile | None = None,
) -> tuple[bool, str | None]:
    """Evaluate a policy's conditions against the provided context.

    Checks each condition type in the policy against the context.
    Returns early on first failure.

    Args:
        policy: The Policy instance to evaluate.
        context: Context dict with request info (ip_address, timestamp, etc.).
        profile: Profile instance for age-related condition checks.

    Returns:
        Tuple of (passes: bool, reason: str | None).
        reason is None if passes is True, otherwise explains the failure.
        Reason codes for age: 'minimum_age_not_met', 'age_unknown'.
    """
    from datetime import datetime

    import pytz


    if not policy.is_active:
        return True, None  # Inactive policies always pass

    conditions = policy.conditions or {}
    ctx = context or {}

    # Check time_window condition
    if "time_window" in conditions:
        tw = conditions["time_window"]
        tz_name = tw.get("timezone", "UTC")
        try:
            tz = pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            tz = pytz.UTC

        now = ctx.get("timestamp", datetime.now(tz))
        if now.tzinfo is None:
            now = tz.localize(now)
        else:
            now = now.astimezone(tz)

        current_time = now.strftime("%H:%M")
        start_time = tw.get("start", "00:00")
        end_time = tw.get("end", "23:59")

        if not (start_time <= current_time <= end_time):
            return False, f"Access restricted to {start_time}-{end_time} {tz_name}"

    # Check ip_whitelist condition
    if "ip_whitelist" in conditions:
        from ipaddress import ip_address, ip_network

        whitelist = conditions["ip_whitelist"]
        client_ip = ctx.get("ip_address")

        if client_ip and whitelist:
            try:
                client = ip_address(client_ip)
                allowed = any(
                    client in ip_network(net, strict=False) for net in whitelist
                )
                if not allowed:
                    return False, "IP address not in allowed range"
            except ValueError:
                return False, "Invalid IP address format"

    # Check require_mfa condition
    if conditions.get("require_mfa"):
        has_mfa = ctx.get("mfa_verified", False)
        if not has_mfa:
            return False, "Multi-factor authentication required"

    # Check minimum_age condition
    if "minimum_age" in conditions:
        min_age = conditions["minimum_age"]
        if profile is None:
            return False, "age_unknown"
        passes, reason = evaluate_minimum_age(profile=profile, minimum_age=min_age)
        if not passes:
            return False, reason

    return True, None


def policies_evaluate_for_user(
    *,
    user: Any,
    context: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Evaluate all active policies for a user's roles.

    Args:
        user: The user instance.
        context: Context dict with request info.

    Returns:
        Tuple of (all_pass: bool, failure_reasons: list[str]).
    """
    from apps.profiles.models import GroupPolicy

    # Get all policies from user's groups
    group_ids = user.groups.values_list("id", flat=True)
    group_policies = GroupPolicy.objects.filter(
        group_id__in=group_ids,
        policy__is_active=True,
    ).select_related("policy")

    failures = []
    for gp in group_policies:
        passes, reason = policy_evaluate(policy=gp.policy, context=context)
        if not passes and reason:
            failures.append(f"{gp.policy.name}: {reason}")

    return len(failures) == 0, failures
