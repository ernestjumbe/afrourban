# User architecture

## Overview

The users app owns authentication identity and account lifecycle. [Routes](../urls.py) are mounted by the [project URL configuration](../../../config/urls.py) at `/api/v1/auth/` and `/api/v1/admin/users/`. Use the existing [endpoint inventory](../../../docs/api/endpoints.md) for the full HTTP surface, and [project architecture](../../../../docs/architecture.md) for cross-component context.

## Key design decisions

- **Email identity is separate from username.** [CustomUser](../models.py) sets `USERNAME_FIELD = "email"` and stores email in a unique column. Registration lowercases email and conflict checks use `iexact` in [serializers](../serializers.py) and [services](../services.py); there is no `Lower(email)` database constraint. Username has a non-empty check, a check that it does not contain `@`, and a `Lower(username)` unique constraint. User-supplied usernames are trimmed, 3-30 characters, contain a letter, do not begin with a dot, and allow only ASCII letters, digits, underscores, and dots.
- **Account deletion is staged, not immediate.** [account_deletion_request](../services.py) checks the requester's permission, then the password (self-service only), then whether a request is already pending, then the blockers from [account_deletion_blockers](../selectors.py) (`owns_organizations`, `last_superuser`). On success it calls `user_deactivate`, blacklists every `OutstandingToken`, and emails a cancel link after commit. SimpleJWT then rejects the inactive account's access tokens and logins with its generic "no active account" error. [account_deletion_purge](../services.py) runs later, deletes the user once the grace period ends, and keeps the request row as an audit tombstone.
- **Registration is a lifecycle service.** `user_create` in [services.py](../services.py) atomically creates user, profile, and verification token. It deletes an existing unverified account for the email before replacement; related rows follow their cascade rules. An account with a pending deletion request is never replaced: `user_create` rejects its email until the purge has run. A verified email is rejected by registration validation. Verification email is sent synchronously inside this operation, not queued after commit.
- **Every account needs a real username.** [create_user](../managers.py) raises `ValueError` without one and applies `validate_username_format`; `REQUIRED_FIELDS` makes `createsuperuser` ask for it, and the [admin forms](../admin.py) apply the same rules. Migration `0008` renames old email usernames to `member_<id>`. The manager still does not create profiles or verification tokens.
- **A date of birth is required to register.** `NewAccountDateOfBirthMixin` in [serializers](../serializers.py) refuses anyone under 13 in the field's own validator, which runs before `validate` looks up or logs the username, so nothing from the form is kept. `user_create` and passkey completion save it through `date_of_birth_set` in [profiles](../../profiles/docs/architecture.md).
- **Verification gates password login.** [CustomTokenObtainPairSerializer](../serializers.py) rejects unverified users after SimpleJWT credential validation. [Verification services](../services.py) consume successful tokens, delete expired tokens on rejection, and replace the old token on resend. Unknown and already-verified resend addresses produce the same successful API response without email.
- **JWTs are snapshots.**
  - [claims.py](../claims.py) embeds identity flags (including `username`), nested `policies` with roles and active policy names, plus `terms_needs_acceptance`.
  - **Tokens carry no permissions.** The frontend keeps both tokens in one encrypted cookie, and Node answers `431` when a request's headers pass 16 KB. All 319 permissions made each token about 9 KB and the cookie 25 KB, for superusers and for staff with many direct or group permissions. The login response body still lists them under `user.policies.permissions`. A new claim must stay small.
  - DOB-derived age metadata is optional; raw DOB is excluded.
  - Verification uses SimpleJWT views. [Base settings](../../../config/settings/base.py) enable refresh rotation and blacklisting.
  - Refresh uses `CustomTokenRefreshSerializer`, which recomputes **only** two claims: `terms_needs_acceptance`, so a user who just accepted the Terms is unblocked, and `age_verification`, because the frontend keeps marketing cookies off for members under 18. It also removes the `policies.permissions` list that tokens from older releases carry. Every other claim, including `username`, keeps its issue-time value until the next login. The frontend keeps its own session copy of the username current after a change.
- **Registration records Terms acceptance.**
  - Once a Terms of Service version is published, `RegisterInputSerializer` requires `accept_terms` and the current `terms_version`. A stale version gives 409 `terms_version_outdated`.
  - `user_create` records a `TermsAcceptance` (source `registration`, with IP and user agent) in the same transaction.
  - See [legal architecture](../../legal/docs/architecture.md).
- **Administration uses staff status.** [Admin views](../apis.py) use `IsStaffUser`, not a superuser-only permission. They manage staff status, groups, direct permissions, activation, and roles. Self-deactivation is rejected; deleting an assigned role requires `force=true`. These controls are not a general policy engine.

## Component relationships

1. [Views](../apis.py) validate through [serializers](../serializers.py), delegate mutations to services, and load account/role data through [selectors](../selectors.py).
2. Registration creates the [profile](../../profiles/models.py) explicitly. Profile privacy and age semantics are described in [profile architecture](../../profiles/docs/architecture.md).
3. Email rendering uses [email_send](../../emails/services.py) with the [verification templates](../templates/users/emails/) and [app settings](../conf.py). The generated link points to `/registration/email-verification?token=...`; that link alone does not prove a frontend verification or Auth.js session flow is wired.
4. [Passkey services](../services.py) store challenge payloads in Django cache and verify responses with configured RP ID, origin, public key, and signature counter before issuing JWTs. Database transactions do not make cache or email operations transactional.

