# API Endpoint Inventory and Permission Matrix

Canonical API version: `/api/v1/`

This inventory is the release source of truth for active API operations and
their documentation visibility.

| Method | Path | Access Scope | Required Access | Public Docs | Internal Docs |
|---|---|---|---|---|---|
| POST | `/api/v1/auth/register/` | public | none | yes | yes |
| POST | `/api/v1/auth/token/` | public | none | yes | yes |
| POST | `/api/v1/auth/token/refresh/` | public | none | yes | yes |
| POST | `/api/v1/auth/token/verify/` | public | none | yes | yes |
| POST | `/api/v1/auth/email-verification/verify/` | public | none | yes | yes |
| POST | `/api/v1/auth/email-verification/resend/` | public | none | yes | yes |
| POST | `/api/v1/auth/password/reset/` | public | none | yes | yes |
| POST | `/api/v1/auth/password/reset/confirm/` | public | none | yes | yes |
| POST | `/api/v1/auth/passkey/register/options/` | public | none | yes | yes |
| POST | `/api/v1/auth/passkey/register/complete/` | public | none | yes | yes |
| POST | `/api/v1/auth/passkey/authenticate/options/` | public | none | yes | yes |
| POST | `/api/v1/auth/passkey/authenticate/complete/` | public | none | yes | yes |
| POST | `/api/v1/auth/account/deletion/cancel/` | public | none | yes | yes |
| GET | `/api/v1/health/` | public | none | yes | yes |
| GET | `/api/v1/legal/pages/{document_type}/` | public | none | yes | yes |
| GET | `/api/v1/health/ready/` | public | none | yes | yes |
| POST | `/api/v1/auth/logout/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/auth/password/change/` | authenticated | authenticated user | no | yes |
| PATCH | `/api/v1/auth/username/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/auth/passkey/add/options/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/auth/passkey/add/complete/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/auth/passkey/` | authenticated | authenticated user | no | yes |
| DELETE | `/api/v1/auth/passkey/{credential_id}/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/legal/terms/status/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/legal/terms/accept/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/auth/account/deletion/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/auth/account/deletion/` | authenticated | non-staff user (staff get `403`) | no | yes |
| GET | `/api/v1/events/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/events/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/places/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/bookmarks/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/mine/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/addresses/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/organizations/places/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/places/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/places/addresses/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/{event_id}/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/events/{event_id}/summary/` | public | none | yes | yes |
| GET | `/api/v1/organizations/{organization_id}/summary/` | public | none | yes | yes |
| PATCH | `/api/v1/events/{event_id}/` | authenticated | personal owner or organization owner | no | yes |
| POST | `/api/v1/events/{event_id}/cover/` | authenticated | personal owner or organization owner | no | yes |
| DELETE | `/api/v1/events/{event_id}/cover/` | authenticated | personal owner or organization owner | no | yes |
| POST | `/api/v1/events/{event_id}/bookmark/` | authenticated | authenticated user | no | yes |
| DELETE | `/api/v1/events/{event_id}/bookmark/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/profiles/me/` | authenticated | authenticated user | no | yes |
| PATCH | `/api/v1/profiles/me/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/profiles/me/avatar/` | authenticated | authenticated user | no | yes |
| DELETE | `/api/v1/profiles/me/avatar/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/images/uploads/` | authenticated | authenticated user; staff for `quiz_choice` and `quiz_question` | no | yes |
| GET | `/api/v1/images/uploads/{upload_id}/` | authenticated | uploader | no | yes |
| POST | `/api/v1/images/uploads/{upload_id}/finish/` | authenticated | uploader | no | yes |
| POST | `/api/v1/images/uploads/{upload_id}/file/` | authenticated | uploader; local development only | no | yes |
| GET | `/api/v1/profiles/policies/{policy_id}/check/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/profiles/{user_id}/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/{username}/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/{username}/quizzes/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/{username}/following/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/{username}/followers/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/members/{username}/follow/` | authenticated | member | no | yes |
| DELETE | `/api/v1/members/{username}/follow/` | authenticated | member | no | yes |
| POST | `/api/v1/members/{username}/block/` | authenticated | member | no | yes |
| DELETE | `/api/v1/members/{username}/block/` | authenticated | member | no | yes |
| POST | `/api/v1/members/{username}/report/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/members/me/privacy/` | authenticated | member | no | yes |
| PATCH | `/api/v1/members/me/privacy/` | authenticated | member | no | yes |
| GET | `/api/v1/members/me/requests/` | authenticated | member | no | yes |
| POST | `/api/v1/members/me/requests/{username}/accept/` | authenticated | member | no | yes |
| POST | `/api/v1/members/me/requests/{username}/decline/` | authenticated | member | no | yes |
| DELETE | `/api/v1/members/me/followers/{username}/` | authenticated | member | no | yes |
| GET | `/api/v1/members/me/blocked/` | authenticated | member | no | yes |
| GET | `/api/v1/notifications/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/notifications/unread-count/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/notifications/read/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/admin/users/` | staff | staff user + `users.view_customuser` | no | yes |
| GET | `/api/v1/admin/users/{user_id}/` | staff | staff user + `users.view_customuser` | no | yes |
| PATCH | `/api/v1/admin/users/{user_id}/` | staff | staff user + `users.change_customuser` | no | yes |
| POST | `/api/v1/admin/users/{user_id}/activate/` | staff | staff user + `users.change_customuser` | no | yes |
| POST | `/api/v1/admin/users/{user_id}/deactivate/` | staff | staff user + `users.change_customuser` | no | yes |
| POST | `/api/v1/admin/users/{user_id}/deletion/` | staff | superuser | no | yes |
| DELETE | `/api/v1/admin/users/{user_id}/deletion/` | staff | superuser | no | yes |
| GET | `/api/v1/admin/users/{user_id}/permissions/` | staff | staff user + `users.view_customuser` | no | yes |
| PUT | `/api/v1/admin/users/{user_id}/permissions/` | staff | staff user + `users.change_customuser` | no | yes |
| GET | `/api/v1/admin/users/roles/` | staff | staff user + `auth.view_group` | no | yes |
| POST | `/api/v1/admin/users/roles/` | staff | staff user + `auth.add_group` | no | yes |
| GET | `/api/v1/admin/users/roles/{role_id}/` | staff | staff user + `auth.view_group` | no | yes |
| PATCH | `/api/v1/admin/users/roles/{role_id}/` | staff | staff user + `auth.change_group` | no | yes |
| DELETE | `/api/v1/admin/users/roles/{role_id}/` | staff | staff user + `auth.delete_group` | no | yes |
| GET | `/api/v1/quizzes/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/filters/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/tags/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/question-of-the-day/` | public | none | yes | yes |
| POST | `/api/v1/quizzes/question-of-the-day/answers/` | public | none | yes | yes |
| POST | `/api/v1/quizzes/question-of-the-day/events/` | public | none | yes | yes |
| GET | `/api/v1/quizzes/{quiz_id}/` | public | none | yes | yes |
| GET | `/api/v1/quizzes/bookmarks/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/{quiz_id}/bookmark/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/{quiz_id}/bookmark/` | authenticated | authenticated user | no | yes |
| DELETE | `/api/v1/quizzes/{quiz_id}/bookmark/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/{quiz_id}/attempts/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/attempts/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/attempts/{attempt_id}/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/attempts/{attempt_id}/next-question/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/attempts/{attempt_id}/answers/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/attempts/{attempt_id}/abandon/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/{quiz_id}/games/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/games/{code}/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/join/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/sync/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/start/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/answers/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/quizzes/games/{code}/invitees/` | authenticated | host, member | no | yes |
| POST | `/api/v1/quizzes/games/{code}/invites/` | authenticated | host, member | no | yes |
| POST | `/api/v1/quizzes/games/{code}/leave/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/players/{player_id}/remove/` | authenticated | authenticated user | no | yes |
| POST | `/api/v1/quizzes/games/{code}/players/{player_id}/report-name/` | authenticated | authenticated user | no | yes |
| GET | `/api/v1/admin/quizzes/tags/` | staff | staff user + `quizzes.view_tag` | no | yes |
| POST | `/api/v1/admin/quizzes/tags/` | staff | staff user + `quizzes.add_tag` | no | yes |
| PATCH | `/api/v1/admin/quizzes/tags/{tag_id}/` | staff | staff user + `quizzes.change_tag` | no | yes |
| DELETE | `/api/v1/admin/quizzes/tags/{tag_id}/` | staff | staff user + `quizzes.delete_tag` | no | yes |
| GET | `/api/v1/admin/quizzes/questions/` | staff | staff user + `quizzes.view_question` | no | yes |
| POST | `/api/v1/admin/quizzes/questions/` | staff | staff user + `quizzes.add_question` | no | yes |
| GET | `/api/v1/admin/quizzes/questions/{question_id}/` | staff | staff user + `quizzes.view_question` | no | yes |
| PATCH | `/api/v1/admin/quizzes/questions/{question_id}/` | staff | staff user + `quizzes.change_question` | no | yes |
| DELETE | `/api/v1/admin/quizzes/questions/{question_id}/` | staff | staff user + `quizzes.delete_question` | no | yes |
| POST | `/api/v1/admin/quizzes/questions/{question_id}/activate/` | staff | staff user + `quizzes.change_question` | no | yes |
| POST | `/api/v1/admin/quizzes/questions/{question_id}/deactivate/` | staff | staff user + `quizzes.change_question` | no | yes |
| POST | `/api/v1/admin/quizzes/questions/{question_id}/choices/` | staff | staff user + `quizzes.add_choice` | no | yes |
| PATCH | `/api/v1/admin/quizzes/questions/{question_id}/choices/{choice_id}/` | staff | staff user + `quizzes.change_choice` | no | yes |
| DELETE | `/api/v1/admin/quizzes/questions/{question_id}/choices/{choice_id}/` | staff | staff user + `quizzes.delete_choice` | no | yes |
| GET | `/api/v1/admin/quizzes/` | staff | staff user + `quizzes.view_quiz` | no | yes |
| POST | `/api/v1/admin/quizzes/` | staff | staff user + `quizzes.add_quiz` | no | yes |
| GET | `/api/v1/admin/quizzes/{quiz_id}/` | staff | staff user + `quizzes.view_quiz` | no | yes |
| PATCH | `/api/v1/admin/quizzes/{quiz_id}/` | staff | staff user + `quizzes.change_quiz` | no | yes |
| DELETE | `/api/v1/admin/quizzes/{quiz_id}/` | staff | staff user + `quizzes.delete_quiz` | no | yes |
| POST | `/api/v1/admin/quizzes/{quiz_id}/publish/` | staff | staff user + `quizzes.change_quiz` | no | yes |
| POST | `/api/v1/admin/quizzes/{quiz_id}/unpublish/` | staff | staff user + `quizzes.change_quiz` | no | yes |
| POST | `/api/v1/admin/quizzes/{quiz_id}/questions/` | staff | staff user + `quizzes.change_quiz` | no | yes |
| DELETE | `/api/v1/admin/quizzes/{quiz_id}/questions/{question_id}/` | staff | staff user + `quizzes.change_quiz` | no | yes |

