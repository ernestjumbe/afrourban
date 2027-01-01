# Feature inventory

**Events and Brand Spaces are switched off for the launch:** only quizzes, profiles and what
belongs to them are open to users. The sections below describe the features with the switch on.
See [launching with quizzes only](features/quizzes-only-launch/launch.md).

This describes source in the current checkout, including uncommitted registration
work. Specifications and design guides are not evidence that a feature is complete.

## Accounts and profiles

- Django implements email/username registration, verification email delivery and
  verification/resend endpoints, JWT issuance/refresh/verification, logout,
  password changes/reset, and WebAuthn endpoint families.
- Account administration includes users, roles, permissions, activation, and
  deactivation. Username changes and email-visibility controls are implemented.
- Profiles support self-service updates and avatar management. Reading another
  member's profile needs a login.
- Registration asks for a date of birth and refuses people under 13. Members cannot
  change it later; staff can, in the Django admin. Document-based age verification
  statuses are reserved, not an implemented verification workflow.
- Account deletion is staged. A member confirms with their password and `DELETE`.
  The account is switched off at once, every refresh token is revoked, and an
  email with a one-time cancel link is sent. A daily Celery beat task (or
  `manage.py purge_account_deletions`) then deletes the account for good after
  `USERS_ACCOUNT_DELETION_GRACE_DAYS` (default 30).
- Owners of Brand Spaces are blocked from deleting their account until those
  Brand Spaces are gone, and so is the last active superuser. Staff and
  superusers cannot delete themselves; a superuser schedules or cancels it
  through `/api/v1/admin/users/{id}/deletion/`. Authored quizzes and other
  people's event audit entries are kept without the user.

Sources and details: [users](../backend/apps/users/docs/AGENTS.MD),
[profiles](../backend/apps/profiles/docs/architecture.md), and
[existing API inventory](../backend/docs/api/endpoints.md).

## Members, following and notifications

- Every member has a page at `/members/[username]`, for signed-in visitors only. Signed out,
  a shared link asks for a login and does not say whether the member exists. Staff have no page.
- Members choose which parts others see: quizzes played alone, quizzes played with others,
  whom they follow, and followers. All are off at first.
- **Private profiles:** people have to ask before they can follow. Members under 18 are
  always private, and so are accounts without a date of birth.
- Members can follow, remove followers, block, and report a profile. Staff handle reports in
  the Django admin. The person blocked or reported is not told.
- **Quizzes:** the host of a game can invite followers from the lobby, and players can
  follow each other after a game.
- `/notifications` lists invites, follow requests, new followers and changes to bookmarked
  events, and the bell in the header counts the unread ones. They are deleted after 90 days.
  There are no emails or push messages about them.

Sources and details: [members](../backend/apps/members/docs/AGENTS.MD),
[notifications](../backend/apps/notifications/docs/AGENTS.MD),
[member routes](../frontend/src/app/members/docs/AGENTS.MD), and
[feature design](features/member-profiles/design.md).

## Brand Spaces and events

People see the name "Brand Space". The code, the API and the database say "organization"
([design](features/brand-space-rename/design.md)).

- Authenticated users can list/filter and create Brand Spaces, retrieve details,
  and update their profiles and branding subject to ownership/admin checks.
  Brand Spaces may be online-only or have a physical address, with a street and postcode.
- **Images** (profile picture, logo, covers) are JPEG, PNG or WebP up to 10 MB. The browser sends them
  straight to storage, and a worker makes a large and a small copy without camera details. Images that
  nothing uses are deleted after 7 days ([images app](../backend/apps/images/docs/AGENTS.MD)).
- Events support creation, detail reads, updates, and cover upload/removal.
  An event has either a personal owner or a Brand Space as organizer, a validated
  schedule, and a physical or web location. A physical location can name its venue
  and street; both are optional.
- **Hosting:** any signed-in user can create and edit events at `/account/hosting`, for themselves or for a
  Brand Space they own, at a place or online, with a cover image. The host cannot be changed later. Only the host
  can edit there, not staff. Events cannot be deleted, cancelled or copied on the site.
- **Local times:** hosts enter the clock at the event, and every page, notification and share image shows it.
  An online event names its time zone. Date searches use the days where the event is.
- **Address search:** the event and Brand Space forms suggest addresses from Geoapify, through Django. It is off
  without a key, and then addresses are entered by hand. The event form also offers the last 10 addresses that
  the account's own events and Brand Spaces used ([design](features/address-search/design.md)). It has not been
  switched on in production ([launch list](features/address-search/launch.md)).
- Selected event changes have audit entries. The event list has upcoming events only,
  and can be narrowed by words, topic, place and date.
- Any signed-in user, staff too, can bookmark an event, upcoming or past. **Only they can
  see it:** other members, the event's host and the Django admin get no list and no count.
  Bookmarks go when the event or the account is deleted for good. There are no
  reminders ([design](features/event-bookmarks/design.md)).
- **News about bookmarked events:** when the title, time or place changes, or an upcoming
  event is removed, everyone who bookmarked it is told on the site, staff too. There is at
  most one unread notification about changes to each event, with the old and the newest facts.
  Nobody is named, the person who made the change is not told, and the host does not learn who
  was told or how many ([design](features/event-change-notifications/design.md)).
- Towns come from one standard list ([places app](../backend/apps/places/docs/AGENTS.MD)):
  GeoNames cities with over 15,000 people, worldwide. An event's town must be in it.
  Owners choose their Brand Space's town from it, and are asked to when it is missing.
  Staff can add towns and other spellings in the Django admin.
