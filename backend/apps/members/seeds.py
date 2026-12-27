"""Development follows and privacy settings (used by ``manage.py seed_dev``)."""

from __future__ import annotations

from typing import Any

from apps.members.models import Follow
from apps.members.services import follow_create, privacy_update, request_accept

SEED_FOLLOWS = [
    ("amara", "kwame"),
    ("kwame", "amara"),
    ("thabo", "amara"),
    ("amara", "thabo"),
    ("nia", "amara"),
    ("nia", "thabo"),
    # Zainab is private: Thabo is accepted, and Kwame's request waits.
    ("thabo", "zainab"),
    ("kwame", "zainab"),
]


def seed_members(*, users: dict[str, Any]) -> list[str]:
    """Let the seed accounts follow each other. Returns what was created.

    Amara's profile shows all four parts, Zainab is private and Nia is under 18.
    Does nothing once any seed account follows someone, so changes are kept.
    """

    if Follow.objects.filter(follower__in=users.values()).exists():
        return []

    privacy_update(
        user=users["amara"],
        show_solo_quizzes=True,
        show_group_quizzes=True,
        show_following=True,
        show_followers=True,
    )
    privacy_update(user=users["zainab"], is_private=True)

    created = []
    for follower, followed in SEED_FOLLOWS:
        state = follow_create(user=users[follower], username=users[followed].username)
        if (follower, followed) == ("thabo", "zainab"):
            request_accept(user=users[followed], username=users[follower].username)
            state = "following"
        created.append(f"{follower} -> {followed} ({state})")
    return created
