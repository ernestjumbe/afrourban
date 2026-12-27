# Member profiles, following and notifications: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Members can play a quiz together, but can only invite each other with a link sent outside AfroUrban. This list builds the approved design: a profile page for every member, following, private profiles, quiz invites from the lobby, and notifications on the site. It starts with age and usernames, because the privacy of members under 18 depends on them.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.2" means section 7.2 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** 1, 2, 3. Phase 4 can start when Phase 1 is done, and works against the contracts below with mocked responses. Phase 5 can start when 4.1 is done. Phase 6 comes last.
- **Branch:** `feat/member-profiles`, from `main`. Phase 1 is useful alone and can be merged first. Release Phases 2 to 5 together, so that no page asks for an endpoint that is missing.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. These shared files have one owner:

   | Files | Owner |
   |---|---|
   | All models and migrations of Phase 2, `config/settings/base.py`, `config/urls.py` | 2.1 |
   | `members/selectors.py` | 2.2 |
   | `members/apis.py`, `serializers.py`, `urls.py` | 2.8 |
   | `lib/members/`, `components/members/`, `styles/members.css`, `globals.css`, `lib/share/pages.ts`, `lib/site-config.ts` | 4.1 |
   | `lib/share/pages.ts`, the `search` entry only | 5.4 |
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 6.

## Found while planning

Checked against the code on 2026-12-26. These fill gaps in design.md; 1.8 adds them there.

1. **The test factory uses email addresses as usernames.** `UserFactory` sets `username` to the email, so the new database rule would break most backend tests. Change the factory in the same task as the rule (1.2). Four existing tests also save such a username.
2. **The Django admin cannot set a username.** Its "add user" form asks only for an email, and works today because the manager copies the email. The form needs a username field (1.2).
3. **An account without a date of birth would open by itself.** Its stored `is_private` is false, so adding an adult date would make the profile public at once. The same happens when staff correct a date. Whenever a date is set or changed, also store `is_private = True` if the profile was private in force before, or is afterwards (1.1).
4. **29 February.** "18 years before today" does not exist when today is 29 February, and `date.replace` raises an error. Use 28 February then (1.1).
5. **Under 13 must be refused before anything is logged.** The username check logs the username. Check the date in the field's own validator, which runs first (1.4).
6. **Search must skip display names that contain `@`.** Such names are never shown. Matching them would let someone test whether an email address has an account (2.2).
7. **Invites to old lobbies.** A lobby expires after 2 hours, but its row only changes when somebody opens it. `notifications/apis.py` must therefore ask `game_is_expired`. It may import from `quizzes`, as `members/apis.py` may (3.1).
8. **Removing a player must delete their invite.** Otherwise their notification still says "Go to the game" (3.2).
9. **Blocking must delete invites, but `members` must not import `quizzes`.** Use the reverse relation: `user.quiz_game_invites.filter(...)`. For this reason all new tables are made together in 2.1.
10. **An invite and a block at the same moment** could leave an invite. Inviting must also lock both `Profile` rows, after the game (3.2).
11. **The signed-in username can be out of date**, for example after a change in another browser. The privacy endpoint also returns the username, and account pages use that one (2.8, 4.5).
12. **The bell does not know that notifications were read.** The page sends a browser event, and the bell then asks again (5.1, 5.2).
13. **Browser tests in CI have no Django.** Specs with signed-in users must skip there, like the existing ones (6.1).

## Shared contracts (fixed; parallel work relies on them)

**Constants** in `apps/profiles/age.py`: `MINIMUM_AGE = 13`, `ADULT_AGE = 18`, `latest_birth_date(age, today) -> date`.

**Profiles app**
- `names.py`: `member_name(user) -> str | None`. This is `user_game_name` moved, with the same behaviour.
- `selectors.py`: `profile_is_locked_private(profile) -> bool` (no date, or under 18), `profile_is_private(profile) -> bool` (in force), and `with_privacy(users) -> QuerySet`, which adds `is_private_now` to a queryset of users.
- `services.py`: `date_of_birth_set(profile, date_of_birth) -> None`, the only place that sets a date.

**Members app**
- `selectors.py`: `member_queryset()`, `members_visible_to(viewer)`, `member_get(viewer, username)` (raises `CustomUser.DoesNotExist`), `member_access(viewer, member) -> MemberAccess`, `member_list_for(viewer, member, direction)`, `member_search(viewer, search)`, `follow_states(viewer, user_ids) -> dict[int, str]`.
- `MemberAccess`: `can_see_details`, `parts` (the set of parts this viewer sees), `follow_state`, `is_self`.
- `services.py`: `follow_create`, `follow_delete`, `request_accept`, `request_decline`, `follower_remove`, `privacy_update`. `block_services.py`: `member_block`, `member_unblock`. `report_services.py`: `profile_report_create`.
- All services take keyword arguments: `user` is the person acting, `username` the other one.
- `locks.py`: `lock_profiles(*user_ids)`, in order of ID (design 7.4).

