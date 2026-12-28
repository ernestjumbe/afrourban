"""Services for organization write operations."""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import structlog
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.organizations.models import Organization, build_physical_address
from apps.organizations.permissions import (
    IsOrganizationOwnerOrAdmin,
    IsOrganizationOwnerOrSuperuser,
    can_delete_organization,
    is_organization_owner,
)
from apps.places.models import Place
from apps.places.services import coordinates_validate, place_get_active

if TYPE_CHECKING:
    from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)

_UNSET = object()
ALLOWED_IMAGE_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
MAX_IMAGE_FILE_SIZE = 5 * 1024 * 1024
DUPLICATE_NAME_ERROR = "You already have a business with this name."
PHYSICAL_ADDRESS_REQUIRED_ERROR = (
    "Physical address is required for organizations with a physical presence."
)
STREET_REQUIRED_ERROR = "Enter the street and number."
ONE_ADDRESS_ERROR = "Send either the whole address or its street and postcode."


@dataclass(frozen=True)
class OrganizationAddress:
    """The address fields of an organization, except its town. Empty when online-only."""

    physical_address: str | None = None
    address_street: str | None = None
    address_postcode: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None


def normalize_organization_name(*, name: str) -> str:
    """Normalize organization name input before validation or persistence."""

    return name.strip()


def normalize_physical_address(*, physical_address: str | None) -> str | None:
    """Normalize organization physical address input."""

    if physical_address is None:
        return None

    normalized_address = physical_address.strip()
    return normalized_address or None


def normalize_contact_detail(*, value: str | None) -> str | None:
    """Trim an optional contact detail; a blank one is stored as null."""

    return (value or "").strip() or None


def organization_name_is_taken(
    *,
    owner_id: int,
    name: str,
    exclude_organization_id: int | None = None,
) -> bool:
    """Check if the owner already has an organization with this name."""

    normalized_name = normalize_organization_name(name=name)
    queryset = Organization.objects.filter(
        owner_id=owner_id,
        name__iexact=normalized_name,
    )
    if exclude_organization_id is not None:
        queryset = queryset.exclude(pk=exclude_organization_id)

    is_taken = queryset.exists()
    log_organization_outcome(
        outcome="name_taken" if is_taken else "name_available",
        owner_id=owner_id,
        organization_name=normalized_name,
        organization_id=exclude_organization_id,
    )
    return is_taken


def validate_presence_mode(
    *,
    is_online_only: bool,
    physical_address: str | None,
) -> str | None:
    """Validate the online-only/physical-address relationship."""

    normalized_address = normalize_physical_address(physical_address=physical_address)
    if is_online_only:
        return None

    if normalized_address is None:
        raise ValidationError(
            {
                "physical_address": [PHYSICAL_ADDRESS_REQUIRED_ERROR]
            }
        )

    return normalized_address


def resolve_address(
    *,
    is_online_only: bool,
    place: Place | None,
    physical_address: str | None | object = _UNSET,
    address_street: str | None | object = _UNSET,
    address_postcode: str | None | object = _UNSET,
    latitude: float | None | object = _UNSET,
    longitude: float | None | object = _UNSET,
    current: Organization | None = None,
) -> OrganizationAddress:
    """Work out the address to save from what was sent and what is saved now.

    Street and postcode make up ``physical_address``. A client that knows only
    ``physical_address`` replaces them, and saved coordinates are of the old address.
    """

    if is_online_only:
        return OrganizationAddress()

    def sent(value: object) -> str | None:
        return normalize_contact_detail(
            value=None if value is _UNSET else cast("str | None", value)
        )

    whole = sent(physical_address)
    street = sent(address_street)
    postcode = sent(address_postcode)
    if whole and (street or postcode):
        raise ValidationError({"physical_address": [ONE_ADDRESS_ERROR]})

    if whole:
        street = postcode = None
        is_same_address = False
    else:
        if (
            address_street is _UNSET
            and physical_address is _UNSET
            and current is not None
        ):
            street = current.address_street
        if address_postcode is _UNSET and street and current is not None:
            postcode = current.address_postcode
        if street:
            whole = build_physical_address(street=street, postcode=postcode)
        elif address_street is not _UNSET or postcode:
            raise ValidationError({"address_street": [STREET_REQUIRED_ERROR]})
        elif physical_address is _UNSET and current is not None:
            whole = current.physical_address
        whole = validate_presence_mode(is_online_only=False, physical_address=whole)
        is_same_address = (
            current is not None
            and (street, postcode) == (current.address_street, current.address_postcode)
            and place == current.place
        )

    if latitude is not _UNSET or longitude is not _UNSET:
        new_latitude, new_longitude = coordinates_validate(
            latitude=None if latitude is _UNSET else cast("float | None", latitude),
            longitude=None if longitude is _UNSET else cast("float | None", longitude),
        )
    elif is_same_address and current is not None:
        new_latitude, new_longitude = current.latitude, current.longitude
    else:
        new_latitude, new_longitude = None, None

    return OrganizationAddress(
        physical_address=whole,
        address_street=street,
        address_postcode=postcode,
        latitude=new_latitude,
        longitude=new_longitude,
    )


