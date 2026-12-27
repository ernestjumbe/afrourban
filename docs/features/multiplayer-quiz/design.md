# Multiplayer Quiz Design

**Feature directory**: `docs/features/multiplayer-quiz/`
**Status**: Implemented on `feat/multiplayer-quiz`, not released
**Last Updated**: 2026-12-26
**Scope**: `backend/apps/quizzes/` and `frontend/src/app/quizzes/`

## 1. Introduction / Overview

**Context.** Quizzes on AfroUrban are played alone. A signed-in user starts a quiz,
answers one question at a time, and only they can see the result. Results cannot be
shared.

This feature lets a user play a quiz live with up to five other people. The host picks a
quiz, invites others with a link or a code, and starts when everyone is in. All players
see the same question at the same time. At the end they see a ranking, can share it as a
story image, and can each review their own answers.

### Decisions made with the product owner (2026-12-26)

| Question | Decision |
| --- | --- |
| Pace | Together, in step: everyone gets the same question at the same time. |
| Scoring | Number of right answers. Total answer time breaks ties. |
| Invites | A private link and a short code. No friends list or username invites. (Hosts can invite followers since [member profiles](../member-profiles/design.md).) |
| Story image | Shows every player's name and score. The lobby tells players this. |
| Time limit | At most 25 seconds for each question in a game. Solo quizzes do not change. |
| Offensive names | The host can report a player's name to staff. |
| Privacy policy | It must cover names and scores in games before release. |

### Terms used in this document

| Term | Meaning |
| --- | --- |
| Game | One multiplayer round of one quiz. `QuizGame` in code. |
| Host | The player who created the game. The host also plays and counts toward the six. |
| Lobby | The waiting page before the game starts. |
| Code | Six characters that identify a game, such as `K7MPQ4`. The link contains it. |
| Attempt | The existing record of one user's run through a quiz (`QuizAttempt`). |
| Sync | The repeated request a player's browser makes to learn the state of the game. |
| Away | A player whose browser has not synced for 15 seconds. |

## 2. Goals

1. A signed-in user can host any published quiz and play it with 1 to 5 others.
2. A game never has more than 6 players, including when several join at once.
3. All players get the same questions, in the same order, at the same time.
4. Nobody can learn a question early, or a right answer before the game ends.
5. Every player who finishes sees the ranking and their own reviewed answers.
6. Every player who finishes can share or save a 1080 by 1920 image of the ranking.
7. Solo quizzes work exactly as they do now.
8. No new service, server type or background job is needed.

## 3. User Stories

- As a host, I want to turn a quiz into a game so that I can play it with friends.
- As a host, I want to send a link or read out a code so that people can join from
  another place or the same room.
- As a host, I want to see who has joined so that I know when to start.
- As a host, I want to remove someone from the lobby so that a stranger cannot stay.
- As a host, I want to report an offensive name so that staff can deal with it.
- As an invited person, I want to see what I am joining before I join.
- As a player, I want the same questions and time as everyone else so that it is fair.
- As a player who loses connection, I want to come back and carry on.
- As a player, I want to see who won and share it as a story.
- As a player, I want to see what I got wrong so that I can learn from it.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Creating a game

- **FR-1** The page of a published quiz has a "Play with others" button beside the solo
  button for signed-in users. Signed-out users log in first and return to the quiz.
- **FR-2** Creating a game puts the host in its lobby as the first player. If the quiz is
  not published the response is `404`. If its pool is too small it is `409 quiz_unavailable`.
- **FR-3** Each game gets a unique random code of six characters from
  `ABCDEFGHJKMNPQRSTVWXYZ23456789`. It leaves out characters that look alike. Use
  Python's `secrets`, never `random`. Input ignores case, spaces and hyphens.
- **FR-4** A user can host one open lobby at a time. Creating another closes the first.
  Games already being played are not affected.

### 4.2 Inviting and joining

- **FR-5** The lobby shows the code in large type, a "Copy link" button, and a "Share
  link" button where the browser supports sharing.
- **FR-6** `/quizzes/join` has one field for the code. The quizzes page links to it.
- **FR-7** Opening a link never joins by itself. The page shows the quiz, the host's name
  and the number of players, with a "Join" button.
- **FR-8** Signed-out visitors see "Log in to join" and return to the game after login.
  Those without an account are told to open the link again after they sign up, because
  sign-up does not return people to where they came from.