**Notifications app**
- Kinds: `quiz_invite`, `follow_request`, `request_accepted`, `new_follower`.
- `services.py`: `notification_create(recipient, actor, kind, game=None)`, `notifications_mark_read(user, up_to_id)`, `notifications_delete_old(now)`.
- `selectors.py`: `notification_list_for(user)`, `notification_unread_count(user)`.

**Error codes**

| Status | Codes |
|---|---|
| 400 | `cannot_follow_self`, `cannot_block_self`, `cannot_report_self` |
| 403 | `not_host` |
| 404 | unknown username, someone without a profile page, blocked in either direction, a hidden part |
| 409 | `no_member_profile`, `private_until_18`, `date_of_birth_locked`, `game_not_in_lobby`, `not_a_follower`, `too_many_invites`, `removed_from_game` |
| 429 | too many requests |

**API** (paths in design 7.5). Lists use `count`, `next`, `previous`, `results`, with `page` and `page_size` (default 20).

Member summary, used in every list of people, in notifications and in game results:

```json
{"username": "amara", "name": "Amara Okafor", "avatar": null, "is_private": true, "follow_state": "none"}
```

- `follow_state` is `none`, `requested`, `following` or `self`, and `null` when the viewer has no member profile (staff). The page then shows no follow button.
- `is_private` is the privacy in force. It decides between "Follow" and "Ask to follow".

Profile: the summary plus the rest of the example in design 7.5, and `settings`.
- A visible part is `{"count": 12, "results": [...]}` with at most 5 results. A hidden part is `null`.
- `settings` holds the four `show_*` values for the member's own profile, for "Only you see this". It is `null` for everyone else.

Quiz row (`best_place` and `best_place_of` are `null` for `solo`):

```json
{
  "quiz_id": 4, "title": "Highlife legends", "tags": [{"id": 2, "name": "Music"}],
  "best_correct": 8, "best_total": 10, "last_played_at": "2026-12-26T12:00:00Z",
  "best_place": 1, "best_place_of": 4
}
```

Privacy (`GET` and `PATCH members/me/privacy/`):

```json
{
  "username": "amara", "is_private": true, "is_locked": false,
  "show_solo_quizzes": false, "show_group_quizzes": false, "show_following": false, "show_followers": false,
  "follower_count": 3, "request_count": 1
}
```

- Following and unfollowing answer `200` with `{"follow_state": "..."}`. Block, unblock, report, accept, decline and remove answer `204`.
- Invitee: `username`, `name`, `avatar`, `invite_state` (`can_invite`, `invited`, `in_game`). People the host removed from the game are left out. Inviting answers `200` with `{"invite_state": "..."}`.
- Notification: `id`, `kind`, `created_at`, `is_read`, `actor` (a member summary), `quiz_title`, `invite_state` (`open`, `started`, `over`) and `game_code`. The last three are `null` for other kinds. `game_code` is only sent while the invite is `open`.
- Results of a finished game gain `member`: `{"username", "is_private", "follow_state"}` or `null`.

**Frontend**
- `src/lib/members/schemas.ts`: `MemberSummarySchema`, `MemberProfileSchema`, `MemberListSchema`, `QuizRowSchema`, `PrivacySchema` and their types.
- `src/app/members/actions.ts`: `followAction`, `unfollowAction`, `blockAction`, `unblockAction`, `reportAction`, `acceptAction`, `declineAction`, `removeFollowerAction`. Each takes the username and returns `{ ok: true, followState? } | { ok: false, message }`.
- `components/members/FollowButton.tsx`: props `member` and an optional `send`, which runs the action. Game pages pass the game's queue as `send`.
- `GameSyncer.load<T>(task: () => Promise<T>): Promise<T>` uses the same queue as `run()` and leaves the game state alone. `useGameSync` returns it as `load`.
- Browser event `afrourban:notifications-read` makes the bell ask for a new count.

## Tasks

### Phase 1: Age and usernames
**Status**: Completed · **Progress**: 9/9 (100%) · **Phase Started**: 2026-12-26 14:43:00 UTC+1 · **Phase Completed**: 2026-12-26 14:53:59 UTC+1

