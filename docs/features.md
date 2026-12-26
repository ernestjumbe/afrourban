# Feature inventory

This describes source in the current checkout, including uncommitted registration
work. Specifications and design guides are not evidence that a feature is complete.

## Accounts and profiles

- Django implements email/username registration, verification email delivery and
  verification/resend endpoints, JWT issuance/refresh/verification, logout,
  password changes/reset, and WebAuthn endpoint families.
- Account administration includes users, roles, permissions, activation, and
  deactivation. Username changes and email-visibility controls are implemented.
- Profiles support self-service updates and avatar management. Other-user profile
  reads still require authentication; the source name "public" does not mean
  anonymous access.
- Age self-declaration and policy checks exist. Document-based age verification
  statuses are reserved, not an implemented verification workflow.
- Account deletion is staged. A member confirms with their password and `DELETE`.
  The account is switched off at once, every refresh token is revoked, and an
  email with a one-time cancel link is sent. A daily Celery beat task (or
  `manage.py purge_account_deletions`) then deletes the account for good after
  `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30).
- Owners of organizations are blocked from deleting their account until those
  organizations are gone, and so is the last active superuser. Staff and
  superusers cannot delete themselves; a superuser schedules or cancels it
  through `/api/v1/admin/users/{id}/deletion/`. Authored quizzes and other
  people's event audit entries are kept without the user.

Sources and details: [users](../backend/apps/users/docs/AGENTS.MD),
[profiles](../backend/apps/profiles/docs/architecture.md), and
[existing API inventory](../backend/docs/api/endpoints.md).

## Organizations and events

- Authenticated users can list/filter and create organizations, retrieve details,
  and update organization profiles and branding subject to ownership/admin checks.
  Organizations may be online-only or have a physical address.
- Events support creation, detail reads, updates, and cover upload/removal.
  An event has either a personal owner or an organization organizer, a validated
  schedule, and a physical or web location. A physical location can name its venue
  and street; both are optional.
- Selected event changes have audit entries. The event list has upcoming events only,
  and can be narrowed by words, topic, place and date.
- Towns come from one standard list ([places app](../backend/apps/places/docs/AGENTS.MD)):
  GeoNames cities with over 15,000 people, worldwide. An event's town must be in it.
  Owners choose their business's town from it, and are asked to when it is missing.
  Staff can add towns and other spellings in the Django admin.
- The owner or a superuser can delete an organization at once by typing its name.
  Its events, their audit entries and its media files go with it. Plain staff
  cannot.

Sources and details: [account deletion design](features/account-deletion/design.md),
[organizations](../backend/apps/organizations/docs/architecture.md) and
[events](../backend/apps/events/docs/architecture.md).

## Quizzes

- Anyone with the link can see which quiz `/quizzes/[quizId]` is. Signed-in users play there and `/quizzes/attempts/[attemptId]`.
  Each answer weaves a strip; right and wrong answers show when the quiz is done.
  The result of a quiz played alone cannot be shared, and there are no explanations of the answers.
- Staff build multiple-choice quizzes from a shared question bank with tags,
  text or image choices, question activation, and quiz publishing, through
  `/api/v1/admin/quizzes/` or the Django admin site. Staff access needs
  `is_staff` plus the Django model permission.
- Authenticated users browse published quizzes and tags and run attempts through
  `/api/v1/quizzes/`: start, serve questions one at a time with a server-enforced
  time limit (plus the `QUIZZES_ANSWER_GRACE_SECONDS` grace, default 2), answer,
  abandon, and review results. Correct answers and scores are hidden until an
  attempt is completed, and users only see their own attempts.
- **Together:** "Play with others" on a quiz's page opens a lobby for up to six people, who join with a
  link or a code (`/quizzes/join`). Everyone gets the same question at the same time, 25 seconds at
  most. At the end all see one ranking, each sees only their own answers, and the ranking can be
  shared or saved as a story image. The host can remove players and report offensive names, which
  staff see in the Django admin. All of it happens at `/quizzes/games/[code]`.

Sources and details: [multiplayer design](features/multiplayer-quiz/design.md), [quizzes](../backend/apps/quizzes/docs/AGENTS.MD),
[architecture](../backend/apps/quizzes/docs/architecture.md), and
[feature design](features/quiz-app/design.md).

## Legal pages and Terms of Service acceptance

- Staff edit the Terms of Service, Privacy Policy and Cookie Policy in a Wagtail
  CMS at `/cms/` (backend). The frontend renders them at `/legal/terms`,
  `/legal/privacy` and `/legal/cookies`, linked from the footer.
- Publishing the Terms with a new version label creates a Terms version. Once one
  exists, registration requires accepting it, and signed-in users who have not
  accepted the newest version are redirected to `/legal/accept` until they do.
- Every acceptance (user, version, time, IP, user agent) is kept as a read-only
  audit record, visible in the Django admin on each user.

Sources: [legal app](../backend/apps/legal/docs/AGENTS.MD),
[legal routes](../frontend/src/app/legal/docs/AGENTS.MD), and
[feature design](features/legal-pages/design.md).

## Frontend surfaces

- The homepage shows signed-in visitors the first quizzes and the next events.
  Signed-out visitors can answer one public question, with a new one every UTC day.
  They also see links to each section, with one login hint. The four topics stand in
  when there is nothing to play. There is no stories section yet.
- `/quizzes`, `/events` and `/businesses` list published quizzes, events that have
  not ended and all organizations for signed-in users; other visitors are asked to
  log in. Colour is the topic, set in `frontend/src/lib/topics.ts`. `/businesses` can be
  searched by name, description, address and kind, and narrowed to one kind. `/events` can be narrowed by topic and place.
- `/search`, opened from the header on every page, finds events, businesses and quizzes
  by words, by town, city or country, and by date, for signed-in users. Results can be
  narrowed to one type. Quizzes have no place, and only events have a date, so the page
  says when a type is left out. Other spellings of a place work too
  ([search routes](../frontend/src/app/search/docs/AGENTS.MD),
  [design](features/site-search/design.md)).
- Each quiz, event and business has its own page. An event page names its host and
  venue; signed-out visitors see only its name, kind, time and city. A
  business page has its website, contact details, address with a map link, and upcoming
  and past events, and an edit link for its owner; signed-out visitors see only its
  name, kind and description. Events cannot be saved or followed.
- Night and day themes; the choice is kept in the browser.
- Registration and email verification routes use Zod and Next.js server actions
  to call Django. This is current working-tree implementation, not a verified
  end-to-end account/session experience.
- The passkey tab is present, but the current registration form does not perform
  a WebAuthn credential ceremony. Do not describe it as working passkey signup.
- Members can reset a forgotten password at `/password-reset` with an emailed link
  that works once. Resetting revokes the refresh tokens of other devices.
- Every email, including the CMS's staff emails, has a branded HTML version and a
  plain-text version ([emails](../backend/apps/emails/docs/AGENTS.MD)).
- Login at `/login` uses Auth.js v5: email and password or a passkey assertion,
  an encrypted session cookie holding the Django tokens, server-side refresh
  rotation, and logout that blacklists the refresh token. The proxy redirects
  signed-out visitors away from `/account`, `/saved`, and `/settings`. Passkey
  login has no usable accounts until passkey registration is implemented.
- The signed-in `/account` area edits the person profile (fields and avatar),
  the organizations a user owns (create, list, edit, logo and cover; owners
  only, even for staff), and the username and password. All Django calls run
  on the Next.js server; Django media is served through a same-origin
  `/media/` proxy. See the [account notes](../frontend/src/app/account/docs/AGENTS.MD).
- `/settings/account` lists what blocks account deletion and lets an owner delete
  each organization inline, then offers the account deletion form. The public
  `/account-deletion/cancel` page is the target of the emailed cancel link.

Sources: [homepage](../frontend/src/app/page.tsx),
[account settings](../frontend/src/app/settings/account/docs/implementation.md),
[registration implementation](../frontend/src/app/registration/docs/implementation.md),
and [frontend architecture](../frontend/docs/architecture.md).

## Operational surfaces

- Health exposes application-process status only. It does not check the database,
  cache, broker, email, or other dependencies.
- Public and session-authenticated internal API documentation are implemented.
- Compose defines worker, beat, and Flower services; Celery autodiscovers task
  modules. Beat's only scheduled workload is the daily account deletion purge
  (03:00 UTC).

Details: [health](../backend/apps/health/docs/AGENTS.MD),
[API infrastructure](../backend/docs/architecture.md), and
[containers](../infra/docs/setup.md).
