"""Admin registration for events models."""

from typing import Any

from django import forms
from django.contrib import admin
from django.db import transaction
from django.http import HttpRequest
from rest_framework.exceptions import ValidationError

from apps.common.admin import HidePrivateRelationsMixin
from apps.events.announcements import event_change_announce, event_snapshot
from apps.events.models import Event, EventAuditEntry, EventLocationType
from apps.events.services import validate_event_location
from apps.places.models import Place


class EventAdminForm(forms.ModelForm):
    """Find the town in the standard list, as the API does."""

    _LOCATION_FIELDS = (
        "location_type",
        "location_web_url",
        "location_country",
        "location_state",
        "location_city",
        "location_postcode",
        "location_venue",
        "location_street",
    )
    _NAME_FIELDS = {"location_country", "location_state", "location_city"}

    class Meta:
        model = Event
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        """Use the chosen place, or the typed names when only those changed."""

        super().clean()
        data = self.cleaned_data
        if data.get("location_type") != EventLocationType.PHYSICAL or self.errors:
            return data

        place = data.get("place")
        names_changed = self._NAME_FIELDS & set(self.changed_data)
        if names_changed and "place" not in self.changed_data:
            place = None
        elif place is not None and "place" not in self.changed_data:
            return data

        location = {field: data.get(field) for field in self._LOCATION_FIELDS}
        if place is not None and "location_state" not in self.changed_data:
            # The old state may belong to the old town.
            location["location_state"] = None
        try:
            location = validate_event_location(
                **location, place_id=place.pk if place else None
            )
        except ValidationError as exc:
            for field, messages in exc.detail.items():  # type: ignore[union-attr]
                name = "place" if field == "place_id" else field
                self.add_error(name, [str(message) for message in messages])
            return data

        data["place"] = Place.objects.get(pk=location.pop("place_id"))
        data.update(location)
        return data


@admin.register(Event)
class EventAdmin(HidePrivateRelationsMixin, admin.ModelAdmin):
    """Admin interface for event records."""

    form = EventAdminForm
    autocomplete_fields = ("place",)

    list_display = (
        "title",
        "organizer_type",
        "owner",
        "organization",
        "category",
        "start_at",
        "end_at",
        "created_at",
        "updated_at",
    )
    list_filter = (
        "category",
        "location_type",
        "created_at",
        "updated_at",
    )
    search_fields = (
        "title",
        "description",
        "owner__email",
        "organization__name",
    )
    ordering = ("-created_at", "title")
    raw_id_fields = ("owner", "organization")
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "owner",
                    "organization",
                    "title",
                    "description",
                    "category",
                )
            },
        ),
        (
            "Schedule",
            {
                "fields": (
                    "start_at",
                    "end_at",
                )
            },
        ),
        (
            "Location",
            {
                "fields": (
                    "location_type",
                    "location_web_url",
                    "location_country",
                    "location_state",
                    "location_city",
                    "location_postcode",
                    "location_venue",
                    "location_street",
                    "place",
                )
            },
        ),
        (
            "Media",
            {
                "fields": (
                    "cover_image",
                    "tickets_url",
                )
            },
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )

    @transaction.atomic
    def save_model(
        self, request: HttpRequest, obj: Event, form: Any, change: bool
    ) -> None:
        """Tell people who bookmarked the event what changed, as the API does.

        Not a `post_save` signal: seeds and cover uploads would send it too.
        """

        if not change:
            super().save_model(request, obj, form, change)
            return
        old = event_snapshot(event=Event.objects.select_for_update().get(pk=obj.pk))
        super().save_model(request, obj, form, change)
        event_change_announce(event_id=obj.pk, old=old, actor=request.user)


@admin.register(EventAuditEntry)
class EventAuditEntryAdmin(admin.ModelAdmin):
    """Admin interface for immutable event audit entries."""

    list_display = (
        "event",
        "field_name",
        "actor_display",
        "changed_at",
    )
    list_filter = ("field_name", "changed_at")
    search_fields = (
        "event__title",
        "actor__email",
        "old_value",
        "new_value",
    )
    ordering = ("-changed_at", "-id")
    raw_id_fields = ("event", "actor")
    readonly_fields = (
        "event",
        "field_name",
        "old_value",
        "new_value",
        "actor",
        "changed_at",
    )

    @admin.display(description="actor", ordering="actor__email")
    def actor_display(self, obj: EventAuditEntry) -> str:
        """Show the actor, or "Deleted user" when the account was purged."""

        return str(obj.actor) if obj.actor is not None else "Deleted user"
