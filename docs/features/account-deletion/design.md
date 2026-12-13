# Account Deletion Design

**Feature directory**: `docs/features/account-deletion/`
**Status**: Implemented (all 6 phases complete)
**Last Updated**: 2026-12-13
**Scope**: Django backend (`backend/apps/users/`, new organization delete in `backend/apps/organizations/`, small model changes in `events`) and the Next.js frontend (`frontend/src/app/settings/`, a cancel page)

> **Context.** AfroUrban has no way for someone to delete their account. The only tool is staff deactivation (`user_deactivate` in `backend/apps/users/services.py`, route `/api/v1/admin/users/<id>/deactivate/`). Calling `user.delete()` directly would be unsafe today:
> - It cascades into the user's organizations, every event under them, and the audit history on those events.
> - Deleting a staff user also deletes audit history on other people's events, because `EventAuditEntry.actor` is `CASCADE`.
> - Uploaded files (avatars, logos, covers) stay on disk after the rows are gone.
>
> This design adds one safe, staged pipeline to delete an account, with different rules for each account type. There is also no way today to delete an organization: `backend/apps/organizations/urls.py` only exposes collection, detail, and logo and cover routes. So this feature also adds **organization deletion**, which lets an owner clear the "owns organizations" blocker before deleting their own account.

---

## 1. Introduction / Overview

Members need to be able to leave AfroUrban and have their personal data removed. Site operators need the same thing for staff accounts, without losing content and audit history that other people depend on.

The feature adds a **two-stage deletion**:

1. **Request (soft delete).** The account is deactivated at once. The user is signed out everywhere and gets an email with a cancel link.
2. **Purge (hard delete).** After a **30-day grace period**, a scheduled job permanently deletes the account and its personal data.

### Terms used in this document

| Term | Meaning |
| --- | --- |
| Member | A `CustomUser` with `is_staff=False` and `is_superuser=False`. |
| Organization owner | A member who is the `owner` of at least one `Organization`. |
| Staff | A user with `is_staff=True` who is not a superuser. |
| Superuser | A user with `is_superuser=True`. |
| Deletion request | An `AccountDeletionRequest` row that records a scheduled deletion. |
| Grace period | 30 days (setting `USERS_ACCOUNT_DELETION_GRACE_DAYS`) between the request and the purge. |
| Purge | The permanent delete of the user row, its owned personal data, and its media files. |
| Blocker | A condition that stops a deletion request, for example owning an organization. |

### Rules by account type

| Account type | Who may start deletion | Blockers | What happens to content |
| --- | --- | --- | --- |
| Member | The member (self-service) or a superuser | None | Profile, personal events, quiz attempts, passkeys and tokens are purged |
| Organization owner | Same as member | Owns at least one organization, so they must first delete each one (§4.8) | Same as member (no organizations remain by then) |
| Staff | **Only a superuser** (self-service returns 403) | Owns organizations | Authored quizzes and questions are kept (`created_by` becomes null). Audit entries are kept (`actor` becomes null) |
| Superuser | **Only another superuser** | Owns organizations. Is the last active superuser. Is the person making the request | Same as staff |
| Unverified account | Not in scope: re-registration already replaces these | — | — |

## 2. Goals

1. A member can request deletion of their own account from `/settings`, after re-entering their password.
2. An organization owner cannot request deletion while they own any organization. They see which organizations block them and can delete each one from the same settings page, after typing the organization's name to confirm.
3. Staff and superuser accounts can only be scheduled for deletion by a superuser. The last active superuser can never be deleted.
4. Within one request, a requested account can no longer sign in, refresh tokens, or call the API.
5. The user can cancel at any time during the 30-day grace period with the emailed link.
6. After the grace period, the account and its personal data (including media files) are permanently removed, and other people's content and audit history stay intact.
7. Every request, cancellation and purge is logged with structlog (no email addresses or other PII in the logs).

## 3. User Stories

