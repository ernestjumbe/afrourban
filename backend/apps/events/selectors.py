"""Selectors for event read operations."""

from django.db.models import QuerySet
from django.utils import timezone

from apps.events.models import Event


def event_get_by_id(*, event_id: int) -> Event:
    """Return one event with its organizer relations loaded."""

    return Event.objects.select_related(
        "owner",
        "organization",
        "organization__owner",
    ).prefetch_related(
        "audit_entries",
    ).get(pk=event_id)


def event_list(
    *, past: bool = False, organization_id: int | None = None
) -> QuerySet[Event]:
    """Return events that have not ended, soonest first, or past ones, latest first."""

    queryset = Event.objects.select_related("organization")
    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    now = timezone.now()
    if past:
        return queryset.filter(end_at__lte=now).order_by("-start_at", "-pk")
    return queryset.filter(end_at__gt=now).order_by("start_at", "pk")