- **FR-9** Joining is refused with `409` and one of these codes: `game_full`,
  `game_already_started`, `game_closed`. A removed player gets `403 removed_from_game`.
  Joining again when already in the lobby changes nothing and succeeds.
- **FR-10** An unknown code is `404`. Looking up and joining games is limited to 20
  requests a minute for each user, to stop code guessing.
- **FR-11** The join page and lobby say: "Everyone in this game sees your name and score,
  and can share them in an image." They show the name that will be used.

### 4.3 Names

- **FR-12** A player's name is the first of these that applies:
  1. their profile's `display_name`;
  2. their `username`, unless it contains `@`;
  3. `Player` and their seat number, such as `Player 3`.

  Step 2 matters because some older usernames are email addresses. **An email address must
  never be shown to other players.**
- **FR-13** If a player's account is deactivated or deleted, others see "Former player".
  The name is read when needed and never copied into the game. The score stays.

### 4.4 The lobby

- **FR-14** The lobby lists the players and updates within about 2 seconds. It marks the
  host and anyone who is away.
- **FR-15** The host can remove another player. That player cannot rejoin this game.
- **FR-16** A player can leave the lobby and join again. If the host leaves, the game
  closes and everyone is told.
- **FR-17** Only the host can start, and only with at least 2 players. Otherwise the
  response is `403 not_host` or `409 not_enough_players`. The host decides when everyone
  is in; the system does not know how many were invited.
- **FR-18** A lobby closes 2 hours after it was created. A game closes when no player has
  synced for 30 minutes. This is checked when someone next opens the game.

### 4.5 Playing

- **FR-19** Starting picks one random set of `question_count` active questions. Everyone
  gets the same set in the same order. If the quiz was unpublished or its pool became too
  small, starting is `409 quiz_unavailable`.
- **FR-20** The first question opens 5 seconds after the start. Each later question opens
  4 seconds after the previous one closes. Players see a countdown.
- **FR-21** During a countdown the response has no question text, choices or question ID.
- **FR-22** The time limit is the question's own limit or 25 seconds, whichever is
  shorter. A question with 15 seconds keeps 15; one with 60 seconds gets 25. The server
  sets the deadline. "Time limit" in this document means this value. The 25 comes from the
  setting `QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS`.
- **FR-23** A question closes when every player who is not away has answered, or at the
  deadline plus `QUIZZES_ANSWER_GRACE_SECONDS`, whichever is first.
- **FR-24** A player can answer each question once. A second answer is
  `409 already_answered`. An answer for any other question is `409 not_current_question`.
- **FR-25** Players see who has answered. They do not see any answer, whether it was right,
  or the scores so far.
- **FR-26** A player who reloads or reconnects continues with the current question.
  Questions that closed while they were gone count as timed out.
- **FR-27** If all players go away, the game stands still. When one returns, the open
  question closes and the next one opens after the countdown.
- **FR-28** A player can leave during play after confirming. Their attempt is abandoned,
  they cannot return, and nobody waits for them. If the host leaves, the game goes on. If
  everyone leaves, the game closes.

### 4.6 Results

- **FR-29** After the last question closes, all remaining attempts are completed in one
  transaction. Right answers become visible to every player at that moment.
- **FR-30** Ranking uses the number of right answers, highest first, then total answer
  time, lowest first. Equal in both means the same place (1, 2, 2, 4).
- **FR-31** Answer time runs from the moment the question opened to the moment the server
  received the answer. It is never more than the time limit. A question without an answer
  counts as the full limit. Total time is compared and shown in tenths of a second.
- **FR-32** Each row shows place, name, score such as "7 of 10", and total time. The
  player's own row is marked with the word "You". Players who left come last as "Left the
  game", with no score.
- **FR-33** Below the ranking each player sees their own answers, reviewed as in a solo
  quiz. **Nobody can see another player's answers.**
- **FR-34** The results stay available at the same link to players who finished. Someone
  who left sees that they left. Anyone else gets "This game has started" or "This game is
  over", without names or scores.
- **FR-35** A finished game counts in "Your results" and "Your best" on the quiz's page,
  marked "Played with others", and links to the game.

### 4.7 The story image

- **FR-36** Players who finished can get a 1080 by 1920 PNG with the logo, what happened
  ("Leo won our quiz"), the quiz title and facts, the ranking of up to 6 players with
  names and scores under the words "Final ranking" and "Right answers", the quiz's topic
  colour and pattern, the quiz's address, and "Play this quiz".
- **FR-37** All text stays out of the top 270 and bottom 380 pixels, where social apps
  place their own controls. The pattern fills those areas.
