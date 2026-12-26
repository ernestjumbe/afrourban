# Multiplayer quiz: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Quizzes can only be played alone. This list builds the approved design: a signed-in host opens a lobby, invites up to five others with a link or a code, everyone plays the same questions in step, and all finishers get a ranking, their own reviewed answers and a story image to share.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means numbered requirement n in design.md section 4.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** 1, then 2. Phase 3 can start together with Phase 2, because it works against the fixed contracts below with mocked responses. Phase 4 can start once 3.1 is done. Phase 5 comes last.
- **Branch:** work on `feat/multiplayer-quiz`. It needs the share image code from `feat/share-previews`, so start from `main` once that is merged, or from that branch.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. Shared files have one owner: `models.py`, `game_rules.py`, `config/settings/base.py` and `tests/factories.py` belong to 1.1; backend `serializers.py`, `urls.py` and the new `game_*` API files to 2.1; `games/_lib/*`, `globals.css` and `lib/share/pages.ts` to 3.1; `og/_lib/render.tsx` to 4.2.
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 5.

## Found while planning

Checked against the code on 2026-12-26. Items 1 to 5 fill gaps in design.md; 1.9 adds them there.

1. **"Carry on" reads the attempt list.** The quiz page asks for `status=in_progress` attempts, so a game attempt would show as an unfinished solo quiz. The attempt list must leave out game attempts that are not completed (1.6).
2. **People who left or were removed need their own answer.** The design gives `404` to everyone who is not a player. The page could then not say what happened. Player actions return `409 left_game` or `403 removed_from_game` for them instead.
3. **An expired game must abandon its unfinished attempts**, or they stay in progress forever.
4. **The Terms gate and expired logins can redirect a sync** to an HTML page. The browser must treat a redirect as "reload the page", not as a network error (3.2).
5. **After a rollback, account purges can fail.** The old release does not know the new tables, so deleting a user who has played a game breaks a foreign key. The daily purge continues with the other accounts and tries again the next day, so rolling forward fixes it. No code is needed, but the release note must say it (5.6).
6. **Every page needs share tags.** `tests/unit/share/share.test.ts` fails for a `page.tsx` without `pageMetadata(`.
7. **The test suite always uses SQLite**, which ignores row locks, and CI has no PostgreSQL. The simultaneous join and answer tests need a separate settings module and are run by hand (5.2).
8. **CI browser tests have no Django backend.** Specs that need a signed-in user must skip there, like the account specs (5.1).
9. **A font must be downloaded.** Noto Sans Ethiopic is not in the repository. Ask the maintainer before downloading it (4.1).

## Shared contracts (fixed; parallel work relies on them)

**Settings** in `config/settings/base.py`
- `QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS`: environment override, default 25.
- `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"quiz_game_lookup": "20/min"}`. Add no default throttle classes: that would limit every endpoint.

**Constants** in `apps/quizzes/game_rules.py` (created in 1.1): `MAX_PLAYERS = 6`, `MIN_PLAYERS = 2`, `FIRST_COUNTDOWN_SECONDS = 5`, `NEXT_COUNTDOWN_SECONDS = 4`, `AWAY_AFTER_SECONDS = 15`, `SEEN_WRITE_SECONDS = 5`, `LOBBY_LIFETIME = 2 hours`, `IDLE_LIFETIME = 30 minutes`.

**Models** in `apps/quizzes/models.py`: `QuizGame`, `QuizGamePlayer`, `QuizNameReport` and `QuizAttempt.game`, exactly as in design 7.2. `related_name`: `game.players`, `game.attempts`, `game.name_reports`. Enums: `GameStatus`, `GameClosedReason`, `GamePlayerStatus`.

**Services** (all take keyword arguments; import them from `game_services.py`)
- `game_create(user, quiz) -> QuizGame`
- `game_join(user, code) -> QuizGame`
- `game_start(user, code, rng=None) -> QuizGame`
- `game_sync(user, code) -> QuizGame`
- `game_answer(user, code, question_id, choice_id) -> QuizGame`
- `game_leave(user, code) -> None`
- `game_player_remove(user, code, player_id) -> QuizGame`
- `game_name_report(user, code, player_id) -> None`
- `game_advance_if_due(game_id, now) -> None`, `game_finish(game, now) -> None` and `game_close(game, reason, now) -> None`. The last two expect the game row to be locked already.

