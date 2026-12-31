# Question Images Design

**Feature directory**: `docs/features/question-images/`
**Status**: Built, not released
**Last Updated**: 2026-12-31
**Scope**: `backend/apps/quizzes/`, `backend/apps/images/kinds.py`, `frontend/src/app/quizzes/`

## 1. Introduction / Overview

**Context.** A quiz question is text only. An answer can already be a picture, but staff cannot ask "Which city is
this?" and show a photo. The [first quiz design](../quiz-app/design.md) left this out on purpose (non-goals, and
decision 3: "The question prompt is text only"). This design replaces that decision.

A question can have one image, shown with its text wherever the question is shown: playing alone, in a live game,
in the answers after finishing, and as the public question of the day.

### Decisions made with the product owner (2026-12-31)

| Question | Decision |
| --- | --- |
| Description for people who cannot see the image | Required with every question image |
| Naming the photographer | An optional credit, shown only after the question is answered |
| Seeing details | Pressing the image opens it larger |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Number of images | One for each question |
| Question text | Still required. The image goes with the words and never replaces them. |
| Answers | Do not change. A question with an image can have text or picture answers. |
| Clock | Does not wait for the image, and keeps running while the image is open |
| Published quizzes | The image can be changed while a quiz is published, as the question text can today |
| Credit | Plain text, not a link |

## 2. Goals

1. Staff can add, replace and remove a question's image in the Django admin and through the staff API.
2. Players see the image in all four places where a question is shown.
3. No answer moves on the page when an image arrives, so nobody presses the wrong one.
4. Every question image has a description that screen readers read out.
5. The credit never reaches the browser before the question is answered.
6. Questions without an image look and work exactly as they do now.

## 3. User Stories

- As a staff member, I want to add an image to a question so that I can ask about what it shows.
- As a staff member, I want to name the photographer so that we respect the licence.
- As a player, I want to see the image and the answers together so that I can answer in time.
- As a player on a phone, I want to look at the image up close so that I can read a map or see a detail.
- As a player who uses a screen reader, I want the image described so that I can take part.
- As a player, I want to see the image again with my answers so that I can learn from it.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Writing questions

- **FR-1** A question can have one image or none. The file rules are the site's own: JPEG, PNG or WebP, up to 10 MB.
- **FR-2** An image must have a description of 1 to 300 characters.
- **FR-3** An image can have a credit of up to 200 characters.
- **FR-4** A description or credit without an image is refused: "Add an image, or leave this empty."
- **FR-5** Removing the image also empties its description and credit.
- **FR-6** Through the API, a new image must come with its description in the same request, so an old description never
  stays with a new picture. The old credit is emptied unless a new one is sent.
- **FR-7** In the Django admin the three fields stand below the question text. Help texts:
  - Description: "Read out to people who cannot see the image. Say what it shows, but do not give away the answer."
  - Credit: "Shown after the question is answered. For example: Photo: Ama Mensah, CC BY 4.0."
- **FR-8** The admin list of questions shows whether each one has an image.

### 4.2 Showing the image

- **FR-9** The image belongs to the question, when playing alone, in a live game, in the reviewed answers and in the question
  of the day. In the page it always comes between the question and the answers. From 900 pixels of page width, the image stands
  beside them while playing, above the cloth.
- **FR-10** The whole image is visible, never cropped and never stretched. Its space is reserved before it arrives. The image is
  up to 360 pixels high from 900 pixels of page width, and 120 to 220 pixels below that, depending on the height of the screen.
- **FR-11** The description is the image's `alt` text. If the image cannot be loaded, the browser shows that text and the
  question can still be answered.
- **FR-12** A live game shows no image, and sends no address of one, during the countdown. The next question stays secret.
- **FR-13** When the time has run out in a solo quiz, the image goes away with the question, as the answers do.

### 4.3 Looking closer

