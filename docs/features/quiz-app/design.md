# Quiz App (Backend) Design

**Feature directory**: `docs/features/quiz-app/`
**Status**: Implemented
**Last Updated**: 2026-12-01 01:59 UTC+1
**Scope**: Django backend only (`backend/apps/quizzes/`)

## 1. Introduction / Overview

AfroUrban has no quiz capability today. This feature adds a new Django app,
`apps.quizzes`, that lets site admins build quizzes from a shared bank of
multiple-choice questions, and lets signed-in users take those quizzes under a
server-enforced time limit per question.

Each attempt shows only some of a quiz's questions, picked at random, so two
attempts rarely look the same. Every attempt is stored. An abandoned attempt
cannot be resumed: the user starts again from the first question and sees the
same questions in a different order.

### Terms used in this document

| Term | Meaning |
| --- | --- |
| Quiz | A title, a difficulty, a question count, tags, and a pool of questions. |
| Question bank | All questions in the system. A question can be attached to many quizzes. |
| Pool | The **active** questions attached to one quiz. |
| Question count | How many questions one attempt presents. Always smaller than the pool. |
| Attempt | One user's run through one quiz. |
| Served | The moment the server hands a question to the user. The timer starts then. |
| Deadline | `served_at` plus the question's time limit. |
| Site admin | A user with `is_staff=True` who also holds the Django model permission for the action. |

## 2. Goals

1. Site admins can create and manage tags, questions, choices and quizzes through
   both the Django admin site and a staff-only REST API.
2. A quiz stores a title, a difficulty (easy, intermediate, difficult) and the
   number of questions to present.
3. A quiz can only be taken when its pool holds more questions than its question
   count.
4. Quizzes and questions can each carry one or more tags from one shared tag list,
   and quizzes can be found by tag.
5. Each choice is either text or an image.
6. Each question has its own time limit, and the server enforces it.
7. Only authenticated users can browse or take quizzes.
8. Every attempt is stored with its questions, order, answers and outcome.
9. An abandoned attempt cannot be resumed, and the next attempt presents the same
   questions in a different order.
10. Correct answers are never exposed until an attempt is completed.

## 3. User Stories

**Site admin**

- As a site admin, I want to add questions with text or image choices to a shared
  bank so that I can reuse them in several quizzes.
- As a site admin, I want to set how long users get for each question so that
  harder questions can allow more time.
- As a site admin, I want to tag quizzes and questions so that they can be found
  by category.
- As a site admin, I want to choose how many questions a quiz presents so that
  each attempt is a random sample of a larger pool.
- As a site admin, I want to publish a quiz only when it is complete so that users
  never see a half-built quiz.

**Authenticated user**

- As a user, I want to find quizzes by tag and difficulty so that I can pick one
  that interests me.
- As a user, I want to answer one question at a time against a countdown so that
  the quiz is fair for everyone.
- As a user, I want to see my score and the correct answers when I finish so that
  I can learn from my mistakes.
- As a user, I want to give up on an attempt and start again so that a bad start
  does not count as my result.
- As a user, I want to see my past attempts so that I can track how I did.

## 4. Functional Requirements

Requirement numbers are stable. Tests and tasks should refer to them.

### 4.1 Tags

- **FR-1** A tag has a `name` (1 to 50 characters, trimmed) and a `slug`. The
  service generates the slug from the name with Django's `slugify`. The slug must
  be unique. Creating or renaming a tag to a slug that already exists is rejected
  with `400`.
- **FR-2** There is one tag list, shared by quizzes and questions. A quiz or a
  question can have zero, one or many tags. A tag can be on many quizzes and
  questions.
- **FR-3** Deleting a tag removes it from every quiz and question. It does not
  delete the quizzes or questions.

### 4.2 Questions and choices

- **FR-4** A question has `text` (1 to 1000 characters, trimmed),
  `time_limit_seconds` (whole number from 5 to 3600), `is_active` (default
  `false`) and tags.
- **FR-5** A choice belongs to exactly one question. It has **either** `text`
  (1 to 255 characters) **or** an `image`, never both and never neither. It also
  has `is_correct` (default `false`) and `position` (whole number, used for
  display order).
- **FR-6** A choice image must be JPEG, PNG or WebP and at most 5 MiB. These are
  the same rules as event covers. Replacing or removing an image deletes the old
  file from storage.
- **FR-7** A question can have at most one correct choice. Marking a choice as
  correct un-marks the question's previous correct choice in the same database
  transaction.