**Selectors** in `apps/quizzes/game_selectors.py`
- `normalize_game_code(text) -> str`
- `player_name(player) -> str`, `player_can_be_reported(player) -> bool`
- `game_get_for_player(user, code)` and `game_get_by_code(code)`, with everything the serializers need prefetched
- `game_state(game, user, now) -> dict`

**Error codes**

| Status | Codes |
|---|---|
| 403 | `not_host`, `removed_from_game` |
| 404 | none. Unknown code, or never a player |
| 409 | `quiz_unavailable`, `game_full`, `game_already_started`, `game_closed`, `game_not_in_lobby`, `not_enough_players`, `not_current_question`, `already_answered`, `left_game`, `attempt_in_game`, `report_not_available` |
| 429 | too many lookups |

**API** (paths in design 7.4)
- Join, sync, start, answers and remove return the **player view**. Create returns it with `201`. Leave and report return `204`.
- `GET games/<code>/` returns the player view to active players, and the preview to everyone else, those who left or were removed included.

Preview:

```json
{
  "view": "preview", "code": "K7MPQ4", "status": "lobby",
  "quiz": {"id": 4, "title": "Highlife legends", "question_count": 10, "tags": []},
  "host_name": "Amina", "player_count": 3, "max_players": 6,
  "can_join": true, "my_status": null, "my_name": "Leo"
}
```

- `my_status` is `null`, `left` or `removed`. Outside the lobby, `host_name`, `player_count` and `my_name` are `null` (FR-34).
- `my_name` in a preview uses `null` when neither a display name nor a usable username exists; the page then says "You will be shown as Player and a number".

Player view, in addition to the example in design 7.4:
- `"view": "player"`, `"max_players": 6`, `"closed_reason": ""`, and `quiz` as in the preview.
- `phase` is `lobby`, `countdown`, `question`, `finished` or `closed`. `phase_ends_in_ms` is a number only for `countdown` and `question`. For a question it counts to the deadline, without the grace period.
- `question` is `null` in every phase except `question`. `me.selected_choice_id` is the player's own choice for the open question.
- Each player has `can_be_reported`, which is `true` only in answers to the host.
- `results` is `null` until the game is finished. Then it is a list ordered by place: `{"player_id", "name", "place", "correct_count", "answer_time_ms", "has_left"}`. Someone who left has `null` for place, count and time.

**Existing attempt API**: list items and detail gain `game_code`, a string or `null`.

**Frontend**
- `src/app/quizzes/games/_lib/schemas.ts`: `GamePreviewSchema`, `GameStateSchema`, `GameViewSchema` (a union on `view`) and their types.
- `src/app/quizzes/games/_lib/use-game-sync.ts`: `useGameSync(initial) -> { state, isReconnecting, run }`. `run(action)` waits for the request in progress, runs the action, and stores the state it returns.
- Server actions return `GameActionResult`: `{ ok: true, state } | { ok: false, message, code? }`.
- `src/app/quizzes/games/_lib/ranking.ts`: `placeLabel(place)` and `answerTime(ms)`, such as `12.4 seconds`.

## Tasks

### Phase 1: Game data and rules
**Status**: Completed · **Progress**: 9/9 (100%) · **Phase Started**: 2026-12-26 12:30:15 UTC+1 · **Phase Completed**: 2026-12-26 12:45:02 UTC+1

