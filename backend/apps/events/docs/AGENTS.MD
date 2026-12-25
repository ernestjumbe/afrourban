# Events

Scheduled activities with personal or organization ownership, validated locations, audited metadata changes, and optional cover assets. See the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- Stack: Django ORM, DRF, Django file storage, drf-spectacular, and structlog.
- Entrypoints: [routes](../urls.py) under `/api/v1/events/` expose a paginated list (upcoming by default, `when=past`, `organization_id`, `category`, `location_type`, `country`, `city`), the places that have events (`places/`), a public summary of one event (`{event_id}/summary/`, never the host, description, address or links), create, detail read/update, and cover mutations.
- Patterns: [services](../services.py) enforce ownership, invariants, and audit writes; [selectors](../selectors.py) load organizer relations and audit entries.

## Structure

- [models.py](../models.py): event categories, location modes, ownership/schedule constraints, and audit records.
- [services.py](../services.py) and [permissions.py](../permissions.py): organizer resolution, authorized mutations, audit persistence, and cover lifecycle.
- [serializers.py](../serializers.py), [apis.py](../apis.py), and [urls.py](../urls.py): structured locations and HTTP orchestration.
- [tests](../tests/): creation, detail, auditing, listing, cover, selector, routing, and schema behavior.

## Documentation

- [Architecture](architecture.md): organizer invariants, permissions, audit scope, and assets.

## Key concepts

- Every event has exactly one organizer context: user or organization.
- Organization event creation requires the actual organization owner.
- End time must be strictly later than start time.
- Physical and web locations have mutually exclusive stored fields.
- Audit entries track selected changed fields, not every mutation.
- Organizer context cannot be changed through the update API.