## Documentation Endpoints

| Endpoint | Access |
|---|---|
| `/api/v1/docs/public/schema/` | AllowAny |
| `/api/v1/docs/public/` | AllowAny |
| `/api/v1/docs/internal/schema/` | IsAuthenticated |
| `/api/v1/docs/internal/` | IsAuthenticated |

## Registration Contract Notes

`POST /api/v1/auth/register/` requires `username` and `date_of_birth` in addition to
`email`, `password`, and `password_confirm`.

- Username must be 3-30 characters.
- Username must include at least one letter.
- Username cannot start with `.`.
- Username may contain only letters, numbers, `_`, and `.`.
- Username uniqueness is enforced case-insensitively.
- `date_of_birth` is `YYYY-MM-DD`. Under 13 the answer is `400` on that field, and
  nothing from the form is saved or logged. Members under 18 get a private profile.
- `POST /api/v1/auth/passkey/register/options/` requires `username` and
  `date_of_birth` too, with the same rules. Both are checked again on completion.
- Authentication remains `POST /api/v1/auth/token/` with `email` and
  `password`; username is not a login credential.

## Date of Birth Notes

- `PATCH /api/v1/profiles/me/` saves a first `date_of_birth`. Afterwards another
  date, or `null`, answers `409 date_of_birth_locked`. The same date is accepted.
