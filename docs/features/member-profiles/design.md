# Member Profiles, Following and Notifications Design

**Feature directory**: `docs/features/member-profiles/`
**Status**: Built, not released. See "Needed before release" in section 9.
**Last Updated**: 2026-12-26
**Scope**: new `backend/apps/members/` and `backend/apps/notifications/`; changes in
`apps/profiles`, `apps/users`, `apps/quizzes`; new `frontend/src/app/members/` and
`frontend/src/app/notifications/`; changes in registration, the account area, search, header and games

## 1. Introduction / Overview

**Context.** Members can play a quiz live with up to five others, but the only way to
invite someone is to send a link or code outside AfroUrban. Members cannot see or find
each other. Every account already has a `Profile` (name, bio, picture), but no page shows
it to anyone else, and the API returns it, with the person's age, to any signed-in user.

This feature gives each regular member a profile page, lets members follow each other, and
lets a host invite followers to a game from inside the site. Members decide whether their
profile is private, and which parts of it others can see. A notifications page and a count
in the header tell people about invites and followers.

### Decisions made with the product owner (2026-12-26)

| Question | Decision |
| --- | --- |
| Private profile | Others see only name and picture, and can ask to follow. Approved followers see the parts that are turned on. Existing followers stay. |
| Who can invite whom | You can be invited only by people you follow. Links and codes still work for everyone. |
| Defaults | Profile public for adults. All four parts off until the member turns them on. |
| Minimum age | 13. Nobody younger can have an account. |
| Under 18 | The profile is always private and cannot be made public. |
| Usernames | Every user must have a real username. There are no accounts in production, so nothing old needs support there. |
| Reports | Kept until the reported account is deleted. |
| Finding people | Search by username or display name, from game results, and from lists on profiles. |
| Quiz details | One row for each quiz: title, best score, last played. Games also show best place. Other players are never named. |
| Audience | Signed-in users only. |
| Safety | Remove a follower, block, and report to staff. |
| Notifications | On the site only. For quiz invites, follow requests, accepted requests and new followers. |

### Terms used in this document

| Term | Meaning |
| --- | --- |
| Member | A regular user who has a profile page. See FR-1. |
| Part | One of the four things a member can show: solo quizzes, quizzes with others, following, followers. |
| Follower of A | Someone whose follow of A is accepted. A pending request is not a follower. |
| Private | A profile where new followers need approval. Chosen by the member, or fixed by FR-57. |
| Block | Two people no longer see or reach each other through profiles. |

## 2. Goals

1. Every member has a page at `/members/<username>`.
2. A member can follow another in one press from a profile, search or game results.
3. A host can invite a follower from the lobby without leaving the site.
4. Nothing about a member's quizzes or connections is shown before they turn it on.
5. A private profile shows only name, username and picture to people who are not approved,
   in the page **and** in every API response.
6. No email address, user ID, age, phone number or date of birth is shown to others.
7. A member can stop unwanted contact alone, without waiting for staff.
8. Nobody under 13 can register, and nobody under 18 can have a public profile.
9. No new server type or outside service is needed.

## 3. User Stories

- As a member, I want a profile page so that people I play with can recognise me.
- As a member, I want to choose which parts others see.
- As a member, I want a private profile so that I decide who follows me.
- As a private member, I want to accept or decline requests.
- As a player, I want to follow the people I just played with so that we can play again.
- As a host, I want to invite my followers so that I do not need another app.
- As an invited member, I want to see the invite and go to the game in one press.
- As a member, I want to find a friend by name or username.
- As a member, I want to block or report someone who bothers me.
- As a member under 18, I want strangers to need my approval without having to set anything up.
- As staff, I want to see reported profiles so that I can act on them.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Who has a profile page

- **FR-1** A user is a member when the account is active, the email is verified, and the user
  is not staff or superuser.
- **FR-2** Anyone else has no profile page. They are not in search or lists, and cannot be
  followed or invited. Their address is `404`, the same as an unknown username.
- **FR-3** Every user has a username that is not an email address (FR-59), so every member has an
  address.