def validate_place(
    *,
    is_online_only: bool,
    place_id: int | None,
    current: Place | None = None,
) -> Place | None:
    """Return the town to save. An online-only organization has none.

    A place that staff hid later may stay on the organizations that have it.
    """

    if is_online_only or place_id is None:
        return None
    if current is not None and current.pk == place_id:
        return current
    return place_get_active(place_id=place_id)


def validate_organization_image(*, uploaded_file: UploadedFile) -> UploadedFile:
    """Validate image type and size for organization branding assets."""

    if uploaded_file.size > MAX_IMAGE_FILE_SIZE:
        raise ValidationError({"file": ["File size exceeds 5MB limit."]})

    content_type = getattr(uploaded_file, "content_type", None)
    if content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValidationError(
            {"file": ["Unsupported file format. Use JPEG, PNG, or WebP."]}
        )

    return uploaded_file


def organization_create(
    *,
    owner: "CustomUser",
    name: str,
    description: str,
    organization_type: str,
    is_online_only: bool,
    physical_address: str | None = None,
    address_street: str | None = None,
    address_postcode: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    website_url: str | None = None,
    contact_email: str | None = None,
    contact_phone: str | None = None,
    place_id: int | None = None,
) -> Organization:
    """Create an organization for the given owner.

    The address is ``physical_address``, or a street with or without a postcode.
    """

    normalized_name = normalize_organization_name(name=name)

    try:
        place = validate_place(is_online_only=is_online_only, place_id=place_id)
        address = resolve_address(
            is_online_only=is_online_only,
            place=place,
            physical_address=physical_address,
            address_street=_UNSET if address_street is None else address_street,
            address_postcode=address_postcode,
            latitude=latitude,
            longitude=longitude,
        )
    except ValidationError:
        log_organization_outcome(
            outcome="create_validation_failed",
            owner_id=owner.pk,
            organization_name=normalized_name,
            reason="presence_or_place_invalid",
        )
        raise

    if organization_name_is_taken(owner_id=owner.pk, name=normalized_name):
        log_organization_outcome(
            outcome="create_validation_failed",
            owner_id=owner.pk,
            organization_name=normalized_name,
            reason="duplicate_name",
        )
        raise ValidationError({"name": [DUPLICATE_NAME_ERROR]})

    organization = Organization(
        owner=owner,
        name=normalized_name,
        description=description,
        organization_type=organization_type,
        is_online_only=is_online_only,
        place=place,
        **asdict(address),
        website_url=normalize_contact_detail(value=website_url),
        contact_email=normalize_contact_detail(value=contact_email),
        contact_phone=normalize_contact_detail(value=contact_phone),
    )

    try:
        organization.full_clean()
    except DjangoValidationError as exc:
        errors = _coerce_django_validation_error(exc)
        log_organization_outcome(
            outcome="create_validation_failed",
            owner_id=owner.pk,
            organization_name=normalized_name,
            reason="model_validation_failed",
            details=errors,
        )
        raise ValidationError(errors) from exc

    try:
        with transaction.atomic():
            organization.save()
    except IntegrityError as exc:
        log_organization_outcome(
            outcome="create_validation_failed",
            owner_id=owner.pk,
            organization_name=normalized_name,
            reason="integrity_error",
        )
        raise ValidationError({"name": [DUPLICATE_NAME_ERROR]}) from exc

    log_organization_outcome(
        outcome="create_success",
        owner_id=owner.pk,
        organization_name=organization.name,
        organization_id=organization.pk,
    )
    return organization


