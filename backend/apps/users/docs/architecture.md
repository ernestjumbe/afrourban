# User architecture

## Overview

The users app owns authentication identity and account lifecycle. [Routes](../urls.py) are mounted by the [project URL configuration](../../../config/urls.py) at `/api/v1/auth/` and `/api/v1/admin/users/`. Use the existing [endpoint inventory](../../../docs/api/endpoints.md) for the full HTTP surface, and [project architecture](../../../../docs/architecture.md) for cross-component context.

## Key design decisions

- **Email identity is separate from username.** [CustomUser](../models.py) sets `USERNAME_FIELD = "email"` and stores email in a unique column. Registration lowercases email and conflict checks use `iexact` in [serializers](../serializers.py) and [services](../services.py); there is no `Lower(email)` database constraint. Username has a non-empty check and `Lower(username)` unique constraint. User-supplied usernames are trimmed, 3-30 characters, contain a letter, do not begin with a dot, and allow only ASCII letters, digits, underscores, and dots.
- **Registration is a lifecycle service.** `user_create` in [services.py](../services.py) atomically creates user, profile, and verification token. It deletes an existing unverified account for the email before replacement; related rows follow their cascade rules. A verified email is rejected by registration validation. Verification email is sent synchronously inside this operation, not queued after commit.
- **The manager is deliberately lower-level.** [create_user](../managers.py) hashes passwords and defaults missing usernames to email, but does not create profiles or verification tokens or apply registration username rules. Passkey registration also uses email as its stored username. Do not treat every persisted username as a valid new username input.
- **Verification gates password login.** [CustomTokenObtainPairSerializer](../serializers.py) rejects unverified users after SimpleJWT credential validation. [Verification services](../services.py) consume successful tokens, delete expired tokens on rejection, and replace the old token on resend. Unknown and already-verified resend addresses produce the same successful API response without email.
- **JWTs are snapshots.**
  - [claims.py](../claims.py) embeds identity flags, nested `policies` with roles, permission codenames, and active policy names, plus `terms_needs_acceptance`.
  - DOB-derived age metadata is optional; raw DOB is excluded.
  - Verification uses SimpleJWT views. [Base settings](../../../config/settings/base.py) enable refresh rotation and blacklisting.
  - Refresh uses `CustomTokenRefreshSerializer`, which recomputes **only** `terms_needs_acceptance` so a user who just accepted the Terms is unblocked. Other claims are still copied from the refresh token and do not change until the next login.
- **Registration records Terms acceptance.**
  - Once a Terms of Service version is published, `RegisterInputSerializer` requires `accept_terms` and the current `terms_version`. A stale version gives 409 `terms_version_outdated`.
  - `user_create` records a `TermsAcceptance` (source `registration`, with IP and user agent) in the same transaction.
  - See [legal architecture](../../legal/docs/architecture.md).
- **Administration uses staff status.** [Admin views](../apis.py) use `IsStaffUser`, not a superuser-only permission. They manage staff status, groups, direct permissions, activation, and roles. Self-deactivation is rejected; deleting an assigned role requires `force=true`. These controls are not a general policy engine.

## Component relationships

1. [Views](../apis.py) validate through [serializers](../serializers.py), delegate mutations to services, and load account/role data through [selectors](../selectors.py).
2. Registration creates the [profile](../../profiles/models.py) explicitly. Profile privacy and age semantics are described in [profile architecture](../../profiles/docs/architecture.md).
3. [Email rendering](../services.py) uses the [verification templates](../templates/users/emails/) and [app settings](../conf.py). The generated link points to `/registration/email-verification?token=...`; that link alone does not prove a frontend verification or Auth.js session flow is wired.
4. [Passkey services](../services.py) store challenge payloads in Django cache and verify responses with configured RP ID, origin, public key, and signature counter before issuing JWTs. Database transactions do not make cache or email operations transactional.

## Data model

- [CustomUser](../models.py): email, username, username-change timestamp, hashed or unusable password, active/staff/verification flags, and Django group/permission relations.
- [EmailVerificationToken](../models.py): one-to-one user relation, unique opaque token, creation time, and expiry. The relation limits stored tokens to one per user, not necessarily one unexpired token.
- Terms acceptances live in the legal app (`TermsAcceptance`). The user admin shows them as a read-only inline.
- [WebAuthnCredential](../models.py): user foreign key, globally unique credential bytes, public key, signature counter, random WebAuthn user handle, device label, enabled flag, and creation time.
- [Username change](../services.py) records `username_changed_at` and returns the next permitted change time. The cooldown defaults to seven days through [conf.py](../conf.py), and database uniqueness remains the final collision guard.

## Patterns in use

- **Viewer-aware output:** [email visibility helpers](../serializers.py) remove the email key for non-owners unless the serializer explicitly allows staff access. Registration explicitly supplies the newly created user as viewer; admin serializers permit staff access. Preserve request/viewer context when reusing serializers.
- **Explicit policy limits:** [HasPermission](../permissions.py) looks for a top-level `permissions` claim and falls back to Django permissions, whereas [issued claims](../claims.py) nest permissions under `policies`. Embedding policy names does not evaluate conditions. Admin detail serialization currently returns an empty `policies` list.
- **Refresh-token logout:** [LogoutApi](../apis.py) blacklists a submitted refresh token after serializer validation. Invalid or already-blacklisted input may fail validation before the view's defensive exception handler; logout is not blanket revocation of existing access tokens.
- **Password reset is not production email delivery:** [password_reset_request](../services.py) generates Django reset material for active users but does not send mail. [PasswordResetRequestApi](../apis.py) returns `_debug.reset_link` when an account is found, without a `DEBUG` guard. Do not describe this response as enumeration-safe production recovery. Confirmation accepts `uid:token`; password change checks the current password.
- **Passkey implementation boundaries:** [services.py](../services.py) provides new-account registration, discoverable authentication, add/list/remove operations, verified-email checks, and a configurable stored-credential cap. Removal is user-scoped and blocks deleting the last stored passkey when no usable password exists. Challenge retrieval uses separate cache `get` and `delete` calls, not atomic consumption. Authentication does not explicitly check `is_active`, and add completion checks the ceremony but does not compare the cached email with the caller. These backend paths are not a claim of a fully integrated or hardened frontend passkey flow.

See [testing](testing.md) for existing regression coverage and its limits.