- **FR-14** A button with the visible words "Enlarge image" covers the image and opens it over the whole page. There is no button
  when the page already shows every pixel.
- **FR-15** It opens fitted to the screen. "Zoom in" shows it at its full stored size, and the player moves around by
  scrolling. "Fit to screen" goes back. (A wide map on an upright phone is hardly larger when it is only fitted.)
- **FR-16** "Close" or the Escape key closes it, and focus returns to the image button. Enlarging never answers the question.
- **FR-17** While playing, the open view shows the seconds left, with the same number and bar as the page.
- **FR-18** When the question ends, the open view closes by itself. Focus goes to the new heading, as it does today.

### 4.4 The credit

- **FR-19** The credit shows under the image in the reviewed answers, and under the question of the day once it has been
  answered.
- **FR-20** While a question is open, no player or public response has the credit. That covers the served question, the game
  state and the question of the day before its answer.

## 5. Non-Goals (Out of Scope)

- More than one image for a question, or video, sound and animation
- A question that is only an image
- Descriptions or credits for picture **answers**. They keep "Picture 1".
- Writing questions on the website. Staff keep using the Django admin and the staff API.
- Hiding part of an image, or revealing it step by step
- Pausing or extending the clock for slow connections
- Images on quizzes themselves, or question images in share previews

## 6. Design Considerations

Follow the [design system](../../../guide/FRONTEND_DESIGN_SYSTEM.md): shared tokens, square corners, sentence case, and
both themes.

| Place | Component | Notes |
| --- | --- | --- |
| Playing alone | `_components/QuizPlayer.tsx` | Between the `h1` and `.answers`; beside them on a computer |
| Live game | `games/_components/GamePlay.tsx`, `OpenQuestion` | Same |
| Reviewed answers | `_components/ReviewedQuestions.tsx` | With the credit |
| Question of the day | `_components/DailyQuestion.tsx` | In the same cell as the `h2`. On a phone that puts it above the answers. |

- One new client component, `quizzes/_components/QuestionImage.tsx`, is used in all four places. It takes the addresses,
  the description, an optional credit, and the clock when one is running.
- The enlarged view is a native `<dialog>` opened with `showModal()`. Copy how
  [`SearchModal`](../../../frontend/src/components/search-modal.tsx) does it: closing, Escape, and the guard for jsdom.
- The zoomed image sits in a scroll area with `tabIndex={0}` and a label, so the arrow keys can move it.
- Reserve the space with a fixed height around the image. The image itself keeps its own size when that is smaller.

## 7. Technical Considerations

### 7.1 Data model

Three new columns on `quizzes.Question`:

| Field | Type |
| --- | --- |
| `image` | `ImageField(null=True, blank=True, upload_to="quizzes/questions/")` |
| `image_description` | `CharField(max_length=300, null=True, blank=True)` |
| `image_credit` | `CharField(max_length=200, null=True, blank=True)` |

- All are nullable, because the previous release still inserts questions without them during a blue/green release.
- Check constraint `quizzes_question_image_has_description`: no image, or a description that is not empty. `ImageField`
  stores `""` when empty, so count both `""` and NULL as "no image", as `quizzes_choice_text_xor_image` does.
- `Question.clean()` trims both texts with `_normalize_optional_text` and checks FR-2 and FR-4.
- Migration `quizzes/0008`. It only adds, so it is safe with the previous release.

### 7.2 Images app

Follow "Adding an image field" in the [images architecture](../../../backend/apps/images/docs/architecture.md).

- New kind `QUIZ_QUESTION = "quiz_question"`, label "Quiz question picture", sizes `KindSizes(large=1920, small=960)`. Do not reuse
  `quiz_choice`: its 1200 pixels are too few for zooming into a map.
- Add `"quizzes.Question.image"` to `IMAGE_FIELDS`. **Without this line the daily cleanup deletes the images.** The test
  `test_no_image_field_is_forgotten` fails when it is missing.