def organization_update(
    *,
    organization: Organization,
    actor: "CustomUser",
    name: str | object = _UNSET,
    description: str | object = _UNSET,
    organization_type: str | object = _UNSET,
    is_online_only: bool | object = _UNSET,
    physical_address: str | None | object = _UNSET,
    address_street: str | None | object = _UNSET,
    address_postcode: str | None | object = _UNSET,
    latitude: float | None | object = _UNSET,
    longitude: float | None | object = _UNSET,
    website_url: str | None | object = _UNSET,
    contact_email: str | None | object = _UNSET,
    contact_phone: str | None | object = _UNSET,
    place_id: int | None | object = _UNSET,
) -> Organization:
    """Update an organization while enforcing owner-only write rules."""

    _ensure_organization_write_access(
        actor=actor,
        organization=organization,
        operation="update",
    )

    normalized_name = organization.name
    if name is not _UNSET:
        normalized_name = normalize_organization_name(name=str(name))
        if organization_name_is_taken(
            owner_id=organization.owner_id,
            name=normalized_name,
            exclude_organization_id=organization.pk,
        ):
            log_organization_outcome(
                outcome="update_validation_failed",
                owner_id=organization.owner_id,
                actor_user_id=getattr(actor, "pk", None),
                organization_name=normalized_name,
                organization_id=organization.pk,
                reason="duplicate_name",
            )
            raise ValidationError({"name": [DUPLICATE_NAME_ERROR]})

    resulting_is_online_only = organization.is_online_only
    if is_online_only is not _UNSET:
        resulting_is_online_only = bool(is_online_only)

    try:
        place = validate_place(
            is_online_only=resulting_is_online_only,
            place_id=(
                organization.place_id
                if place_id is _UNSET
                else cast("int | None", place_id)
            ),
            current=organization.place,
        )
        address = resolve_address(
            is_online_only=resulting_is_online_only,
            place=place,
            physical_address=physical_address,
            address_street=address_street,
            address_postcode=address_postcode,
            latitude=latitude,
            longitude=longitude,
            current=organization,
        )
    except ValidationError:
        log_organization_outcome(
            outcome="update_validation_failed",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_name=normalized_name,
            organization_id=organization.pk,
            reason="presence_or_place_invalid",
        )
        raise

    fields_to_update: list[str] = []

    if name is not _UNSET and organization.name != normalized_name:
        organization.name = normalized_name
        fields_to_update.append("name")

    if description is not _UNSET and organization.description != description:
        organization.description = str(description)
        fields_to_update.append("description")

    if (
        organization_type is not _UNSET
        and organization.organization_type != organization_type
    ):
        organization.organization_type = str(organization_type)
        fields_to_update.append("organization_type")

    if organization.is_online_only != resulting_is_online_only:
        organization.is_online_only = resulting_is_online_only
        fields_to_update.append("is_online_only")

    for field, address_value in asdict(address).items():
        if getattr(organization, field) != address_value:
            setattr(organization, field, address_value)
            fields_to_update.append(field)

    if organization.place != place:
        organization.place = place
        fields_to_update.append("place")

    for field, value in (
        ("website_url", website_url),
        ("contact_email", contact_email),
        ("contact_phone", contact_phone),
    ):
        if value is _UNSET:
            continue
        contact_detail = normalize_contact_detail(value=cast("str | None", value))
        if getattr(organization, field) != contact_detail:
            setattr(organization, field, contact_detail)
            fields_to_update.append(field)

    try:
        organization.full_clean()
    except DjangoValidationError as exc:
        errors = _coerce_django_validation_error(exc)
        log_organization_outcome(
            outcome="update_validation_failed",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_name=organization.name,
            organization_id=organization.pk,
            reason="model_validation_failed",
            details=errors,
        )
        raise ValidationError(errors) from exc

    if fields_to_update:
        fields_to_update.append("updated_at")
        organization.save(update_fields=fields_to_update)

    log_organization_outcome(
        outcome="update_success",
        owner_id=organization.owner_id,
        actor_user_id=getattr(actor, "pk", None),
        organization_name=organization.name,
        organization_id=organization.pk,
    )
    return organization