- **FR-8** A question can be activated only when it has at least two choices and
  exactly one correct choice. Otherwise activation is rejected with `400` and
  code `question_not_ready`.
- **FR-9** While a question is active, any change that would break FR-8 is
  rejected with `400` and code `question_not_ready`. Examples: deleting the
  correct choice, deleting a choice so that only one remains, or setting
  `is_correct` to `false` on the only correct choice.
- **FR-10** Deactivating a question is rejected with `409` and code
  `question_in_published_quiz` when the question is attached to any published
  quiz.
- **FR-11** Deleting a question is rejected with `409` when it is attached to a
  published quiz (code `question_in_published_quiz`) or has been used in any
  attempt (code `in_use`). Deleting a choice is rejected with `409` and code
  `in_use` when any attempt selected it. Admins deactivate instead of deleting.

### 4.3 Quizzes

- **FR-12** A quiz has `title` (1 to 255 characters, trimmed), `difficulty` (one
  of `easy`, `intermediate`, `difficult`), `question_count` (whole number, 2 or
  more), `is_published` (default `false`), tags, and a pool of questions.
- **FR-13** Questions are attached to and detached from a quiz. Attaching a
  question that is already attached does nothing. Inactive questions may be
  attached, but they do not count toward the pool and are never presented.
- **FR-14** A quiz can be published only when the number of **active** questions
  attached to it is **strictly greater than** `question_count`. Otherwise
  publishing is rejected with `400` and code `quiz_pool_too_small`.
- **FR-15** While a quiz is published, its structure is frozen: `question_count`
  cannot change and questions cannot be attached or detached. Such requests are
  rejected with `409` and code `quiz_structure_frozen`. Title, difficulty and
  tags can still be changed.
- **FR-16** Unpublishing is always allowed. An unpublished quiz is hidden from
  users and no new attempt can be started. Attempts already in progress can still
  be finished.
- **FR-17** Deleting a quiz is rejected with `409` and code `in_use` when any
  attempt exists for it. Admins unpublish instead.

### 4.4 Authoring access

- **FR-18** The Django admin site registers tags, questions (with choices
  inline), quizzes (with attached questions inline) and attempts (read-only).
  Publishing, unpublishing, activating and deactivating are admin actions that
  call the same services as the API. `is_published` and `is_active` are read-only
  in the admin forms. When a quiz is published, `question_count` and the attached
  questions inline are read-only. The choices inline validates FR-8 when the
  question is active.
- **FR-19** A staff REST API under `/api/v1/admin/quizzes/` exposes the same
  operations. Every request must come from a user with `is_staff=True` who also
  holds the Django model permission listed in section 7.4.
- **FR-20** A signed-in user without staff status or without the permission
  receives `403`. An anonymous caller receives `401`.

### 4.5 Browsing quizzes

- **FR-21** `GET /api/v1/quizzes/` lists **published** quizzes only. It supports:
  - `tags`: comma-separated tag slugs. A quiz must have **all** listed tags.
  - `difficulty`: one of the three difficulty values.
  - `search`: case-insensitive match on the title.
  - `ordering`: `title`, `-title`, `created_at` or `-created_at`. The default is
    `-created_at`. Unsupported values fall back to the default.
  - `page` (default 1) and `page_size` (default 20, capped at 100).

  The response uses the existing envelope: `count`, `next`, `previous`, `results`.
- **FR-22** `GET /api/v1/quizzes/tags/` lists tags with the same pagination and an
  optional `search` on the name.
- **FR-23** `GET /api/v1/quizzes/{quiz_id}/` returns one published quiz: `id`,
  `title`, `difficulty`, `question_count`, `tags`, `created_at`, `updated_at`. An
  unpublished or missing quiz returns `404`. Browsing endpoints never return
  questions or choices.

### 4.6 Taking a quiz

- **FR-24** `POST /api/v1/quizzes/{quiz_id}/attempts/` starts an attempt and
  returns `201`. The quiz must be published, otherwise `404`. If the pool no
  longer satisfies FR-14, the request is rejected with `409` and code
  `quiz_unavailable`.
- **FR-25** If the user already has an in-progress attempt for the same quiz,
  that attempt is marked abandoned in the same transaction before the new one is
  created. The response reports its ID as `abandoned_attempt_id`.
- **FR-26** A user can have at most one in-progress attempt per quiz. The
  database enforces this.