- **FR-4** Staff can open profiles as any signed-in user does, with no extra access. They cannot
  follow or invite (`409 no_member_profile`).
- **FR-5** The name shown is the display name, or the username when the display name is empty
  or contains `@`. The username is shown below it.

### 4.2 The profile page

- **FR-6** `/members/<username>` ignores case. Signed-out visitors see "Log in to see this
  profile", which is the same whether or not the username exists.
- **FR-7** What each viewer sees:

| | The member | Approved follower | Someone else, public | Someone else, private |
| --- | --- | --- | --- | --- |
| Name, username, picture | Yes | Yes | Yes | Yes |
| Bio | Yes | Yes | Yes | No |
| Parts that are on | Yes | Yes | Yes | No |
| Parts that are off | Yes, marked "Only you see this" | No | No | No |

- **FR-8** A part that is on but empty says so ("No quizzes yet"). A part that is off is left
  out without a remark. If the viewer sees no part at all, the page says "Amara has not chosen to show anything yet."
  For a private profile it says "This profile is private. Ask to follow to see more."
- **FR-9** The page shows up to 5 items of each part, and "See all" for the rest, 20 to a page.
- **FR-10** The member sees "Edit profile", "Choose what people see" and "Copy link" on their
  own page. The account page links to it.

### 4.3 Quizzes on a profile

- **FR-11** "Quizzes played alone" has one row for each quiz with a completed solo attempt:
  title, best score ("8 of 10") and the date it was last played. Most recently played first.
- **FR-12** "Quizzes played with others" does the same for completed attempts in games, and adds
  the best place with the number of players who finished, such as "Best place: 1st of 4 players".
- **FR-13** The best score is the highest share of right answers; if equal, the latest. The best
  place is the lowest number; if equal, the game with most players. They may come from
  different games.
- **FR-14** Quizzes that are not published are left out. So are unfinished attempts and games the
  member left.
- **FR-15** A row links to the quiz's page. **It never contains an attempt ID, a game code, other
  players' names or any answers.**

### 4.4 Following

- **FR-16** Following a public profile takes effect at once. Following a private one creates a
  request. Doing either twice changes nothing and succeeds.
- **FR-17** The button says "Follow", "Ask to follow", "Requested" or "Following". "Requested"
  withdraws the request. "Following" stops following; for a private profile it first says
  that they will need to ask again.
- **FR-18** A private member accepts or declines requests on `/account/followers`. The asker is
  told only about acceptance. After a decline the button says "Ask to follow" again.
- **FR-19** A member can remove a follower, who is not told. On a public profile that person can
  follow again, so the page also offers "Block".
- **FR-20** (For members of 18 and over.) Changing from public to private keeps all followers, and
  the page says how many there are with a link to review them. Changing from private to public
  accepts all waiting requests; the page says so before saving.
- **FR-21** Nobody can follow themselves (`400`).

### 4.5 Lists of people

- **FR-22** The following and followers lists show name, username, picture and a follow button.
- **FR-23** **A private member is left out of other people's lists**, unless the viewer is that
  member, their approved follower, or the owner of the list. People blocked in either
  direction are left out too.
- **FR-24** Any count on a page is the number of people this viewer can see in the list, so it
  does not reveal hidden people.
- **FR-25** A public member can still appear in lists of others, even with their own lists off. The
  privacy page says this.

### 4.6 Finding people

- **FR-26** `/search` gets a fourth type, "People". It needs words of at least 2 characters. With
  a place or date it is left out, and the note says why.
- **FR-27** Every word must match the start of the username or of a word in the display name. **Emails
  are never searched.** Order: exact username, people you follow, then by name.
- **FR-28** Private members can be found, with name, username and picture. There is no list of all
  members.
- **FR-29** After a game, the results page has "Follow the people you played with" below the
  ranking. It leaves out the viewer, former players, people without a profile page and
  anyone blocked.

### 4.7 Inviting to a game

- **FR-30** In the lobby the host sees "Invite followers" beside the link buttons. It opens a list
  of the host's followers with a search field, and an "Invite" button in each row. Rows
  say "Invited" or "In the game" when that is so.