## Data model

- [CustomUser](../models.py): email, username, username-change timestamp, hashed or unusable password, active/staff/verification flags, and Django group/permission relations.
- [EmailVerificationToken](../models.py): one-to-one user relation, unique opaque token, creation time, and expiry. The relation limits stored tokens to one per user, not necessarily one unexpired token.
- Terms acceptances live in the legal app (`TermsAcceptance`). The user admin shows them as a read-only inline.
- [WebAuthnCredential](../models.py): user foreign key, globally unique credential bytes, public key, signature counter, random WebAuthn user handle, device label, enabled flag, and creation time.
- [AccountDeletionRequest](../models.py): one row per user (one-to-one, `SET_NULL`) that records a staged account deletion: `initiator` (`self` or `admin`), `status` (`pending`, `cancelled`, `purged`, `failed`), `requested_at`, `scheduled_purge_at`, `cancelled_at`, `purged_at`, `failure_reason`, and a nullable unique `cancel_token` for the emailed cancel link. `user_id_snapshot` keeps the account id after the purge sets `user` to null. A new request after a cancellation or failure reuses the same row. The grace period comes from `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30) through [conf.py](../conf.py). The [admin](../admin.py) view is read-only and hides the cancel token. See the account deletion pattern below and the [account deletion design](../../../../docs/features/account-deletion/design.md).
- [Username change](../services.py) records `username_changed_at` and returns the next permitted change time. The cooldown defaults to seven days through [conf.py](../conf.py), and database uniqueness remains the final collision guard.

## Patterns in use

- **Viewer-aware output:** [email visibility helpers](../serializers.py) remove the email key for non-owners unless the serializer explicitly allows staff access. Registration explicitly supplies the newly created user as viewer; admin serializers permit staff access. Preserve request/viewer context when reusing serializers.
- **Explicit policy limits:** [HasPermission](../permissions.py) asks Django's permission system, never the token, so removing a permission takes effect at once. Embedding policy names does not evaluate conditions. Admin detail serialization currently returns an empty `policies` list.
- **Refresh-token logout:** [LogoutApi](../apis.py) blacklists a submitted refresh token after serializer validation. Invalid or already-blacklisted input may fail validation before the view's defensive exception handler; logout is not blanket revocation of existing access tokens.
- **Password reset never reveals whether an account exists:**
  - [PasswordResetRequestApi](../apis.py) gives every valid address the same 200 response, with only `detail`. For an active account, `password_reset_request` queues `users.send_password_reset_email` with just the user id. A queue failure is logged and does not change the response.
  - `password_reset_email_deliver` sends at most one email a minute for each account (cache key `password_reset_email:<user_id>`). The token is created there, so it is never in the queue. A failed send clears the limit and logs only the error's class name, because the error details could hold the link.
  - The link is `/password-reset/confirm?token=<uid>:<token>`, works once, and lasts `PASSWORD_RESET_TIMEOUT` (3 days).
  - `password_reset_confirm` refuses inactive accounts with the same error as a bad link, and revokes refresh tokens. Access tokens already issued last until they expire (30 minutes at most).
- **Celery in web processes:** [UsersConfig.ready](../apps.py) loads `config.celery`. Without it, tasks queued by gunicorn would use Celery's default app, which has no broker settings.
- **Account deletion lifecycle:**
  - Who can request it:
    - Members request deletion themselves with their password.
    - Staff and superusers return `PermissionDenied` on self-service. Only an active superuser may schedule another account, and never their own.
  - The cancel token is a one-time value. The emailed link ([account_deletion_cancel](../services.py)) and superuser cancel (`account_deletion_admin_cancel`) both reactivate the user and clear the token to `NULL`. Unknown, used and expired tokens share one generic `deletion_link_invalid` error.
  - [account_deletion_purge](../services.py) locks the request row, skips anything not pending or not due, and re-checks blockers, marking the request `failed` with the blocker codes if any appear. Otherwise it deletes the user. The cascade removes the profile, personal events (with their audit entries), quiz attempts, passkeys and tokens; `SET_NULL` keeps authored quizzes and audit entries on other people's events. The avatar, personal event covers and unused uploads go in the next cleanup of the [images app](../../images/docs/architecture.md), without the usual 7 days.
  - `account_deletion_purge_due` purges each due request in its own transaction and logs and continues past failures.
  - Logs carry user ids only, never email addresses.
- **Passkey implementation boundaries:** [services.py](../services.py) provides new-account registration, discoverable authentication, add/list/remove operations, verified-email checks, and a configurable stored-credential cap. Removal is user-scoped and blocks deleting the last stored passkey when no usable password exists. New-account options take `username` and `date_of_birth`, store them with the challenge, and completion checks both again. Challenge retrieval uses separate cache `get` and `delete` calls, not atomic consumption. Authentication does not explicitly check `is_active`, and add completion checks the ceremony but does not compare the cached email with the caller. These backend paths are not a claim of a fully integrated or hardened frontend passkey flow.

See [testing](testing.md) for existing regression coverage and its limits.
