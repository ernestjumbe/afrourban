# Event architecture

## Overview

Events represent scheduled activities belonging to a person or organization. [Routes](../urls.py), mounted by [project URLs](../../../config/urls.py), expose an authenticated list (events that have not ended, or past ones with `when=past`, optionally for one `organization_id`, `category`, `location_type`, `country` or `city`), the places with events that have not ended (`places/`, for filter lists), a public summary of one event (`{event_id}/summary/`: name, category, times, city and country, so shared links work without an account), creation, detail reads/PATCH, and cover POST/DELETE at `/api/v1/events/`. There is no event DELETE implementation. See [project architecture](../../../../docs/architecture.md) for system context and the [endpoint inventory](../../../docs/api/endpoints.md) for contracts.

## Key design decisions

- **Exactly one organizer context.** The [model](../models.py) has nullable user-owner and organization foreign keys with a database XOR check. [Creation services](../services.py) use the caller as personal owner when organization ID is omitted/null; otherwise they resolve the organization and require its actual owner. Staff status does not bypass this creation check.
- **Write access follows the effective owner.** [can_write_event](../permissions.py) permits the personal owner, the owning organization's owner, or staff/superuser. [Views](../apis.py) require authentication and services enforce mutation authorization. Any authenticated user may read event detail, regardless of ownership.
- **Organizer identity is fixed through supported updates.** [Update serialization](../serializers.py) rejects submitted `organization_id` or `owner_user_id`, including attempts to submit the existing value. [event_update](../services.py) independently rejects its `organization_id` argument. These are API/service guarantees, not a database prohibition on changing foreign keys.
- **Schedule and location are validated together.** [Services](../services.py) validate the resulting start/end pair on PATCH; the [database](../models.py) also requires `end_at > start_at`. Web locations require a URL and clear physical fields. Physical locations require country, state, city, and postcode, can name a venue and street, and clear the web URL. A supplied nested location is validated as a complete location, not merged field by field.
- **Towns come from a standard list.** [validate_event_location](../services.py) finds the [Place](../../places/models.py) from `place_id`, or from city, country and state, and saves the link and the standard names. The event form in [Django admin](../admin.py) uses the same check. [places_link](../management/commands/places_link.py) updates older events without an audit entry, because no person made the change.
- **Dates are UTC days.** `date_from` and `date_to` are both included, and an event matches when any part of it falls in the range. They add to the "has not ended" rule.
- **Audits cover normalized changes only.** [event_update](../services.py) records changed title, start, end, and whole-location state; descriptions, category, tickets URL, and covers are not audited. The event save and audit insertion share one transaction. Re-submitting an unchanged tracked value does not create an audit row.

## Component relationships

1. [Views](../apis.py) validate with [serializers](../serializers.py), obtain events through [event_get_by_id](../selectors.py), and delegate writes to services.
2. The selector loads user/organization/organization-owner relations and prefetches audit entries. [EventDetailSerializer](../serializers.py) returns organizer IDs and a nested location, but does not expose audit history.
3. [Organizer resolution](../services.py) uses [organization selectors](../../organizations/selectors.py) and [ownership helpers](../../organizations/permissions.py). See [organization architecture](../../organizations/docs/architecture.md) for the independent organization lifecycle.
4. Cover uploads use Django storage and request-aware URL serialization, not an external media service. API authentication does not itself protect a returned storage URL.

## Data model

- [Event](../models.py): organizer foreign keys, title, description, category, start/end timestamps, location mode and mode-specific fields, optional tickets URL and cover reference, and timestamps. Category defaults to `other`; indexes support owner/organization chronology and category/location schedules.
- [EventAuditEntry](../models.py): event, actor, tracked field name, old/new text values, and change time. Datetimes are stored as ISO strings in audit values; location snapshots use sorted-key JSON from [serialize_location_for_audit](../services.py).
- Foreign-key deletion cascades apply to owners, organizations, and events. Deleting an event or its organization deletes its audit rows. Audit actors use `SET_NULL`: deleting the user who made a change keeps the audit row with a null `actor`, which the [audit admin](../admin.py) shows as "Deleted user". This preserves edit history when a staff account is removed (see the [account deletion design](../../../../docs/features/account-deletion/design.md)).

## Patterns in use

- [Mutation services](../services.py) trim text, collapse optional blanks to null, distinguish omitted fields with `_UNSET`, validate with `full_clean`, and persist changed fields explicitly.
- Audit rows are append-only in the [update service](../services.py). The [audit admin](../admin.py) marks their fields read-only but has no explicit add/delete permission overrides; the model has no general immutability override. Direct ORM or ordinary event-admin edits do not automatically invoke service auditing.
- [Cover validation](../services.py) checks declared JPEG/PNG/WebP content type and a 5 MiB limit, not decoded image content. The [upload serializer](../serializers.py) uses `FileField`. Replacement deletes the old file before saving an event-ID/UUID filename under `events/covers/`; deleting a missing cover is a no-op. Storage operations are not database-transactional.
- [Service tests](../tests/test_services.py) verify ownership, schedule/location validation, tracked-field auditing, location-mode clearing, and organizer-change rejection. [API detail tests](../tests/test_api_detail.py) and [cover tests](../tests/test_api_cover.py) exercise HTTP permissions and storage mutations. [Existing release checks](../../../docs/api/README.md) contain the domain test targets rather than duplicating a runbook here.