- **FR-31** Only the host can invite, only in the lobby, and only people who follow the host at
  that moment. Otherwise: `403 not_host`, `409 game_not_in_lobby`, `409 not_a_follower`.
  Inviting twice changes nothing and succeeds.
- **FR-32** One game can have at most 20 invites (`409 too_many_invites`). Someone the host removed
  from the game cannot be invited to it (`409 removed_from_game`).
- **FR-33** An invite does not hold a seat and never joins by itself. It leads to the existing join
  page, where the usual rules and notices apply.
- **FR-34** The list explains itself: "You can invite people who follow you." With no followers it
  says so and keeps the link and code as the way on.

### 4.8 Notifications

- **FR-35** The header shows a bell for signed-in users with the number of unread notifications, or
  "9+". Its label says it in words: "Notifications, 3 unread".
- **FR-36** `/notifications` lists them newest first, 20 to a page:

| Kind | Text | Action |
| --- | --- | --- |
| Quiz invite | "Amara invites you to play Highlife legends" | "Go to the game" while it can be joined, else "This game has started" or "This game is over" |
| Follow request | "Kwame asks to follow you" | Accept, Decline |
| Request accepted | "Amara accepted your request" | See profile |
| New follower | "Kwame follows you" | Follow back |

- **FR-37** A notification is shown and counted only while it is true. It disappears when the
  follow, request or account behind it is gone, or either person blocks the other.
- **FR-38** Opening the page marks what it shows as read. Ones that arrive later stay unread.
- **FR-39** Following, stopping and following again gives at most one notification in 24 hours for
  each pair of people and kind.
- **FR-40** The count updates about once a minute while the tab is visible, and when the user
  moves to another page. It does not update on game pages.
- **FR-41** Notifications are deleted after 90 days.
- **FR-42** The lobby tells the host: "They see your invite on AfroUrban. Send the link too if they
  are not here now."

### 4.9 Privacy settings

- **FR-43** `/account/privacy` has "Private profile" and four checkboxes, one for each part, saved
  together. A line says who sees the parts: everyone signed in, or approved followers.
- **FR-44** New members of 18 and over start public with all four off. Members under 18 start, and
  stay, private with all four off. They may turn parts on for their approved followers.
- **FR-45** The same page lists blocked people with "Unblock".

### 4.10 Blocking and reporting

- **FR-46** Blocking removes follows and requests in both directions, and unused invites between
  the two. From then on each gets `404` for the other's profile, does not see the
  other in search or lists, and cannot follow or invite them.
- **FR-47** The blocked person is not told. Unblocking does not bring follows back.
- **FR-48** Blocking does not affect games: two people can still join the same game by link, and see
  each other's names there. The confirmation says this. A host can remove a player.
- **FR-49** Any signed-in user who can open a profile can report it: name, picture, bio or something
  else, with an optional note of 500 characters. They cannot report themselves.
- **FR-50** A report stores the reason, note, reporter, time, and the name, username, bio and picture
  file name as they were. Reporting again while a report is open succeeds and changes
  nothing. The reported person is not told.
- **FR-51** Staff see reports in the Django admin as they do name reports: open ones first, a link to
  the profile, and "Mark as handled". Reports change nothing by themselves.

### 4.11 The existing profile endpoint

- **FR-52** `GET /api/v1/profiles/<user_id>/` follows the same rules, or it would be a way around
  them. For others, `404` under FR-2 and FR-46, and `bio` empty when FR-7 hides it. `age` is
  always null and `age_verified` false for others. Field names do not change.

### 4.12 Privacy policy

- **FR-53** Before release the privacy policy covers profiles, following, invites, notifications,
  blocks and reports, with how long they are kept. Staff edit it at `/cms/`. The site
  owner approves the wording. Reports are kept until the reported account is deleted.

### 4.13 Age and usernames

- **FR-54** Registration asks for the date of birth, and it is required. The page says why: "You must
  be at least 13. We never show your date of birth to others."
- **FR-55** Someone under 13 cannot register. The answer is `400` on that field: "You must be at least
  13 to have an account." Nothing from the form is saved or logged.
