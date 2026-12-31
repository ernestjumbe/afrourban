# Question images: tasks

**Status**: Completed
**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

A quiz question is text only, so staff cannot ask "Which city is this?" and show a photo. This list builds the approved design: one optional image for each question, with a required description, an optional credit that players see only after answering, and a larger view. It shows when playing alone, in live games, in the reviewed answers and in the question of the day.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- The sub-tasks were done together in one session, so only the phases have times. Times without seconds come from file times.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.2" means section 7.2 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phases 1 and 2 can run at the same time, because Phase 2 works against the contracts below with mocked answers. Phase 3 needs both.
- **Branch:** `feat/question-images`, from `main`, with design.md and this file as the first commit. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task at the end of the phase.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 3.

## Found while planning

Checked against the code on 2026-12-31.

1. **The model field and `IMAGE_FIELDS` must arrive together.** The images app looks up every listed field when Django starts, and a test fails for a field that is not listed. That is why 1.1 is one task.
2. **`test_image_attachment.py` assumes that an upload ID is enough.** A question also needs a description. Its test for older images writes the field directly, so it needs a description too, or the new constraint refuses it.
3. **`serializers.py` and `apis.py` are used by both the staff API and the player API.** So 1.5 waits for 1.4.
4. **`actions.ts` serves both the solo player and the question of the day.** So all data work is in 2.1, before the pages are done in parallel.
5. **The question of the day is public**, so `openapi-public.yaml` changes too, not only the internal file.
6. **jsdom has no `showModal`.** `tests/unit/components/search-modal.test.tsx` shows how to replace it.

## Shared contracts (fixed; parallel work relies on them)

**Backend:**

- `apps/images/kinds.py`: `ImageKind.QUIZ_QUESTION = "quiz_question"`, 1920 and 960 pixels.
- `Question.image`, `Question.image_description` (300), `Question.image_credit` (200). Constraint `quizzes_question_image_has_description`.
- `question_create(*, actor, ..., image_upload_id=None, image_description=None, image_credit=None)`
- `question_update(*, question, actor=None, ..., image_upload_id=_UNSET, image_description=_UNSET, image_credit=_UNSET)`

**API.** Every field below is `null` when the question has no image:

| Answer | Fields |
| --- | --- |
| Staff question | `image_url`, `image_small_url`, `image_description`, `image_credit` |
| `question` in next-question, the game state and the question of the day | `image_url`, `image_small_url`, `image_description` |
| Result of the question of the day | `image_credit` |
| Each question in the review | All four |

**Frontend**, in `app/quizzes/`:

- `_lib/schemas.ts`: `QuestionImageData` = `{ image_url?, image_small_url?, image_description? }`, each a text, `null` or missing. The served question, daily question, review and game question all have these fields. The review and `DailyResultSchema` also have `image_credit`.
- `_lib/public-choice.ts`: `toPublicQuestion(question)` makes the image addresses **and** those of the choices public. Server only.
- `actions.ts`: the `question` step has the three image fields. `DailyAnswer` has `imageCredit: string | null` when `ok`.
- `_components/QuestionImage.tsx`: `<QuestionImage question={QuestionImageData} isTimed?={boolean} credit?={string | null} isLazy?={boolean} />`. It renders nothing without `image_url`.

## Tasks

### Phase 1: Question images in Django

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-31 01:13:22 UTC+1
**Phase Completed**: 2026-12-31 01:18 UTC+1