- **FR-27** Question selection for a new attempt:
  1. Find the user's most recent attempt on this quiz.
  2. If it exists and is **abandoned**, reuse its question set (see section 7.6
     for what happens when some of those questions are no longer available).
  3. Otherwise (no earlier attempt, or the most recent one is completed), pick
     `question_count` questions at random from the pool.
- **FR-28** The questions are placed in random order. The ordered list of
  question IDs must differ from the ordered list of the user's most recent
  attempt on the same quiz.
- **FR-29** `POST /api/v1/quizzes/attempts/{attempt_id}/next-question/` serves the
  current question. The current question is the lowest-position question that has
  no outcome yet.
  - If it has not been served, the server records `served_at`, copies the
    question's `time_limit_seconds`, and records `deadline_at`.
  - If it has been served and the deadline has not passed, the same question is
    returned again with the remaining seconds. The timer does not restart.
  - If it has been served and the deadline has passed, it is recorded as
    `timed_out` and the next question becomes current and is served.
  - If no question is left, the attempt is completed and `question` is `null`.
- **FR-30** `POST /api/v1/quizzes/attempts/{attempt_id}/answers/` records the
  answer to the current served question. The body is `question_id` and
  `choice_id`.
  - `question_id` must be the current served question, otherwise `409` with code
    `not_current_question`. If no question is currently served, `409` with code
    `no_question_served`.
  - `choice_id` must belong to that question, otherwise `400`.
  - If the request arrives at or before `deadline_at` plus the grace period, the
    outcome is `correct` or `incorrect` and the selected choice is stored.
  - If it arrives later, the outcome is `timed_out` and no choice is stored.
  - The response says whether the answer was `recorded` or `timed_out`. It never
    says whether the answer was correct.
- **FR-31** The grace period allows for network delay. It is read from the
  setting `QUIZZES_ANSWER_GRACE_SECONDS`, which defaults to 2.
- **FR-32** Timeouts are applied when the attempt is next touched by
  `next-question` or `answers`. No background job is required. A missed deadline
  does **not** abandon the attempt.
- **FR-33** An attempt is completed as soon as every one of its questions has an
  outcome. On completion the server stores `correct_count` and `ended_at`.
- **FR-34** `POST /api/v1/quizzes/attempts/{attempt_id}/abandon/` marks an
  in-progress attempt as abandoned and stores `ended_at`.
- **FR-35** An attempt that is completed or abandoned can never be changed.
  `next-question`, `answers` and `abandon` on such an attempt return `409` with
  code `attempt_not_in_progress`.
- **FR-36** An in-progress attempt stays in progress until the user finishes it,
  abandons it, or starts the same quiz again. A user who leaves and comes back
  continues from the current question; questions whose deadline passed in the
  meantime are recorded as `timed_out`.
- **FR-37** Users can only see and act on their own attempts. Any attempt
  endpoint called for another user's attempt returns `404`.

### 4.7 Results

- **FR-38** `GET /api/v1/quizzes/attempts/{attempt_id}/` returns the attempt:
  `id`, `quiz` (`id`, `title`), `status`, `total_questions`, `resolved_count`
  (questions answered or timed out), `started_at`, `ended_at`.
- **FR-39** Only when the status is `completed`, the response also contains
  `correct_count`, `score_percent` (rounded to a whole number) and `questions`.
  Each entry in `questions` has `position`, `question_id`, `text`, `outcome`,
  `selected_choice_id`, `correct_choice_id` and `choices`.
- **FR-40** For in-progress and abandoned attempts, `correct_count`,
  `score_percent` and `questions` are `null`. No endpoint returns `is_correct`,
  `correct_choice_id` or an outcome for such attempts.
- **FR-41** `GET /api/v1/quizzes/attempts/` lists the caller's own attempts,
  newest first, with optional `quiz_id` and `status` filters and the standard
  pagination. List entries never include `questions`.

### 4.8 Cross-cutting

- **FR-42** Every quiz endpoint requires JWT authentication. This is already the
  project default.
- **FR-43** Errors use the existing Problem Details format. State conflicts use a
  new `409` exception that carries a machine-readable `code`.
- **FR-44** Services log outcomes with structlog, following the events app.
- **FR-45** In the OpenAPI schemas, `/api/v1/quizzes/` routes have scope
  `authenticated` and `/api/v1/admin/quizzes/` routes have scope `staff`. Neither
  appears in the public schema.

## 5. Non-Goals (Out of Scope)

- Any frontend work. No Next.js pages, components or server actions.
- Quiz creation by regular users or organizations.
- Questions with more than one correct choice, free-text answers or partial credit.
- An image or other media on the question prompt itself. Only choices can be images.
  (Replaced: questions can have an image since [question images](../question-images/design.md).)