- **FR-56** After registration a member cannot change their date of birth. Otherwise one edit would
  undo FR-57. The profile page shows it with "Contact us if this is wrong", and staff can
  correct it in the Django admin.
- **FR-57** A member under 18 always has a private profile. The switch on `/account/privacy` is shown
  as on and cannot be changed, with "Profiles are private until you are 18." The API
  refuses with `409 private_until_18`.
- **FR-58** On their 18th birthday nothing changes by itself. The profile stays private, and the member
  can now change it. An account without a date of birth counts as under 18. Its owner can
  add the date once, on the profile page, and FR-55 applies.
- **FR-59** Every way of creating an account needs a valid username: registration, passkey
  registration, the Django admin and the superuser command. The database refuses a username
  that contains `@`.
- **FR-60** The Terms of Service state the minimum age before release. Staff edit them at `/cms/`, and the
  site owner approves the wording.

## 5. Non-Goals (Out of Scope)

- Email, browser push and phone notifications, and settings for each kind.
- Messages, comments, likes, an activity feed and suggestions of people to follow.
- Profiles for visitors who are not signed in, or in search engines.
- Inviting from a profile page, inviting before a game exists, and guests inviting others.
- Declining an invite. The invited person can ignore it, or stop following the host.
- Showing single plays, answers, or who someone played with.
- Following businesses or event hosts.
- Hiding a public member from search, or from the lists of people they follow.
- Redirects from an old username. A freed username can be taken by someone else.
- Checking a date of birth against documents, or asking for a parent's consent. The date is what
  the person says it is.
- Profile pages for staff. Automatic filters for names, bios or pictures.

## 6. Design Considerations

Follow the three files in `guide/`: shared tokens, square corners, round pictures for people,
one gold main action, sentence case, both themes.

### 6.1 Pages

| Address | Recipe | What it shows |
| --- | --- | --- |
| `/members/[username]` | Detail page | `IdentityHeader`, follow button, bio, parts |
| `/members/[username]/quizzes?kind=solo` or `together` | List page | All quizzes of one kind |
| `/members/[username]/following`, `/followers` | List page | People |
| `/notifications` | List page | FR-36 |
| `/account/followers` | Account page | Requests, followers, following |
| `/account/privacy` | Account page | FR-43 and FR-45 |

"Followers" and "Privacy" join `accountSections`. Both are hidden for staff.

### 6.2 Details

- Quizzes on a profile are `rows` with a topic mark, as in "Your results" on a quiz's page, not
  `QuizBlocks`: in a cloth, width means the number of questions.
- On a profile the gold button is "Follow", or on one's own page "Edit profile". In lists, follow
  buttons are `btn btn-line`.
- "Block" and "Report" sit behind one "More" button, as "Manage" does in the lobby. Each says
  what it does before the person goes ahead.
- Follow buttons after a game are in their own list. The guide keeps buttons out of ranking rows.
- Names go through `displayFontClass()`. They can be 100 characters, so they wrap.

### 6.3 Accessibility

- The bell is a link, not a menu. A changed count is not announced.
- A follow button names the person for screen readers ("Follow Amara Okafor") and its result is
  announced through a polite live region. Focus stays on the button.
- After accepting, declining, removing or unblocking, focus moves to the list's heading.
- "Unread" and "Requested" are words, never only a colour.

## 7. Technical Considerations

### 7.1 Where the code goes

| App | Owns |
| --- | --- |
| `apps/profiles` | The new settings fields, and `member_name()` |
| `apps/members` (new) | Follows, blocks, reports, who sees what, member endpoints |
| `apps/notifications` (new) | Notifications, their endpoints and the cleanup task |
| `apps/quizzes` | Game invites, and the selector for quizzes on a profile |

To avoid circular imports: services and selectors in `quizzes` may import from `members` and
`notifications`. Services and selectors in `members` and `notifications` must not import from
`quizzes`. Only `members/apis.py` may, for the quiz lists. `notifications` stores a game
through the lazy reference `"quizzes.QuizGame"`.

