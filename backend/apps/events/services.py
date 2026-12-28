"""Services for event write operations."""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Iterable, Mapping, cast

import structlog
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.common.timezones import DEFAULT_TIMEZONE
from apps.events.announcements import event_change_announce, event_snapshot
from apps.events.local_time import local_to_instant, timezone_get
from apps.events.locations import (
    serialize_event_location,
    serialize_location_for_audit,
)
from apps.events.models import (
    Event,
    EventAuditEntry,
    EventAuditField,
    EventCategory,
    EventLocationType,
)
from apps.events.permissions import can_write_event
from apps.organizations.models import Organization
from apps.organizations.permissions import is_organization_owner
from apps.organizations.selectors import organization_get_by_id
from apps.places.models import Place
from apps.places.services import (
    coordinates_validate,
    place_for_event,
    place_get_active,
)

if TYPE_CHECKING:
    from apps.organizations.models import Organization as OrganizationModel
    from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)

_UNSET = object()
ALLOWED_IMAGE_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
MAX_IMAGE_FILE_SIZE = 5 * 1024 * 1024
END_BEFORE_START_ERROR = "End date and time must be later than the start date and time."
TIME_REQUIRED_ERROR = "This field is required."
TWO_KINDS_OF_TIME_ERROR = (
    "Send either start_local and end_local, or start_at and end_at, not both."
)
BOTH_LOCAL_TIMES_ERROR = "Send start_local and end_local together."
WEB_LOCATION_REQUIRED_ERROR = "Web address is required for web event locations."
INVALID_LOCATION_TYPE_ERROR = "Location type must be either physical or web."
ORGANIZATION_CREATE_PERMISSION_ERROR = (
    "You do not have permission to create an event for this business."
)
EVENT_WRITE_PERMISSION_ERROR = "You do not have permission to modify this event."
ORGANIZATION_NOT_FOUND_ERROR = "This business does not exist."
ORGANIZER_CONTEXT_IMMUTABLE_ERROR = (
    "Organizer context cannot be changed after creation."
)
PHYSICAL_LOCATION_REQUIRED_ERRORS = {
    "location_country": "Country is required for physical event locations.",
    "location_city": "City or town is required for physical event locations.",
}


def normalize_event_title(*, title: str) -> str:
    """Normalize event title input before validation or persistence."""

    return title.strip()


def normalize_event_description(*, description: str) -> str:
    """Normalize event description input before validation or persistence."""

    return description.strip()


def normalize_optional_text(*, value: str | None) -> str | None:
    """Normalize optional text values and collapse blanks to ``None``."""

    if value is None:
        return None

    normalized_value = value.strip()
    return normalized_value or None


def normalize_location_type(*, location_type: str) -> str:
    """Normalize location-type input."""

    return location_type.strip().lower()


def validate_event_schedule(
    *,
    start_at: datetime,
    end_at: datetime,
) -> None:
    """Validate the event schedule ordering."""

    if end_at <= start_at:
        raise ValidationError({"end_at": [END_BEFORE_START_ERROR]})


def event_timezone(
    *, location_type: str, place_id: int | None, requested: str | None, current: str
) -> str:
    """Return the time zone of an event with this location.

    An event at a place takes its town's. An online event takes the requested one, or
    keeps the current one.
    """

    if location_type == EventLocationType.PHYSICAL:
        if place_id is None:  # From before the standard list of places.
            return current
        place = Place.objects.only("timezone").get(pk=place_id)
        return place.timezone or DEFAULT_TIMEZONE
    if requested is None:
        return current
    return timezone_get(name=requested).key


def event_times(
    *,
    start_at: datetime | None,
    end_at: datetime | None,
    start_local: datetime | None,
    end_local: datetime | None,
    timezone: str,
) -> tuple[datetime | None, datetime | None]:
    """Return the moments that were sent, as such or as the clock at the event."""

    if start_local is None and end_local is None:
        return start_at, end_at
    if start_at is not None or end_at is not None:
        raise ValidationError({"start_local": [TWO_KINDS_OF_TIME_ERROR]})

    zone = timezone_get(name=timezone)
    moments = []
    errors: dict[str, Any] = {}
    for field, local in (("start_local", start_local), ("end_local", end_local)):
        if local is None:
            errors[field] = [BOTH_LOCAL_TIMES_ERROR]
            continue
        try:
            moments.append(local_to_instant(local=local, timezone=zone))
        except ValidationError as exc:
            errors[field] = exc.detail
    if errors:
        raise ValidationError(errors)
    return moments[0], moments[1]