- Shuffling the order of choices. Choices are shown in the admin-defined order.
- Skipping a question or going back to a previous one.
- Resuming an abandoned attempt.
- Automatic expiry of attempts that are left in progress.
- Pass marks, certificates, leaderboards, badges or sharing.
- Limits on how many times a user can take a quiz.
- A staff API for viewing other users' attempts. Admins use the Django admin site.
- Background jobs. Nothing here needs Celery.
- Checking the decoded content of uploaded images. As with event covers, only the
  declared content type and size are checked.

## 6. Design Considerations

There is no UI in this feature. The API is designed so that a later frontend can
follow this loop through the Next.js server (the browser must never call Django
directly):

1. List quizzes, optionally filtered by tags and difficulty.
2. Start an attempt.
3. Call `next-question`, show the question and a countdown from
   `seconds_remaining`.
4. Call `answers`. Repeat from step 3 until `status` is `completed`.
5. Fetch the attempt to show the score and the review.

The server is the only source of truth for time. The client countdown is for
display only.

## 7. Technical Considerations

### 7.1 Where the code goes

Create a new app that follows the documented per-app layout
(`backend/docs/AGENTS.MD`). Use `backend/apps/events/` as the reference.

```text
backend/apps/quizzes/
  __init__.py
  apps.py            QuizzesConfig: name "apps.quizzes", label "quizzes"
  models.py          data model and constraints only
  exceptions.py      Conflict (HTTP 409)
  permissions.py     staff + model-permission helpers
  selectors.py       all reads
  services.py        all writes and business rules
  serializers.py     input and output serializers (plain Serializer classes)
  apis.py            thin *Api views
  urls.py            api_v1_urlpatterns
  admin.py           Django admin registration
  migrations/0001_initial.py
  tests/             factories.py and test_*.py
  docs/AGENTS.MD, docs/architecture.md
```

### 7.2 Changes to existing files

| File | Change |
| --- | --- |
| `backend/config/settings/base.py` | Add `apps.quizzes` to `INSTALLED_APPS`, add an `apps.quizzes` logger, add `QUIZZES_ANSWER_GRACE_SECONDS` (env override, default 2). |
| `backend/config/urls.py` | Mount the app's `api_v1_urlpatterns` at `""`, as the users app does. |
| `backend/config/api_schema.py` | Classify `/api/v1/admin/quizzes/` as `staff`. Today only `/api/v1/admin/users/` is. |
| `backend/docs/api/endpoints.md` | Add every new route. |
| `backend/docs/api/README.md` | Add a quiz section with the test targets. |
| `backend/docs/api/openapi-internal.yaml` | Regenerate with the documented script. |
| `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` | Add the new app. |
| `docs/features.md`, `docs/architecture.md`, `AGENTS.md` | Add the new app. |

No new dependency is needed.

### 7.3 Data model

All models have `created_at` and `updated_at` unless stated. Primary keys use the
project default (`BigAutoField`).

**`Tag`**

| Field | Type | Notes |
| --- | --- | --- |
| `name` | `CharField(50)` | |
| `slug` | `SlugField(60, unique=True)` | Generated by the service. |

**`Question`**

| Field | Type | Notes |
| --- | --- | --- |
| `text` | `TextField(max_length=1000)` | |
| `time_limit_seconds` | `PositiveIntegerField` | Check constraint: 5 to 3600. |
| `is_active` | `BooleanField(default=False)` | |
| `tags` | `ManyToManyField(Tag, related_name="questions", blank=True)` | |
| `created_by` | `ForeignKey(user, SET_NULL, null=True)` | |

**`Choice`** (ordered by `position`, then `id`)

| Field | Type | Notes |
| --- | --- | --- |
| `question` | `ForeignKey(Question, CASCADE, related_name="choices")` | |
| `text` | `CharField(255, null=True, blank=True)` | |
| `image` | `ImageField(upload_to="quizzes/choices/", null=True, blank=True)` | |
| `is_correct` | `BooleanField(default=False)` | |
| `position` | `PositiveSmallIntegerField(default=0)` | |

Constraints: a check constraint for "exactly one of `text` and `image`", repeated
in `clean()`. A partial unique constraint on `question` where `is_correct` is
true, so the database guarantees at most one correct choice.

**`Quiz`**