Move the rule in `user_game_name()` (`quizzes/game_selectors.py`) to `profiles/names.py`, and use
it in both places. Its behaviour in games must not change. It still skips display names with `@`.

### 7.2 Data model

**`Profile`** gets `is_private`, `show_solo_quizzes`, `show_group_quizzes`, `show_following` and
`show_followers`: booleans, `default=False` **and** `db_default=False`. Do not use the
`preferences` JSON: the client can write anything to it, and these fields must be reliable.

Privacy in force is not only the stored `is_private`. It is `is_private`, **or** no date of birth,
**or** under 18. Registration stores `is_private=True` for people under 18, so that turning 18
opens nothing. Put the rule in one place in `profiles/selectors.py`, as a function for one profile
and as a queryset annotation, and use nothing else to decide. Reading the date each time also
covers a date that staff correct later. A test must check that both forms agree with `Profile.age`,
including for people born on 29 February.

**`CustomUser`**: a check constraint that `username` does not contain `@`. First, in the same
migration, rename any such username to `member_<id>`, with a suffix if that is taken. Production
has no accounts, so this is for local databases.

**`members.Follow`**: `follower`, `followed` (FKs, `CASCADE`), `status` (`requested`,
`accepted`), `created_at`, `accepted_at`. Unique on the pair, and a check that they differ.
Indexes on (`followed`, `status`, `-created_at`) and (`follower`, `status`, `-created_at`).

**`members.Block`**: `blocker`, `blocked` (FKs, `CASCADE`), `created_at`. Unique on the pair, and a
check that they differ.

**`members.ProfileReport`**: `reported_user` (`CASCADE`), `reported_by` (`SET_NULL`), `reason`,
`note`, the four copied values from FR-50, `created_at`, `handled_at`, `handled_by`. Unique on
(`reported_user`, `reported_by`) while `handled_at` is null.

**`quizzes.QuizGameInvite`**: `game`, `user` (`CASCADE`), `created_at`. Unique on the pair. The
inviter is always the game's host.

**`notifications.Notification`**: `recipient`, `actor` (`CASCADE`), `kind`, `game` (nullable,
`CASCADE`), `created_at`, `read_at`. Index on (`recipient`, `-created_at`), and one limited to
`read_at IS NULL`.

**Migrations.** Releases are blue/green, so the previous release runs against the new schema.
It inserts `Profile` rows without the new columns, which is why `db_default` is required. It also
registers people without a date of birth, so that column stays nullable and FR-58 covers them.
After a rollback, the old code cannot delete a user who has rows in the new tables, so that
account's purge fails until the release goes forward again. Other accounts are not affected.

### 7.3 One place decides who sees what

Put the rules in `members/selectors.py`. No view or serializer may repeat them.

- `member_queryset()`: FR-1.
- `members_visible_to(viewer)`: FR-1 without anyone blocked in either direction. Search, lists,
  game results and the old endpoint all start from it.
- `member_access(viewer, member)`: returns whether the viewer sees the bio and each part, and
  the state of the follow (`none`, `requested`, `following`, `self`).
- `member_list_for(viewer, member, direction)`: FR-22 to FR-24.

A part that is hidden is `null` in the API, and its own endpoint answers `404`. The frontend
never receives data that it must hide.

### 7.4 Writes

- Follow, accept, block and privacy changes first lock the `Profile` rows involved, in order of
  user ID, with `select_for_update`. Without this, a block and a follow at the same moment
  could both succeed. SQLite ignores row locks, so test this on PostgreSQL.
- `notification_create` is called inside the same transaction as its cause. It does nothing if
  the same recipient, actor and kind had one in the last 24 hours. For invites it also
  compares the game, so each new game gives a new notification.
- Do not delete notifications when a follow ends. The list and the count filter them with
  `Exists(...)` (FR-37). Both must use the same selector.
- Inviting uses `game_id_for_code`, `lock_game` and `game_require_host`, like other host actions.
- `notifications.delete_old` runs daily through `CELERY_BEAT_SCHEDULE`.
- Log outcomes with IDs only. Never log names, notes, search words or codes of open games.

### 7.5 API