- [x] 1.0 Store question images, let staff write them and serve them to players
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - authoring, attempts, games and what players may see
    - `backend/apps/images/docs/AGENTS.MD`, `backend/apps/images/docs/architecture.md`, `backend/apps/images/docs/testing.md` - "Adding an image field", the admin form and the cleanup
    - `backend/tests/docs/AGENTS.MD` - repository-level tests
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - backend layout, errors and tests
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - endpoint list and how to generate the schema files
    - `docs/features/question-images/design.md` - sections 4 and 7.1 to 7.5
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 1.1 Add the image kind and the three model fields together (design 7.1 and 7.2). Owns `apps/images/kinds.py`, `apps/images/upload_services.py`, `apps/quizzes/models.py`, both migrations and `apps/quizzes/tests/factories.py`.
    - In `kinds.py`: the kind, its label "Quiz question picture", its sizes, and `"quizzes.Question.image"` in `IMAGE_FIELDS`.
    - In `image_upload_start`: ask for `quizzes.change_question` for both quiz kinds.
    - In `models.py`: the fields with help texts (FR-7), the check constraint, and in `clean()` trim both texts and check FR-2 and FR-4. Count `""` and NULL both as "no image", as `Choice` does.
    - Generate `images/0003` and `quizzes/0008`. `makemigrations --check --dry-run` must find nothing left to do.
    - Add `make_image_question` to `factories.py`, next to `make_image_choice`.
    - Test in `apps/quizzes/tests/test_models.py`: an image without a description is refused by `clean()` and by the database, a description or credit without an image is refused by `clean()`, spaces alone are not a description, and a question without any of them still works.
    - Test in `apps/images/tests/`: the sizes in `test_kinds.py`, and the staff permission in `test_uploads.py` and `test_api.py`.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Extend `question_create` and `question_update` in `apps/quizzes/services.py` (design 7.3).
      - Follow `choice_create` and `choice_update`: call `image_upload_use` inside the transaction, then validate, then save. Raise `TypeError` for an upload without an actor.
      - A new image without a description in the same call is refused, even if the question already has one (FR-6). A new image empties the old credit unless a new one is given. `None` removes all three (FR-5).
      - Add `has_image` to the two log lines. Never log a description, credit or file name.
      - Test in `tests/test_services_authoring.py`: every row of the table in design 7.3, that an upload stays usable when saving fails, that a question in a published quiz can get an image, and that the log has no text of the image.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 1.3 Add the image to `QuestionAdmin` in `apps/quizzes/admin.py` (design 7.5, FR-7, FR-8).
      - Set `image_kinds`, put the three fields after `text`, and add a yes or no column "Image" to the list.
      - Add a form whose `clean()` empties the description and credit when "Clear" is ticked.
      - Test in `tests/test_admin_site.py`: add, replace and clear an image; a missing description shows an error and saves nothing; a description without an image shows an error; the list shows who has an image; picture answers on the same page still work.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 1.4 Serve the image to players (design 7.4). Owns the player part of `serializers.py`, `QuestionOfTheDayAnswerApi` in `apis.py`, `game_selectors.py` and `game_serializers.py`.
      - Write the shared image fields once in `serializers.py`. They must work for a `Question` and for the dictionary from `game_state()`. Add `image` and `image_description` to that dictionary.
      - Add them to the five serializers in design 7.4. Only the review and the result of the question of the day get `image_credit`.
      - Test in `test_api_attempt_flow.py`, `test_api_question_of_the_day.py` and `test_api_games.py`:
        - the image is there with full addresses, and all fields are `null` without one
        - **the credit text is nowhere in the answer** while a question is open, in all three places (FR-20)
        - it is in the review and in the result of the question of the day (FR-19)
        - a game's countdown has no question, and no address of the next image (FR-12)
      - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 1.5 Add the image to the staff API (after Parallel Group A completes). Edits the staff part of `serializers.py` and the two question views in `apis.py`.
    - Input: `image_upload_id` (nullable), `image_description`, `image_credit`, with help texts. Output: all four fields.
    - Pass `actor=request.user` to `question_update`. Name the new kind and the `409` in the schema descriptions.
    - Test in `test_api_admin_questions.py`: create and change with an image, each `400` in design 7.3, `409 upload_not_ready`, and that a change without image fields leaves the image alone.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - **Parallel Group B** (after 1.5 completes):
    - [x] 1.6 Add a question to `backend/tests/test_image_attachment.py` (found while planning, 2).
      - `Place` needs extra fields for the attach request. Removing sends `{"image_upload_id": null}`.
      - All tests of the file must pass for `quiz-question`: attach, replace and remove, uploads that cannot be used, who may not change it, and an older image without a small file.
      - Also check that the daily cleanup keeps an image that a question uses, and that deleting a question lists its image.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 1.7 Update the backend docs: `AGENTS.MD` and `architecture.md` in `apps/quizzes/docs/` (model table, serving, result visibility, "Image lifecycle", admin) and in `apps/images/docs/`, `backend/docs/api/endpoints.md`, and both generated files `openapi-public.yaml` and `openapi-internal.yaml`.
      - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 1.8 Check the phase (after Parallel Group B completes): `task test:backend`, `task lint:backend`, `task typecheck:backend`. Fix what fails, then write `docs/tasks/TASK-1.0-QUESTION-IMAGES-BACKEND-COMPLETION-SUMMARY.md` with what was built, decisions, files and test results.
    - **Completed**: 2026-12-31 (times are kept for each phase)