- `image_upload_start` must ask for the same staff permission for the new kind as for `quiz_choice`.
- The new choice of `ImageUpload.kind` needs a migration in `images` (`0003`), as `0002_brand_space_labels` did.
- Replaced and deleted images need no code: the signals follow `IMAGE_FIELDS`.

### 7.3 Services and staff API

- `question_create` and `question_update` take `image_upload_id`, `image_description` and `image_credit`. `question_update` also
  gets an optional `actor`, as `choice_update` has, because only the owner of an upload can use it.
- Call `image_upload_use(user=actor, upload_id=..., kind=ImageKind.QUIZ_QUESTION)` in the transaction that saves the question.
- Log `has_image` at most. Never log the description, credit or file name.

`POST /api/v1/admin/quizzes/questions/` and `PATCH .../questions/{id}/`:

| Request has | Result |
| --- | --- |
| `image_upload_id` and `image_description` | Image set or replaced. Credit from the request, otherwise empty. |
| `image_upload_id` without `image_description` | `400` on `image_description` |
| `image_upload_id: null` | Image, description and credit removed |
| `image_upload_id: null` with a description or credit | `400` |
| Only `image_description` or `image_credit`, and the question has an image | That text changes. An empty description is `400`. |
| Only `image_description` or `image_credit`, and there is no image | `400` |

An upload that is not ready gives `409 upload_not_ready`, and one that cannot be used `400 upload_not_usable`, as for choices.
The answer has `image_url`, `image_small_url`, `image_description` and `image_credit`. All are `null` without an image.

### 7.4 Player API

| Serializer | `image_url`, `image_small_url`, `image_description` | `image_credit` |
| --- | --- | --- |
| `ServedQuestionSerializer` | Yes | No |
| `GameQuestionSerializer` | Yes | No |
| `DailyQuestionSerializer` | Yes | No |
| `QuestionOfTheDayResultSerializer` | No | Yes |
| `AttemptReviewQuestionSerializer` | Yes | Yes |

- Write the image fields once and share them. `GameQuestionSerializer` gets a dictionary from `game_state()`, the others get
  objects, so add `image` and `image_description` to that dictionary and make the shared fields work for both.
- Build addresses with `_build_media_url` and `small_image_url`, as for choices. No selector needs another query.
- Stored names are random (`images/quiz_question/<uuid>-large.webp`), so an address does not give away the answer.

### 7.5 Django admin

- `QuestionAdmin` already has `ProcessedImagesMixin`. Add `image_kinds = {"image": ImageKind.QUIZ_QUESTION}` and the fields.
- "Clear" on the image must also empty the two texts (FR-5). Do that in the form's `clean()`, before the model checks run.
- All images of one page share 20 seconds, picture answers included. That is an existing limit.
- When the form has an error, such as a missing description, staff must choose the file again. That is also how it works today.
- The admin cannot tell whether an old description fits a new image, so FR-6 is for the API only.

### 7.6 Frontend

- Add the fields to the Zod schemas in `_lib/schemas.ts` and `games/_lib/schemas.ts` as `nullish()`, because an older backend does
  not send them.
- **Every address must pass through `publicMediaUrl` on the server.** Otherwise images break in Docker. There are four places:
  `nextQuestionAction` in `actions.ts`, `_lib/daily-question.ts`, `games/_lib/public-state.ts` and `ReviewedQuestions.tsx`.
  Put one helper next to `toPublicChoice`.
- `nextQuestionAction` copies fields one by one, so add the image to the `question` step there. `checkDailyAnswerAction` must
  return the credit.
- Show the small file, and the large one in the larger view. Do not use `srcSet`: with it the browser does not know the real size
  of a small image. Add `quiz_question` to `ImageKindSchema`.
- The image loads at once (no `loading="lazy"`) and with high priority while playing. In the reviewed answers it loads lazily.

### 7.7 Release