| Field | Type | Notes |
| --- | --- | --- |
| `title` | `CharField(255)` | |
| `difficulty` | `CharField(16, choices=QuizDifficulty)` | `easy`, `intermediate`, `difficult`. |
| `question_count` | `PositiveSmallIntegerField` | Check constraint: 2 or more. |
| `is_published` | `BooleanField(default=False)` | |
| `tags` | `ManyToManyField(Tag, related_name="quizzes", blank=True)` | |
| `questions` | `ManyToManyField(Question, through="QuizQuestion", related_name="quizzes")` | |
| `created_by` | `ForeignKey(user, SET_NULL, null=True)` | |

**`QuizQuestion`** (the link between a quiz and a question)

| Field | Type | Notes |
| --- | --- | --- |
| `quiz` | `ForeignKey(Quiz, CASCADE)` | |
| `question` | `ForeignKey(Question, CASCADE)` | |
| `created_at` | `DateTimeField(auto_now_add=True)` | No `updated_at`. |

Constraint: unique on (`quiz`, `question`).

**`QuizAttempt`** (ordered by `-started_at`)

| Field | Type | Notes |
| --- | --- | --- |
| `quiz` | `ForeignKey(Quiz, PROTECT, related_name="attempts")` | |
| `user` | `ForeignKey(user, CASCADE, related_name="quiz_attempts")` | |
| `status` | `CharField(16, choices=AttemptStatus)` | `in_progress`, `completed`, `abandoned`. |
| `total_questions` | `PositiveSmallIntegerField` | Copy of `question_count` at start. |
| `correct_count` | `PositiveSmallIntegerField(null=True)` | Set on completion. |
| `started_at` | `DateTimeField(auto_now_add=True)` | |
| `ended_at` | `DateTimeField(null=True)` | Set on completion or abandonment. |

Constraint: partial unique on (`user`, `quiz`) where `status` is `in_progress`.
Index on (`user`, `quiz`, `-started_at`).

**`QuizAttemptQuestion`** (one row per question in an attempt, ordered by `position`)

| Field | Type | Notes |
| --- | --- | --- |
| `attempt` | `ForeignKey(QuizAttempt, CASCADE, related_name="attempt_questions")` | |
| `question` | `ForeignKey(Question, PROTECT)` | |
| `position` | `PositiveSmallIntegerField` | 1-based order in this attempt. |
| `time_limit_seconds` | `PositiveIntegerField(null=True)` | Copied when served. |
| `served_at` | `DateTimeField(null=True)` | |
| `deadline_at` | `DateTimeField(null=True)` | |
| `answered_at` | `DateTimeField(null=True)` | |
| `selected_choice` | `ForeignKey(Choice, PROTECT, null=True)` | |
| `outcome` | `CharField(16, choices=AttemptQuestionOutcome)` | `pending` (default), `correct`, `incorrect`, `timed_out`. |

Constraints: unique on (`attempt`, `position`) and on (`attempt`, `question`).

The time limit is copied when the question is served so that a later edit to the
question cannot change a timer that is already running.

Partial unique constraints and check constraints work on both SQLite (dev and
test) and PostgreSQL (production). Do not use PostgreSQL-only fields.

### 7.4 API

All paths are under `/api/v1/`. Mount them the way `backend/apps/users/urls.py`
mounts `auth/` and `admin/users/`: one `api_v1_urlpatterns` list containing a
`quizzes/` include and an `admin/quizzes/` include.

**User endpoints** (any authenticated user)

| Method | Path | Purpose | Success |
| --- | --- | --- | --- |
| GET | `quizzes/` | List published quizzes (FR-21) | 200 |
| GET | `quizzes/tags/` | List tags (FR-22) | 200 |
| GET | `quizzes/{quiz_id}/` | Quiz detail (FR-23) | 200 |
| POST | `quizzes/{quiz_id}/attempts/` | Start or restart an attempt (FR-24 to FR-28) | 201 |
| GET | `quizzes/attempts/` | List my attempts (FR-41) | 200 |
| GET | `quizzes/attempts/{attempt_id}/` | Attempt detail and results (FR-38 to FR-40) | 200 |
| POST | `quizzes/attempts/{attempt_id}/next-question/` | Serve the current question (FR-29) | 200 |
| POST | `quizzes/attempts/{attempt_id}/answers/` | Answer the current question (FR-30) | 200 |
| POST | `quizzes/attempts/{attempt_id}/abandon/` | Abandon the attempt (FR-34) | 200 |

**Staff endpoints** (prefix `admin/quizzes/`; `is_staff` plus the listed permission)

