"""Row locks for everything that changes the relation between members (design 7.4)."""

from __future__ import annotations

from apps.profiles.models import Profile


def lock_profiles(*user_ids: int) -> None:
    """Lock the profiles in order of ID. Must be called inside a transaction.

    The fixed order means two requests about the same people never wait for each
    other. Read the relation again after this: it may have changed while waiting.
    A game's lock comes before these.
    """

    list(
        Profile.objects.select_for_update()
        .filter(pk__in=user_ids)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