- **FR-38** The results page shows the image with two buttons. "Share image" opens the
  device's share sheet and appears only where the browser can share files. "Save image"
  is always there.
- **FR-39** The image does not contain the game's code or link.
- **FR-40** Only players who finished can load it. Others get `404`. It is sent with
  `Cache-Control: private, no-store`.
- **FR-41** **Player names must not be sent to another company to draw the image.** See 7.7.

### 4.8 Solo quizzes stay the same

- **FR-42** Playing in a game never abandons, changes or blocks a user's solo attempt.
- **FR-43** The solo endpoints for next question, answer and abandon refuse a game's
  attempt with `409 attempt_in_game`. Without this, a player could ask for later questions
  early.
- **FR-44** A game in progress does not make a quiz show "Not finished" or "Carry on", and
  game attempts do not affect which questions the next solo attempt gets.

### 4.9 Reporting a name

- **FR-45** The host can report another player's name in the lobby and on the results page,
  from "Manage" in that player's row, or "Report a name" below the ranking. The page first says what a report does. It is
  not offered during play, where it would cost the host answer time.
- **FR-46** A report stores the name as it was shown, the reported player, the host, the
  game and the time. Reporting the same player again in the same game changes nothing and
  succeeds.
- **FR-47** The host sees "Thank you. We will look at this name." The reported player is
  not told, and stays in the game. In the lobby the host can also remove them (FR-15).
- **FR-48** Staff see reports in the Django admin, newest first, with open ones easy to
  filter. They can mark a report as handled, and change the name on the player's profile.
  Reports do not change a name or block an account by themselves.
- **FR-49** Only the host can report. Others get `403 not_host`. The host cannot report
  themselves. "Former player" and "Player 3" style names have no report button.

### 4.10 Privacy policy

- **FR-50** Before release, the privacy policy says that players in a game see each
  other's names and scores, that any of them can share these in an image, and that a
  reported name is stored for staff to review. Staff edit the page in the CMS at `/cms/`.
  The site owner approves the wording.

## 5. Non-Goals (Out of Scope)

- Playing without an account, and native mobile apps. The site works in phone browsers.
- Friends lists, user search, username or email invites, and notifications.
- Public games, matchmaking, and watching without playing.
- Chat, reactions, teams, points for speed, and scores between questions.
- Leaderboards across games, and a "play again with the same group" button.
- Reports from players who are not the host, automatic name filters, and emails to staff
  about reports.
- Pausing a game, or passing the host role to someone else.
- Returning people to the invite after sign-up. FR-8 explains the workaround.
- A story image for solo results. The new image code should not rule it out.
- Posting directly to a social network. The device's share sheet does this.

## 6. Design Considerations

Follow `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md` and `guide/RECIPES.md`:
topic colours, square corners, one gold main action, plain words, both themes.

### 6.1 Pages

| Address | What it shows |
| --- | --- |
| `/quizzes/[quizId]` | Existing page, with "Play with others" added. |
| `/quizzes/join` | The code field. |
| `/quizzes/games/[code]` | One address for the whole game: join, lobby, play, results. |
| `/quizzes/games/[code]/story` | The PNG. |

### 6.2 States of the game page

| State | Main content | Main action |
| --- | --- | --- |
| Not joined | Quiz, host, players so far, the FR-11 notice | Join |
| Lobby, host | Code, link buttons, player list with "Manage" for each player (remove, report name) | Start (disabled below 2 players, with the reason) |
| Lobby, player | Player list, "Waiting for the host to start" | None. "Leave" is secondary |
| Countdown | "Question 3 of 10 in 4 seconds" | None |
| Question | Question, answers, time left, who has answered | Choose an answer |
| Answered | The chosen answer, "Waiting for Amina and Leo" | None |
| Results | Ranking, story image, "Report a name" for the host, own cloth and answers | Share image, or Save image |
| Closed | Why it closed | Back to the quiz |

The six places in the lobby are strips of a cloth: empty places are bare threads and a
joined player fills one. Each strip also has the name in text.

### 6.3 Two rules that need an exception in the guide

- The guide says the next clock never starts without the player. In a game it must. The
  countdown and FR-20 replace that rule for games only.
- Nothing slides or fades by itself when the state changes. The content is replaced.

### 6.4 Accessibility

- Move focus to the question heading when a question opens. Never move focus because
  another player joined or answered.