| Method | Path | Permission | Success |
| --- | --- | --- | --- |
| GET | `tags/` | `quizzes.view_tag` | 200 |
| POST | `tags/` | `quizzes.add_tag` | 201 |
| PATCH | `tags/{tag_id}/` | `quizzes.change_tag` | 200 |
| DELETE | `tags/{tag_id}/` | `quizzes.delete_tag` | 204 |
| GET | `questions/` | `quizzes.view_question` | 200 |
| POST | `questions/` | `quizzes.add_question` | 201 |
| GET | `questions/{question_id}/` | `quizzes.view_question` | 200 |
| PATCH | `questions/{question_id}/` | `quizzes.change_question` | 200 |
| DELETE | `questions/{question_id}/` | `quizzes.delete_question` | 204 |
| POST | `questions/{question_id}/activate/` | `quizzes.change_question` | 200 |
| POST | `questions/{question_id}/deactivate/` | `quizzes.change_question` | 200 |
| POST | `questions/{question_id}/choices/` | `quizzes.add_choice` | 201 |
| PATCH | `questions/{question_id}/choices/{choice_id}/` | `quizzes.change_choice` | 200 |
| DELETE | `questions/{question_id}/choices/{choice_id}/` | `quizzes.delete_choice` | 204 |
| GET | (prefix root) | `quizzes.view_quiz` | 200 |
| POST | (prefix root) | `quizzes.add_quiz` | 201 |
| GET | `{quiz_id}/` | `quizzes.view_quiz` | 200 |
| PATCH | `{quiz_id}/` | `quizzes.change_quiz` | 200 |
| DELETE | `{quiz_id}/` | `quizzes.delete_quiz` | 204 |
| POST | `{quiz_id}/publish/` | `quizzes.change_quiz` | 200 |
| POST | `{quiz_id}/unpublish/` | `quizzes.change_quiz` | 200 |
| POST | `{quiz_id}/questions/` | `quizzes.change_quiz` | 200 |
| DELETE | `{quiz_id}/questions/{question_id}/` | `quizzes.change_quiz` | 204 |

Notes for the staff endpoints:

- Staff list endpoints use the standard pagination. `questions/` filters by
  `tags`, `is_active`, `quiz_id` and `search`. The quiz list filters by `tags`,
  `difficulty`, `is_published` and `search`, and includes unpublished quizzes.
- Quiz and question payloads take `tag_ids` (a list of tag IDs). On `PATCH`, a
  supplied `tag_ids` replaces the whole set; an omitted `tag_ids` leaves it alone.
- A new question is always created inactive and without choices. Choices are
  added through the choices endpoint, then the question is activated. There is
  one way to do this, on purpose.
- The choices endpoints accept JSON (for text choices) and multipart form data
  (for image choices). A request must not contain both `text` and `image`. On
  `PATCH`, sending `text` removes the image and sending `image` removes the text.
- `POST {quiz_id}/questions/` takes `question_ids` (a list) and attaches them.
- Staff output serializers include `is_correct`. User serializers never do. Keep
  them as separate classes so that a field cannot leak by accident.

**Example: serve a question**

```json
{
  "attempt_id": 12,
  "status": "in_progress",
  "position": 1,
  "total_questions": 10,
  "question": {
    "id": 41,
    "text": "Which city is the capital of Kenya?",
    "time_limit_seconds": 30,
    "choices": [
      {"id": 101, "text": "Nairobi", "image_url": null},
      {"id": 102, "text": null, "image_url": "https://example.com/media/quizzes/choices/41-1f0c.png"}
    ]
  },
  "served_at": "2026-12-01T10:00:00Z",
  "deadline_at": "2026-12-01T10:00:30Z",
  "seconds_remaining": 30
}
```

When no question is left, `status` is `completed` and `position`, `question`,
`served_at`, `deadline_at` and `seconds_remaining` are `null`.

**Example: answer a question**

Request: `{"question_id": 41, "choice_id": 101}`

```json
{
  "attempt_id": 12,
  "status": "in_progress",
  "position": 1,
  "result": "recorded",
  "resolved_count": 1,
  "total_questions": 10
}
```

`result` is `recorded` or `timed_out`. `status` becomes `completed` when this was
the last question.

**Example: completed attempt**