All routes need a signed-in user and are under `/api/v1/`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `members/?search=` | Find people |
| GET | `members/<username>/` | Profile as this viewer may see it, with the first 5 of each part |
| GET | `members/<username>/quizzes/?kind=` | `solo` or `together` |
| GET | `members/<username>/following/`, `followers/` | Lists |
| POST, DELETE | `members/<username>/follow/` | Follow or ask; stop or withdraw |
| POST, DELETE | `members/<username>/block/` | Block, unblock |
| POST | `members/<username>/report/` | `reason`, `note` |
| GET, PATCH | `members/me/privacy/` | The five settings, with counts of followers and requests |
| GET | `members/me/requests/`, `members/me/blocked/` | Own lists |
| POST | `members/me/requests/<username>/accept/`, `decline/` | Answer a request |
| DELETE | `members/me/followers/<username>/` | Remove a follower |
| GET | `quizzes/games/<code>/invitees/?search=` | Followers with `can_invite`, `invited` or `in_game` |
| POST | `quizzes/games/<code>/invites/` | `username` |
| GET | `notifications/` | List |
| GET | `notifications/unread-count/` | `{"count": 3}` |
| POST | `notifications/read/` | `up_to_id`: marks this one and older ones |

`me` cannot be a username, because usernames have at least 3 characters. List the `me/` routes
first. Unblocking works although the profile itself is `404`.

A profile that a stranger sees:

```json
{
  "username": "amara", "name": "Amara Okafor", "avatar": null,
  "is_private": true, "follow_state": "none", "bio": null,
  "solo_quizzes": null, "group_quizzes": null, "following": null, "followers": null
}
```

Responses use usernames, **never user IDs**. In a finished game, each result gains a nullable
`member` with `username` and `follow_state`. This replaces the rule in the multiplayer design
that no response contains a username. It applies only after the game, only for people in
`members_visible_to(viewer)`. Emails and user IDs stay out.

Lists use the existing `count`, `next`, `previous`, `results` shape. New throttle scopes for
each user: `member_search` 60 a minute, `member_follow` 60 an hour, `quiz_game_invite` 60 an
hour, `profile_report` 10 an hour.

**Quizzes on a profile.** Group the completed attempts by quiz for the order and the page, with
`Max("ended_at")`. Then load the attempts of the 20 quizzes on that page and work out the best
in Python. This keeps the query simple and its cost limited.

**Accounts.** `POST auth/register/` gains a required `date_of_birth`. `POST
auth/passkey/register/options/` gains required `username` and `date_of_birth`, stored with the
challenge and checked again on completion. It saves the email as the username today. The page does
not use it yet, but the endpoint is reachable. `PATCH profiles/me/` refuses to change a date that is
set (`409 date_of_birth_locked`). Sending the same date again is not an error.

`create_user` falls back to the email when no username is given: make it raise instead. Add
`username` to `REQUIRED_FIELDS`, so `createsuperuser` asks for it. `backend/docker/start` runs that
command without questions, so it also needs `DJANGO_SUPERUSER_USERNAME` in the env templates.

### 7.6 The header count must not refresh the login

Django's refresh tokens work once. Production has two frontend copies that do not share a
refreshed token (`refreshTokens` in `frontend/src/lib/auth/django.ts`). A background request
that refreshes at the same time as a page load could sign the user out. So:

- The bell asks the route handler `app/api/notifications/count/route.ts`.
- Exclude that path from the `matcher` in `src/proxy.ts`, because the proxy refreshes.
- Read the token with a new `peekDjangoAccessToken()` in `lib/auth/session-token.ts`. It returns
  the token only while it is valid and **never** calls `refreshTokens`.
- Without a valid token the route answers `204` and the bell keeps its last number. The next
  page load refreshes the login as usual.
- Do not use `djangoGet` in this route: it may refresh or redirect.
- Stop asking on `/quizzes/games/`, while the tab is hidden, and when signed out.

### 7.7 Other frontend changes