- Staff correct a date in the Django admin. A correction never opens a profile.

## Email Visibility Notes

- `POST /api/v1/auth/register/` returns the created user's email.
- `GET /api/v1/profiles/me/` returns the authenticated user's email.
- `GET /api/v1/profiles/{user_id}/` includes `email` only when the
  requested profile is owned by the authenticated user.
- Non-owned profile payloads omit `email` for non-privileged users.
- Authorized staff/admin endpoints under `/api/v1/admin/users/` retain
  non-owned email visibility.

### Password reset

- `POST /api/v1/auth/password/reset/` takes `{"email"}` and always returns `200` with
  only `detail`, whether or not the account exists. The link is sent by email.
- `POST /api/v1/auth/password/reset/confirm/` takes `{"token", "password",
  "password_confirm"}`. A bad, used or expired link returns `400` with a `token` error.

## Staff User and Role Notes

- Every method under `/api/v1/admin/users/` except `deletion/` needs staff status and
  the Django model permission in the table. Without either, the answer is `403`.
  Superusers hold every permission.
- Staff who are not superusers can hand out only what they hold. Each refusal is a
  `403` that changes nothing, with one of these codes:
  - `permission_not_held`: `PUT …/permissions/`, `POST …/roles/` or
    `PATCH …/roles/{role_id}/` would add a permission that the caller does not hold,
    directly or through a role.
  - `role_not_held`: `PATCH …/{user_id}/` would add a role that the caller does not
    have. Holding the same permissions is not enough, because a role also carries policies.
  - `superuser_protected`: `PATCH`, `activate/`, `deactivate/` or `PUT …/permissions/`
    on a superuser.
