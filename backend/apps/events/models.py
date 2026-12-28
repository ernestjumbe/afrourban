"""Models for event entities."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.timezones import DEFAULT_TIMEZONE, TIMEZONE_MAX_LENGTH
from apps.events.local_time import local_days, timezone_get
from apps.organizations.models import Organization


def _normalize_optional_text(value: str | None) -> str | None:
    """Trim optional string values and collapse blanks to ``None``."""

    if value is None:
        return None

    normalized_value = value.strip()
    return normalized_value or None


class EventCategory(models.TextChoices):
    """Supported event classifications."""

    MUSIC = "music", "Music"
    FOOD_DRINK = "food_drink", "Food & Drink"
    ARTS_CULTURE = "arts_culture", "Arts & Culture"
    COMMUNITY = "community", "Community"
    SPORTS_FITNESS = "sports_fitness", "Sports & Fitness"
    BUSINESS_NETWORKING = "business_networking", "Business & Networking"
    EDUCATION_WORKSHOP = "education_workshop", "Education & Workshop"
    OTHER = "other", "Other"


class EventLocationType(models.TextChoices):
    """Supported event location modes."""

    PHYSICAL = "physical", "Physical"
    WEB = "web", "Web"


class EventAuditField(models.TextChoices):
    """Tracked event fields for immutable audit entries."""

    TITLE = "title", "Title"
    START_AT = "start_at", "Start Time"
    END_AT = "end_at", "End Time"
    LOCATION = "location", "Location"


class Event(models.Model):
    """Scheduled activity owned by a user or an organization."""

    TITLE_MAX_LENGTH = 255
    DESCRIPTION_MAX_LENGTH = 1000
    CATEGORY_MAX_LENGTH = 32
    LOCATION_TYPE_MAX_LENGTH = 16
    URL_MAX_LENGTH = 500
    COUNTRY_MAX_LENGTH = 100
    STATE_MAX_LENGTH = 100
    CITY_MAX_LENGTH = 100
    POSTCODE_MAX_LENGTH = 32
    VENUE_MAX_LENGTH = 200
    STREET_MAX_LENGTH = 200

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="personal_events",
        blank=True,
        null=True,
        help_text="User who owns this personal event.",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="events",
        blank=True,
        null=True,
        verbose_name="Brand Space",
        help_text="Brand Space that owns this event when not personal.",
    )
    title = models.CharField(
        max_length=TITLE_MAX_LENGTH,
        help_text="Public event title.",
    )
    description = models.TextField(
        max_length=DESCRIPTION_MAX_LENGTH,
        help_text="Public event description.",
    )
    category = models.CharField(
        max_length=CATEGORY_MAX_LENGTH,
        choices=EventCategory.choices,
        default=EventCategory.OTHER,
        help_text="Primary event category.",
    )
    start_at = models.DateTimeField(
        help_text="Scheduled event start date and time.",
    )
    end_at = models.DateTimeField(
        help_text="Scheduled event end date and time.",
    )
    timezone = models.CharField(
        max_length=TIMEZONE_MAX_LENGTH,
        default=DEFAULT_TIMEZONE,
        # The previous release saves events without it.
        db_default=DEFAULT_TIMEZONE,
        help_text="Time zone that the times are shown in, like Africa/Lagos.",
    )
    # Set on save. Date searches use them, because the database cannot work them out
    # in the same way everywhere. Empty when the previous release saved the event.
    starts_on = models.DateField(
        blank=True,
        null=True,
        editable=False,
        db_index=True,
        help_text="First day of the event, where it takes place.",
    )
    ends_on = models.DateField(
        blank=True,
        null=True,
        editable=False,
        db_index=True,
        help_text="Last day of the event, where it takes place.",
    )
    location_type = models.CharField(
        max_length=LOCATION_TYPE_MAX_LENGTH,
        choices=EventLocationType.choices,
        help_text="Whether the event uses a physical or web location.",
    )
    location_web_url = models.URLField(
        max_length=URL_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Web address for online events.",
    )
    location_country = models.CharField(
        max_length=COUNTRY_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Country for physical event locations.",
    )
    location_state = models.CharField(
        max_length=STATE_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="State or region for physical event locations.",
    )
    location_city = models.CharField(
        max_length=CITY_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="City or town for physical event locations.",
    )
    location_postcode = models.CharField(
        max_length=POSTCODE_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Postcode or zipcode for physical event locations, if there is one.",
    )
    location_venue = models.CharField(
        max_length=VENUE_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Optional name of the venue for physical event locations.",
    )
    location_street = models.CharField(
        max_length=STREET_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Optional street and number for physical event locations.",
    )
    place = models.ForeignKey(
        "places.Place",
        on_delete=models.PROTECT,
        related_name="events",
        blank=True,
        null=True,
        help_text=(
            "Town or city from the standard list. Its names are also in the country "
            "and city fields. Empty for online events."
        ),
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
        help_text="Where the address is. Empty when it was entered by hand.",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    cover_image = models.ImageField(
        upload_to="events/covers/",
        blank=True,
        null=True,
        help_text="Optional event cover image.",
    )
    tickets_url = models.URLField(
        max_length=URL_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Optional tickets or registration link.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "event"
        verbose_name_plural = "events"
        ordering = ["-created_at", "title"]
        indexes = [
            models.Index(fields=["owner", "-created_at"]),
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["category", "start_at"]),
            models.Index(fields=["location_type", "start_at"]),
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(owner__isnull=False, organization__isnull=True)
                    | models.Q(owner__isnull=True, organization__isnull=False)
                ),
                name="events_event_exactly_one_owner",
            ),
            models.CheckConstraint(
                condition=models.Q(end_at__gt=models.F("start_at")),
                name="events_event_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True, longitude__isnull=True)
                | models.Q(latitude__isnull=False, longitude__isnull=False),
                name="events_event_both_coordinates",
            ),
        ]

    def __str__(self) -> str:
        """Return the public event title."""

        return self.title

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Keep the local days in step with the times and the time zone."""

        changed = kwargs.get("update_fields")
        if changed is None or {"start_at", "end_at", "timezone"} & set(changed):
            self.set_local_days()
            if changed is not None:
                kwargs["update_fields"] = {*changed, "starts_on", "ends_on"}
        super().save(*args, **kwargs)

    def set_local_days(self) -> None:
        """Work out the first and last day from the times and the time zone."""

        self.starts_on, self.ends_on = local_days(
            start_at=self.start_at,
            end_at=self.end_at,
            timezone=timezone_get(name=self.timezone),
        )

    @property
    def organizer_type(self) -> str:
        """Return the organizer context label for the event."""

        return "organization" if self.organization_id is not None else "person"

    def clean(self) -> None:
        """Enforce core organizer, schedule, and location constraints."""

        super().clean()

        self.title = (self.title or "").strip()
        self.description = (self.description or "").strip()
        self.location_web_url = _normalize_optional_text(self.location_web_url)
        self.location_country = _normalize_optional_text(self.location_country)
        self.location_state = _normalize_optional_text(self.location_state)
        self.location_city = _normalize_optional_text(self.location_city)
        self.location_postcode = _normalize_optional_text(self.location_postcode)
        self.location_venue = _normalize_optional_text(self.location_venue)
        self.location_street = _normalize_optional_text(self.location_street)
        self.tickets_url = _normalize_optional_text(self.tickets_url)

        errors: dict[str, list[str]] = {}

        has_owner = self.owner_id is not None
        has_organization = self.organization_id is not None
        if has_owner == has_organization:
            errors["owner"] = [
                "Exactly one organizer context must be set on an event."
            ]

        if self.end_at and self.start_at and self.end_at <= self.start_at:
            errors["end_at"] = [
                "End date and time must be later than the start date and time."
            ]

        if self.location_type == EventLocationType.WEB:
            self.location_country = None
            self.location_state = None
            self.location_city = None
            self.location_postcode = None
            self.location_venue = None
            self.location_street = None
            self.place = None
            self.latitude = None
            self.longitude = None
            if self.location_web_url is None:
                errors["location_web_url"] = [
                    "Web address is required for web event locations."
                ]
        elif self.location_type == EventLocationType.PHYSICAL:
            self.location_web_url = None

            required_physical_fields = (
                ("location_country", self.location_country, "Country is required."),
                ("location_city", self.location_city, "City or town is required."),
            )
            for field_name, value, message in required_physical_fields:
                if value is None:
                    errors[field_name] = [message]

        if errors:
            raise ValidationError(errors)


