"""Reporting a profile to staff (FR-49, FR-50)."""

from __future__ import annotations

from django.db import transaction

from apps.members.exceptions import cannot_do_to_self
from apps.members.models import ProfileReport
from apps.members.selectors import member_get
from apps.members.services import log_member_outcome
from apps.profiles.names import member_name
from apps.users.models import CustomUser


@transaction.atomic
def profile_report_create(
    *, user: CustomUser, username: str, reason: str, note: str = ""
) -> None:
    """Store a report with a copy of the profile. A second open one changes nothing.

    Anyone who can open the profile can report it, staff too. The copy holds the bio
    even when the reporter cannot see it: only staff read the copy.
    """

    member = member_get(viewer=user, username=username)
    if member.pk == user.pk:
        raise cannot_do_to_self("report")

    profile = member.profile
    _, created = ProfileReport.objects.get_or_create(
        reported_user=member,
        reported_by=user,
        handled_at=None,
        defaults={
            "reason": reason,
            "note": note,
            "reported_name": member_name(member) or member.username,
            "reported_username": member.username,
            "reported_bio": profile.bio,
            "reported_avatar": profile.avatar.name or "" if profile.avatar else "",
        },
    )
    if created:
        log_member_outcome(
            outcome="profile_reported", user_id=user.pk, other_id=member.pk
        )