- The same rules apply to the caller's own account. Permissions and roles that are
  already there may be sent again or left out, whoever holds them.

## Account Deletion Notes

- Deletion is staged: a request deactivates the account at once, blacklists every
  refresh token, and emails a one-time cancel link. A daily purge permanently
  deletes the account after `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30).
- `GET /api/v1/auth/account/deletion/` returns `can_delete`, `blockers`,
  `grace_days`, `status` (`null` or `"pending"`) and `scheduled_purge_at`.
  Blocker codes: `owns_organizations` (with `organizations`: `id`, `name`,
  `event_count`, `upcoming_event_count`), `last_superuser`, and `admin_managed`
  (staff and superusers, who cannot delete themselves)
- `POST /api/v1/auth/account/deletion/` takes `{"password", "confirm": "DELETE"}`
  and returns `202` with `status` and `scheduled_purge_at`. Errors: `400` on
  `password` or `confirm`; `400` with code `deletion_blocked` or
  `deletion_already_pending`; `403` for staff. The caller's access token stops
  working immediately
- `POST /api/v1/auth/account/deletion/cancel/` is public, ignores any
  `Authorization` header, takes `{"token"}`, and returns `200 {"status": "cancelled"}`.
  Unknown, used and expired tokens all return `400` with code `deletion_link_invalid`
- `POST`/`DELETE /api/v1/admin/users/{user_id}/deletion/` need a superuser (other
  staff get `403`). `POST` schedules any other account and returns `202`; targeting
  yourself returns `403`; blockers return `400 deletion_blocked`. `DELETE` cancels
  and returns `200`, or `400 deletion_not_pending`
- The admin user detail adds `deletion_status` (`null` or `"pending"`) and
  `scheduled_purge_at`

## Username Change Notes

- `PATCH /api/v1/auth/username/` is available to authenticated users.
- Username changes use the same format and case-insensitive uniqueness rules
  as registration.
- The first post-registration username change is allowed immediately.
- After a successful change, the user enters a cooldown window.
- The default cooldown is 7 days and can be overridden with
  `USERS_USERNAME_CHANGE_COOLDOWN_DAYS`.
- Cooldown failures return a `cooldown_active` problem-details code and include
  the next allowed timestamp in the response detail.

## Published Schema Notes

- `docs/api/openapi-public.yaml` excludes authenticated and staff-only routes,
  including `PATCH /api/v1/auth/username/`.
- `docs/api/openapi-internal.yaml` includes the username-change endpoint and the
  internal `x-deprecations` metadata extension.

## Application Health Endpoint Notes

- `GET /api/v1/health/` is a public route intended for monitoring systems and
  frontend startup checks.
- The endpoint accepts requests with or without credentials and returns the
  same machine-readable payload shape either way.
- Healthy responses return HTTP `200` with `{"status":"healthy"}`.
- Non-healthy responses return HTTP `503` with `{"status":"unhealthy"}`.
- The endpoint reports only application-process health; database, cache, third-
  party API, and other external dependency checks are out of scope.
- External dependency failures alone do not change the reported health status
  while the application process can still handle requests normally.
- Response bodies stay status-only and do not expose dependency names,
  diagnostics, or internal failure details.
- The committed `docs/api/openapi-public.yaml` and
  `docs/api/openapi-internal.yaml` artifacts both publish the same status-only
  contract for `/api/v1/health/`.
- Each request emits one structured `health_check_evaluated` event with the
  outcome, HTTP status, request method, path, and nullable request user ID.
- The endpoint appears in both `docs/api/openapi-public.yaml` and
  `docs/api/openapi-internal.yaml`.

## Readiness Endpoint Notes

- `GET /api/v1/health/ready/` is public, unauthenticated and unthrottled. The
  deploy pipeline calls it before switching traffic to a new release.
- It probes the database and the cache. HTTP `200` with `"status": "ok"` when both
  answer; HTTP `503` with `"status": "unavailable"` otherwise.
- `checks` has one entry per dependency: `{"ok": true}`, or
  `{"ok": false, "error": "<exception class name>"}`. Messages, hosts and
  connection strings are never returned or logged.
- `GET /api/v1/health/` is unchanged and still reports process health only.
- Container liveness is `GET /livez`, answered by the WSGI wrapper before Django;
  it is not part of the versioned API or the schema.

## Images

- Every image is sent in four steps. `POST /api/v1/images/uploads/` with `kind`,
  `content_type` and `size` returns `id`, `url`, `fields`, `expires_at` and `max_bytes`.
  Send a multipart `POST` to `url` with all `fields` first and `file` last, without
  credentials, within 10 minutes. Then call `finish/`, and read the upload until its
  `status` is `ready` or `failed`
- `kind` is `avatar`, `organization_logo`, `organization_cover`, `event_cover` or
  `quiz_choice` and `quiz_question` (staff only). JPEG, PNG and WebP are accepted, up to 10,485,760 bytes
- `finish/` returns `202`, or `409 upload_missing` when no file arrived. Calling it again is
  harmless
- A failed upload has a `failure_code`: `wrong_type`, `too_large`, `too_many_pixels`
  or `unreadable`. It is empty otherwise
- Endpoints that use an image take JSON: `{"upload_id"}` for the profile picture, the logo
  and both covers, and `image_upload_id` for a quiz choice. They return
  `409 upload_not_ready` while the image is being prepared, and `400 upload_not_usable`
  when the upload failed, was used, has another kind or belongs to someone else
- An unused upload is forgotten after a day. Limit: 30 an hour for each user (`429`)
- Beside each image address there is one for the small size: `avatar_small`,
  `logo_small_url`, `cover_image_small_url` and `image_small_url`. It is `null` when there
  is no image, and for older images with only one size
- `file/` stands in for the bucket in local development. In production it returns `404`

## Organization Profiles

- Namespace: `/api/v1/organizations/`
- Auth scope: all organizations endpoints are authenticated in `v1`, except the
  public summary of one organization
- Active routes:
  `GET`/`POST /api/v1/organizations/`,
  `GET /api/v1/organizations/places/`,
  `GET`/`PATCH`/`DELETE /api/v1/organizations/{organization_id}/`,
  `GET /api/v1/organizations/{organization_id}/summary/`,
  `GET /api/v1/organizations/{organization_id}/deletion-summary/`,
  `POST`/`DELETE /api/v1/organizations/{organization_id}/logo/`, and
  `POST`/`DELETE /api/v1/organizations/{organization_id}/cover/`
- Collection reads return the standard pagination envelope with `count`, `next`,
  `previous`, and `results`
- Supported collection query parameters:
  `owner_scope=all|mine`,
  `organization_type=<choice>`,
  `is_online_only=true|false`,
  `kind=food_drink|hair_style|music|community|shops|other`,
  `search=<words>` (every word in the name, description, address, town or
  country, or naming the type or kind),
  `place=<town, country or both>` (see [Places](#places)),
  `ordering=name|-name|created_at|-created_at`,
  `page`,
  and `page_size` (clamped to `100`)
- Collection and detail payloads expose organization-only fields:
  `id`, `owner_id`, `name`, `description`, `organization_type`,
  `is_online_only`, `physical_address`, `place`, `logo_url`, `logo_small_url`,
  `cover_image_url`, `cover_image_small_url`, `created_at`, and `updated_at`
- The detail payload adds `website_url`, `contact_email` and `contact_phone`. Each is
  optional on create and `PATCH`, and a blank one is stored as `null`. A website must
  start with `http://` or `https://`. Collections leave these three out