def organization_branding_upload(
    *,
    organization: Organization,
    actor: "CustomUser",
    asset_kind: str,
    uploaded_file: UploadedFile,
) -> str:
    """Upload or replace one organization branding asset."""

    _ensure_organization_write_access(
        actor=actor,
        organization=organization,
        operation="branding_upload",
        asset_kind=asset_kind,
    )

    try:
        validated_file = validate_organization_image(uploaded_file=uploaded_file)
    except ValidationError:
        log_organization_branding_outcome(
            outcome="upload_validation_failed",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_id=organization.pk,
            asset_kind=asset_kind,
            reason="invalid_file",
        )
        raise

    existing_file = getattr(organization, asset_kind)
    if existing_file:
        existing_file.delete(save=False)

    generated_name = _generate_organization_asset_filename(
        original_name=validated_file.name,
        organization_id=organization.pk,
        asset_kind=asset_kind,
    )
    getattr(organization, asset_kind).save(generated_name, validated_file, save=False)
    organization.save(update_fields=[asset_kind, "updated_at"])

    log_organization_branding_outcome(
        outcome="upload_success",
        owner_id=organization.owner_id,
        actor_user_id=getattr(actor, "pk", None),
        organization_id=organization.pk,
        asset_kind=asset_kind,
    )
    return getattr(organization, asset_kind).url


def organization_branding_delete(
    *,
    organization: Organization,
    actor: "CustomUser",
    asset_kind: str,
) -> None:
    """Delete one organization branding asset as a safe no-op when missing."""

    _ensure_organization_write_access(
        actor=actor,
        organization=organization,
        operation="branding_delete",
        asset_kind=asset_kind,
    )

    existing_file = getattr(organization, asset_kind)
    if not existing_file:
        log_organization_branding_outcome(
            outcome="delete_noop",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_id=organization.pk,
            asset_kind=asset_kind,
        )
        return

    existing_file.delete(save=False)
    setattr(organization, asset_kind, None)
    organization.save(update_fields=[asset_kind, "updated_at"])

    log_organization_branding_outcome(
        outcome="delete_success",
        owner_id=organization.owner_id,
        actor_user_id=getattr(actor, "pk", None),
        organization_id=organization.pk,
        asset_kind=asset_kind,
    )


CONFIRM_NAME_MISMATCH_ERROR = "Type the business name exactly to confirm."


@transaction.atomic
def organization_delete(
    *,
    organization: Organization,
    actor: "CustomUser",
    confirm_name: str,
) -> None:
    """Permanently delete an organization, its events and their files.

    Only the owner or a superuser may delete. The caller must type the
    organization name (case and surrounding whitespace are ignored). Events
    and their audit entries are removed by the database cascade. Media files
    are removed only after the transaction commits, so a rollback never
    deletes files that are still referenced.
    """

    _ensure_organization_delete_access(actor=actor, organization=organization)

    typed_name = normalize_organization_name(name=confirm_name or "")
    if typed_name.casefold() != organization.name.casefold():
        log_organization_outcome(
            outcome="delete_validation_failed",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_name=organization.name,
            organization_id=organization.pk,
            reason="confirm_name_mismatch",
        )
        raise ValidationError({"confirm_name": [CONFIRM_NAME_MISMATCH_ERROR]})

    file_paths = [
        field_file.name
        for field_file in (organization.logo, organization.cover_image)
        if field_file
    ]
    event_cover_paths = [
        path
        for path in organization.events.values_list("cover_image", flat=True)
        if path
    ]
    file_paths.extend(event_cover_paths)
    deleted_event_count = organization.events.count()

    organization_id = organization.pk
    owner_id = organization.owner_id
    organization_name = organization.name

    organization.delete()
    _delete_files_after_commit(paths=file_paths)

    log_organization_outcome(
        outcome="delete_success",
        owner_id=owner_id,
        actor_user_id=getattr(actor, "pk", None),
        organization_name=organization_name,
        organization_id=organization_id,
        details={"deleted_event_count": deleted_event_count},
    )