- [x] 1.0 Require a date of birth and a real username for every account
  - **Relevant Documentation:**
    - `backend/apps/profiles/docs/AGENTS.MD`, `backend/apps/profiles/docs/architecture.md` - age rules, profile updates
    - `backend/apps/users/docs/AGENTS.MD`, `backend/apps/users/docs/architecture.md`, `backend/apps/users/docs/testing.md` - registration, passkeys, usernames
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - service layout and tests
    - `frontend/src/app/registration/docs/AGENTS.MD`, `frontend/src/app/registration/docs/implementation.md` - registration form
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - profile form
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - shared code and tests
    - `infra/docs/setup.md`, `infra/docs/deployment.md` - creating the superuser
    - `docs/features/member-profiles/design.md` - FR-3, FR-44, FR-54 to FR-59, sections 7.2 and 7.5
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - **Parallel Group A** (can start at once):
    - [x] 1.1 Add the age and privacy rules to `apps/profiles`.
      - Add the five fields to `Profile` with `default=False` **and** `db_default=False`, and make the migration.
      - Write `age.py`, the three selectors and `date_of_birth_set` from the contract. Move the age status and `age_verified_at` changes from `profile_update` into `date_of_birth_set`. It also stores `is_private` as item 3 of "Found while planning" says.
      - `date_of_birth_set` refuses anyone under 13 with the text in FR-55.
      - Test the rule for one profile and the queryset together, over the same dates: no date, the day before and the day of the 13th and 18th birthdays, born on 29 February, and today being 29 February. Both must agree with `Profile.age`.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
    - [x] 1.2 Require a real username (FR-59), in `apps/users/{managers,models,admin}.py`.
      - `create_user` raises `ValueError` without a username, and checks its format with `validate_username_format`. Import that inside the method, because `services.py` imports the models. Set `REQUIRED_FIELDS = ["username"]`.
      - Add the check constraint against `@`. In the same migration, first rename such usernames to `member_<id>`, with a suffix if that is taken. Test the migration in the style of `test_migrations_username_backfill.py`.
      - Admin: username in the add form, checked with the same rules, and in the change form, the list and the search.
      - `UserFactory`: usernames such as `user1`. Fix the tests that save an email address as a username (`test_game_names.py`, `test_game_reports.py`, `test_username_change.py`): set it on the object without saving, or drop a case that can no longer happen.
      - `docker/start`: pass the username through `DJANGO_SUPERUSER_USERNAME`. If the email and password are set but the username is not, print what to add and start without creating a superuser. Add the variable to `infra/env/.env.example` and `.env.local.example`.
      - Check: the whole backend test suite passes.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
    - [x] 1.3 Move the date checks in `account/profile/_lib/schemas.ts` to a new `src/lib/date-of-birth.ts`: `toIsoDate`, `earliestDateOfBirth` and the messages. Add `latestDateOfBirth(age, today)` with the rule for 29 February, and a `RequiredDateOfBirthSchema` that refuses under 13. Existing profile tests must pass.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
  - [x] 1.4 Ask for the date when registering (after 1.1 and 1.2). Files: `apps/users/{serializers,services,apis,seeds}.py`.
    - `RegisterInputSerializer.date_of_birth` is required. Refuse under 13 in `validate_date_of_birth`, so that nothing is logged and no unverified account is replaced (FR-55). Test both.
    - `user_create` takes a required `date_of_birth` and saves it through `date_of_birth_set`. A member under 18 gets `is_private=True`.
    - Passkeys: `register/options/` requires `username` and `date_of_birth`, stores them with the challenge, and checks both again on completion. Do not save the email as username any more.
    - `create_test_user` gets `--date-of-birth`, by default an adult.
    - Seeds: dates for all accounts, plus one more adult and one member of 16, with the date worked out from today. Running the seeds again fills in missing dates.
    - Update `registration_payload` and the callers of `user_create`.
    - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
  - **Parallel Group B** (after 1.3 and 1.4 complete):
    - [x] 1.5 Lock the date (FR-56, FR-58), in `apps/profiles/{services,serializers,apis,admin}.py`.
      - `PATCH profiles/me/`: a different date, or `null`, when one is set gives `409 date_of_birth_locked`. The same date is accepted. A first date is saved once.
      - Admin: staff can correct the date, and it goes through `date_of_birth_set`. Test that a correction never opens a profile.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
    - [x] 1.6 Add the date to `src/app/registration/` for both passkey and password (FR-54, FR-55).
      - Field with the label "Date of birth" and the text "You must be at least 13. We never show your date of birth to others." Use `type="date"` and `autocomplete="bday"`.
      - Check it in the browser and in the server action. Show Django's error on the field. Never log it or put it in the address.
      - Update the unit tests and `tests/e2e/registration.spec.ts`.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
    - [x] 1.7 Change `src/app/account/profile/` (FR-56, FR-58).
      - With a date: show it as text with "Contact us if this is wrong", linked the way other pages link to support. Do not send the field.
      - Without a date: the field, and "You can set this once. Until then your profile is private."
      - Update the unit tests and `tests/e2e/account-profile.spec.ts`.
      - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
  - [x] 1.8 Check and document (after Parallel Group B).
    - Run `pytest`, `ruff check .`, `mypy .`, `makemigrations --check`, and `npm run lint`, `typecheck`, `test`, `build`.
    - Run both migrations on PostgreSQL. With the new schema, insert a `Profile` row without the new columns, as the previous release does.
    - Start a fresh local stack with and without `DJANGO_SUPERUSER_USERNAME`.
    - Update `docs/AGENTS.MD` and `docs/architecture.md` of `apps/users` and `apps/profiles`, `implementation.md` of registration and account, `infra/docs/setup.md`, `infra/docs/deployment.md`, and `backend/docs/api/endpoints.md` with the two OpenAPI files (see `backend/docs/api/README.md`).
    - Add items 1 to 12 of "Found while planning" to design.md.
    - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min
  - [x] 1.9 Write `docs/tasks/TASK-1.0-MEMBER-PROFILES-AGE-AND-USERNAMES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 14:43:00 UTC+1 · **Completed**: 2026-12-26 14:53:59 UTC+1 · **Duration**: 11 min

### Phase 2: Following, privacy and safety in Django
**Status**: Completed · **Progress**: 13/13 (100%) · **Phase Started**: 2026-12-26 14:56:00 UTC+1 · **Phase Completed**: 2026-12-26 15:05:05 UTC+1

- [x] 2.0 Add members, follows, blocks and reports with their API
  - **Relevant Documentation:**
    - `backend/apps/profiles/docs/AGENTS.MD`, `backend/apps/profiles/docs/architecture.md` - profile data and the old endpoint
    - `backend/apps/users/docs/architecture.md` - account states and deletion
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - attempts, games, names, name reports
    - `backend/config/docs/AGENTS.MD` - settings, errors, schema scopes
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md`, `backend/docs/api/README.md` - conventions, tests, API files
    - `docs/features/member-profiles/design.md` - FR-1 to FR-28, FR-43 to FR-52, FR-57, sections 7.1 to 7.5
    - `docs/features/multiplayer-quiz/design.md` - names and places in games
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - [x] 2.1 Lay the base: both new apps, every new table, and settings.
    - Create `apps/members` and `apps/notifications` with `Follow`, `Block`, `ProfileReport` and `Notification`, and add `QuizGameInvite` to `quizzes`, exactly as in design 7.2. `Notification.game` uses `"quizzes.QuizGame"`. `related_name`: `game.invites` and `user.quiz_game_invites`.
    - Settings: both apps, the four throttle rates in design 7.5, and a daily `notifications.delete_old` in `CELERY_BEAT_SCHEDULE`. Add no default throttle classes.
    - Include the two empty route files in `config/urls.py`.
    - Move `user_game_name` to `profiles/names.py` as `member_name`. All game tests must pass unchanged apart from the import.
    - Write `members/locks.py` and `members/tests/factories.py`: `MemberFactory` (verified, with an adult profile), `PrivateMemberFactory`, `YoungMemberFactory`, `FollowFactory`, `BlockFactory`.
    - Test each constraint, and that deleting an account removes its follows, blocks, invites and notifications, but keeps reports it made.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:00:45 UTC+1 · **Duration**: 5 min
  - [x] 2.2 Write the access rules in `members/selectors.py` (FR-1, FR-2, FR-5, FR-7, FR-22 to FR-24, FR-26 to FR-28).
    - Write every selector in the contract. Accounts without a `Profile` have no page. No other file may repeat these rules.
    - Search: every word must start the username or a word of the display name. Skip display names that contain `@`. Order: exact username, people you follow, then by name.
    - Test FR-7 as a table: the member, an approved follower, someone with a request, a stranger, staff and someone blocked; public, private and under 18; each part on and off.
    - Test that a private member is missing from other people's lists **and** from their count, and that the number of queries does not grow with the length of a list.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:00:45 UTC+1 · **Duration**: 5 min
  - [x] 2.3 Write `notification_create` in `notifications/services.py` (FR-39). It runs inside the caller's transaction, does nothing when the same recipient, actor and kind (and game, for invites) had one in the last 24 hours, and ignores recipients without a profile page. This comes before the services that call it.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:00:45 UTC+1 · **Duration**: 5 min
  - **Parallel Group C** (after 2.3 completes):
    - [x] 2.4 Write following and privacy in `members/services.py` (FR-16 to FR-21, FR-43, FR-44, FR-57).
      - Every service locks the profiles first, then reads the state again.
      - Staff get `409 no_member_profile`. Following twice, or accepting twice, succeeds and changes nothing.
      - Notify: a new follower, a request, and an accepted request. Never tell anyone about a decline or a removal.
      - `privacy_update`: from private to public accepts all requests and notifies those people. `is_private: false` while locked gives `409 private_until_18`. The four `show_*` values can always be changed.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
    - [x] 2.5 Write blocking in `members/block_services.py` (FR-46 to FR-48). Delete follows and requests in both directions, and lobby invites between the two through the reverse relation. Unblocking works although the profile is `404`, and brings nothing back. Test that both can still join the same game.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
    - [x] 2.6 Write reports in `members/report_services.py` and `members/admin.py` (FR-49 to FR-51).
      - Copy name, username, bio and picture file name. Reporting again while one is open changes nothing. Only someone who can open the profile can report it.
      - A reporter who may not see the bio must not cause an error. The copy is for staff and may hold it.
      - Admin like `QuizNameReportAdmin`: open ones first, a link to the profile, "Mark as handled", nothing else can be changed. Follows and blocks are not shown in the admin.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
    - [x] 2.7 Write the quiz lists in a new `quizzes/profile_selectors.py` (FR-11 to FR-15).
      - `profile_quiz_page(user, kind, offset, limit)`: the count and the rows of the contract. Follow "Quizzes on a profile" in design 7.5: one grouped query for order and page, then the attempts of those quizzes.
      - Compare shares without rounding, such as 8 of 10 with 4 of 5. Places count only players who finished.
      - Test ties, quizzes no longer published, abandoned attempts, games the member left, and a game someone else left.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
  - [x] 2.8 Add the member endpoints (after Parallel Group C).
    - All `members/` routes of design 7.5, in `members/{apis,serializers,urls}.py`, with the `me/` routes first. `members/me/privacy/` also returns the username.
    - `username` ignores case. Every reason for `404` gives the same body.
    - Throttle search, follow and report. Never log names, notes or search words.
    - Document every operation with `extend_schema`, error codes included.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
  - **Parallel Group D** (after 2.8 completes):
    - [x] 2.9 Close the old endpoint `GET profiles/<user_id>/` in `profiles/{apis,serializers}.py` (FR-52). Use `members_visible_to` and `member_access`. For others `age` is null and `age_verified` false, and `bio` is empty when hidden. The owner's own answer does not change. Field names stay.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
    - [x] 2.10 Test the API in `members/tests/test_api_*.py`: every route, every error code, `401`, `429` (clear the cache between tests), scope `authenticated`, and absent from the public schema. Add a leak test that reads every answer about someone else as JSON: no email, user ID, age, phone number, date of birth, attempt ID or game code, also when the display name is an email address.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
    - [x] 2.11 Write `members/seeds.py` and call it in `seed_dev`: members who follow each other, one private with a waiting request, one under 18, and one with all four parts on. Running it again changes nothing.
      - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
  - [x] 2.12 Check and document (after Parallel Group D). Run all backend checks and fix defects. Create `docs/AGENTS.MD` and `docs/architecture.md` for `apps/members`. Update those of `profiles` and `quizzes`, `backend/docs/architecture.md`, `backend/docs/api/endpoints.md` and the OpenAPI files.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min
  - [x] 2.13 Write `docs/tasks/TASK-2.0-MEMBER-PROFILES-MEMBERS-API-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 14:56:00 UTC+1 · **Completed**: 2026-12-26 15:05:05 UTC+1 · **Duration**: 9 min

### Phase 3: Notifications and game invites in Django
**Status**: Completed · **Progress**: 6/6 (100%) · **Phase Started**: 2026-12-26 15:05:00 UTC+1 · **Phase Completed**: 2026-12-26 15:09:31 UTC+1

- [x] 3.0 Tell members what happened, and let hosts invite followers
  - **Relevant Documentation:**
    - `backend/apps/members/docs/AGENTS.MD`, `backend/apps/members/docs/architecture.md` - access rules (made in 2.12)
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - life of a game, locks, API
    - `backend/config/docs/AGENTS.MD` - daily tasks, errors
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - layout, and tests on PostgreSQL
    - `docs/features/member-profiles/design.md` - FR-29 to FR-42, sections 7.4 and 7.5
    - `docs/features/multiplayer-quiz/design.md` - lobby and result rules
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - **Parallel Group E** (after Phase 2 completes):
    - [x] 3.1 Finish `apps/notifications` (FR-36 to FR-41).
      - `notification_list_for` returns only what is still true, using `Exists` on follows and invites and `members_visible_to(recipient)`. The count uses the same selector.
      - Endpoints: list, unread count, and read with `up_to_id`. Marking read never touches newer ones or other people's.
      - Work out `invite_state` in `apis.py`: `open` for a lobby that has not expired, `started` while playing, otherwise `over`.
      - The daily task deletes notifications older than 90 days.
      - Test each kind appearing and disappearing: unfollow, decline, block, a deactivated account, and an accepted request whose follow ended. Check that the count takes a fixed number of queries.
      - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min
    - [x] 3.2 Let the host invite (FR-30 to FR-34), in new `quizzes/game_invites.py` and `game_invite_serializers.py`, plus `game_apis.py`, `urls.py` and `game_services.py`.
      - Lock the game, then both profiles, then check. Follow `game_name_report` for the order of checks. At most 20 invites for one game.
      - Inviting creates the invite and the notification in one transaction. It never takes a seat.
      - `game_player_remove` deletes that player's invite.
      - The invitee list starts from the host's accepted followers and can be searched like members.
      - Test every error code, a guest trying to invite, an expired lobby and staff as host. Raise the number of operations in `test_api_docs.py` from 43 to 45.
      - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min
    - [x] 3.3 Add `member` to the results of a finished game (FR-29), in `game_selectors.py` and `game_serializers.py`.
      - It is `null` for the viewer, former players, people without a page and anyone blocked, and for all when the viewer is staff.
      - Extend the test that searches every answer of a whole game: before the end there is still no username, and never an email address or user ID.
      - Check that the number of queries does not grow with the players, and does not change at all before the end.
      - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min
  - [x] 3.4 Test simultaneous requests on PostgreSQL (after Parallel Group E), in the style of `test_game_concurrency.py`: follow and block never leave a follow; two follows, or two invites, make one row; invite and block never leave an invite; privacy change and request never leave a request on a public profile; no deadlock when two members block each other. Add the new apps to the command in `backend/docs/testing.md`.
    - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min
  - [x] 3.5 Check and document. Run all backend checks, on SQLite and PostgreSQL. Create `docs/AGENTS.MD` and `docs/architecture.md` for `apps/notifications`. Update those of `quizzes` and `members`, `endpoints.md`, the OpenAPI files, and `docs/features/multiplayer-quiz/design.md` where results now contain usernames.
    - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min
  - [x] 3.6 Write `docs/tasks/TASK-3.0-MEMBER-PROFILES-NOTIFICATIONS-AND-INVITES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 15:05:00 UTC+1 · **Completed**: 2026-12-26 15:09:31 UTC+1 · **Duration**: 5 min

