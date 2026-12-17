"""Audit entries must survive deletion of the user who made the change."""

from __future__ import annotations

import pytest

from apps.events.admin import EventAuditEntryAdmin
from apps.events.models import EventAuditEntry
from apps.events.tests.factories import EventFactory
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db


def _audit_entry(*, actor) -> EventAuditEntry:  # type: ignore[no-untyped-def]
    event = EventFactory()
    return EventAuditEntry.objects.create(
        event=event,
        field_name=EventAuditEntry._meta.get_field("field_name").choices[0][0],
        old_value="before",
        new_value="after",
        actor=actor,
    )


def test_deleting_actor_keeps_audit_entry_with_null_actor():
    staff = StaffUserFactory()
    entry = _audit_entry(actor=staff)

    staff.delete()
    entry.refresh_from_db()

    assert entry.actor is None
    assert entry.new_value == "after"


def test_admin_shows_deleted_user_for_null_actor():
    entry = _audit_entry(actor=None)
    model_admin = EventAuditEntryAdmin(EventAuditEntry, admin_site=None)  # type: ignore[arg-type]

    assert model_admin.actor_display(entry) == "Deleted user"


def test_admin_shows_actor_when_present():
    staff = StaffUserFactory()
    entry = _audit_entry(actor=staff)
    model_admin = EventAuditEntryAdmin(EventAuditEntry, admin_site=None)  # type: ignore[arg-type]

    assert model_admin.actor_display(entry) == str(staff)