- [x] 1.0 Add the game models and every rule of the game
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - attempts, timing, result visibility
    - `backend/apps/users/docs/architecture.md`, `backend/apps/profiles/docs/architecture.md` - usernames, display names, account purge
    - `backend/config/docs/AGENTS.MD` - settings conventions
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - service layout and test commands
    - `docs/features/multiplayer-quiz/design.md` - FR-1 to FR-35, FR-42 to FR-49, sections 7.2, 7.3 and 7.5
    - `docs/features/quiz-app/design.md` - rules of solo attempts
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - [x] 1.1 Add the models, migration, settings and test factories.
    - Write the three models, the enums and `QuizAttempt.game` from design 7.2. Replace `quizzes_attempt_one_in_progress` with `quizzes_attempt_one_solo_in_progress`, whose condition is `status = in_progress` and `game IS NULL`. Add a unique constraint on (`user`, `game`).
    - Add both settings and `game_rules.py` with the constants from the contract. Also put there `lock_game(game_id)`, which locks the row, and `game_close`, because several services need them. `game_close` also abandons unfinished attempts.
    - Extend `tests/factories.py`: a game in the lobby, a game being played with N players, and a finished game.
    - Test each constraint, including a seventh seat, and that deleting a user keeps the game and the player's score but removes their attempt and any report about them.
    - Check: `manage.py makemigrations --check` passes, and the migration only adds tables, a nullable column and constraints, apart from the one constraint it replaces.
    - **Started**: 2026-12-26 12:30:15 UTC+1 · **Completed**: 2026-12-26 12:32:29 UTC+1 · **Duration**: with 1.2
  - [x] 1.2 Write the lookups and names in `game_selectors.py` (FR-3, FR-12, FR-13, FR-49).
    - `normalize_game_code`: upper case, without spaces and hyphens.
    - `player_name`: "Former player" when the user is missing or inactive, then display name, username without `@`, and `Player` with the seat number.
    - A display name can contain an email address too. Treat one that contains `@` like such a username, so no email address is ever shown.
    - `player_can_be_reported` is false for "Former player" and "Player N".
    - Check: a test for each step, with an email-shaped username and an email-shaped display name.
    - **Started**: 2026-12-26 12:30:15 UTC+1 · **Completed**: 2026-12-26 12:32:29 UTC+1 · **Duration**: with 1.1
  - **Parallel Group A** (after 1.2 completes):
    - [x] 1.3 Write the lobby services: create, join, leave, remove (FR-2 to FR-4, FR-9, FR-15, FR-16, FR-18).
      - Put them in `game_services.py`. Use `lock_game` and `game_close` from `game_rules.py`. The play part has its own file (1.4), and 1.7 joins them.
      - Make codes with `secrets.choice`. On a duplicate code or a simultaneous create, try again; follow `attempt_start` for the retry.
      - Every change locks the game first. Join takes the lowest free seat. Create closes the host's earlier lobby with reason `replaced`.
      - Close expired games when they are loaded for a change.
      - Never log a code or a name. Use `log_quiz_outcome` with the game ID.
      - Tests in `tests/test_game_lobby.py`: every rule and error code, seat reuse after leaving, no return after removal, seventh player refused.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 1.4 Write the play services in a new `game_play.py`: start, sync, answer, advance and finish (FR-17, FR-19 to FR-31).
      - Start: draw the set with `quiz_eligible_question_ids` and `rng.sample`, create one attempt and its questions for each player, and schedule position 1 with a 5 second countdown.
      - The time limit is `min(question limit, QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS)`. Store it on the attempt questions.
      - `game_advance_if_due` follows the four steps in design 7.3. Check again after taking the lock, and close at most one question for each call.
      - Sync: record that the player is here (write at most every 5 seconds) **before** checking who is away, then advance. Answer records it too.
      - Answer: refuse during a countdown with `not_current_question`. Accept until deadline plus grace; reuse `_answer_grace`.
      - Finish: complete the attempts with `_attempt_complete`, then store count, time and place. Compare times in whole tenths of a second. Equal in both means the same place (1, 2, 2, 4).
      - Tests in `tests/test_game_play.py`: limits of 15, 25 and 60 seconds; one player away; all away and one back; the last answer finishing the game; ties; an answer in the grace period; a second answer. Move stored times into the past, never sleep.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 1.5 Write name reports in a new `game_reports.py` (FR-45 to FR-49).
      - Store the name from `player_name`. Allowed in the lobby and after the game, otherwise `409 report_not_available`. Reporting again changes nothing and succeeds.
      - Reporting yourself, "Former player" or "Player N" is `409 report_not_available`.
      - Tests in `tests/test_game_reports.py`.
      - **Notes**: Written in this session instead of by a sub-agent, like 1.4 and Parallel Groups B, C, D and E.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 1.6 Keep solo quizzes as they are, in `services.py` and `selectors.py` (FR-35, FR-42 to FR-44).
      - Next question, answer and abandon refuse a game's attempt with `409 attempt_in_game`.
      - Starting a solo attempt ignores game attempts, both when it abandons the old one and when it picks questions.
      - `has_attempt_in_progress` ignores games. "Your best" includes finished games. The attempt list shows game attempts only when completed.
      - The message for a quiz that cannot be deleted mentions attempts and games.
      - Tests in `tests/test_game_solo_isolation.py`. All existing quiz tests must pass unchanged.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 1.7 Join the parts (after Parallel Group A): make `game_services.py` export the names in the contract, and add leaving during play, which needs both the lobby and play parts (FR-28): abandon the attempt, advance if everyone left has answered, and close the game when nobody remains. Test that the host can leave and the game goes on.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 1.8 Write `game_state()` in `game_selectors.py` (FR-21, FR-25, FR-32, FR-34).
    - Build the player view and the preview from the contract. It reads only; `now` is passed in.
    - Add a test that walks a whole game and searches every response as JSON: before the end there is no `is_correct`, `correct_choice_id`, outcome, later question or question during a countdown, and never a username or email address of another player.
    - Check that the number of database queries for a sync does not grow with the number of players.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 1.9 Run `pytest`, `ruff check .`, `mypy .` and `makemigrations --check`. Update `backend/apps/quizzes/docs/AGENTS.MD` and `architecture.md` (models, game life cycle, locking order, names, privacy). Add items 1 to 5 of "Found while planning" to design.md. Write `docs/tasks/TASK-1.0-MULTIPLAYER-QUIZ-RULES-COMPLETION-SUMMARY.md`.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately

### Phase 2: API and staff pages
**Status**: Completed · **Progress**: 5/5 (100%) · **Phase Started**: 2026-12-26 12:32:29 UTC+1 · **Phase Completed**: 2026-12-26 12:45:02 UTC+1

- [x] 2.0 Expose games through the API and the Django admin
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - API patterns, admin behaviour
    - `backend/config/docs/AGENTS.MD` - errors, schema scopes
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - API reference to update
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - view layout and tests
    - `docs/features/multiplayer-quiz/design.md` - section 7.4, FR-9, FR-10, FR-34, FR-48
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - [x] 2.1 Add the serializers, views and routes.
    - Put the views in a new `game_apis.py` and the serializers in `game_serializers.py`; the existing files are long. Add the routes to `user_urlpatterns` in `urls.py`.
    - Build image addresses for choices with `ChoiceOptionSerializer`, as attempts do.
    - Use `ScopedRateThrottle` with `quiz_game_lookup` on the preview and join views only.
    - Add `game_code` to the attempt list and detail, and load `game` in their selectors.
    - Document every operation with `extend_schema`, error codes included.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - **Parallel Group B** (after 2.1 completes):
    - [x] 2.2 Test the API in `tests/test_api_games.py`: a whole game for three players over HTTP; every error code and status in the contract; `401` without a login; `404` for someone who was never a player; the preview in each status; `429` on the 21st lookup in a minute (clear the cache between tests); sync is never throttled.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 2.3 Add the admin pages in `admin.py`, with tests in `tests/test_admin_games.py`.
      - Games: read-only, with the players inline.
      - Name reports: newest first, filter for open ones, a link to the player's profile page, and a "Mark as handled" action that stores who and when. Nothing else can be changed.
      - Show `game` on the attempt page.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 2.4 Test the documentation and versions: extend `test_api_docs.py` and `test_api_versioning.py` so that all game routes have the scope `authenticated` and are not in the public schema.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 2.5 Run all backend checks and fix defects (after Parallel Group B). Update `backend/apps/quizzes/docs/AGENTS.MD`, `architecture.md` and `backend/docs/api/endpoints.md`. Write `docs/tasks/TASK-2.0-MULTIPLAYER-QUIZ-API-COMPLETION-SUMMARY.md`.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately

### Phase 3: Game pages
**Status**: Completed · **Progress**: 8/8 (100%) · **Phase Started**: 2026-12-26 12:41:33 UTC+1 · **Phase Completed**: 2026-12-26 12:54:02 UTC+1

