"""Admin registration for events models."""

from datetime import datetime
from typing import Any

from django import forms
from django.contrib import admin
from django.db import transaction
from django.http import HttpRequest
from rest_framework.exceptions import ValidationError

from apps.common.admin import HidePrivateRelationsMixin
from apps.common.timezones import DEFAULT_TIMEZONE, timezone_choices
from apps.events.announcements import event_change_announce, event_snapshot
from apps.events.models import Event, EventAuditEntry, EventLocationType
from apps.events.services import validate_event_location
from apps.images.forms import ProcessedImagesMixin
from apps.images.kinds import ImageKind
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
        labels = {"start_at": "Start (UTC)", "end_at": "End (UTC)"}

    timezone = forms.ChoiceField(
        required=False,
        choices=[("", "---------"), *timezone_choices()],
        help_text=(
            "For an online event only; empty means UTC. An event at a place takes the "
            "time zone of its town."
        ),
    )

    def clean(self) -> dict[str, Any]:
        """Use the chosen place, or the typed names when only those changed."""

        super().clean()
        data = self.cleaned_data
        data["timezone"] = data.get("timezone") or DEFAULT_TIMEZONE
        if data.get("location_type") != EventLocationType.PHYSICAL or self.errors:
            return data

        data = self._clean_place(data)
        place = data.get("place")
        if place is not None:
            data["timezone"] = place.timezone or DEFAULT_TIMEZONE
        if {"location_street", "location_postcode"} & set(self.changed_data) or (
            place is None or place.pk != self.initial.get("place")
        ):
            # They are of the old address.
            self.instance.latitude = self.instance.longitude = None
        return data

    def _clean_place(self, data: dict[str, Any]) -> dict[str, Any]:
        place = data.get("place")
        names_changed = self._NAME_FIELDS & set(self.changed_data)
        if names_changed == {"location_state"} and not data.get("location_state"):
            # Only emptied, so the town stays and its region fills it in again.
            pass
        elif names_changed and "place" not in self.changed_data:
            place = None
        elif place is not None and "place" not in self.changed_data:
            return data

        location: dict[str, Any] = {
            field: data.get(field) for field in self._LOCATION_FIELDS
        }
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
class EventAdmin(ProcessedImagesMixin, HidePrivateRelationsMixin, admin.ModelAdmin):
    """Admin interface for event records."""

    form = EventAdminForm
    image_kinds = {"cover_image": ImageKind.EVENT_COVER}
    autocomplete_fields = ("place",)

    list_display = (
        "title",
        "organizer",
        "owner",
        "organization",
        "category",
        "start_utc",
        "end_utc",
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
    readonly_fields = (
        "starts_on",
        "ends_on",
        "latitude",
        "longitude",
        "created_at",
        "updated_at",
    )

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
                    "timezone",
                    "starts_on",
                    "ends_on",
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
                    "latitude",
                    "longitude",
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

    @admin.display(description="Organizer type")
    def organizer(self, obj: Event) -> str:
        """Use the words people see. The API sends `Event.organizer_type` as it is."""

        return "Brand Space" if obj.organization_id is not None else "Person"

    @admin.display(description="start (UTC)", ordering="start_at")
    def start_utc(self, obj: Event) -> datetime:
        """Say in which time zone the list shows the start."""

        return obj.start_at

    @admin.display(description="end (UTC)", ordering="end_at")
    def end_utc(self, obj: Event) -> datetime:
        """Say in which time zone the list shows the end."""

        return obj.end_at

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