- Announce joins, "10 seconds left" and closing through a polite live region.
- "Away", "answered" and "You" are written out, never shown by colour alone.
- Player names can be 100 characters: wrap them on pages and shorten them in the image.

## 7. Technical Considerations

### 7.1 Live updates: short polling

Browsers ask for the state every 2 seconds in the lobby and every 1.5 seconds during play.

- **Why not WebSockets:** Django runs on Gunicorn's WSGI workers
  (`infra/swarm/app.stack.yml`). WebSockets would need an ASGI server, a channel layer and
  a way through the Next.js server.
- **Why not server-sent events:** each open stream would hold one of the few workers.
- **Load:** a full game makes about 4 requests a second. The success metric in section 8
  sets the load to test before release.

Each response has `phase_ends_in_ms`. The browser also syncs at that moment, so a question
appears when it opens instead of up to 1.5 seconds later. Use this duration, not the
device's clock, for countdowns.

**One request at a time.** The browser must never have two game requests open. An answer
waits for a sync in progress, and a sync is never cancelled. The reason is login:
Django's refresh tokens work once, and the cache that shares a refreshed token
(`refreshTokens` in `frontend/src/lib/auth/django.ts`) lives in one process, while
production runs two frontend copies. Two requests at once could sign a player out.

### 7.2 Data model

New models in `backend/apps/quizzes/models.py`:

**`QuizGame`**

| Field | Notes |
| --- | --- |
| `quiz` | FK, `PROTECT` |
| `host` | FK to user, `SET_NULL`, nullable |
| `code` | Unique, 6 characters |
| `status` | `lobby`, `playing`, `finished`, `closed` |
| `closed_reason` | Blank, `host_left`, `everyone_left`, `replaced` or `expired` |
| `total_questions` | Copied from the quiz at the start |
| `current_position` | Null in the lobby, then 1 and up |
| `opens_at`, `deadline_at` | For the current question |
| `created_at`, `started_at`, `ended_at`, `last_activity_at` | |

Partial unique constraint: one `lobby` game for each `host`.

**`QuizGamePlayer`**

| Field | Notes |
| --- | --- |
| `game` | FK, `CASCADE` |
| `user` | FK, `SET_NULL`, nullable (FR-13) |
| `seat` | 1 to 6, null after removal |
| `status` | `active`, `left`, `removed` |
| `last_seen_at` | Written at most every 5 seconds |
| `correct_count`, `answer_time_ms`, `place` | Set when the game finishes |
| `joined_at` | |

Constraints: unique (`game`, `user`); unique (`game`, `seat`); `seat` from 1 to 6. The seat
makes the database enforce the limit of 6, not only the code. Leaving the lobby deletes the
row and frees the seat. Removal keeps the row without a seat, so FR-15 can be checked.

**`QuizNameReport`**

| Field | Notes |
| --- | --- |
| `game` | FK, `CASCADE` |
| `reported_user` | FK to user, `CASCADE`, so the stored name goes when the account is purged |
| `reported_by` | FK to user, `SET_NULL`, nullable |
| `reported_name` | The name as shown when it was reported |
| `created_at`, `handled_at`, `handled_by` | `handled_at` is null while the report is open |

Unique constraint on (`game`, `reported_user`).

**Change to `QuizAttempt`:** add a nullable `game` FK (`PROTECT`). `null` means solo.
Replace `quizzes_attempt_one_in_progress` with the same rule limited to `game IS NULL`, and
add a unique constraint on (`user`, `game`).

At the start, one attempt with its `QuizAttemptQuestion` rows is created for each player,
all with the same questions and positions. So the review, history and deletion protection
already built for attempts work for games.

**Migration.** Releases are blue/green, so the previous release must work with the new
schema. A nullable column, new tables and a looser constraint are safe. After a rollback,
the old code could treat an unfinished game attempt as a solo one; this only affects games
being played at that moment.

### 7.3 How a game moves forward

There is no background job. The state is worked out from the stored times:

```text
now < opens_at                      countdown
opens_at <= now, not yet closed     question open
all present players answered,
or now > deadline_at + grace        close it: the next sync or answer does this
```

Put this in one service, `game_advance_if_due`, called by both sync and answer:

1. Read the game without a lock. If nothing is due, return.
2. In a transaction, lock the game row with `select_for_update` and check again.
3. Mark unanswered attempt questions at this position as `timed_out`.
4. If questions remain, raise `current_position`, set `opens_at` to now plus 4 seconds and
   `deadline_at` to `opens_at` plus the limit from FR-22, and copy the times to that position's
   attempt questions. Otherwise finish the game (FR-29 to FR-31).

