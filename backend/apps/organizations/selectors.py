"""Selectors for organization read operations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.organizations.models import (
    ORGANIZATION_KIND_TYPES,
    Organization,
    OrganizationKind,
    OrganizationType,
)

if TYPE_CHECKING:
    from apps.users.models import CustomUser

VALID_ORGANIZATION_ORDERINGS = {
    "name",
    "-name",
    "created_at",
    "-created_at",
}
# Words that say nothing about a business, as in "barber in Leeds".
_SKIPPED_SEARCH_WORDS = {"&", "and", "in", "of", "the"}
_MAX_SEARCH_WORDS = 10
_MIN_KIND_WORD_LENGTH = 3


def organization_get_by_id(*, organization_id: int) -> Organization:
    """Return one organization with its owner loaded."""

    return Organization.objects.select_related("owner").get(pk=organization_id)


def _types_named(word: str) -> set[str]:
    """Return the types whose own name, or whose kind's name, has the word.

    The word has to start a word of the name, so "art" is not a "Bar". A final
    "s" does not count: "barbers" finds the barbers.
    """

    stem = word.casefold().removesuffix("s")
    if len(stem) < _MIN_KIND_WORD_LENGTH:
        return set()

    def is_named(label: str) -> bool:
        return any(part.startswith(stem) for part in label.casefold().split())

    named = {
        str(value)
        for value, label in OrganizationType.choices
        if value != OrganizationType.OTHER and is_named(label)
    }
    for kind, types in ORGANIZATION_KIND_TYPES.items():
        if kind != OrganizationKind.OTHER and is_named(OrganizationKind(kind).label):
            named.update(str(value) for value in types)
    return named


def _search_filter(search: str) -> Q:
    """Match every word against the name, description, address or kind."""

    words = search.split()
    words = [
        word for word in words if word.casefold() not in _SKIPPED_SEARCH_WORDS
    ] or words

    condition = Q()
    for word in words[:_MAX_SEARCH_WORDS]:
        condition &= (
            Q(name__icontains=word)
            | Q(description__icontains=word)
            | Q(physical_address__icontains=word)
            | Q(organization_type__in=_types_named(word))
        )
    return condition


def organization_list(
    *,
    owner: "CustomUser | None" = None,
    owner_scope: str = "all",
    organization_type: str | None = None,
    kind: str | None = None,
    is_online_only: bool | None = None,
    search: str | None = None,
    ordering: str = "-created_at",
) -> QuerySet[Organization]:
    """List organizations with the planned filter and ordering options."""

    queryset = Organization.objects.select_related("owner")
    normalized_owner_scope = owner_scope.strip().lower() if owner_scope else "all"

    if normalized_owner_scope == "mine" and owner is not None:
        queryset = queryset.filter(owner=owner)

    if organization_type:
        queryset = queryset.filter(organization_type=organization_type)

    if kind:
        queryset = queryset.filter(organization_type__in=ORGANIZATION_KIND_TYPES[kind])

    if is_online_only is not None:
        queryset = queryset.filter(is_online_only=is_online_only)

    if search:
        queryset = queryset.filter(_search_filter(search))

    if ordering not in VALID_ORGANIZATION_ORDERINGS:
        ordering = "-created_at"

    return queryset.order_by(ordering, "pk")


def organization_deletion_summary(*, organization: Organization) -> dict[str, int]:
    """Count what deleting the organization would remove.

    Returns the number of events owned by the organization and how many of
    them start in the future, so callers can warn before an irreversible delete.
    """

    counts = organization.events.aggregate(
        event_count=Count("pk"),
        upcoming_event_count=Count("pk", filter=Q(start_at__gt=timezone.now())),
    )
    return {
        "event_count": counts["event_count"] or 0,
        "upcoming_event_count": counts["upcoming_event_count"] or 0,
    }