- The detail payload also adds `address_street`, `address_postcode`, `latitude` and
  `longitude`, each `null` when unknown. To write an address, send `address_street` with
  an optional `address_postcode`, and `physical_address` is built from them. Or send only
  `physical_address`, which removes the parts. Both at once return `400`
- Send `latitude` and `longitude` together or not at all. A changed street, postcode, town
  or `physical_address` without new coordinates removes the saved ones
- `summary/` needs no account and returns only `id`, `name`, `description` and
  `organization_type`
- `place` is `{"id", "name", "region", "country"}` or `null`. Create and `PATCH` take
  an optional `place_id`; an unknown one returns `400`
- An organization with no `place` matches the `place` filter when its address has
  every typed part as whole words
- `places/` lists the towns that organizations saved
- Online-only organizations always return `physical_address: null` and `place: null`
- Metadata writes and branding mutations are owner-only; non-owner attempts
  return `403` Problem Details responses
- `DELETE /api/v1/organizations/{organization_id}/` takes JSON
  `{"confirm_name": "<organization name>"}` (case and surrounding whitespace
  ignored) and returns `204`. It permanently removes the organization, its
  events and their audit entries. Their images are deleted after 7 days. Only the owner or a superuser may delete; plain staff get `403`. A
  name mismatch returns `400` on `confirm_name`; an unknown id returns `404`
