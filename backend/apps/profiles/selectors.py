"""Profile selectors for read operations.

Following HackSoftware Django Styleguide - selectors
are used for all read operations (queries).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from django.db.models import BooleanField, Case, Q, QuerySet, Value, When

from apps.profiles.age import ADULT_AGE, is_under, latest_birth_date
from apps.profiles.models import Profile

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def profile_get_by_user(*, user: CustomUser) -> Profile:
    """Get profile for the given user.

    Args:
        user: The user whose profile to retrieve.

    Returns:
        The user's profile.

    Raises:
        Profile.DoesNotExist: If no profile exists for the user.
    """
    return Profile.objects.select_related("user").get(user=user)


def profile_get_by_user_id(*, user_id: int) -> Profile:
    """Get profile by user ID.

    Args:
        user_id: The ID of the user whose profile to retrieve.

    Returns:
        The user's profile.

    Raises:
        Profile.DoesNotExist: If no profile exists for the user ID.
    """
    return Profile.objects.select_related("user").get(user_id=user_id)


def profile_is_locked_private(profile: Profile) -> bool:
    """Return whether the member cannot choose: under 18, or no date of birth."""
    return profile.date_of_birth is None or is_under(ADULT_AGE, profile.date_of_birth)


def profile_is_private(profile: Profile) -> bool:
    """Return the privacy in force. `with_privacy` is the same rule for a queryset."""
    return profile.is_private or profile_is_locked_private(profile)


def with_privacy(users: QuerySet[CustomUser]) -> QuerySet[CustomUser]:
    """Add `is_private_now`, the privacy in force, to a queryset of users."""
    adult = Q(profile__date_of_birth__lte=latest_birth_date(ADULT_AGE, date.today()))
    return users.annotate(
        is_private_now=Case(
            When(adult & Q(profile__is_private=False), then=Value(False)),
            default=Value(True),
            output_field=BooleanField(),
        )
    )