- [x] 3.0 Build joining, the lobby, playing and results
  - **Relevant Documentation:**
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - quiz routes and their parts
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client, sessions, proxy
    - `frontend/src/components/docs/AGENTS.MD` - shared components
    - `frontend/src/app/og/docs/implementation.md` - share tags for new pages
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required design rules
    - `docs/features/multiplayer-quiz/design.md` - FR-1, FR-5 to FR-11, FR-14 to FR-35, sections 6, 7.1 and 7.6
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - [x] 3.1 Lay the shared base.
    - `games/_lib/schemas.ts` and `games/_lib/ranking.ts` from the contract, with test fixtures for each phase in `tests/unit/quizzes/game-fixtures.ts`.
    - `games/actions.ts`: create, join, start, answer, leave, remove, report. Follow `quizzes/actions.ts`, and pass choice images through `publicMediaUrl`.
    - Move `Countdown` out of `QuizPlayer.tsx` and `ReviewedQuestion` out of `QuizResult.tsx` into their own files. Solo tests must pass unchanged.
    - Add `gameCode` handling to the attempt schemas: `game_code` is optional, because an older backend does not send it.
    - Add the share entries `quiz-game` ("Join my quiz") and `quiz-join`. Create `styles/game-lobby.css`, `game-play.css` and `game-results.css` and import them in `globals.css`.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - **Parallel Group C** (after 3.1 completes):
    - [x] 3.2 Write the sync route `games/[code]/sync/route.ts` and the hook `use-game-sync.ts` (design 7.1).
      - Ask every 2 seconds in the lobby and every 1.5 seconds during play, and once more exactly when `phase_ends_in_ms` runs out. Stop when finished or closed.
      - Never have two requests open, and never cancel one. `run()` waits its turn.
      - The route returns `401` as JSON when there is no usable login. The hook uses `redirect: 'manual'`, and reloads the page on a `401` or a redirect.
      - After a failure keep the last state, set `isReconnecting`, and retry after 2, 4 and then every 8 seconds. Sync at once when the tab becomes visible.
      - Tests with fake timers for each of these, including an answer pressed during a sync.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 3.3 Build joining: `quizzes/join/page.tsx` with its form, and `JoinGame.tsx` for the preview (FR-6 to FR-11, FR-34).
      - The code field accepts lower case, spaces and hyphens, and goes to `/quizzes/games/<code>`. A wrong code gives a clear message.
      - Texts for: signed out, can join, full, started, over, closed, left, removed, too many tries.
      - Add "Play with others" to `quizzes/[quizId]/page.tsx`, and "Join with a code" to the quizzes page (add a slot to `ListPage` if needed).
      - On the quiz page, mark results from games "Played with others" and link them to the game (FR-35).
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 3.4 Build the lobby in `GameLobby.tsx`, with `game-lobby.css` (FR-5, FR-11, FR-14 to FR-17, FR-45 to FR-47).
      - Six strips of cloth: a name fills one, bare threads are free. Write "Host", "You" and "Away" in words.
      - "Copy link" confirms in text. "Share link" appears only when `navigator.share` exists.
      - Start is disabled below two players and says why. Remove and report each ask first, following the "Start again" pattern in the component guide.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 3.5 Build playing in `GamePlay.tsx`, with `game-play.css` (FR-20 to FR-28).
      - Countdown, question, answered and waiting. Show who has answered in words.
      - Move focus to the question when it opens, and never when another player acts. Announce "10 seconds left" politely.
      - "Leave game" asks first and says that you cannot come back.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 3.6 Build results in `GameResults.tsx`, with `game-results.css` (FR-30 to FR-34, FR-45).
      - The ranking as an ordered list, "You" in words, those who left last, and "Report name" for the host.
      - Below it the player's own cloth and reviewed answers, from the attempt loaded by the page. Leave a named place for the story image, which 4.4 fills.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 3.7 Put the page together (after Parallel Group C).
    - `games/[code]/page.tsx` loads the first view, sends signed-out visitors to log in and back, and shows `JoinGame` or `GameRoom.tsx`. `GameRoom` uses the hook and picks the part for the phase, with the closed texts for each reason.
    - When the game finishes, refresh once so that the server loads the player's reviewed answers.
    - `/quizzes/attempts/[attemptId]` of a game attempt goes to its game.
    - Test every state in design 6.2, and that game pages are not indexed.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 3.8 Run `npm run lint`, `typecheck`, `test` and `build`. Look at every state on a phone and a wide screen, in both themes, with names of 100 characters. Update `frontend/src/app/docs/AGENTS.MD` and `architecture.md`, and create `frontend/src/app/quizzes/games/docs/AGENTS.MD` and `implementation.md`. Write `docs/tasks/TASK-3.0-MULTIPLAYER-QUIZ-PAGES-COMPLETION-SUMMARY.md`.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately

### Phase 4: Story image
**Status**: Completed · **Progress**: 5/5 (100%) · **Phase Started**: 2026-12-26 12:46:00 UTC+1 · **Phase Completed**: 2026-12-26 13:02:24 UTC+1

