# Organizations

Standalone organization profiles owned by users, with authenticated browsing and controlled metadata/branding mutations. See the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- Stack: Django ORM, DRF, Django file storage, drf-spectacular, and structlog.
- Entrypoints: [routes](../urls.py) under `/api/v1/organizations/` for collection, detail, public summary, logo, and cover operations.
- Patterns: [selectors](../selectors.py) implement browsing; [services](../services.py) enforce mutation permissions and domain invariants.

## Structure

- [models.py](../models.py): organization fields, categories, ownership, and name constraint.
- [services.py](../services.py) and [permissions.py](../permissions.py): validation, owner/admin mutation rules, and asset lifecycle.
- [apis.py](../apis.py), [serializers.py](../serializers.py), and [selectors.py](../selectors.py): API orchestration, projections, filtering, and pagination.
- [tests](../tests/): services, selectors, metadata, branding, routes, and schema assertions.

## Documentation

- [Architecture](architecture.md): ownership, address invariants, and media behavior.

## Key concepts

- People see the name "Brand Space", in messages and in the admin too. The code, the API and the database say "organization". See the [design](../../../../docs/features/brand-space-rename/design.md).
- Organizations are separate from person profiles.
- Organization names are case-insensitively unique per owner, not globally.
- `physical_address` is made from the street and postcode when there is a street. Do not write one without the other: use the services.
- Physical organizations require an address; online-only organizations store no address.
- `place` links to the standard list of towns in the [places app](../../places/docs/AGENTS.MD). It is optional in the API; the website form asks for it.
- Anyone can read an organization's name, description and category; any authenticated user can browse the rest; metadata and asset writes require owner or staff/superuser access.
- Organization-event creation has stricter ownership rules than organization administration.