```json
{
  "id": 12,
  "quiz": {"id": 3, "title": "African Capitals"},
  "status": "completed",
  "total_questions": 10,
  "resolved_count": 10,
  "started_at": "2026-12-01T10:00:00Z",
  "ended_at": "2026-12-01T10:04:10Z",
  "correct_count": 7,
  "score_percent": 70,
  "questions": [
    {
      "position": 1,
      "question_id": 41,
      "text": "Which city is the capital of Kenya?",
      "outcome": "correct",
      "selected_choice_id": 101,
      "correct_choice_id": 101,
      "choices": [
        {"id": 101, "text": "Nairobi", "image_url": null},
        {"id": 102, "text": null, "image_url": "https://example.com/media/quizzes/choices/41-1f0c.png"}
      ]
    }
  ]
}
```

### 7.5 Errors

All errors go through `config.exceptions.problem_details_exception_handler`.

| Status | When |
| --- | --- |
| 400 | Invalid input, or a rule about the shape of the data (FR-1, FR-8, FR-9, FR-14, bad `choice_id`). |
| 401 | No valid JWT. |
| 403 | Staff API called without `is_staff` or without the model permission. |
| 404 | Not found, quiz not published, or attempt owned by another user. |
| 409 | The request is valid but the current state forbids it. |

DRF has no `409` exception and the repo has none yet. Add
`apps/quizzes/exceptions.py` with `class Conflict(APIException)` using
`status_code = 409`. Raise it with a `code` so the handler adds `code` to the
response. Codes:

| Code | Requirement |
| --- | --- |
| `quiz_structure_frozen` | FR-15 |
| `question_in_published_quiz` | FR-10, FR-11 |
| `in_use` | FR-11, FR-17 |
| `quiz_unavailable` | FR-24 |
| `not_current_question` | FR-30 |
| `no_question_served` | FR-30 |
| `attempt_not_in_progress` | FR-35 |

`question_not_ready` and `quiz_pool_too_small` are `400` validation errors.
Deletes blocked by `PROTECT` raise Django's `ProtectedError`; the service catches
it and raises `Conflict` with code `in_use`.

**Last Updated**: 2026-12-01 01:59 UTC+1. Implementation additions: a start that
loses a concurrent race twice raises `Conflict` with the default code `conflict`
(not listed above). Starting an attempt on an unpublished quiz is `404`; the
`quiz_unavailable` `409` is for a published quiz whose active pool is no longer
larger than `question_count`.

### 7.6 Question selection and ordering

Put this in one service function so it can be tested alone. Give it an optional
`rng: random.Random | None` argument so tests can pass a seeded generator.

```text
eligible = IDs of active questions attached to the quiz
previous = the user's most recent attempt on this quiz (before the new one), or none

if previous exists and previous.status == abandoned:
    kept = [id for id in previous question IDs if id in eligible]
    if len(kept) > question_count:
        chosen = random sample of question_count from kept
    else:
        spare = eligible minus kept
        chosen = kept + random sample of (question_count - len(kept)) from spare
else:
    chosen = random sample of question_count from eligible

shuffle chosen
if previous exists and chosen == previous question IDs in order:
    rotate chosen left by one position
```

Why this is safe:

- `question_count` is at least 2 and question IDs are unique, so rotating by one
  always gives a different order.
- A published quiz has more eligible questions than `question_count`, so there are
  always enough spare questions.
- The `kept` logic only matters when an admin unpublished and edited the quiz
  between the two attempts. In the normal case `kept` is the whole previous set.

When FR-25 applies, the attempt that was just auto-abandoned is the "previous"
attempt, so restarting mid-quiz also reuses the same questions.

Select in Python with `random.sample` on a list of IDs. Pools are small. Do not
use `order_by("?")`.

### 7.7 Attempt state

```text
            start
              |
              v
        +-------------+   every question has an outcome   +-----------+
        | in_progress | --------------------------------> | completed |
        +-------------+                                   +-----------+
              |
              |  abandon endpoint, or the user starts the same quiz again
              v
         +-----------+
         | abandoned |
         +-----------+
```

`completed` and `abandoned` are final.

Run every attempt mutation inside `transaction.atomic()` and load the attempt
with `select_for_update()`, so two simultaneous requests cannot both answer the
same question. `select_for_update()` does nothing on SQLite, which is fine for
tests.

Read `timezone.now()` once per service call and use that one value for every
comparison in the call.

### 7.8 Permissions

- User endpoints rely on the default `IsAuthenticated`. Ownership of an attempt is
  enforced in the selector by filtering on `user`, which is why another user's
  attempt is a `404` and not a `403`.
- Staff endpoints use `permission_classes = [IsStaffUser, HasPermission]`, both
  from `backend/apps/users/permissions.py`.