def log_organization_outcome(
    *,
    outcome: str,
    owner_id: int | None,
    actor_user_id: int | None = None,
    organization_name: str | None,
    organization_id: int | None = None,
    reason: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Log structured organization lifecycle outcomes."""

    logger.info(
        "organization_operation_outcome",
        outcome=outcome,
        owner_id=owner_id,
        actor_user_id=actor_user_id,
        organization_name=organization_name,
        organization_id=organization_id,
        reason=reason,
        details=details or {},
    )


def log_organization_branding_outcome(
    *,
    outcome: str,
    owner_id: int | None,
    actor_user_id: int | None = None,
    organization_id: int | None,
    asset_kind: str,
    reason: str | None = None,
) -> None:
    """Log structured organization branding outcomes."""

    logger.info(
        "organization_branding_outcome",
        outcome=outcome,
        owner_id=owner_id,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        asset_kind=asset_kind,
        reason=reason,
    )


def _coerce_django_validation_error(
    exc: DjangoValidationError,
) -> dict[str, list[str]]:
    """Convert Django validation errors into DRF-friendly payloads."""

    if hasattr(exc, "message_dict"):
        return {
            field: [str(message) for message in messages]
            for field, messages in exc.message_dict.items()
        }

    return {"non_field_errors": [str(message) for message in exc.messages]}


def _ensure_organization_write_access(
    *,
    actor: "CustomUser",
    organization: Organization,
    operation: str,
    asset_kind: str | None = None,
) -> None:
    """Raise when the actor is not allowed to mutate the organization."""

    if bool(getattr(actor, "is_staff", False) or getattr(actor, "is_superuser", False)):
        return

    if is_organization_owner(user=actor, organization=organization):
        return

    if asset_kind is None:
        log_organization_outcome(
            outcome=f"{operation}_permission_denied",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_name=organization.name,
            organization_id=organization.pk,
            reason="not_owner",
        )
    else:
        log_organization_branding_outcome(
            outcome=f"{operation}_permission_denied",
            owner_id=organization.owner_id,
            actor_user_id=getattr(actor, "pk", None),
            organization_id=organization.pk,
            asset_kind=asset_kind,
            reason="not_owner",
        )

    raise PermissionDenied(IsOrganizationOwnerOrAdmin.message)


def _ensure_organization_delete_access(
    *,
    actor: "CustomUser",
    organization: Organization,
) -> None:
    """Raise unless the actor is the owner or a superuser."""

    if can_delete_organization(user=actor, organization=organization):
        return

    log_organization_outcome(
        outcome="delete_permission_denied",
        owner_id=organization.owner_id,
        actor_user_id=getattr(actor, "pk", None),
        organization_name=organization.name,
        organization_id=organization.pk,
        reason="not_owner_or_superuser",
    )
    raise PermissionDenied(IsOrganizationOwnerOrSuperuser.message)


def _delete_files_after_commit(*, paths: list[str]) -> None:
    """Delete stored files once the surrounding transaction commits."""

    if not paths:
        return

    def _delete() -> None:
        for path in paths:
            try:
                default_storage.delete(path)
            except OSError as exc:
                logger.warning(
                    "organization_file_delete_failed",
                    path=path,
                    error=str(exc),
                )

    transaction.on_commit(_delete)


def _generate_organization_asset_filename(
    *,
    original_name: str,
    organization_id: int,
    asset_kind: str,
) -> str:
    """Generate a predictable-unique filename for branding uploads."""

    ext = os.path.splitext(original_name)[1].lower()
    unique_id = uuid.uuid4().hex[:8]
    return f"{organization_id}_{asset_kind}_{unique_id}{ext}"