- [x] 4.0 Draw the ranking as a story image and let players share it
  - **Relevant Documentation:**
    - `frontend/src/app/og/docs/implementation.md` - how images and their fonts work
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - quiz routes
    - `frontend/src/lib/docs/architecture.md` - proxy and signed-in Django calls
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md` - build output and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md` - share image rules
    - `docs/features/multiplayer-quiz/design.md` - FR-36 to FR-41, section 7.7
    - `AGENTS.md`, `docs/architecture.md` - project-wide context
  - [x] 4.1 Add the Ethiopic font and a list of covered letters.
    - **Ask the maintainer first**, with the source and size: Noto Sans Ethiopic from the `google/fonts` repository, OFL licence. Store the licence beside it, as for the other fonts.
    - Extend `scripts/build-share-fonts.py` to make `NotoSansEthiopic-700.ttf`, and to write `share-font-coverage.json` with the letters that Source Sans 3 bold and this font have.
    - `games/_lib/story-name.ts`: `storyName(name, seat)` removes emoji and invisible joiners, trims, and returns `Player` and the seat number when nothing is left or a letter is not covered.
    - Tests: Latin with accents, Amharic, Arabic, emoji only, and a name with one uncovered letter.
    - **Notes**: The maintainer approved the download on 2026-12-26. The font holds only Ethiopic letters (317 KB). 1,386 letters are covered in all.
    - **Started**: with the phase · **Completed**: 2026-12-26 13:02:24 UTC+1 · **Duration**: not measured separately
  - **Parallel Group D** (after 4.1 completes):
    - [x] 4.2 Draw the card in `og/_lib/StoryCard.tsx` (FR-36, FR-37, FR-39).
      - Export the font and logo loading from `render.tsx` and add the Ethiopic font to it. Reuse `palette.ts` and `PATTERN_TILES`. Use gold's dark text and logo for food, as `ShareCard` does.
      - 1080 by 1920; no text in the top 270 or bottom 380 pixels. Names on one line, shortened with "…". Those who left are not on the image.
      - Take the site's address from the runtime configuration.
      - Look at the image for 2 and 6 players, in each topic, with long names and a 255 character title.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 4.3 Build `StoryShare.tsx`: load the file when the results appear, show it with a text description of the ranking, "Share image" only when `navigator.canShare` accepts the file, and "Save image" always (FR-38). Closing the share sheet is not an error. If the image fails, say so and offer "Try again". Test with mocked browser functions.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 4.4 Serve and connect it (after Parallel Group D).
    - `games/[code]/story/route.ts` reads the game as the signed-in player. Only players of a finished game get the image; everyone else gets `404`, without a login redirect. Send `Cache-Control: private, no-store` (FR-40).
    - Put `StoryShare` in the results (3.6 must be done).
    - Tests: size, `404` cases, cache header, and **no outside request** while drawing names in Amharic, Arabic and emoji: make `fetch` fail the test for any address except Django (FR-41).
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 4.5 Run all frontend checks, and check the image in a production build of the Docker image, where missing font files would show. Update `frontend/src/app/og/docs/implementation.md` and `frontend/src/app/quizzes/games/docs/implementation.md`. Write `docs/tasks/TASK-4.0-MULTIPLAYER-QUIZ-STORY-IMAGE-COMPLETION-SUMMARY.md`.
    - **Notes**: Six players finished a game on the production Docker image, and its story image was drawn with all fonts.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately

### Phase 5: Proof, load test and shared docs
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Started**: 2026-12-26 12:47:00 UTC+1 · **Phase Completed**: 2026-12-26 12:58:00 UTC+1