- `HasPermission` reads one `required_permission` attribute from the view. Staff
  views need a different permission per HTTP method. Add a small base view in the
  quizzes app that holds a dictionary from method to permission and exposes
  `required_permission` as a property that looks up `self.request.method`.
- The property must fail closed. `HasPermission` allows the request when
  `required_permission` is empty, so for a method that is not in the dictionary
  return a permission name that does not exist instead of `None`.
- Write permissions as `app_label.codename`, for example `quizzes.add_quiz`.
- Known limitation in existing code: `HasPermission` first looks for a
  `permissions` claim at the top level of the JWT, but tokens store bare codenames
  under `policies.permissions`. That lookup never matches, so the decision falls
  through to `user.has_perm(...)`, which reads the database. This is the behavior
  we want, because removing a permission takes effect at once. Do not change
  `HasPermission` in this feature. (Since 2026-12-29 tokens carry no permissions
  and `HasPermission` calls only `user.has_perm(...)`.)
- Superusers pass `has_perm` for every permission.
- In the Django admin site, the attached-questions inline is governed by the
  `QuizQuestion` model permissions, so an admin role needs those as well.

### 7.9 Django admin and the rules

The Django admin site writes through the ORM, not through the services. The rules
still hold because:

- `is_published` and `is_active` are read-only in forms and are changed only by
  admin actions that call the services.
- `question_count` and the attached-questions inline are read-only while a quiz is
  published.
- The choices inline formset validates FR-8 for an active question.
- The database constraints in section 7.3 always apply.
- Starting an attempt re-checks the pool (FR-24).

### 7.10 Images

Follow the event cover code in `backend/apps/events/services.py`: check the
declared content type and the size, generate the stored filename as
`<question_id>-<uuid>.<ext>`, and delete the old file when an image is replaced
or removed. Build absolute URLs with `request.build_absolute_uri`, as
`EventDetailSerializer` does. Copy the two constants into the quizzes app; do not
refactor the events app.

Image tests must point `MEDIA_ROOT` at `tmp_path`, as
`backend/apps/events/tests/test_api_cover.py` does, because the test settings do
not define it.

### 7.11 Tests

Follow `backend/docs/testing.md`. Put tests in `backend/apps/quizzes/tests/` with
factory-boy factories, `pytestmark = pytest.mark.django_db` and DRF `APIClient`.
Reuse `UserFactory` and `StaffUserFactory` from
`backend/apps/users/tests/factories.py`. Include `test_api_versioning.py` and
`test_api_docs.py` in the same shape as the events app.

## 8. Success Metrics

This is a backend-only feature, so success is measured by verifiable behavior:

1. Every requirement FR-1 to FR-45 is covered by at least one automated test.
2. `task test:backend`, `task lint:backend` and `task typecheck:backend` pass.
3. No response for an in-progress or abandoned attempt contains `is_correct`,
   `correct_choice_id` or an outcome. A test asserts this for every user endpoint.
4. Across 50 abandon-and-restart cycles in a test, the question set is always
   identical to the previous attempt and the order is never identical.
5. Across repeated fresh starts in a test, every drawn question belongs to the
   quiz's active pool and the draw always has exactly `question_count` questions.
6. A late answer (after the deadline plus the grace period) is always stored as
   `timed_out`.
7. The internal schema lists every new route with the correct scope, and the
   public schema lists none of them.

## 9. Open Questions

These are assumptions made while drafting. Each is implemented as written unless
changed.

1. **Retakes after a completed attempt** are allowed without limit and use a fresh
   random draw from the pool. Only an abandoned attempt reuses the same questions.
2. **`question_count` must be at least 2.** With one question a different order is
   impossible.
3. **A choice is text or an image, never both.** The question prompt is text only.
   (Replaced: a question can have an image beside its text, see [question images](../question-images/design.md).)
4. **Several tags in a filter mean "all of them"**, not "any of them".
5. **Attempts in progress survive unpublishing** and can be finished.
6. **An attempt left in progress never expires on its own.**
7. **A quiz has no description field.** Only the fields that were requested.
8. **The grace period for answers is 2 seconds.**

**Last Updated**: 2026-12-01 01:59 UTC+1. Implemented as written. The grace
period is the setting `QUIZZES_ANSWER_GRACE_SECONDS` (default 2). The staff tag
detail route supports only `PATCH` and `DELETE`; the staff API has 23 operations
and the user API 9, 32 in total.
9. **Time limits range from 5 to 3600 seconds.**
