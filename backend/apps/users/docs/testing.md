# User testing

## Commands and configuration

Run from `backend/` in its Poetry environment (`task install:backend`):

```bash
poetry run pytest apps/users/tests -q
```

For registration, verification, username, and cross-app privacy changes, use one focused invocation:

```bash
poetry run pytest \
  apps/users/tests/test_registration.py \
  apps/users/tests/test_email_verification.py \
  apps/users/tests/test_username_change.py \
  apps/users/tests/test_api_email_visibility.py \
  apps/profiles/tests/test_api_email_visibility.py -q
```

[pyproject.toml](../../../pyproject.toml) sets `DJANGO_SETTINGS_MODULE=config.settings.test` and `pythonpath=["."]`. [Test settings](../../../config/settings/test.py) use in-memory SQLite, local-memory email and cache, fast MD5 password hashing, localhost WebAuthn configuration, and a seven-day username cooldown. They inherit base settings and import the project's secrets settings module; never copy configuration values into tests or documentation. Repository-wide setup and validation belong in [backend testing](../../../docs/testing.md) and [project setup](../../../../docs/setup.md).

## Fixtures and authentication

- [UserFactory](../tests/factories.py) defaults to an active, unverified user named `user<n>`. It does not create a profile. Use [ProfileFactory](../../profiles/tests/factories.py) when the selected endpoint requires one.
- Set `is_email_verified=True` and explicitly set/save a password when exercising actual token login, as in [registration tests](../tests/test_registration.py).
- Many permission/privacy tests use `APIClient.force_authenticate`; they exercise view access and serialization, not JWT parsing or verification gates.
- `UserFactory` sets the password after creating the row without saving it. Call `user.save()` before any `refresh_from_db()` in tests that later check the password, as the account deletion tests do.
- Account deletion emails and file removal run in `transaction.on_commit` callbacks. Wrap the service call in `django_capture_on_commit_callbacks(execute=True)` to run them; without it, nothing is sent or deleted because the test transaction never commits.
- Use pytest-django's `mailoutbox` for dispatched verification email and `override_settings` for configuration changes. [Username tests](../tests/test_username_change.py) freeze service time with `monkeypatch` rather than waiting through cooldowns.

## Important behavioral coverage

- [Registration](../tests/test_registration.py): required username, invalid formats, case-insensitive collisions, persisted username, and unchanged email/password login.
- [Email verification](../tests/test_email_verification.py): registration mail, replacement of an unverified account, login rejection before verification, one-use token consumption, expired-token deletion, invalid/reused token errors, and resend replacement/no-op behavior.
- [Password reset](../tests/test_password_reset.py): identical responses, the emailed link, the one-minute limit, queue and send failures, inactive accounts, revoked refresh tokens, and logs without tokens or addresses. Test settings run Celery tasks at once, with no broker.
- [Age at registration](../tests/test_registration_age.py): password and passkey accounts, under 13 without saving or logging, and privacy under 18.
- [Real usernames](../tests/test_real_usernames.py): manager, database rule, superuser command and admin forms.
- [Token claims](../tests/test_token_claims.py): the username claim, tokens under 1,000 characters for a superuser and for staff with every direct or group permission, and tokens from an older release that still work and lose their permission list on refresh.
- [Username changes](../tests/test_username_change.py): first change, active and expired cooldowns, configured cooldown length, invalid inputs, duplicate rejection, and unchanged state on rejected changes.
- [User privacy](../tests/test_api_email_visibility.py) and [profile privacy](../../profiles/tests/test_api_email_visibility.py): owner email visibility, non-owned email omission, and staff access through admin detail.
- [Staff permissions](../tests/test_api_admin_permissions.py): every operation of the user and role API without a permission, with only the others, with the right one and as a superuser; permissions and roles that the caller does not hold, also for themselves; and changes to superusers.
- [Django admin permissions](../tests/test_admin_permissions.py): the same rules in the admin forms for accounts and roles, setting or deleting a superuser, the password page, and normal use by staff and superusers.
- [Passkeys in the Django admin](../tests/test_admin_passkeys.py): nobody adds a passkey or changes its owner, and only superusers change or delete the passkeys of superusers.
- [CMS users](../tests/test_cms_users.py): superusers add and edit users in the CMS, and a username that cannot be used is a form error.
- [CMS account page](../tests/test_cms_account.py): people change their own email address or password without being asked for a name.
- [CMS permissions](../tests/test_cms_permissions.py): only superusers open the user and role pages of the CMS or use its list actions. It reads the addresses from Wagtail's URL list, so pages added by an upgrade are covered. A new list action makes a test fail until it is added to `cms.py`.
- Account deletion:
  - [Model rules](../tests/test_account_deletion_models.py) cover one request per user, the row surviving the user, and nullable cancel tokens.
  - [Request and cancel](../tests/test_account_deletion_request.py) covers each account type, every blocker, the password check, double requests, token revocation, the confirmation email, valid/used/unknown/expired cancel tokens, admin cancel, and reuse of the row.
  - [Purge](../tests/test_account_deletion_purge.py) covers due versus not-due versus cancelled requests, the cascade of personal data, quizzes and other people's audit entries being kept, images due at once, blockers found at purge time, batch failure isolation, and dry runs.
  - [Guards](../tests/test_account_deletion_guards.py) cover re-registration of a pending email, the generic login error, and email template rendering.
- [Historical username backfill](../tests/test_migrations_username_backfill.py): missing/blank values, preservation of existing usernames, and deterministic case-insensitive collision fallback. The transactional fixture migrates historical model states and restores the original leaf migrations. Run this file separately when touching username schema history.
- [Versioned routing](../tests/test_api_versioning.py) and [schema visibility](../tests/test_api_docs.py): canonical routes, rejected legacy paths, complete internal operation inventory, and authenticated internal documentation access. Registration of a route is not proof of successful authentication behavior.

## Coverage boundaries

The [current test package](../tests/) has passkey factories, route/schema coverage and new-account registration with the attestation check replaced, but no real WebAuthn ceremony. Do not infer end-to-end passkey, recovery-email, or frontend Auth.js coverage from routing tests. See [architecture](architecture.md) for the actual implementation boundaries.

Reuse the existing [API verification runbook](../../../docs/api/README.md) for schema/deprecation release checks rather than duplicating its commands. The [pre-commit configuration](../../../../.pre-commit-config.yaml) runs repository-wide Ruff, mypy, and pytest; focused commands above are for local iteration.