- As a **member**, I want to delete my account so AfroUrban no longer holds my personal data.
- As a **member**, I want a grace period and a cancel link so a mistake or an account takeover doesn't destroy my account.
- As an **organization owner**, I want to be told which organizations stop me deleting my account, so I know what to deal with first.
- As an **organization owner**, I want to delete an organization I own (and its events), so I can close it down or clear the way to delete my account.
- As a **superuser**, I want to remove a departing staff member's account without losing the quizzes they wrote or the audit trail of their edits.
- As a **superuser**, I want to process a member's deletion request received outside the app (for example by email to support).
- As an **operator**, I want purges to run automatically and safely, and to be runnable by hand.

## 4. Functional Requirements

### 4.1 Data model (users app)

1. Add a model `AccountDeletionRequest` in `backend/apps/users/models.py` with these fields:
   - `user`: `OneToOneField(AUTH_USER_MODEL, on_delete=SET_NULL, null=True, related_name="deletion_request")`, set to null after the purge.
   - `requested_by`: `ForeignKey(AUTH_USER_MODEL, SET_NULL, null=True)`, the same user for self-service or the superuser.
   - `initiator`: TextChoices `self` / `admin`.
   - `status`: TextChoices `pending` / `cancelled` / `purged` / `failed`.
   - `requested_at`, `scheduled_purge_at`, `cancelled_at` (nullable), `purged_at` (nullable).
   - `cancel_token`: `CharField(64, unique, null=True)`, generated the same way as `EmailVerificationToken.token`. Set to `None` on cancel or purge. It is nullable because a unique column would reject a second empty string. *(Last Updated: 2026-12-12, Phase 1)*
   - `failure_reason`: `TextField(blank=True)`.
   - `user_id_snapshot`: `PositiveBigIntegerField`, kept after the purge for audit.
2. At most one `pending` request may exist per user, enforced by the OneToOne field. A new request after a cancel reuses and resets the same row.
3. Change `EventAuditEntry.actor` to `on_delete=SET_NULL, null=True`, with a migration in `events`. Existing serializers and admin must show a null actor as "Deleted user".
4. Quizzes are already `SET_NULL` (`Question.created_by`, `Quiz.created_by`): no change. `QuizAttempt.user` stays CASCADE, since attempts are the user's own data.

### 4.2 Services (`backend/apps/users/services.py`)

5. `account_deletion_blockers(*, user) -> list[dict]` (a selector in `selectors.py`) returns structured blockers:
   - `{"code": "owns_organizations", "organizations": [{"id", "name"}]}`
   - `{"code": "last_superuser"}`
6. `account_deletion_request(*, user, requested_by, password: str | None) -> AccountDeletionRequest`, wrapped in `@transaction.atomic`:
   - Self-service (`requested_by == user`):
     - Reject staff and superusers with `PermissionDenied`.
     - Require `user.check_password(password)`, otherwise a `ValidationError` on field `password`.
   - Admin (`requested_by != user`):
     - `requested_by` must be an active superuser.
     - A superuser may not target themself.
   - Raise a `ValidationError` with code `deletion_blocked` and the blocker list when any blocker exists.
   - Raise `ValidationError` code `deletion_already_pending` when a pending request exists.
   - Call the existing `user_deactivate`, create or reset the request with `scheduled_purge_at = now + grace`, then blacklist every outstanding refresh token for the user (`OutstandingToken` → `BlacklistedToken.get_or_create`).
   - Send the confirmation email with `transaction.on_commit`.
7. `account_deletion_cancel(*, token: str) -> CustomUser`:
   - Look up the pending request by `cancel_token`.
   - Refuse an unknown token, a request that is no longer pending, or a request past `scheduled_purge_at`, with a generic `ValidationError("Invalid or expired link.")`.
   - Otherwise set the status to `cancelled`, clear the token and call `user_activate`. Send a "deletion cancelled" email.