- Pages are server components that use `djangoGet`. Writes are server actions with Zod checks.
- `components/members/`: `FollowButton`, `MemberRow` and `CopyLink`. Reuse `IdentityHeader`, `ListPage`,
  `ListSignIn`, `EmptyPage`, `FormMessage`, `ConfirmAction` and `publicMediaUrl`.
- **In games, one request at a time still applies.** Loading and searching followers, inviting,
  and following after a game must go through the queue in `GameSyncer`. `run()` only carries
  game states, so add a `load()` method that uses the same queue and returns other data.
  Search followers when the form is sent, not on each key.
- Add `people` to `SEARCH_TYPES`, `searchableTypes`, `TYPE_NAMES`, `loadResults` and
  `ResultSections`, and to the texts that list what search finds.
- Add `/notifications` to `authRoutePrefixes`. Do not add `/members`: it shows `ListSignIn`, so a
  shared link has a preview.
- Add share entries. The one for a profile is general and names nobody. Profile pages are not
  indexed by search engines.
- Mark notifications as read from a small client component after the page appears, not while a
  server component renders. Next.js may load links in advance, which must not mark anything.

### 7.8 Files changed most

| File | Change |
| --- | --- |
| `backend/apps/profiles/models.py`, `apis.py`, `serializers.py`, `admin.py` | 7.2 and FR-52 |
| `backend/apps/users/models.py`, `managers.py`, `services.py`, `serializers.py`, `docker/start` | FR-54 to FR-59 |
| `frontend/src/app/registration/`, `app/account/profile/` | Date of birth: asked once, then read-only |
| `backend/apps/quizzes/models.py`, `game_selectors.py`, `game_serializers.py`, new `game_invites.py` | FR-29 to FR-34 |
| `backend/apps/quizzes/selectors.py` | FR-11 to FR-14 |
| `backend/config/settings/base.py`, `config/urls.py` | Apps, throttles, daily task, logging, routes |
| `backend/apps/users/seeds.py` | Dates of birth, and accounts that follow each other: one private, one under 18 |
| `frontend/src/proxy.ts`, `components/site-navigation.tsx`, `lib/auth/session-token.ts` | The bell |
| `frontend/src/app/quizzes/games/_components/GameLobby.tsx`, `GameResults.tsx`, `_lib/game-syncer.ts` | Inviting and following |
| `frontend/src/app/account/_lib/sections.ts`, `app/search/` | New sections and people |

### 7.9 Verification

- **Backend** (`task test:backend`, `task lint:backend`, `task typecheck:backend`): each FR and
  error code. Test FR-7 as a table: every viewer, public and private, each part on and off.
- **No leaks:** for every new endpoint and the old one, no response to others contains an email,
  user ID, age, phone number, date of birth, attempt ID or game code. The one exception is
  the code in an invite sent to its recipient. Include a display name that is an email address.
- **Age:** the day before and the day of the 13th and 18th birthdays, 29 February, no date, and a
  member under 18 who sends `is_private: false` straight to the API.
- **Hidden people:** a private member is absent from another's list and its count.
- **PostgreSQL:** simultaneous follow and block never leave a follow. Double follows and
  invites create one row.
- **Migration:** with the new schema, the previous release can still register a user.
- **Frontend** (`npm run lint`, `typecheck`, `test`, `build`): button states, search, the bell's
  timing with fake timers, and that the count route never refreshes a token.
- **Playwright:** with two members, follow a private profile, accept, invite from the lobby, open the
  invite, play, and see the quiz on the profile once it is turned on. Then block.
- **By hand:** both themes, keyboard only, a phone, and names of 100 characters.

### 7.10 Documentation to update

`docs/features.md`, `docs/architecture.md`, `AGENTS.md`, docs for the two new apps, the users,
profiles, quizzes and registration docs, `infra/docs/deployment.md` and `infra/docs/setup.md`
(superuser command), `backend/docs/api/`, the account, search and games route docs, the three guide
files, and the multiplayer design where 4.7 and 7.5 above change it.

### 7.11 Suggested order of work

1. Date of birth and usernames at registration.
2. Settings, follows, blocks, reports and access rules, with the old endpoint fixed.
3. Profile pages, privacy page, followers page and quiz lists.
4. Notifications and the bell.
5. Game invites and following after a game.
6. People in search, and documentation.