### Phase 4: Profile and account pages
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Started**: 2026-12-26 15:09:00 UTC+1 · **Phase Completed**: 2026-12-26 15:20:31 UTC+1

- [x] 4.0 Build the profile, its lists, and the followers and privacy pages
  - **Relevant Documentation:**
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account pages and forms
    - `frontend/src/components/docs/AGENTS.MD` - shared components
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes and list pages
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client, sessions, media
    - `frontend/src/app/og/docs/implementation.md` - share tags for new pages
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required design rules
    - `docs/features/member-profiles/design.md` - FR-5 to FR-25, FR-43 to FR-49, FR-57, sections 6 and 7.7
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - [x] 4.1 Lay the shared base.
    - `lib/members/schemas.ts` and `app/members/actions.ts` from the contract. Pass every picture through `publicMediaUrl`. Test data in `tests/unit/members/fixtures.ts`.
    - `components/members/`: `FollowButton` (all four states, asks before unfollowing a private profile, says the result politely, keeps focus, names the person for screen readers), `MemberRow` and `CopyLink`.
    - `styles/members.css`, imported in `globals.css`.
    - Share entries for `member`, `member-list`, `notifications`, `account-followers` and `account-privacy`. The one for a profile names nobody.
    - Add `/notifications` to `authRoutePrefixes`. Do not add `/members`.
    - Set `export const metadata` with `pageMetadata(` and `robots: { index: false }` on every new page; `share.test.ts` fails without the first.
    - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
  - **Parallel Group F** (after 4.1 completes):
    - [x] 4.2 Build `/members/[username]/page.tsx` (FR-5 to FR-15, FR-46 to FR-49).
      - Signed out: `ListSignIn` with "Log in to see this profile", without asking Django, so it never tells whether the name exists.
      - `IdentityHeader`, follow button, bio, then the parts as `rows`. "See all" only when there are more than 5. Texts for an empty, hidden and private profile from FR-8.
      - Own page: "Edit profile", "Choose what people see", "Copy link", and "Only you see this" on parts that are off.
      - "More" opens Block and Report. Each says what it does first; blocking says that both can still meet in a game. After blocking, go to `/account/privacy`, because the profile is then `404`.
      - Test every column of the table in FR-7, and an unknown name.
      - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
    - [x] 4.3 Build `/members/[username]/quizzes`, `/following` and `/followers` with `ListPage` (FR-9, FR-11 to FR-15, FR-22 to FR-24). An unknown `kind` counts as `solo`. A hidden part is the site's 404 page.
      - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
    - [x] 4.4 Build `/account/privacy` (FR-20, FR-25, FR-43 to FR-45, FR-57).
      - One form for all five settings. Going private says how many followers stay, with a link to review them. Going public says how many requests will be accepted, before saving.
      - Under 18: the switch is on, cannot be changed, and says why.
      - Say that a public member can still appear in other people's lists. Below: blocked people with "Unblock".
      - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
    - [x] 4.5 Build `/account/followers` (FR-18, FR-19): requests with Accept and Decline, followers with Remove and Block, and the people you follow. Take the username from the privacy endpoint. After an action, move focus to the list's heading.
      - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
  - [x] 4.6 Join, check and document (after Parallel Group F).
    - Add "Followers" and "Privacy" to `accountSections`, hidden when `session.user.isStaff`. If Django still answers `no_member_profile`, the page says that staff accounts have no profile. Link the account profile page to the member's own page.
    - Run `npm run lint`, `typecheck`, `test` and `build`. Look at every page against the real backend, on a phone and a wide screen, in both themes, by keyboard, with names of 100 characters.
    - Create `frontend/src/app/members/docs/AGENTS.MD` and `implementation.md`. Update the docs of account, components, `app/docs/` and `lib/docs/`.
    - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min
  - [x] 4.7 Write `docs/tasks/TASK-4.0-MEMBER-PROFILES-PAGES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 15:09:00 UTC+1 · **Completed**: 2026-12-26 15:20:31 UTC+1 · **Duration**: 12 min

### Phase 5: Bell, notifications, games and search
**Status**: Completed · **Progress**: 6/6 (100%) · **Phase Started**: 2026-12-26 15:20:00 UTC+1 · **Phase Completed**: 2026-12-26 15:28:14 UTC+1

- [x] 5.0 Connect following to the rest of the site
  - **Relevant Documentation:**
    - `frontend/src/app/quizzes/games/docs/AGENTS.MD`, `frontend/src/app/quizzes/games/docs/implementation.md` - syncs and the request queue
    - `frontend/src/app/search/docs/AGENTS.MD`, `frontend/src/app/search/docs/implementation.md` - search types and address
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - login refresh and proxy. **Read before 5.1.**
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - header and routes
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required design rules
    - `docs/features/member-profiles/design.md` - FR-26 to FR-42, sections 6, 7.6 and 7.7
    - `docs/features/site-search/design.md` - how search works
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - **Parallel Group G** (after 4.1 completes; full checks need Phase 3):
    - [x] 5.1 Build the bell (FR-35, FR-40; design 7.6). Files: `lib/auth/session-token.ts`, `app/api/notifications/count/route.ts`, `proxy.ts`, `components/notification-bell.tsx`, `components/site-navigation.tsx`, `styles/shell.css`.
      - `peekDjangoAccessToken()` shares the cookie reading with `getDjangoAccessToken` and **never** calls `refreshTokens`.
      - The route answers `{ count }`, or `204` without a valid token or when Django fails. It must not use `djangoGet`, and sends `Cache-Control: no-store`. Exclude its path from the proxy `matcher`.
      - The bell is a link to `/notifications`, shown at every width beside search. It asks on load, every 60 seconds while visible, when the page changes, and on the browser event. It stops on `/quizzes/games/`, in a hidden tab and when signed out. On `204` it keeps its number.
      - Tests with fake timers for each of these. Test that an expired login causes no refresh and sets no cookie.
      - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min
    - [x] 5.2 Build `/notifications` (FR-36 to FR-38) in `app/notifications/`.
      - `ListPage` with the texts and actions of FR-36. "Unread" is a word. Accept, Decline and Follow back use the shared actions.
      - A small client component marks the newest shown notification and older ones as read **after** the page appears, then sends the browser event. Test that drawing the page on the server marks nothing.
      - Keep "Unread" visible until the next visit, so that marking does not change what the member is reading.
      - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min
    - [x] 5.3 Invite and follow in games (FR-29 to FR-34, FR-42) in `app/quizzes/games/`.
      - Add `load()` to `GameSyncer` and `useGameSync`. **Everything new here goes through it.** Test that a load never overlaps a sync.
      - Lobby: "Invite followers" beside `InviteLinks`, for the host only. It loads when opened and searches when the form is sent. Show the texts of FR-34 and FR-42, and Django's reason when it refuses. Hide it when the game is full.
      - Results: "Follow the people you played with" below the ranking, with `FollowButton` and `send={load}`. Leave it out when nobody can be followed. Keep buttons out of the ranking rows.
      - `member` is optional in the schema. Extend `game-fixtures.ts`.
      - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min
    - [x] 5.4 Add people to search (FR-26 to FR-28) in `app/search/`.
      - `people` in `SEARCH_TYPES`, `searchableTypes`, `LIST_PATHS`, `TYPE_NAMES`, `loadResults`, `ResultSections` and `OneType`. Rows are `MemberRow`.
      - Leave people out with a place, a date, or fewer than 2 characters, and say why in the note. `describeSearch` must join up to four types well: "events, businesses, quizzes and people".
      - Update every text that lists what search finds, also in `search-modal.tsx` and the `search` share entry.
      - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min
  - [x] 5.5 Check and document (after Parallel Group G and Phase 3). Run all frontend checks, and look at each part against the real backend in both themes and on a phone. Create `frontend/src/app/notifications/docs/AGENTS.MD` and `implementation.md`. Update the docs of games, search, components and `lib/docs/architecture.md`, with the reason why the bell must not refresh the login.
    - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min
  - [x] 5.6 Write `docs/tasks/TASK-5.0-MEMBER-PROFILES-BELL-GAMES-AND-SEARCH-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 15:20:00 UTC+1 · **Completed**: 2026-12-26 15:28:14 UTC+1 · **Duration**: 8 min