8. `account_deletion_admin_cancel(*, user, cancelled_by)` does the same for a superuser without a token. When nothing is pending, it raises `ValidationError` with code `deletion_not_pending`. *(Last Updated: 2026-12-13, Phase 3)*
9. `account_deletion_purge(*, request_obj) -> None` removes one account:
   - Lock the row with `select_for_update`. Skip it unless it is `pending` and due.
   - Check the blockers again. If any exist (for example an organization was assigned meanwhile), set `failed` plus a `failure_reason`, log it, and stop without deleting.
   - Collect media file paths: the profile avatar and the cover images of the user's personal events.
   - Delete the user. Cascades remove the profile, personal events (with their audit entries), quiz attempts, passkeys and verification tokens. `SET_NULL` keeps quizzes and other people's audit entries.
   - Mark the request `purged` and set `user=None`.
   - After commit, delete the collected files through `default_storage.delete`, logging and ignoring missing files.
10. `account_deletion_purge_due() -> int` loops over pending requests with `scheduled_purge_at <= now`, purging each one in its own transaction so one failure doesn't stop the batch. It returns the number purged.

### 4.3 Sign-in behaviour while pending

11. A pending account has `is_active=False`, so SimpleJWT rejects access tokens and login (confirmed in Phase 3: its stock "No active account found" 401 needed no change). `CustomTokenObtainPairApi` must return the same generic invalid-credentials error used today. It must not reveal that deletion is pending.
12. `user_create` must not replace or re-register an email that belongs to a pending-deletion account. Today the unverified-replacement path could otherwise match it, so add an explicit guard and a test.

### 4.4 API (all under `/api/v1/`, following the HackSoft `*Api` pattern in `apis.py`)

13. `GET auth/account/deletion/` (authenticated, self) returns `{ "can_delete": bool, "blockers": [...], "grace_days": 30 }`. Staff and superusers get `can_delete: false` with blocker `{"code": "admin_managed"}`.
14. `POST auth/account/deletion/` (authenticated, self) takes body `{ "password": str, "confirm": "DELETE" }`.
    - Success: `202 Accepted` with `{ "status": "pending", "scheduled_purge_at": ISO8601 }`.
    - `400` for a validation error or blockers.
    - `403` for staff and superusers.
15. `POST auth/account/deletion/cancel/` (public) takes body `{ "token": str }`. Returns `200` with `{ "status": "cancelled" }`, or `400` with a generic message.
16. `POST admin/users/<id>/deletion/` (`IsSuperUser`) has an empty body and returns `202` with the request. A superuser targeting their own account gets `403`. *(Last Updated: 2026-12-13, Phase 4)* `DELETE admin/users/<id>/deletion/` (`IsSuperUser`) cancels it and returns `200`.
17. Add `deletion_status` (`null | "pending"`) and `scheduled_purge_at` to the admin user detail serializer.
18. Document all endpoints with drf-spectacular and add them to `backend/docs/api/`.

### 4.5 Purge scheduling

19. Add a Celery task `apps.users.tasks.purge_due_account_deletions` that calls `account_deletion_purge_due`. Register it in a new `CELERY_BEAT_SCHEDULE` entry that runs daily at 03:00 UTC. No beat schedule exists yet, so this is the first one.
20. Add a management command `python manage.py purge_account_deletions [--dry-run]` that calls the same service, for environments without beat.

### 4.6 Email

21. Add these templates under `backend/apps/users/templates/users/emails/`, each as `.txt` and `.html`, sent with `send_mail` in the same way as `email_verification_send`:
    - `account_deletion_requested` contains the purge date and the cancel link `{EMAIL_VERIFICATION_BASE_URL}/account-deletion/cancel?token=...`.
    - `account_deletion_cancelled`.
    - Purge sends no email, since the address is gone by then.

### 4.7 Frontend (Next.js, App Router, BFF only)

22. **New route `frontend/src/app/settings/account/page.tsx`**, a server component. It is already protected, because the proxy guards `/settings`.
    - It fetches `GET auth/account/deletion/` on the server with the session's access token.
    - It renders a "Delete account" section that follows the **Auth Page recipe** (`guide/RECIPES.md` §3): a serif heading, uppercase tracked labels, and a restrained terracotta-accented warning panel, with no SaaS "danger zone" styling.