Step 1 comes first so that no member account is ever created without an age.

### 7.12 Found while planning

Checked against the code on 2026-12-26, before building.

1. **The test factory uses email addresses as usernames.** `UserFactory` sets `username` to the email, so the new database rule would break most backend tests. Change the factory in the same task as the rule (1.2). Four existing tests also save such a username.
2. **The Django admin cannot set a username.** Its "add user" form asks only for an email, and works today because the manager copies the email. The form needs a username field.
3. **An account without a date of birth would open by itself.** Its stored `is_private` is false, so adding an adult date would make the profile public at once. The same happens when staff correct a date. Whenever a date is set or changed, also store `is_private = True` if the profile was private in force before, or is afterwards.
4. **29 February.** "18 years before today" does not exist when today is 29 February, and `date.replace` raises an error. Use 28 February then.
5. **Under 13 must be refused before anything is logged.** The username check logs the username. Check the date in the field's own validator, which runs first.
6. **Search must skip display names that contain `@`.** Such names are never shown. Matching them would let someone test whether an email address has an account.
7. **Invites to old lobbies.** A lobby expires after 2 hours, but its row only changes when somebody opens it. `notifications/apis.py` must therefore ask `game_is_expired`. It may import from `quizzes`, as `members/apis.py` may.
8. **Removing a player must delete their invite.** Otherwise their notification still says "Go to the game".
9. **Blocking must delete invites, but `members` must not import `quizzes`.** Use the reverse relation: `user.quiz_game_invites.filter(...)`. For this reason all new tables are made together in 2.1.
10. **An invite and a block at the same moment** could leave an invite. Inviting must also lock both `Profile` rows, after the game.
11. **The signed-in username can be out of date**, for example after a change in another browser. The privacy endpoint also returns the username, and account pages use that one.
12. **The bell does not know that notifications were read.** The page sends a browser event, and the bell then asks again.

**Decided while building phase 1.** A profile that is not saved yet has no "private in force before":
otherwise every new adult would start private, against FR-44. The site has no contact page, so
"Contact us if this is wrong" is text without a link, as elsewhere.

**Decided while building the rest.**

- Accepting a request that was withdrawn answers `404`. Unblocking always answers `204`.
- Staff have no profile, so they cannot follow or block (`409`), and their notifications are empty. A follow from before someone became staff gives them nothing.
- A game that nobody has touched for 30 minutes counts as over in an invite.
- People are searched only with a word of at least 2 letters.
- `/notifications` does not use `ListPage`: the list has to stay on the page after its last request is answered.
- During a game the browser has one request open at a time. Inviting, following and the story image therefore wait their turn in the game's own queue.
- After a design review: "Following" always asks before it stops, "More" stands beside it, a person's page has no empty cover, a public profile has no "Requests" panel, and people come first in search when the words are someone's whole name or username.
- After a game, "Follow the people you played with" is left out for someone who already follows them all.

## 8. Success Metrics

Before release:

- With 500 visible tabs asking for the count, 95% of answers take less than 200 ms.
- A profile with 1,000 completed attempts opens in less than 500 ms on a copy of production.

In the first 60 days, measured from the database. The targets are starting points, since there is
no earlier data:

- At least 25% of members who finish a game follow someone.
- At least 30% of lobbies of hosts with followers have an invite.
- At least 40% of invited people join the game.
- At least 20% of members with a follower turn on one part of their profile.

## 9. Open Questions

None. The three questions from the first draft were answered on 2026-12-26: see FR-54 to FR-58
(age), FR-53 (privacy policy and keeping reports) and FR-59 (usernames).

**Needed before release, not before building** (drafts and the full list are in the [closeout summary](../../tasks/TASK-6.0-MEMBER-PROFILES-CLOSEOUT-COMPLETION-SUMMARY.md)): approved wording for the privacy policy (FR-53) and
the Terms (FR-60). The site owner should also check whether any country where people sign up asks for
a parent's consent above the age of 13. In the EU this age is set by each country, from 13 to 16.