def validate_event_location(
    *,
    location_type: str,
    location_web_url: str | None,
    location_country: str | None,
    location_state: str | None,
    location_city: str | None,
    location_postcode: str | None,
    location_venue: str | None,
    location_street: str | None,
    place_id: int | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    """Validate and normalize the mutually exclusive event location payload.

    A physical location is saved with a place from the standard list, and with that
    place's standard names. ``place_id`` picks it; otherwise the names do. A missing
    state becomes the town's region, or its name when it has none.
    """

    normalized_location_type = normalize_location_type(location_type=location_type)
    normalized_web_url = normalize_optional_text(value=location_web_url)
    normalized_country = normalize_optional_text(value=location_country)
    normalized_state = normalize_optional_text(value=location_state)
    normalized_city = normalize_optional_text(value=location_city)
    normalized_postcode = normalize_optional_text(value=location_postcode)

    if normalized_location_type == EventLocationType.WEB:
        if normalized_web_url is None:
            raise ValidationError({"location_web_url": [WEB_LOCATION_REQUIRED_ERROR]})

        return {
            "location_type": str(EventLocationType.WEB),
            "location_web_url": normalized_web_url,
            "location_country": None,
            "location_state": None,
            "location_city": None,
            "location_postcode": None,
            "location_venue": None,
            "location_street": None,
            "place_id": None,
            "latitude": None,
            "longitude": None,
        }

    if normalized_location_type == EventLocationType.PHYSICAL:
        place: Place | None = None
        if place_id is not None:
            place = place_get_active(place_id=place_id)
            normalized_country = place.country.name
            normalized_city = place.name

        errors = {
            field_name: [message]
            for field_name, value, message in (
                (
                    "location_country",
                    normalized_country,
                    PHYSICAL_LOCATION_REQUIRED_ERRORS["location_country"],
                ),
                (
                    "location_city",
                    normalized_city,
                    PHYSICAL_LOCATION_REQUIRED_ERRORS["location_city"],
                ),
            )
            if value is None
        }

        if errors:
            raise ValidationError(errors)

        if place is None:
            place = place_for_event(
                city=cast("str", normalized_city),
                country=cast("str", normalized_country),
                state=normalized_state,
            )
        new_latitude, new_longitude = coordinates_validate(
            latitude=latitude, longitude=longitude
        )

        return {
            "location_type": str(EventLocationType.PHYSICAL),
            "location_web_url": None,
            "location_country": place.country.name,
            "location_state": normalized_state or place.region or place.name,
            "location_city": place.name,
            "location_postcode": normalized_postcode,
            "location_venue": normalize_optional_text(value=location_venue),
            "location_street": normalize_optional_text(value=location_street),
            "place_id": place.pk,
            "latitude": new_latitude,
            "longitude": new_longitude,
        }

    raise ValidationError({"location_type": [INVALID_LOCATION_TYPE_ERROR]})


def validate_event_cover_image(*, uploaded_file: UploadedFile) -> UploadedFile:
    """Validate image type and size for event cover assets."""

    if uploaded_file.size > MAX_IMAGE_FILE_SIZE:
        raise ValidationError({"file": ["File size exceeds 5MB limit."]})

    content_type = getattr(uploaded_file, "content_type", None)
    if content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValidationError(
            {"file": ["Unsupported file format. Use JPEG, PNG, or WebP."]}
        )

    return uploaded_file


def resolve_event_organizer(
    *,
    actor: "CustomUser",
    organization_id: int | None,
) -> tuple["CustomUser | None", "OrganizationModel | None"]:
    """Resolve and authorize the target organizer context for event creation."""

    if organization_id is None:
        return actor, None

    try:
        organization = organization_get_by_id(organization_id=organization_id)
    except Organization.DoesNotExist as exc:
        errors = {"organization_id": [ORGANIZATION_NOT_FOUND_ERROR]}
        log_event_outcome(
            outcome="create_validation_failed",
            actor_user_id=getattr(actor, "pk", None),
            organization_id=organization_id,
            reason="organization_not_found",
            details=errors,
        )
        raise ValidationError(errors) from exc

    if not is_organization_owner(user=actor, organization=organization):
        log_event_outcome(
            outcome="create_permission_denied",
            actor_user_id=getattr(actor, "pk", None),
            organization_id=organization.pk,
            reason="not_owner",
        )
        raise PermissionDenied(ORGANIZATION_CREATE_PERMISSION_ERROR)

    return None, organization


def event_create(
    *,
    owner: "CustomUser",
    organization_id: int | None = None,
    title: str,
    description: str,
    location: Mapping[str, Any],
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    start_local: datetime | None = None,
    end_local: datetime | None = None,
    timezone: str | None = None,
    category: str | None = None,
    tickets_url: str | None = None,
) -> Event:
    """Create a personal or organization-owned event for the authenticated user.

    The times are either moments (``start_at``, ``end_at``) or what the clock at the
    event shows (``start_local``, ``end_local``, without a time zone).
    """

    actor = owner
    normalized_title = normalize_event_title(title=title)
    normalized_description = normalize_event_description(description=description)
    normalized_tickets_url = normalize_optional_text(value=tickets_url)
    normalized_category = category or str(EventCategory.OTHER)
    event_owner, organization = resolve_event_organizer(
        actor=actor,
        organization_id=organization_id,
    )

    try:
        normalized_location = validate_event_location(
            location_type=str(location.get("type", "")),
            location_web_url=location.get("web_url"),
            location_country=location.get("country"),
            location_state=location.get("state"),
            location_city=location.get("city"),
            location_postcode=location.get("postcode"),
            location_venue=location.get("venue"),
            location_street=location.get("street"),
            place_id=location.get("place_id"),
            latitude=location.get("latitude"),
            longitude=location.get("longitude"),
        )
        event_zone = event_timezone(
            location_type=normalized_location["location_type"],
            place_id=normalized_location["place_id"],
            requested=timezone,
            current=DEFAULT_TIMEZONE,
        )
        starts, ends = event_times(
            start_at=start_at,
            end_at=end_at,
            start_local=start_local,
            end_local=end_local,
            timezone=event_zone,
        )
        if starts is None or ends is None:
            raise ValidationError(
                {
                    field: [TIME_REQUIRED_ERROR]
                    for field, value in (("start_at", starts), ("end_at", ends))
                    if value is None
                }
            )
        validate_event_schedule(start_at=starts, end_at=ends)
    except ValidationError:
        log_event_outcome(
            outcome="create_validation_failed",
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=getattr(event_owner, "pk", None),
            organization_id=getattr(organization, "pk", organization_id),
            reason="input_validation_failed",
        )
        raise

    event = Event(
        owner=event_owner,
        organization=organization,
        title=normalized_title,
        description=normalized_description,
        category=normalized_category,
        start_at=starts,
        end_at=ends,
        timezone=event_zone,
        tickets_url=normalized_tickets_url,
        **normalized_location,
    )

    try:
        event.full_clean()
    except DjangoValidationError as exc:
        errors = coerce_django_validation_error(exc)
        log_event_outcome(
            outcome="create_validation_failed",
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=getattr(event_owner, "pk", None),
            organization_id=getattr(organization, "pk", organization_id),
            reason="model_validation_failed",
            details=errors,
        )
        raise ValidationError(errors) from exc

    with transaction.atomic():
        event.save()

    log_event_outcome(
        outcome="create_success",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        owner_user_id=event.owner_id,
        organization_id=event.organization_id,
    )
    return event


def event_update(
    *,
    event: Event,
    actor: "CustomUser",
    title: str | object = _UNSET,
    description: str | object = _UNSET,
    category: str | object = _UNSET,
    start_at: datetime | object = _UNSET,
    end_at: datetime | object = _UNSET,
    start_local: datetime | None = None,
    end_local: datetime | None = None,
    timezone: str | None = None,
    location: Mapping[str, Any] | object = _UNSET,
    tickets_url: str | None | object = _UNSET,
    organization_id: int | None | object = _UNSET,
) -> Event:
    """Update one event while preserving organizer immutability and audit rows.

    Local times are the clock in the time zone after the change. Without new times,
    a new location or time zone keeps the exact moments.
    """

    _ensure_event_write_access(
        actor=actor,
        event=event,
        operation="update",
    )

    if organization_id is not _UNSET:
        errors = {
            "organization_id": [ORGANIZER_CONTEXT_IMMUTABLE_ERROR],
        }
        log_event_outcome(
            outcome="update_validation_failed",
            event_id=event.pk,
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=event.owner_id,
            organization_id=event.organization_id,
            reason="organizer_immutable",
            details=errors,
        )
        raise ValidationError(errors)

    normalized_title = event.title
    if title is not _UNSET:
        normalized_title = normalize_event_title(title=str(title))

    normalized_description = event.description
    if description is not _UNSET:
        normalized_description = normalize_event_description(description=str(description))

    normalized_category = event.category
    if category is not _UNSET:
        normalized_category = str(category)

    try:
        if location is _UNSET:
            normalized_location = {
                "location_type": event.location_type,
                "location_web_url": event.location_web_url,
                "location_country": event.location_country,
                "location_state": event.location_state,
                "location_city": event.location_city,
                "location_postcode": event.location_postcode,
                "location_venue": event.location_venue,
                "location_street": event.location_street,
                "place_id": event.place_id,
                "latitude": event.latitude,
                "longitude": event.longitude,
            }
        else:
            location_data = cast("Mapping[str, Any]", location)
            normalized_location = validate_event_location(
                location_type=str(location_data.get("type", "")),
                location_web_url=location_data.get("web_url"),
                location_country=location_data.get("country"),
                location_state=location_data.get("state"),
                location_city=location_data.get("city"),
                location_postcode=location_data.get("postcode"),
                location_venue=location_data.get("venue"),
                location_street=location_data.get("street"),
                place_id=location_data.get("place_id"),
                latitude=location_data.get("latitude"),
                longitude=location_data.get("longitude"),
            )
            if not {"latitude", "longitude"} & set(location_data) and all(
                getattr(event, field) == normalized_location[field]
                for field in ("location_street", "location_postcode", "place_id")
            ):
                # Still the same address, so the saved coordinates are still right.
                normalized_location["latitude"] = event.latitude
                normalized_location["longitude"] = event.longitude
        event_zone = event_timezone(
            location_type=cast("str", normalized_location["location_type"]),
            place_id=cast("int | None", normalized_location["place_id"]),
            requested=timezone,
            current=event.timezone,
        )
        new_start_at, new_end_at = event_times(
            start_at=None if start_at is _UNSET else cast("datetime", start_at),
            end_at=None if end_at is _UNSET else cast("datetime", end_at),
            start_local=start_local,
            end_local=end_local,
            timezone=event_zone,
        )
        resulting_start_at = new_start_at or event.start_at
        resulting_end_at = new_end_at or event.end_at
        validate_event_schedule(
            start_at=resulting_start_at,
            end_at=resulting_end_at,
        )
    except ValidationError:
        log_event_outcome(
            outcome="update_validation_failed",
            event_id=event.pk,
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=event.owner_id,
            organization_id=event.organization_id,
            reason="input_validation_failed",
        )
        raise

    normalized_tickets_url = (
        event.tickets_url
        if tickets_url is _UNSET
        else normalize_optional_text(value=cast("str | None", tickets_url))
    )

    location_before = serialize_event_location(event=event)
    location_after = serialize_location_for_audit(
        location_type=str(normalized_location["location_type"]),
        location_web_url=cast("str | None", normalized_location["location_web_url"]),
        location_country=cast("str | None", normalized_location["location_country"]),
        location_state=cast("str | None", normalized_location["location_state"]),
        location_city=cast("str | None", normalized_location["location_city"]),
        location_postcode=cast("str | None", normalized_location["location_postcode"]),
        location_venue=cast("str | None", normalized_location["location_venue"]),
        location_street=cast("str | None", normalized_location["location_street"]),
    )

    fields_to_update: list[str] = []
    audit_changes: list[dict[str, str]] = []

    if title is not _UNSET and event.title != normalized_title:
        audit_changes.append(
            {
                "field_name": str(EventAuditField.TITLE),
                "old_value": event.title,
                "new_value": normalized_title,
            }
        )
        event.title = normalized_title
        fields_to_update.append("title")

    if description is not _UNSET and event.description != normalized_description:
        event.description = normalized_description
        fields_to_update.append("description")

    if category is not _UNSET and event.category != normalized_category:
        event.category = normalized_category
        fields_to_update.append("category")

    if event.start_at != resulting_start_at:
        audit_changes.append(
            {
                "field_name": str(EventAuditField.START_AT),
                "old_value": event.start_at.isoformat(),
                "new_value": resulting_start_at.isoformat(),
            }
        )
        event.start_at = resulting_start_at
        fields_to_update.append("start_at")

    if event.end_at != resulting_end_at:
        audit_changes.append(
            {
                "field_name": str(EventAuditField.END_AT),
                "old_value": event.end_at.isoformat(),
                "new_value": resulting_end_at.isoformat(),
            }
        )
        event.end_at = resulting_end_at
        fields_to_update.append("end_at")

    if event.timezone != event_zone:
        event.timezone = event_zone
        fields_to_update.append("timezone")

    if location is not _UNSET:
        for field_name, value in normalized_location.items():
            if getattr(event, field_name) != value:
                setattr(event, field_name, value)
                fields_to_update.append(field_name)

        if location_before != location_after:
            audit_changes.append(
                {
                    "field_name": str(EventAuditField.LOCATION),
                    "old_value": location_before,
                    "new_value": location_after,
                }
            )

    if tickets_url is not _UNSET and event.tickets_url != normalized_tickets_url:
        event.tickets_url = normalized_tickets_url
        fields_to_update.append("tickets_url")

    try:
        event.full_clean()
    except DjangoValidationError as exc:
        errors = coerce_django_validation_error(exc)
        log_event_outcome(
            outcome="update_validation_failed",
            event_id=event.pk,
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=event.owner_id,
            organization_id=event.organization_id,
            reason="model_validation_failed",
            details=errors,
        )
        raise ValidationError(errors) from exc

    unique_fields_to_update = list(dict.fromkeys(fields_to_update))
    if unique_fields_to_update:
        unique_fields_to_update.append("updated_at")

        with transaction.atomic():
            old = None
            if audit_changes:
                # `event` can be out of date when two people edit at once.
                locked = Event.objects.select_for_update().get(pk=event.pk)
                old = event_snapshot(event=locked)
            event.save(update_fields=unique_fields_to_update)
            create_event_audit_entries(
                event=event,
                actor=actor,
                changes=audit_changes,
            )
            if old is not None:
                event_change_announce(event_id=event.pk, old=old, actor=actor)

    log_event_outcome(
        outcome="update_success",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        owner_user_id=event.owner_id,
        organization_id=event.organization_id,
        audit_entry_count=len(audit_changes),
    )
    return event


def event_cover_upload(
    *,
    event: Event,
    actor: "CustomUser",
    uploaded_file: UploadedFile,
) -> str:
    """Upload or replace one event cover image."""

    _ensure_event_write_access(
        actor=actor,
        event=event,
        operation="cover_upload",
    )

    try:
        validated_file = validate_event_cover_image(uploaded_file=uploaded_file)
    except ValidationError:
        log_event_outcome(
            outcome="cover_upload_validation_failed",
            event_id=event.pk,
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=event.owner_id,
            organization_id=event.organization_id,
            reason="invalid_file",
        )
        raise

    existing_file = event.cover_image
    if existing_file:
        existing_file.delete(save=False)

    generated_name = _generate_event_asset_filename(
        original_name=validated_file.name,
        event_id=event.pk,
        asset_kind="cover",
    )
    event.cover_image.save(generated_name, validated_file, save=False)
    event.save(update_fields=["cover_image", "updated_at"])

    log_event_outcome(
        outcome="cover_upload_success",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        owner_user_id=event.owner_id,
        organization_id=event.organization_id,
    )
    return event.cover_image.url


def event_cover_delete(
    *,
    event: Event,
    actor: "CustomUser",
) -> None:
    """Delete an event cover image as a safe no-op when it is missing."""

    _ensure_event_write_access(
        actor=actor,
        event=event,
        operation="cover_delete",
    )

    existing_file = event.cover_image
    if not existing_file:
        log_event_outcome(
            outcome="cover_delete_noop",
            event_id=event.pk,
            actor_user_id=getattr(actor, "pk", None),
            owner_user_id=event.owner_id,
            organization_id=event.organization_id,
        )
        return

    existing_file.delete(save=False)
    event.cover_image = None
    event.save(update_fields=["cover_image", "updated_at"])

    log_event_outcome(
        outcome="cover_delete_success",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        owner_user_id=event.owner_id,
        organization_id=event.organization_id,
    )


def create_event_audit_entries(
    *,
    event: Event,
    actor: "CustomUser",
    changes: Iterable[Mapping[str, str]],
) -> list[EventAuditEntry]:
    """Persist immutable audit entries for tracked event-field changes."""

    audit_entries = [
        EventAuditEntry(
            event=event,
            actor=actor,
            field_name=change["field_name"],
            old_value=change["old_value"],
            new_value=change["new_value"],
        )
        for change in changes
    ]

    if not audit_entries:
        return []

    with transaction.atomic():
        created_entries = EventAuditEntry.objects.bulk_create(audit_entries)

    log_event_outcome(
        outcome="audit_entries_created",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        audit_entry_count=len(created_entries),
    )
    return created_entries


def coerce_django_validation_error(
    exc: DjangoValidationError,
) -> dict[str, list[str]]:
    """Convert Django ``ValidationError`` objects into REST-friendly payloads."""

    if hasattr(exc, "message_dict"):
        return {
            field_name: [str(message) for message in messages]
            for field_name, messages in exc.message_dict.items()
        }

    return {"non_field_errors": [str(message) for message in exc.messages]}


def log_event_outcome(
    *,
    outcome: str,
    event_id: int | None = None,
    actor_user_id: int | None = None,
    owner_user_id: int | None = None,
    organization_id: int | None = None,
    field_name: str | None = None,
    reason: str | None = None,
    audit_entry_count: int | None = None,
    details: Any | None = None,
) -> None:
    """Log structured event-domain outcomes for later service operations."""

    logger.info(
        "event_service_outcome",
        outcome=outcome,
        event_id=event_id,
        actor_user_id=actor_user_id,
        owner_user_id=owner_user_id,
        organization_id=organization_id,
        field_name=field_name,
        reason=reason,
        audit_entry_count=audit_entry_count,
        details=details,
    )


def _ensure_event_write_access(
    *,
    actor: "CustomUser",
    event: Event,
    operation: str,
) -> None:
    """Raise when the actor is not allowed to mutate the event."""

    if can_write_event(user=actor, event=event):
        return

    log_event_outcome(
        outcome=f"{operation}_permission_denied",
        event_id=event.pk,
        actor_user_id=getattr(actor, "pk", None),
        owner_user_id=event.owner_id,
        organization_id=event.organization_id,
        reason="not_owner",
    )
    raise PermissionDenied(EVENT_WRITE_PERMISSION_ERROR)


def _generate_event_asset_filename(
    *,
    original_name: str,
    event_id: int,
    asset_kind: str,
) -> str:
    """Generate a predictable-unique filename for event assets."""

    ext = os.path.splitext(original_name)[1].lower()
    unique_id = uuid.uuid4().hex[:8]
    return f"{event_id}_{asset_kind}_{unique_id}{ext}"