- The owner or a superuser can delete a Brand Space at once by typing its name.
  Its events and their audit entries go with it, and its images 7 days later.
  Plain staff cannot.

Sources and details: [account deletion design](features/account-deletion/design.md),
[organizations](../backend/apps/organizations/docs/architecture.md) and
[events](../backend/apps/events/docs/architecture.md).

## Quizzes

- Anyone with the link can see which quiz `/quizzes/[quizId]` is. Signed-in users play there and `/quizzes/attempts/[attemptId]`.
  Each answer weaves a strip; right and wrong answers show when the quiz is done.
  The result of a quiz played alone cannot be shared, and there are no explanations of the answers.
- Staff build multiple-choice quizzes from a shared question bank with tags,
  text or image choices, an optional image for each question, question activation, and quiz publishing, through
  `/api/v1/admin/quizzes/` or the Django admin site. Staff access needs
  `is_staff` plus the Django model permission.
- Authenticated users browse published quizzes and tags and run attempts through
  `/api/v1/quizzes/`: start, serve questions one at a time with a server-enforced
  time limit (plus the `QUIZZES_ANSWER_GRACE_SECONDS` grace, default 2), answer,
  abandon, and review results. Correct answers and scores are hidden until an
  attempt is completed, and users only see their own attempts.
- **Finding a quiz:** signed-in users narrow `/quizzes` by words, topic, country or region, difficulty, length,
  time period and "Not played yet". The choice is in the address. A region finds quizzes about every country in it.
  Each quiz page has "More like this" links to quizzes with the same topic, place, period or tag.
- Every published quiz has a topic: Django adds "General" when staff choose none. Staff read
  [how to tag a quiz](features/quiz-filters/tagging.md).
- **Images in questions:** the image shows under the question, and pressing it opens a larger view with zoom and
  the time left. It has a description for people who cannot see it. Who made it shows only after answering. Staff read
  [how to add one](features/question-images/writing.md) ([design](features/question-images/design.md)).
- **Saved quizzes:** any signed-in user, staff too, can bookmark a published quiz on its page or on the result page.
  **Only they can see it:** other members and the Django admin get no list and no count. One's own profile page shows the
  first five, and `/account/quizzes` shows all of them with the best score. An unpublished quiz leaves the list until it is
  published again. There are no reminders ([design](features/quiz-bookmarks/design.md)).
- **Sample questions.** Staff can choose the question of the day for visitors without an account, and compare
  it with the automatic one by the accounts that follow. Only daily totals are kept
  ([design](features/sample-questions/design.md)).
- **Together:** "Play with others" on a quiz's page opens a lobby for up to six people, who join with a
  link or a code (`/quizzes/join`). Everyone gets the same question at the same time, 25 seconds at
  most. At the end all see one ranking, each sees only their own answers, and the ranking can be
  shared or saved as a story image. The host can remove players and report offensive names, which
  staff see in the Django admin. All of it happens at `/quizzes/games/[code]`.

Sources and details: [filters design](features/quiz-filters/design.md), [multiplayer design](features/multiplayer-quiz/design.md), [quizzes](../backend/apps/quizzes/docs/AGENTS.MD),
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
- `/quizzes`, `/events` and `/brand-spaces` list published quizzes, events that have
  not ended and all Brand Spaces for signed-in users; other visitors are asked to
  log in. Colour is the topic, set in `frontend/src/lib/topics.ts`; staff choose it for quiz topics in the Django admin. `/brand-spaces` can be
  searched by name, description, address and kind, and narrowed to one kind. `/events` can be narrowed by topic and place, and `/quizzes` by [what a quiz is about](#quizzes).
- `/search`, opened from the header on every page, finds events, Brand Spaces, quizzes
  and people by words, by town, city or country, and by date, for signed-in users. Results can be
  narrowed to one type. A place covers events and Brand Spaces only, only events have a date, and people
  need a word of 2 letters, so the page says when a type is left out. Other spellings of a place work too
  ([search routes](../frontend/src/app/search/docs/AGENTS.MD),
  [design](features/site-search/design.md)).
- Each quiz, event and Brand Space has its own page. An event page names its host and
  venue; signed-out visitors see only its name, kind, time and city. A
  Brand Space page has its website, contact details, address with a map link, and upcoming
  and past events; it and an event page have an edit link for the owner; signed-out visitors see only its
  name, kind and description. Events cannot be followed.
- The bookmark button is on the event page and in the opened details of an event on
  `/events`. One's own profile page shows the first bookmarks, coming up and past, and
  `/account/events` shows all of them. Nobody else sees that section.
- The footer of every page links to AfroUrban on Instagram, TikTok, Facebook, YouTube and X
  ([design](features/social-links/design.md)).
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
  signed-out visitors away from `/account`, `/notifications`, `/saved`, and `/settings`. Passkey
  login has no usable accounts until passkey registration is implemented.
- The signed-in `/account` area edits the person profile (fields and avatar),
  the Brand Spaces a user owns and the events they host (create, list, edit, images; owners
  only, even for staff), and the username and password. All Django calls run
  on the Next.js server; Django media is served through a same-origin
  `/media/` proxy. See the [account notes](../frontend/src/app/account/docs/AGENTS.MD).
- `/settings/account` lists what blocks account deletion and lets an owner delete
  each Brand Space inline, then offers the account deletion form. The public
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
  modules. Beat runs the daily account deletion purge (03:00 UTC) and deletes
  notifications older than 90 days (03:30 UTC) and images that nothing uses (04:00 UTC).

Details: [health](../backend/apps/health/docs/AGENTS.MD),
[API infrastructure](../backend/docs/architecture.md), and
[containers](../infra/docs/setup.md).