class EventAuditEntry(models.Model):
    """Immutable audit record for tracked event-field changes."""

    FIELD_NAME_MAX_LENGTH = 16

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="audit_entries",
        help_text="Event whose tracked field changed.",
    )
    field_name = models.CharField(
        max_length=FIELD_NAME_MAX_LENGTH,
        choices=EventAuditField.choices,
        help_text="Tracked event field that changed.",
    )
    old_value = models.TextField(
        help_text="Previous normalized value for the tracked field.",
    )
    new_value = models.TextField(
        help_text="New normalized value for the tracked field.",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="event_audit_entries",
        help_text="User who made the tracked event change; null once deleted.",
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "event audit entry"
        verbose_name_plural = "event audit entries"
        ordering = ["-changed_at", "-id"]
        indexes = [
            models.Index(fields=["event", "-changed_at"]),
            models.Index(fields=["actor", "-changed_at"]),
            models.Index(fields=["field_name", "-changed_at"]),
        ]

    def __str__(self) -> str:
        """Return a compact audit entry summary."""

        return f"EventAuditEntry(event={self.event_id}, field={self.field_name})"


class EventBookmark(models.Model):
    """A private link between one user and one event.

    Only the user may learn that it exists, so it is not in the admin.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_bookmarks",
        help_text="User who bookmarked the event.",
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="bookmarks",
        help_text="Event that was bookmarked.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "event bookmark"
        verbose_name_plural = "event bookmarks"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event"], name="events_bookmark_unique"
            ),
        ]

    def __str__(self) -> str:
        """Name nobody: the admin lists this text when it deletes an event."""

        return f"EventBookmark({self.pk})"