### Phase 2: Question images on the site

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-31 01:18 UTC+1
**Phase Completed**: 2026-12-31 01:25 UTC+1

- [x] 2.0 Show the image in all four places, with a larger view
  - **Relevant Documentation:**
    - `frontend/src/app/quizzes/games/docs/AGENTS.MD`, `frontend/src/app/quizzes/games/docs/implementation.md` - live games
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes and quiz pages
    - `frontend/src/components/docs/AGENTS.MD` - `SearchModal`, the dialog to follow
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client and media addresses
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - frontend rules and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - tokens, "Quiz answers and cloth", "Playing a quiz"
    - `docs/features/question-images/design.md` - sections 4.2 to 4.4, 6 and 7.6
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 2.1 Bring the image data to the pages. Owns `_lib/schemas.ts`, `_lib/public-choice.ts`, `_lib/daily-question.ts`, `actions.ts`, `games/_lib/schemas.ts`, `games/_lib/public-state.ts`, `lib/images/sources.ts` and `lib/images/schemas.ts`.
    - Add the fields to the Zod schemas as `nullish()`. Write `toPublicQuestion` and use it in `nextQuestionAction`, `getDailyQuestion` and `toPublicState`. Return `imageCredit` from `checkDailyAnswerAction`.
    - Add `quizQuestion: [960, 1920]` to `WIDTHS` and `quiz_question` to `ImageKindSchema`.
    - Test in `actions.test.ts`, `daily-question.test.tsx` and `game-server.test.ts`: addresses on Django's own host become `/media/…`, other addresses stay, and answers from an older backend without the fields still work.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 2.2 Build `_components/QuestionImage.tsx` and its styles in `styles/detail.css` (after 2.1 completes; FR-10, FR-11, FR-14 to FR-17).
    - A client component: a `button type="button"` with the image and the words "Enlarge image", and the credit below when given.
    - Fixed height, 220 pixels below 900 pixels of page width and 360 above, with `object-fit: contain`. Use `imageSources('quizQuestion', …)`. High priority, or lazy with `isLazy`.
    - The larger view is a native `<dialog>`, as in `SearchModal`. It uses the large file and has "Close", "Zoom in" or "Fit to screen", and "The clock keeps running." when `isTimed`. The zoomed image is in a scroll area with `tabIndex={0}` and a label.
    - Shared tokens only, square corners, and both themes. It must also be readable on the coloured block of the question of the day.
    - Test in a new `tests/unit/quizzes/question-image.test.tsx`: nothing without an image, the `alt` text, opening, zooming both ways, closing with the button, the clock line only when timed, and the credit only when given.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - **Parallel Group C** (after 2.2 completes):
    - [x] 2.3 Playing alone. Owns `_components/QuizPlayer.tsx` and `player.test.tsx`.
      - Put `<QuestionImage isTimed>` between the `h1` and the answers. Give it the question's ID as `key`, so an open view never stays for the next question.
      - Test: the image shows, it goes away when time runs out, also when the larger view is open (FR-13, FR-18), and enlarging sends no answer (FR-16).
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 2.4 Live game. Owns `games/_components/GamePlay.tsx`, `game-fixtures.ts` and `game-pages.test.tsx`.
      - The same place in `OpenQuestion`. A new state from the server must not close the larger view; the next question must.
      - Test both, and that the countdown shows no image.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 2.5 Reviewed answers. Owns `_components/ReviewedQuestions.tsx` and a new `reviewed-questions.test.tsx`.
      - Use `toPublicQuestion`. Show the image between the `h3` and the answers, with `isLazy` and the credit.
      - Test with and without an image and credit. `GameReview` uses the same component and needs no change.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 2.6 Question of the day. Owns `_components/DailyQuestion.tsx`, `styles/home.css` and `tests/unit/components/home-page.test.tsx`. Put new tests for the credit in a new `daily-question-image.test.tsx`.
      - The image goes in the same cell as the `h2`. Pass the credit only after a successful answer.
      - Test: no credit before the answer or after a failed one, and the credit after it.
      - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 2.7 Update the frontend docs (after Parallel Group C completes): `frontend/src/app/docs/architecture.md`, `frontend/src/app/quizzes/games/docs/implementation.md` and `frontend/src/lib/docs/architecture.md`.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 2.8 Check the phase: `npm run typecheck`, `npm run lint`, `npm run test` and `npm run build`. Fix what fails, then write `docs/tasks/TASK-2.0-QUESTION-IMAGES-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Completed**: 2026-12-31 (times are kept for each phase)

### Phase 3: Browser tests, staff guide and closeout

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-31 01:21 UTC+1
**Phase Completed**: 2026-12-31 01:38:52 UTC+1

- [x] 3.0 Prove it in a browser and document it
  - **Relevant Documentation:**
    - `frontend/tests/docs/`, `frontend/docs/testing.md` - Playwright with Django and `djangoShell()`
    - `backend/apps/quizzes/docs/architecture.md`, `backend/apps/images/docs/architecture.md` - as updated in Phase 1
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - to update
    - `docs/AGENTS.MD`, `docs/features.md`, `docs/setup.md`, `AGENTS.md` - to update, and how to start the stack
    - `docs/features/quiz-filters/tagging.md` - the staff guide whose style to follow
    - `docs/features/question-images/design.md`, `docs/features/quiz-app/design.md`
  - **Parallel Group D** (after Phases 1 and 2 complete):
    - [x] 3.1 Write `frontend/tests/e2e/question-images.spec.ts`.
      - Skip without `djangoManage`, as `quiz-bookmarks.spec.ts` does. Create a published quiz with picture questions through `djangoShell()`, with a name of its own, and remove it at the end.
      - Delay the image with `page.route` and compare the position of the first answer before and after it loads: 0 pixels of difference (FR-10).
      - Open the larger view, zoom, and close it with Escape: focus is back on the image (FR-16). Let a short question run out with the view open: it closes (FR-18).
      - Finish the quiz: the review has the image and the credit. The credit is not on the page before that.
      - Check both a phone and a computer width.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 3.2 Write the staff guide `docs/features/question-images/writing.md` (design 7.9): describing without giving away the answer, with good and bad examples; checking the licence and writing the credit; choosing clear images; allowing more time, and the 25 seconds of live games; and that a changed image needs a new description.
      - **Completed**: 2026-12-31 (times are kept for each phase)
    - [x] 3.3 Update the shared docs: root `AGENTS.md` (Recent Changes, the quizzes links, one key concept about the description and the credit), `docs/features.md`, `guide/COMPONENT_GUIDE.md` (`QuestionImage`), `guide/RECIPES.md` ("Playing a quiz"), and a note at decision 3 and the non-goal in `docs/features/quiz-app/design.md` that this design replaces them.
      - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 3.4 Look at it in the running stack (after Parallel Group D completes). Rebuild with `task up` first, because old containers keep serving old code.
    - Add an image in the Django admin, then play it alone, in a live game with two browsers, and as the question of the day. Look at both themes, at phone and computer width, with a wide, a tall and a very small image, and with picture answers.
    - Run the new Playwright spec and the existing quiz specs.
    - List what only a person can check, and do not mark it as done: iOS Safari and Android Chrome (zoom and scroll), VoiceOver, and a slow connection.
    - **Not done, only a person can:** iOS Safari and Android Chrome, VoiceOver, a slow connection.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 3.5 Run every check once more: `task test:backend`, `task lint:backend`, `task typecheck:backend`, and in `frontend/` the type check, lint, unit tests and build. Compare the finished work with each FR.
    - **Completed**: 2026-12-31 (times are kept for each phase)
  - [x] 3.6 Close the feature: set the status and date in design.md, add "Found while building" with anything that differs, bring this file up to date, and write `docs/tasks/TASK-3.0-QUESTION-IMAGES-CLOSEOUT-COMPLETION-SUMMARY.md`. Repeat the release warning of design 7.7 there: no question images until it is clear that the release stays.
    - **Completed**: 2026-12-31 (times are kept for each phase)

## Verification

The feature is done when all checks in 3.5 pass, the Playwright spec passes against the running stack, every FR has a test or a recorded check by hand, and what only a person can check is listed for the maintainer.
