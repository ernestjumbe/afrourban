# Events

Scheduled activities with personal or organization ownership, validated locations, audited metadata changes, and optional cover assets. See the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- Stack: Django ORM, DRF, Django file storage, drf-spectacular, and structlog.
- Entrypoints: [routes](../urls.py) under `/api/v1/events/` expose a paginated list (upcoming by default, `when=past`, `organization_id`, `category`, `location_type`, `country`, `city`, `search`, `place`, `date_from`, `date_to`), the places that have events (`places/`), a public summary of one event (`{event_id}/summary/`, never the host, description, address or links), create, detail read/update, cover mutations, the caller's own bookmarks (`bookmarks/`, `{event_id}/bookmark/`), the events they host (`mine/`) and the addresses they used before (`addresses/`).
- Patterns: [services](../services.py) enforce ownership, invariants, and audit writes; [selectors](../selectors.py) load organizer relations and audit entries.

## Structure

- [models.py](../models.py): event categories, location modes, ownership/schedule constraints, audit records, and bookmarks.
- [services.py](../services.py) and [permissions.py](../permissions.py): organizer resolution, authorized mutations, audit persistence, and cover lifecycle.
- [bookmark_services.py](../bookmark_services.py): adding and removing bookmarks.
- [announcements.py](../announcements.py) and [signals.py](../signals.py): telling people who bookmarked an event that it changed or was removed. [locations.py](../locations.py) has the one stored form of a location, for these and the audit.
- [local_time.py](../local_time.py): between the clock at an event and the stored moment, and the local days.
- [serializers.py](../serializers.py), [apis.py](../apis.py), and [urls.py](../urls.py): structured locations and HTTP orchestration.
- [tests](../tests/): creation, detail, auditing, listing, hosting, cover, bookmark, announcement, removal, selector, routing, and schema behavior.

## Documentation

- [Architecture](architecture.md): organizer invariants, permissions, audit scope, and assets.

## Key concepts

- Every event has exactly one organizer context: user or organization.
- Organization event creation requires the actual organization owner.
- End time must be strictly later than start time.
- `start_at` and `end_at` are exact moments. `timezone` says how to show them, and `starts_on` and `ends_on` are the days where the event is. Date searches use the days; "has ended" and the order use the moments.
- An event at a place always has the time zone of its town. `save()` sets the days, but `.update()` and `bulk_update()` do not: run `manage.py events_set_local_days` after those.
- Physical and web locations have mutually exclusive stored fields.
- Full answers have the town of an event, so every list must load `place__country` with it.
- A physical event's town must be in the [standard list of places](../../places/docs/AGENTS.MD). `manage.py places_link` links events saved before that rule and lists those that do not match.
- Audit entries track selected changed fields, not every mutation.
- Organizer context cannot be changed through the update API.
- Bookmarks are private to the user who made them: never in the members API, the admin, a count or a log.
- A new title, time or place is told to everyone with a bookmark but the editor, through [notifications](../../notifications/docs/AGENTS.MD). Code that changes these fields for a person must lock the event, take `event_snapshot()` before saving, and call `event_change_announce()` in the same transaction. Code that only tidies data must not.
- `is_mine` in a full event is true for the owner of the event or of its Brand Space, and never because someone is staff. Give the serializer the request, or it is an error.
- Used addresses are private to the account. `event_address_list` takes only the caller.
- `is_bookmarked` in a full event is about the caller. Load the event with its viewer, or the serializer default silently says `false`.