- During a release, the old worker does not know the new kind. An upload then says "The upload did not finish. Try again.",
  and works once the release is done.
- **Do not add question images until it is clear that the release stays.** After a rollback, the previous release does
  not know the new field. Its cleanup at 04:00 UTC would treat images added in the admin during the last day as unused and delete them.
- No new setting, outside service or background job is needed.

### 7.8 Testing

- **Models and services:** the constraint, every row of the table in 7.3, and that a failed save leaves the upload usable.
- **Images:** add a question to `backend/tests/test_image_attachment.py` (attaching now also sends a description, and removing
  sends `null`), the new kind to `test_kinds.py`, and the staff permission to `test_uploads.py`.
- **Player API:** the image in all four places, `null` without one, no credit while a question is open (FR-20), and nothing
  during a game's countdown (FR-12).
- **Admin:** add, replace and clear an image, and a missing description.
- **Frontend unit tests:** each of the four places with and without an image, an answer from an older backend, and
  opening, zooming and closing.
- **Playwright:** play a question with an image. Check that the answers do not move when it loads, that Escape returns the
  focus, and that the view closes when time runs out.
- **By hand:** iOS Safari and Android Chrome (zoom and scroll), VoiceOver, both themes, and a slow connection.

Run `task test:backend`, `task lint:backend` and `task typecheck:backend`, and the frontend checks in
[frontend setup](../../../frontend/docs/setup.md).

### 7.9 Documentation to update

- Quizzes, images and frontend quiz docs, `AGENTS.md`, `guide/COMPONENT_GUIDE.md` (the new component) and `guide/RECIPES.md`
- The two OpenAPI files and `endpoints.md`, as described in `backend/docs/api/README.md`
- A note in `docs/features/quiz-app/design.md` that decision 3 is replaced by this design
- A short guide for staff, `docs/features/question-images/writing.md`: describing without giving away the answer, checking the
  licence, choosing clear images, and allowing more time for a question with an image. A live game never allows more than 25 seconds.

## 8. Success Metrics

- Staff can add an image to a question without help from a developer.
- Answers move 0 pixels when an image loads (checked in Playwright).
- Every question image has a description (enforced by the database).
- No question image is missing one week after the release.

## 9. Open Questions

None block the work. One to watch: if many players run out of time on questions with images, consider starting the clock only
when the image has arrived. That is a larger change, because the server owns the clock.

## 10. Found while building

- **The next question could be hidden on a phone.** An image makes the page longer. After an answer far down the page, the next
  question and its clock stayed under the header. The heading now has a scroll margin (`.quiz-play h1` in `detail.css`), which
  helps every quiz. The browser test checks it.
- **A live game can go from one question straight to the next**, without a countdown on this device. `QuestionImage` therefore needs
  the question's ID as `key` in `GamePlay` too, or an open view stays for the next question.
- **On a phone, the credit of the question of the day moves the answers down** by its own height when it arrives. That is after the
  answer, so nobody presses the wrong one.
- **"Zoom in" shows only when the file has more to show** than fits on the screen.
- `multiplayer-quiz.spec.ts` looked for the only `h1` on the page and failed wherever the cookie banner is on, because that has
  one too. It now looks inside `main`.

### After the design critique (2026-12-31)

- **On a laptop no answer was visible** under the image without scrolling (1280 × 720, 1366 × 650 and 1440 × 780). The image now
  stands beside the question while playing. The browser test checks that three answers show whole with the image at six screen sizes.
- On a short phone the image is lower. Picture answers and long questions can still need scrolling there.
- The larger view shows the seconds left, not only that the clock runs.
- Small images are no longer stretched, and have no "Enlarge image" when there is nothing more to see.
- The button is apart from the image. Its name is short, and screen readers find the image with its description.
- With an image, the result of the question of the day stands below the answers on a computer.
- In reviewed picture answers on a phone, "Your answer" goes below the picture. Before, it ran off the screen.