### Phase 6: Proof, shared docs and release notes
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Started**: 2026-12-26 15:28:00 UTC+1 · **Phase Completed**: 2026-12-26 15:37:14 UTC+1

- [x] 6.0 Prove that it works and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md`, `backend/tests/docs/AGENTS.MD` - backend tests
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md`, `infra/docs/deployment.md` - local stack, releases
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - how staff change legal pages
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md`, `guide/FRONTEND_DESIGN_SYSTEM.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/member-profiles/design.md` - sections 7.9, 7.10, 8 and 9
    - `AGENTS.md` - project-wide context
  - **Parallel Group H** (after Phases 1 to 5 complete):
    - [x] 6.1 Write `tests/e2e/member-profiles.spec.ts`.
      - Without Django (runs in CI): a profile link asks signed-out visitors to log in and keeps the address; `/notifications` goes to the login page.
      - With `E2E_DJANGO_MANAGE`: two members follow a private profile, accept, invite from the lobby, open the invite, play, and see the quiz on the profile once it is turned on. Then block. Also: a member under 18 cannot go public, and registering under 13 is refused.
      - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
    - [x] 6.2 Measure speed with a script outside the repository, against local production builds and PostgreSQL. Targets in design 8: 500 tabs asking for the count, 95% under 200 ms; a profile with 1,000 completed attempts under 500 ms. Look at the queries first if it misses. Record the machine and the numbers. A local result does not prove the server copes, so give the maintainer the command to repeat it on a copy of production.
      - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
    - [x] 6.3 Update the shared docs: `docs/features.md`, `docs/architecture.md`, `docs/AGENTS.MD`, `AGENTS.md` (apps, key concepts, recent changes, links), and the guide (follow button, member row, bell, recipes for a profile and notifications).
      - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
    - [x] 6.4 Draft the texts for the privacy policy (FR-53) and the Terms (FR-60) in the completion summary. The site owner approves them and staff publish them in `/cms/`. **Do not publish them.** A new Terms version makes every user accept again; say so.
      - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
  - [x] 6.5 Go through design 7.9 on a fresh local stack (after Parallel Group H). If the maintainer's stack is running, use separate ports and a separate database.
    - With a short token lifetime and two frontend copies, leave several tabs open with the bell while using the site. Nobody may be signed out.
    - Check both themes, keyboard only, a phone, and names of 100 characters.
    - Fix defects, then run every check again.
    - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
  - [x] 6.6 Update design.md with decisions made while building, and mark this list complete. Write down what must happen before release: both legal texts published, the parental consent ages checked by the site owner, and what a rollback does (design 7.2).
    - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min
  - [x] 6.7 Write `docs/tasks/TASK-6.0-MEMBER-PROFILES-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-26 15:28:00 UTC+1 · **Completed**: 2026-12-26 15:37:14 UTC+1 · **Duration**: 9 min

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-5 (who has a page) | 1.2, 2.1, 2.2, 2.4 |
| FR-6 to FR-10 (profile page) | 2.2, 2.8, 4.2, 4.3 |
| FR-11 to FR-15 (quizzes) | 2.7, 2.8, 4.2, 4.3 |
| FR-16 to FR-21 (following) | 2.4, 2.8, 4.1, 4.4, 4.5 |
| FR-22 to FR-25 (lists) | 2.2, 4.3, 4.4 |
| FR-26 to FR-28 (search) | 2.2, 2.8, 5.4 |
| FR-29 (after a game) | 3.3, 5.3 |
| FR-30 to FR-34 (invites) | 3.2, 5.3 |
| FR-35 to FR-42 (notifications) | 2.3, 3.1, 5.1, 5.2, 5.3 |
| FR-43 to FR-45 (privacy page) | 2.4, 2.8, 4.4 |
| FR-46 to FR-48 (blocking) | 2.5, 4.2, 4.4 |
| FR-49 to FR-51 (reports) | 2.6, 4.2 |
| FR-52 (old endpoint) | 2.9 |
| FR-53, FR-60 (legal texts) | 6.4, 6.6 |
| FR-54 to FR-56, FR-58 (date of birth) | 1.1, 1.3 to 1.7 |
| FR-57 (private under 18) | 1.1, 2.4, 4.4 |
| FR-59 (usernames) | 1.2, 1.4 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `npm run build`, `npm run test:e2e`), the PostgreSQL tests in 3.4 pass, and 6.5 has gone through design 7.9 without open defects. Release also needs the steps in 6.6.
