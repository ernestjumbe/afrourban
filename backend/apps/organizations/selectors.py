"""Selectors for organization read operations."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.common.search import label_has_word, search_words
from apps.organizations.models import (
    ORGANIZATION_KIND_TYPES,
    Organization,
    OrganizationKind,
    OrganizationType,
)
from apps.places.selectors import is_online, places_resolve_or_error

if TYPE_CHECKING:
    from apps.users.models import CustomUser

VALID_ORGANIZATION_ORDERINGS = {
    "name",
    "-name",
    "created_at",
    "-created_at",
}
# What may stand on either side of a town's name in an address. Not `\b`, which
# means something else in PostgreSQL.
_ADDRESS_SEPARATOR = r"[\s,;.()/-]"


def organization_get_by_id(*, organization_id: int) -> Organization:
    """Return one organization with its owner and town loaded."""

    return Organization.objects.select_related("owner", "place__country").get(
        pk=organization_id
    )


def _types_named(word: str) -> set[str]:
    """Return the types whose own name, or whose kind's name, has the word."""

    named = {
        str(value)
        for value, label in OrganizationType.choices
        if value != OrganizationType.OTHER and label_has_word(label, word)
    }
    for kind, types in ORGANIZATION_KIND_TYPES.items():
        if kind != OrganizationKind.OTHER and label_has_word(
            OrganizationKind(kind).label, word
        ):
            named.update(str(value) for value in types)
    return named


def _search_filter(search: str) -> Q:
    """Match every word against the name, description, address, town or kind."""

    condition = Q()
    for word in search_words(search):
        condition &= (
            Q(name__icontains=word)
            | Q(description__icontains=word)
            | Q(physical_address__icontains=word)
            | Q(place__name__icontains=word)
            | Q(place__country__name__icontains=word)
            | Q(organization_type__in=_types_named(word))
        )
    return condition


def _place_filter(place: str) -> Q:
    """Match the saved town or country, or the address of older organizations.

    An organization with no saved place matches when its address has every typed
    part as whole words. That is less exact, and does not try other spellings.
    """

    if is_online(place):
        return Q(is_online_only=True)

    match = places_resolve_or_error(place)
    in_address = Q(place__isnull=True, is_online_only=False)
    for part in match.parts:
        words = re.escape(" ".join(part.split()))
        in_address &= Q(
            physical_address__iregex=(
                f"(^|{_ADDRESS_SEPARATOR}){words}($|{_ADDRESS_SEPARATOR})"
            )
        )
    return (
        Q(place_id__in=match.place_ids)
        | Q(place__country_id__in=match.country_codes)
        | in_address
    )


def organization_list(
    *,
    owner: "CustomUser | None" = None,
    owner_scope: str = "all",
    organization_type: str | None = None,
    kind: str | None = None,
    is_online_only: bool | None = None,
    search: str | None = None,
    place: str | None = None,
    ordering: str = "-created_at",
) -> QuerySet[Organization]:
    """List organizations with the planned filter and ordering options.

    ``place`` is a town, a country, both separated by a comma, or "online".
    """

    queryset = Organization.objects.select_related("owner", "place__country")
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

    if place:
        queryset = queryset.filter(_place_filter(place))

    if ordering not in VALID_ORGANIZATION_ORDERINGS:
        ordering = "-created_at"

    return queryset.order_by(ordering, "pk")


def organization_place_list() -> list[dict[str, str]]:
    """Return each country and town that an organization saved, from A to Z."""

    rows = (
        Organization.objects.filter(place__isnull=False)
        .order_by("place__country__name", "place__name")
        .values_list("place__country__name", "place__name")
        .distinct()
    )
    return [{"country": country, "city": city} for country, city in rows if country]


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