One call closes at most one question. Join, start, remove, leave and answer also lock the
game row first. Always lock the game before attempts to avoid deadlocks. SQLite ignores
row locks, so test simultaneous joins and answers on PostgreSQL.

### 7.4 API

All routes need a signed-in user and are under `/api/v1/quizzes/`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `<quiz_id>/games/` | Create a game (`201`) |
| GET | `games/<code>/` | Preview for non-players; full state for players |
| POST | `games/<code>/join/` | Join |
| POST | `games/<code>/sync/` | Record presence, move the game on, return the state |
| POST | `games/<code>/start/` | Host only |
| POST | `games/<code>/answers/` | `question_id`, `choice_id` |
| POST | `games/<code>/leave/` | Leave the lobby or the game |
| POST | `games/<code>/players/<player_id>/remove/` | Host only, in the lobby |
| POST | `games/<code>/players/<player_id>/report-name/` | Host only, in the lobby or after the game |

Sync is a `POST` because it changes data. For anyone who is not a player, every action
except preview and join is `404`, the same as for an unknown code.

Example state while a question is open:

```json
{
  "code": "K7MPQ4",
  "status": "playing",
  "phase": "question",
  "phase_ends_in_ms": 11250,
  "quiz": {"id": 4, "title": "Highlife legends"},
  "position": 3,
  "total_questions": 10,
  "me": {"player_id": 12, "is_host": false, "has_answered": false, "attempt_id": 88},
  "players": [
    {"id": 11, "name": "Amina", "seat": 1, "is_host": true, "is_away": false, "has_answered": true}
  ],
  "question": {"id": 51, "text": "...", "time_limit_seconds": 20, "choices": []},
  "results": null
}
```

`results` has the ranking once the game is finished. The player's own review comes from the
existing `GET attempts/<id>/`, which gains a nullable `game_code`. No response contains a
user ID or email address of another player, and none contains a username before the end. In a
finished game each result has a nullable `member` with the username, so that players can follow
each other ([member profiles](../member-profiles/design.md), FR-29).

DRF has no throttling configured, so add a scoped, per-user throttle to preview and join
only (FR-10). Do not throttle sync.

### 7.5 Backend changes

| File | Change |
| --- | --- |
| `models.py`, new migration | Section 7.2 |
| `game_services.py`, `game_selectors.py` (new) | Game rules. `services.py` already has over 1,100 lines |
| `services.py` | Refuse game attempts (FR-43); limit solo lookups to `game IS NULL`; reuse `_attempt_complete` and `_answer_grace` |
| `selectors.py` | FR-44 in `quiz_list_with_progress` and `attempt_get_latest_for_user` |
| `serializers.py`, `apis.py`, `urls.py`, `admin.py` | New endpoints, `game_code`, read-only admin for games, and the report list with a "Mark as handled" action |
| `config/settings/base.py` | The throttle rate and `QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS` (default 25) |

Deleting a quiz that has games must stay `409 in_use`, and its message should mention games.
Log each outcome with `log_quiz_outcome`; do not log codes of open games or player names.

### 7.6 Frontend changes

- `app/quizzes/games/[code]/page.tsx`: a server component that loads the first state.
- `GameRoom.tsx`: the client component with the sync loop. Keep the loop in its own hook,
  `use-game-sync.ts`, so it can be tested with fake timers.
- `games/[code]/sync/route.ts`: a route handler, because server actions are queued and may
  refresh the page. On an expired login it returns `401` as JSON instead of a redirect.
  The browser then reloads the page, which leads to login and back.
- Server actions for create, join, start, answer, leave, remove and report.
- Sync at once when the tab becomes visible again. After a failed sync, keep the last
  state, show "Reconnecting…", and retry after 2, 4 and then every 8 seconds.
- Move `Countdown` out of `QuizPlayer.tsx` and `ReviewedQuestion` out of `QuizResult.tsx`
  so both modes share them. Reuse `QuizCloth`, `ChoiceLabel` and `FormMessage`.
- Opening `/quizzes/attempts/[id]` for a game attempt goes to the game page.
- Add entries to `lib/share/pages.ts`: "Join my quiz" for a game and one for the join
  page. The preview is general and does not name the quiz or host, because apps read links
  without signing in. Game pages are not indexed by search engines.

### 7.7 Story image

