"""Signals of the events app."""

from __future__ import annotations

from typing import Any

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from apps.events.announcements import event_removal_announce
from apps.events.models import Event


@receiver(pre_delete, sender=Event)
def announce_removed_event(instance: Event, **kwargs: Any) -> None:
    """Tell people who bookmarked the event.

    A signal, because most events go with their owner, their business or a bulk
    deletion in the admin, which no service of this app sees.
    """

    event_removal_announce(event=instance)
