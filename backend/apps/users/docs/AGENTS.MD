# Users

Backend identity, registration, verification, JWT issuance, passkeys, and staff account administration. Start with the [project orientation](../../../../docs/AGENTS.MD) for system-wide context.

## Quick reference

- Stack: Django custom user model, DRF, SimpleJWT, py_webauthn, Django cache, and structlog.
- Entrypoints: [routes](../urls.py) expose authentication and staff administration under `/api/v1/`; [services](../services.py) implement account lifecycle operations.
- Patterns: serializers validate and project responses, selectors query, and services mutate. Permission and transaction boundaries differ by operation.

## Structure

- [models.py](../models.py) and [managers.py](../managers.py): identity, verification tokens, credentials, and low-level account creation.
- [services.py](../services.py), [selectors.py](../selectors.py), and [claims.py](../claims.py): lifecycle, reads, and JWT claim construction.
- [apis.py](../apis.py), [serializers.py](../serializers.py), and [permissions.py](../permissions.py): HTTP orchestration and access boundaries.
- [conf.py](../conf.py), [email templates](../templates/users/emails/), and [tests](../tests/): app settings, messages (layout in [emails](../../emails/docs/AGENTS.MD)), and regression coverage.

## Documentation

- [Architecture](architecture.md): identity invariants and integration boundaries.
- [Testing](testing.md): focused commands, fixtures, and behavioral coverage.

## Key concepts

- Email remains the login identifier; username is separate account metadata.
- Password registration creates a profile and sends verification email without issuing login tokens.
- Re-registering an unverified email replaces the old account, not just its verification token.
- JWT claims contain role and policy snapshots, not automatic policy enforcement. They never contain permissions: the tokens live in a cookie and must stay small.
- `manage.py seed_dev` (DEBUG only, idempotent) seeds legal pages, accounts, organizations, events and quizzes. Each app's data is in its own `seeds.py`; see [backend setup](../../../docs/setup.md#development-seed-data).
- Every account needs a username without `@`, and every registration a date of birth of someone of 13 or over.
- `manage.py create_test_user --email … --username … [--date-of-birth YYYY-MM-DD]` (password on stdin, an adult by default) creates a verified user for browser tests; it refuses to run unless `DEBUG` is on.
- Backend passkey endpoints exist; they do not establish a complete frontend authentication flow.
- Account deletion is staged: a request deactivates the account and revokes its refresh tokens at once, and a daily purge deletes it after the grace period (30 days by default). The emailed link cancels it until then.
- Staff and superuser accounts cannot delete themselves; only another superuser can schedule them, and the last active superuser can never be deleted. Owning an organization blocks deletion until each one is deleted.
- The staff user and role API needs a Django model permission for each method. There and in the Django admin, staff who are not superusers can only hand out permissions and roles they hold, and cannot change a superuser. In the CMS, only superusers can open the user and role pages.