- Draw it with `next/og`, like `app/og/_lib/ShareCard.tsx`, in a new `StoryCard.tsx`. Reuse
  `palette.ts`, `PATTERN_TILES` and the font loading in `render.tsx`.
- Serve it from `/quizzes/games/[code]/story`, **not** `/og/`. The proxy skips `/og/` and
  those images are public. This one needs the session.
- **Fonts and privacy.** For letters the bundled fonts lack, `next/og` asks Google Fonts or
  an emoji CDN and sends the text. That is acceptable for public titles but not for names
  (FR-41). Bundle Noto Sans Ethiopic (OFL licence) through `scripts/build-share-fonts.py`.
  Before drawing, remove emoji from names. If a name still has an uncovered letter, or
  nothing is left, use `Player` and the seat number in the image. A test must check that
  drawing a player's name makes no outside request.
- Browsers only allow sharing right after a press, so load the file when the results
  appear, not when "Share image" is pressed. Check support with `navigator.canShare`.

### 7.8 Verification

- **Backend** (`task test:backend`, `task lint:backend`, `task typecheck:backend`): every
  FR in 4.1 to 4.6, 4.8 and 4.9; limits of 15, 25 and 60 seconds; each error code; ties;
  names that are email addresses; removed, away and deleted players. Move stored times into the past instead of sleeping.
- **No leaks:** in every phase before the end, no response contains `is_correct`,
  `correct_choice_id`, an outcome, or a later question.
- **PostgreSQL:** 10 simultaneous joins give exactly 6 players, and simultaneous last
  answers finish the game once.
- **Frontend** (`npm run lint`, `typecheck`, `test`, `build`): the sync hook, every page
  state, and image size and content for 2 and 6 players with long names.
- **Playwright:** two signed-in browsers create, join, play and finish a game. Repeat by
  hand with six.
- **By hand:** share the image from iOS Safari and Android Chrome; lock a phone during a
  game and come back; check both themes and keyboard use.

### 7.9 Documentation to update

`docs/features.md`, the quizzes app docs, `backend/docs/api/`, `frontend/src/app/docs/`,
the og docs, the three guide files (including 6.3), and `AGENTS.md`.

### 7.10 Decisions made while planning and building

1. The attempt list leaves out game attempts that are not completed. Otherwise "Carry on" would show a game as an unfinished solo quiz.
2. People who left or were removed get their own answers, `409 left_game` and `403 removed_from_game`, so the page can say what happened. Everyone else who was never a player gets `404`. A guest who leaves the lobby is forgotten and can join again.
3. An expired game abandons its unfinished attempts.
4. An expired login or new Terms can redirect a sync to a page. The browser then reloads instead of reporting a network error.
5. After a rollback to a release without games, deleting a user who has played one fails until the release is rolled forward again. The daily purge continues with other accounts.
6. Expiry and advancing run in a transaction of their own before a request can be refused, so that a refusal does not undo them.
7. When the time is up the page takes no more answers, although Django accepts them for 2 more seconds. The grace is for answers already on their way.
8. A display name that contains `@` is skipped, like such a username.
9. The countdown says "Next question in 4 seconds" below "Question 3 of 10".
10. After the player's own answer, the page only says who everyone is waiting for, or how many when there are more than two.
11. The story image loads after the reviewed answers, not together with them (see "One request at a time").

Changed after a design review on 2026-12-26:

12. The share image says what the ranking is for, and shows the quiz's address instead of only the site's.
13. When nobody has a right answer, the page says "Nobody got one right" and no row is marked as the winner. The order still follows answer time.
14. The host's choices for a player are behind one "Manage" button, and after the game behind one "Report a name" button.
15. During a question the page gives numbers ("2 of 5 others have answered") instead of a list of names.

## 8. Success Metrics

Before release:

- With 20 full games at once (120 players) on a copy of production, 95% of syncs take less
  than 300 ms and none fail.
- In a six-player test, a question appears for everyone within 1 second.

In the first 60 days, measured from the database. The targets are starting points, since
there is no earlier data:

- At least 60% of lobbies with 2 or more players are started.
- At least 85% of started games are finished.
- At least 20% of joined players later create a game or play another quiz.

Image shares are not measured. The site has no product analytics, and a device's share
sheet does not reliably report what was posted.

## 9. Open Questions

None. The three questions from the first draft were answered on 2026-12-26: see FR-50
(privacy policy), FR-22 (time limit) and FR-45 to FR-49 (reporting names).

**Check during content review:** questions written for more than 25 seconds may be too long
to read in a game. Staff should review published quizzes with such questions before release.