- `GET /api/v1/organizations/{organization_id}/deletion-summary/` returns
  `{"event_count": int, "upcoming_event_count": int}` (upcoming means
  `start_at` in the future) to the owner or a superuser; others get `403`
- Only the summary appears in the public schema; every other organizations endpoint
  requires authentication and is in the internal schema only

## Members

- A member is an active, verified user who is not staff. Accounts without a member profile
  get `409 no_member_profile` on routes marked "member".
- People are named by username, in upper or lower case. Answers never hold user IDs or email
  addresses.
- `404` has one body for every reason: unknown, no profile page, blocked in either
  direction, or a hidden part.
- In a profile, `bio` and the four parts are null when hidden. `settings` is only there for
  the owner. `follow_state` is null when the caller has no member profile.
- `quizzes/` needs `kind=solo` or `kind=together`. `?search=` needs at least 2 characters.
- `400` codes: `cannot_follow_self`, `cannot_block_self`, `cannot_report_self`. `409` codes:
  `no_member_profile`, `private_until_18`.
- Limits for each user (`429`): search 60 a minute, follow 60 an hour, report 10 an hour.
- `GET /api/v1/profiles/{user_id}/` follows the same rules. For others `age` is null and
  `age_verified` false.

## Notifications

- Newest first, and only while they are true. Opening the list marks nothing as read:
  send the newest `id` as `up_to_id` to `read/`.
- `quiz_title`, `invite_state` (`open`, `started`, `over`) and `game_code` are null unless
  the kind is `quiz_invite`. The code is only there while the invite is `open`.
- News about people has an `actor` and `event: null`. `event_changed` and `event_removed` have
  `actor: null` and an `event`: `id`, `category`, `changed` (some of `title`, `time`, `place`, in
  that order), `old` and `new`, each with `title`, `start_at`, `end_at`, `timezone` and `place` (`type`,
  `venue`, `city`, `country`). For a removal `id`, `category`, `new` and `old.place` are null and
  `changed` is empty.
- `place` in `changed` can also mean a new street, postcode, state or web address. Those are never
  sent: read the event.
- A changed event comes as a new notification with a new `id`, and the unread one before it is gone.
- Accounts without a profile page, such as staff, get only news about events.

## Places

- `GET /api/v1/places/?search=<text>` (authenticated) returns at most 10 towns with a
  name that starts with the text, as `{"results": [{"id", "name", "region",
  "country"}]}`. Whole-name matches come first, then standard
  names before other names, then the largest. A country or region
  after a comma narrows it. Fewer than 2 characters finds nothing
- `POST /api/v1/places/addresses/` (authenticated, 30 a minute for each user) takes
  `{"search": "<3 to 200 characters>"}` and returns `{"available", "results"}` with at most
  5 addresses: `label`, `venue`, `street`, `postcode`, `state`, `place`,
  `place_is_nearest`, `latitude` and `longitude`. `place` is the town in the standard list,
  or `null`. `place_is_nearest` means that the address is in a smaller place nearby.
  `available: false` comes with `200` when addresses cannot be searched now