- [x] 5.0 Prove that it works for six people, and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md`, `backend/tests/docs/AGENTS.MD` - backend test setup
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md`, `infra/docs/deployment.md` - local stack, production images, releases
    - `backend/apps/legal/docs/AGENTS.MD` - how staff change the privacy policy
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md`, `guide/FRONTEND_DESIGN_SYSTEM.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/multiplayer-quiz/design.md` - sections 6.3, 7.8, 7.9 and 8
    - `AGENTS.md` - project-wide context
  - **Parallel Group E** (after Phases 2, 3 and 4 complete):
    - [x] 5.1 Write `tests/e2e/multiplayer-quiz.spec.ts`.
      - Without Django (runs in CI): `/quizzes/join` and a game link ask signed-out visitors to log in, and keep the address.
      - With `E2E_DJANGO_MANAGE`: two people in separate browser contexts create, join, play and finish a game, see the same ranking and only their own answers. Also: reload during a question, leave during play, and a removed player.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 5.2 Test on PostgreSQL. Add `config/settings/test_postgres.py`, which takes its database from the environment, and `tests/test_game_concurrency.py`, which skips on SQLite. With threads: 10 simultaneous joins give exactly 6 players, two creates leave one lobby, and simultaneous last answers finish the game once without a deadlock. Then run the whole quiz test suite on PostgreSQL. Write the command in `backend/docs/testing.md`.
      - **Notes**: 925 quiz tests pass on PostgreSQL 17, 7 of them with simultaneous requests.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 5.3 Measure the load with a script outside the repository, against the local production images (`task up ENV=production`) with the production numbers of copies and workers. Play 20 full games at once for a whole quiz. Target: 95% of syncs under 300 ms and no failures. If it misses, look at the queries first. Record the machine and the numbers. A local result does not prove the droplet copes, so also give the maintainer the command to repeat it on a copy of production.
      - **Notes**: MacBook with 11 cores, everything on one machine: 2 Django servers with 3 workers each, 2 frontend copies, PostgreSQL 17. 20 games, 120 players, 3,434 syncs in 58 s: median 23 ms, 95% under 49 ms, longest 163 ms, no failures. Used locally built production builds, not `task up ENV=production`, because the maintainer's stack was running. Not yet repeated on a copy of production.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
    - [x] 5.4 Update the shared docs.
      - `docs/features.md`: add multiplayer quizzes and correct "Results cannot be shared". `docs/architecture.md`: polling and why.
      - Guide: lobby, ranking and story image; a recipe for the game page; the exception for clocks that start without the player (design 6.3); fonts and size of story images.
      - `AGENTS.md`: key concepts and recent changes.
      - Write a draft for the privacy policy (FR-50) in the completion summary, for the site owner to approve and staff to publish in `/cms/`. Do not publish it.
      - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 5.5 Go through design section 7.8 on a fresh local stack (after Parallel Group E). If the maintainer's stack is running, use separate ports and a separate database.
    - Play one game with six browser sessions. Check that each question appears for everyone within 1 second.
    - Let a login refresh happen during a game: set a short token lifetime locally, with two frontend copies. Nobody may be signed out.
    - Fix defects, then run every check again.
    - List for the maintainer what needs real phones: sharing from iOS Safari and Android Chrome, and locking a phone during a game.
    - **Notes**: Six browser sessions: each question opened for everyone within 37 ms. With 40 second logins and two frontend copies every login refreshed once or twice during the game and nobody was signed out. Phones are for the maintainer.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 5.6 Update design.md with decisions made while building, and mark this list complete. Write down what must happen before release: the privacy policy is published, published quizzes with questions over 25 seconds are reviewed, phones are tested, and what a rollback does (item 5 of "Found while planning").
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately
  - [x] 5.7 Write `docs/tasks/TASK-5.0-MULTIPLAYER-QUIZ-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: with the phase · **Completed**: with the phase · **Duration**: not measured separately

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-4 (create) | 1.3, 2.1, 3.3 |
| FR-5 to FR-11 (invite, join) | 1.3, 2.1, 2.2, 3.3, 3.4 |
| FR-12, FR-13 (names) | 1.2, 1.8 |
| FR-14 to FR-18 (lobby) | 1.3, 1.4, 3.4 |
| FR-19 to FR-28 (playing) | 1.4, 1.7, 1.8, 3.2, 3.5 |
| FR-29 to FR-35 (results) | 1.4, 1.6, 1.8, 3.3, 3.6, 3.7 |
| FR-36 to FR-41 (story image) | 4.1 to 4.4 |
| FR-42 to FR-44 (solo) | 1.1, 1.6 |
| FR-45 to FR-49 (reports) | 1.5, 2.3, 3.4, 3.6 |
| FR-50 (privacy policy) | 5.4, 5.6 |
| Goal 2 and section 8 (limit, load) | 5.2, 5.3, 5.5 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `npm run build`, `npm run test:e2e`), the PostgreSQL tests pass, and task 5.5 has gone through design section 7.8 without open defects. Release also needs the steps in 5.6.
