# Profiles

Extended person data, avatar management, DOB-derived age metadata, and conditional policy evaluation. See the [project orientation](../../../../docs/AGENTS.MD) for system-wide context.

## Quick reference

- Stack: Django ORM, DRF serializers/views, Django file storage, and structlog.
- Entrypoints: [routes](../urls.py) under `/api/v1/profiles/`; every profile route requires authentication, including the public-profile projection.
- Patterns: [selectors](../selectors.py) load profiles; [services](../services.py) update fields, manage avatars, and evaluate policies.

## Structure

- [models.py](../models.py): `Profile`, age status choices, `Policy`, and `GroupPolicy`.
- [serializers.py](../serializers.py) and [apis.py](../apis.py): owner/public projections, input validation, and explicit policy checks.
- [services.py](../services.py) and [selectors.py](../selectors.py): mutations, policy evaluation, and user-keyed reads.
- [tests](../tests/): privacy, route, and documentation-visibility regressions.

## Documentation

- [Architecture](architecture.md): privacy, age-state semantics, and policy integration.

## Key concepts

- Profiles are created explicitly during registration, not automatically for every saved user.
- Public means a limited authenticated projection, not anonymous access.
- Self-declared age is not document-verified age.
- Policies are evaluated explicitly; storing or embedding them does not globally enforce them.
- Preferences are shallow-merged on update.