23. **When `can_delete` is false**, the page lists the blockers in plain language. For organizations, it shows each one with its event counts and a delete control; it does not link to the organization, because the frontend has no organization pages yet. *(Last Updated: 2026-12-13, Phase 5)* For admin-managed accounts it says: "Staff accounts are removed by a site administrator."
24. **When `can_delete` is true**, a client component (`_components/delete-account-form.tsx`, `'use client'`) collects the password and a typed `DELETE` confirmation, validated with Zod.
    - It submits through a server action in `settings/account/actions.ts` that calls Django.
    - On `202`, the action calls Auth.js `signOut` and redirects to `/` with a notice explaining the 30-day window.
25. **New route `frontend/src/app/account-deletion/cancel/page.tsx`** reads `?token=`. It shows a confirm button that calls a server action, which posts to `auth/account/deletion/cancel/`, then shows success with a link to `/login`, or a generic error.
26. Field errors from Django (`password`, `deletion_blocked`) are mapped onto the form using the same error-mapping helpers that `frontend/src/app/login/_lib` and `registration/_lib` use.

### 4.8 Organization deletion (organizations app)

27. Add the service `organization_delete(*, organization, actor, confirm_name: str) -> None` in `backend/apps/organizations/services.py`, wrapped in `@transaction.atomic`.
    - **Who may delete:** the organization owner or a superuser.
      - Plain staff may **not** delete, even though `_ensure_organization_write_access` lets them edit.
      - Add a separate check `_ensure_organization_delete_access` that logs `delete_permission_denied` and raises `PermissionDenied`.
      - Owners whose account is pending deletion cannot reach this, because they are inactive.
    - **Confirmation:** `confirm_name` must equal `organization.name`, compared case-insensitively after `normalize_organization_name`. Otherwise raise a `ValidationError` on field `confirm_name`.
    - **Effects:**
      - Collect media paths: the organization `logo` and `cover_image`, plus `cover_image` of every event in `organization.events`.
      - Delete the organization. The existing CASCADE removes its events and their audit entries.
      - After commit, delete the collected files via `default_storage.delete`, logging and ignoring missing files.
    - Deletion is **immediate and permanent**, with no grace period. The UI must say so.
    - Log `delete_success` with `log_organization_outcome`, including `organization_id`, `owner_id`, `actor_user_id` and the number of deleted events.
28. Add the selector `organization_deletion_summary(*, organization) -> dict` in `selectors.py`. It returns `{ "event_count": int, "upcoming_event_count": int }` so the UI can warn about what will be lost.
29. Add `DELETE` to `OrganizationDetailApi` (`/api/v1/organizations/<id>/`).
    - Body: `{ "confirm_name": str }`.
    - Returns `204` on success, `400` for a name mismatch, `403` when the actor is not the owner or a superuser, and `404` when the organization is missing.
    - Document it with drf-spectacular.
30. Add `GET /api/v1/organizations/<id>/deletion-summary/` (owner or superuser), which returns the selector output.
31. Make the `owns_organizations` blocker items returned by `GET auth/account/deletion/` include `event_count` and `upcoming_event_count` for each organization, so the settings page doesn't need extra calls.
32. **Frontend:** on `/settings/account`, every blocking organization row gets a "Delete organization" control.
    - It opens an inline confirmation panel (client component `_components/delete-organization-form.tsx`) that shows the event counts.
    - It requires the organization's name to be typed, validated with Zod.
    - It submits through a server action in `settings/account/actions.ts`, which calls the Django `DELETE` endpoint through the BFF.
    - On success the action calls `revalidatePath('/settings/account')`. Once no blockers remain, the account delete form appears.
33. **Tests:**
    - Owner deletes successfully: the organization, its events and their audit entries are removed, and the files are deleted.
    - A superuser can delete.
    - Staff and non-owners get 403.
    - A name mismatch gets 400.
    - A missing organization gets 404.
    - Account deletion becomes allowed after the last organization is deleted.

## 5. Non-Goals (Out of Scope)

