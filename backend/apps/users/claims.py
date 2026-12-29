"""JWT claims builder for embedding user policies in tokens.

This module provides functions to build custom claims that are
embedded in JWT tokens, including user roles, policies, and age
verification data. Permissions stay out of the tokens: the frontend keeps
both tokens in a cookie, and a superuser's list alone passes the size limit
for request headers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.contrib.auth.models import Permission

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def get_age_verification(user: "CustomUser") -> dict[str, Any] | None:
    """Get user's age verification data for JWT claims.

    Args:
        user: The CustomUser instance.

    Returns:
        Dictionary with age, status, and verified_at, or None if no DOB.
        Note: date_of_birth is NEVER included (privacy compliance FR-013).
    """
    if not hasattr(user, "profile"):
        return None

    profile = user.profile
    if not profile.date_of_birth:
        return None

    return {
        "age": profile.age,
        "status": profile.age_verification_status,
        "verified_at": (
            profile.age_verified_at.isoformat() if profile.age_verified_at else None
        ),
    }


def get_policy_claims(user: "CustomUser") -> dict[str, Any]:
    """Get user's roles and active policies for JWT claims.

    Args:
        user: The CustomUser instance.

    Returns:
        Dictionary containing roles and active_policies lists.
    """
    from apps.profiles.models import GroupPolicy

    # Get role names from user's groups
    roles = list(user.groups.values_list("name", flat=True))

    # Get active policies from user's groups
    group_ids = user.groups.values_list("id", flat=True)
    active_policies = list(
        GroupPolicy.objects.filter(
            group_id__in=group_ids,
            policy__is_active=True,
        )
        .values_list("policy__name", flat=True)
        .distinct()
    )

    return {
        "roles": roles,
        "active_policies": active_policies,
    }


def get_user_policies(user: "CustomUser") -> dict[str, Any]:
    """Get user's roles, permissions, and policies for the login response.

    Never put this in a token: the permission list can be several kilobytes.

    Args:
        user: The CustomUser instance.

    Returns:
        Dictionary containing roles, permissions, and active_policies lists.
    """
    # Get all permissions: direct + from groups
    if user.is_superuser:
        # Superusers have all permissions
        permissions = list(Permission.objects.values_list("codename", flat=True))
    else:
        # Get permissions from groups and direct assignments
        group_permissions = Permission.objects.filter(group__user=user).values_list(
            "codename", flat=True
        )

        direct_permissions = user.user_permissions.values_list("codename", flat=True)

        permissions = list(set(group_permissions) | set(direct_permissions))

    return {**get_policy_claims(user), "permissions": permissions}


def get_terms_needs_acceptance(user: "CustomUser") -> bool:
    """Return True when the user must accept the current Terms of Service."""
    from apps.legal.selectors import user_terms_status

    return bool(user_terms_status(user=user)["needs_acceptance"])


def build_token_claims(user: "CustomUser") -> dict[str, Any]:
    """Build custom claims to embed in JWT token.

    Creates the claims dictionary that will be added to the
    JWT token payload as private claims.

    Args:
        user: The CustomUser instance.

    Returns:
        Dictionary of claims to embed in the token.
    """
    policies = get_policy_claims(user)
    age_verification = get_age_verification(user)

    claims = {
        "user_id": user.pk,
        "email": user.email,
        "username": user.username,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "policies": policies,
        "terms_needs_acceptance": get_terms_needs_acceptance(user),
    }

    # Only include age_verification if user has provided DOB
    if age_verification is not None:
        claims["age_verification"] = age_verification

    return claims