- The `place` filter on events and organizations takes a town, a country, or both
  separated by a comma ("London, Canada"), in any spelling in the standard list.
  `online` finds online events and online-only organizations. An unknown place
  returns `400` on `place`

## Events App

- Namespace: `/api/v1/events/`
- Auth scope: all events endpoints are authenticated in `v1`, except the public
  summary of one event
- Active routes:
  `GET`/`POST /api/v1/events/`,
  `GET /api/v1/events/places/`,
  `GET`/`PATCH /api/v1/events/{event_id}/`,
  `GET /api/v1/events/{event_id}/summary/`,
  `POST`/`DELETE /api/v1/events/{event_id}/cover/`,
  `GET /api/v1/events/bookmarks/`,
  `GET /api/v1/events/mine/`,
  `GET /api/v1/events/addresses/`, and
  `POST`/`DELETE /api/v1/events/{event_id}/bookmark/`
- `GET /api/v1/events/` lists events that have not ended (`end_at` in the
  future), soonest first, with `page` and `page_size` (default 20, maximum 100).
  `when=past` lists ended events instead, latest first, and `organization_id`
  keeps only one host's events. `category`, `location_type`, `country` and
  `city` narrow it further, and `places/` lists the countries and cities that
  have events which have not ended. `search` matches every word against the
  title, description, host, category, venue, city and country. `place` is a town,
  a country or both (see [Places](#places)). `date_from` and `date_to` are days
  where the event is, both included, and match events that are on during any part of them. Items are the detail payload, where
  `organization_name` is `null` for personal events
- Create requests support both personal events and organization-owned events
  when the authenticated actor owns the selected organization
- `start_at` and `end_at` are exact moments, and `timezone` (such as `Africa/Lagos`)
  is the one to show them in
- To write times, send `start_at` and `end_at`, or `start_local` and `end_local`:
  the clock at the event, such as `2027-01-10T18:00`, without an offset. Send both
  local times or neither, and never mix the two kinds. A time that the clock skips
  returns `400`. An event at a place takes the time zone of its town. `timezone` can
  be sent for an online event, and is `UTC` otherwise. A `PATCH` with only a new
  location or `timezone` keeps the exact moments
- Detail reads are available to any authenticated viewer. `summary/` needs no
  account and returns only the title, category, times, time zone, location type, country and
  city
- The city and country of a physical `location` must name one place in the standard
  list, in any known spelling, and are saved under their standard names. When
  several towns in the country share the name, `state` decides. Send
  `location.place_id` instead to pick the place directly; then country, state and
  city may be left out. A town that is not listed returns `400`
- A physical `location` takes an optional `venue`, `street` and `postcode`. Without
  `state`, it gets the region of the town. A `PATCH` replaces the whole location, so
  leaving them out clears them
- `location` also takes `latitude` and `longitude`, both or neither. A changed street,
  postcode or town without new coordinates removes the saved ones. Full answers have
  them, and the town as `place`. The public summary has neither
- Metadata writes are limited to the personal event owner or the current owner
  of the event's organization
- Successful updates to `title`, `start_at`, `end_at`, and `location` create
  immutable audit rows; organizer context remains immutable after creation
- `cover/` takes the `upload_id` of an [image](#images) and follows the same
  write-permission rules as metadata updates
- `bookmarks/` lists the caller's own bookmarked events in the same form as the
  event list, with `when` (`upcoming` or `past`), `page` and `page_size`. It takes
  no user, so nobody can ask for someone else's
- `mine/` lists the events that the caller hosts, personal ones and those of
  Brand Spaces they own, with the same parameters as `bookmarks/`
- `addresses/` returns up to 5 addresses that the caller's events and Brand Spaces
  used, latest first and never only a town, in the form of `POST /api/v1/places/addresses/`. `available`
  is always `true`
- Every full event has `is_mine`: true when the caller owns it or its Brand Space. Being
  staff does not make it true
- `POST` on `bookmark/` returns `{"is_bookmarked": true}`, also when it was
  bookmarked already, and `404` for an unknown event. `DELETE` always returns
  `{"is_bookmarked": false}`
- Every full event has `is_bookmarked`, which is about the caller. The summary and
  the members API have nothing about bookmarks
- Only the summary appears in the public schema; every other events endpoint
  requires authentication and is in the internal schema only

## Quiz App Notes

- User routes under `/api/v1/quizzes/` require any authenticated user; attempt
  routes only resolve the caller's own attempts (other users' attempts return
  `404`). Staff routes under `/api/v1/admin/quizzes/` require `is_staff` plus the
  Django model permission listed per method.
- The question of the day and one published quiz are public. Every other quiz endpoint
  appears in the internal schema only.
- `GET /api/v1/quizzes/` filters by `tags` (all of them), `difficulty`, `country`,
  `region` (with everything inside it), `length` (`short`, `medium`, `long`),
  `not_played` and `search`. Unknown tags and places find nothing.
- `GET /api/v1/quizzes/filters/` lists what published quizzes have: `topics`, `periods`,
  `tags`, `regions` (with `parent`) and `countries` (with `region`).
- `GET /api/v1/quizzes/bookmarks/` lists the caller's own bookmarked quizzes, newest
  bookmark first, in the same form as `GET /api/v1/quizzes/`. It has `page` and
  `page_size` only, and leaves out unpublished quizzes.
- `GET`, `POST` and `DELETE` on `/api/v1/quizzes/{quiz_id}/bookmark/` return
  `{"is_bookmarked": true}` or `false`. Only `POST` gives a `404`, for an unknown or
  unpublished quiz. No other answer says anything about bookmarks.
- A tag has a `kind` (`topic`, `period`, `other`) and a `colour`, which is empty unless
  it is a topic with one. `position` orders the periods. A quiz has `countries` and `regions` with `code` and `name`.
- Staff set `kind`, `colour` and `position` on a tag, and `country_codes` and
  `region_codes` on a quiz. The default topic cannot be deleted or change its kind:
  `409` `default_topic`.
- A question can have an image: `image_url`, `image_small_url` and `image_description`, all
  `null` without one. `image_credit` is only in the review of a completed attempt, in the
  answer to the question of the day and for staff. Staff send `image_upload_id` (an upload of
  kind `quiz_question`) together with `image_description`, and optionally `image_credit`;
  `image_upload_id: null` removes all three. `409` `upload_not_ready`, `400`
  `upload_not_usable`.
- Staff question requests and responses carry optional `difficulty` (`easy`,
  `intermediate`, `difficult` or `null`) and `review_notes` (staff only, up to 4000
  characters, or `null`). `GET /api/v1/admin/quizzes/questions/` filters by
  `difficulty`. User routes never return `review_notes`.
- Coded errors return a top-level `code` in the Problem Details body. Authoring
  codes: `400` `question_not_ready` and `quiz_pool_too_small`; `409`
  `quiz_structure_frozen`, `question_in_published_quiz` and `in_use`. Attempt `409`
  codes: `quiz_unavailable`, `not_current_question`, `no_question_served`,
  `attempt_not_in_progress`, `attempt_in_game`.
- Multiplayer games: `create`, `join`, `sync`, `start`, `answers` and `remove` return
  the player's view of the game; `leave` and `report-name` return `204`. `GET` returns a
  preview to anyone who is not playing. `403` codes: `not_host`, `removed_from_game`.
  `409` codes: `quiz_unavailable`, `game_full`, `game_already_started`, `game_closed`,
  `game_not_in_lobby`, `not_enough_players`, `not_current_question`, `already_answered`,
  `left_game`, `report_not_available`. `GET` and `join` share a limit of 20 a minute for
  each user (`429`). Only the host may start, remove and report.
- `invites` takes a `username` and answers with `invite_state`. `409` codes:
  `game_not_in_lobby`, `not_a_follower`, `too_many_invites` (20 for one game),
  `removed_from_game`, `no_member_profile`. Limit: 60 an hour for each user.
- In a finished game each result has `member` (`username`, `is_private`, `follow_state`) or
  null. No other game answer holds a username.

## Legal and Terms of Service notes

- `POST /api/v1/auth/register/` accepts `accept_terms` (boolean) and
  `terms_version` (string). Once a Terms of Service version is published, both are
  required: `accept_terms` must be `true` and `terms_version` must equal the
  current version, or the response is `409` with `code: terms_version_outdated`.
- Access tokens from `/auth/token/` and `/auth/token/refresh/` carry
  `terms_needs_acceptance`; refresh recomputes it, and `age_verification`.
- Contracts: [legal architecture](../../apps/legal/docs/architecture.md).