- Organization ownership transfer. Owners who want an organization to live on must ask staff (see open question 1).
- A grace period, soft delete or restore for organizations. Organization deletion is immediate.
- Organization deletion pages outside `/settings/account`: the frontend has no organization pages yet.
- Exporting personal data before deletion (GDPR data portability).
- Deleting single events as a feature of its own.
- Hard-deleting staff-authored content (quizzes and questions are kept).
- Anonymising rows instead of deleting them. Purge is a real delete.
- Backups and log retention policy (operations concern).
- Passkey re-authentication for the delete form. Password only for now (see open question 2).

## 6. Design Considerations

- Follow `guide/FRONTEND_DESIGN_SYSTEM.md` and `guide/COMPONENT_GUIDE.md`:
  - dark-first
  - gold primary actions
  - terracotta for the warning accent
  - serif narrative copy explaining what is removed and what is kept
- The destructive button is secondary, not gold. It stays disabled until the password is filled and `DELETE` is typed.
- Copy must state the 30-day window, that the user is signed out immediately, and that the emailed link cancels the deletion.

## 7. Technical Considerations

- **Reuse:**
  - `user_deactivate` / `user_activate` (`users/services.py`)
  - the token generation from `email_verification_token_create`
  - the `IsSuperUser` permission (`users/permissions.py`)
  - `LogoutApi`'s blacklist approach
  - the structlog outcome helpers pattern (`log_username_outcome`)
- **Token revocation:** blacklisting all `OutstandingToken`s together with `is_active=False` covers both refresh and access tokens. SimpleJWT's `JWTAuthentication` rejects inactive users.
- **Concurrency:** the purge uses `select_for_update` and re-checks the status, so a cancel that races a purge cannot be lost.
- **Media cleanup** runs after commit, so a rolled-back purge never deletes files.
- **Event audit migration** (`actor` → nullable `SET_NULL`) is backward compatible and has no data backfill.
- **Tests (pytest)** must cover each account type and each blocker, plus:
  - password failure
  - the double request
  - cancel with valid, used and expired tokens
  - purge effects (rows gone, other users' audit entries kept with a null actor, quizzes kept, files deleted)
  - purge failure when a blocker appears
  - the last-superuser guard
  - the re-registration guard
  - the login rejection while pending
- **Frontend tests:** Vitest for the Zod schema and the action error mapping. Playwright for the settings flow and the cancel page.
- **Docs to update:**
  - `backend/apps/users/docs/` (architecture and testing)
  - `backend/apps/events/docs/` (nullable actor)
  - `docs/features.md`
  - `frontend/docs`
  - the root `AGENTS.md` "Recent Changes"

## 8. Success Metrics

- 100% of self-service deletion requests revoke API access within one request (verified by tests).
- No orphaned media files for purged accounts (a purge test plus a periodic storage spot-check).
- Zero lost audit entries or staff-authored quizzes caused by account deletion.
- Daily purge job completion and `failed` counts are visible in logs. The target is zero silent failures.
- Support tickets of the form "please delete my account" go to near zero after launch.

## 9. Open Questions

1. Should an organization ownership-transfer flow follow as a separate feature, for owners who want their organization to outlive their account?
2. Passkey-only accounts (once passkey signup ships) have no password. Should re-authentication accept a passkey assertion instead?
3. Should purge keep a hashed email on `AccountDeletionRequest` to stop someone re-registering the same address within N days?
4. Should a pending user who signs in see a "your account is scheduled for deletion — restore?" screen instead of a generic login failure? (This trades convenience for revealing account state.)

## Verification (for implementation)

- `task test:backend`, `task lint:backend` and `task typecheck:backend` pass.
- Manual check:
  1. With `task up`, register, verify and log in, then delete from `/settings/account`.
  2. Confirm you are signed out and login fails.
  3. Use the emailed cancel link (console email backend) and confirm you can sign in again.
  4. Request deletion again, then run `python manage.py purge_account_deletions` with the grace setting at 0. Confirm the user, profile and avatar file are gone.
- Repeat as an organization owner: confirm you are blocked, delete the organization from `/settings/account` by typing its name, check that its events and logo file are gone, then delete the account. Also repeat as staff (403 self-service, then deletion through the superuser admin endpoint).
- Frontend: `npm run lint`, `vitest`, `playwright`, `next build`.
