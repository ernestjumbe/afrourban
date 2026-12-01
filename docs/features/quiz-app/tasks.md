# Quiz App (Backend) Tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md` does not exist in this repository).

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`, for example `2026-12-01 14:30:00 UTC+1`.
- Run every command from `backend/` unless a task says otherwise.
- `FR-n` refers to a numbered requirement in the design document.
- Sub-tasks under a `**Parallel Group**` marker can be done at the same time.
  Everything else is done in the order listed.
- Reference app: copy the style of `backend/apps/events/` (models, services,
  serializers, views, tests). Do not change the events app.

### Rules for parallel groups

1. Each sub-task in a group owns the files named in it. Do not edit a file that
   another sub-task in the same group owns.
2. Test sub-tasks create only their own test file. If a test shows a defect in
   application code, do not fix the application code. Write down the failing test
   and the cause. The integration sub-task after the group fixes it.
3. Do not edit `tests/factories.py` after Phase 1 inside a parallel group. Put
   extra helpers in your own test file.

## Shared contracts

These names and shapes are fixed. Parallel sub-tasks rely on them.

### Errors

- A `400` for a single field: `raise ValidationError({"field": ["message"]})`
  (`rest_framework.exceptions.ValidationError`).
- A `400` that needs a `code` (`question_not_ready`, `quiz_pool_too_small`):
  `raise ValidationError("message", code="question_not_ready")`. The detail must
  be a string, not a dict, or the Problem Details handler will not output `code`.
- A `409`: `raise Conflict("message", code="quiz_structure_frozen")`
  (`apps.quizzes.exceptions.Conflict`).
- A missing object: selectors and services raise `Model.DoesNotExist`. Views
  convert it to `NotFound("Quiz not found.")` and similar.

### Selectors (`apps/quizzes/selectors.py`)

```python
# Phase 2
def tag_list(*, search: str | None = None) -> QuerySet[Tag]            # ordered by name
def tag_get_by_id(*, tag_id: int) -> Tag
def question_list(*, tag_slugs: Sequence[str] | None = None, is_active: bool | None = None,
                  quiz_id: int | None = None, search: str | None = None) -> QuerySet[Question]
def question_get_by_id(*, question_id: int) -> Question                # prefetch tags, choices, quizzes
def choice_get_by_id(*, question_id: int, choice_id: int) -> Choice
def quiz_list(*, published_only: bool, tag_slugs: Sequence[str] | None = None,
              difficulty: str | None = None, is_published: bool | None = None,
              search: str | None = None, ordering: str = "-created_at") -> QuerySet[Quiz]
def quiz_get_by_id(*, quiz_id: int, published_only: bool = False) -> Quiz
def quiz_eligible_question_ids(*, quiz: Quiz) -> list[int]             # active questions attached to the quiz

# Phase 3
def attempt_list_for_user(*, user, quiz_id: int | None = None,
                          status: str | None = None) -> QuerySet[QuizAttempt]
def attempt_get_for_user(*, user, attempt_id: int) -> QuizAttempt
def attempt_get_latest_for_user(*, user, quiz: Quiz) -> QuizAttempt | None
```

- `tag_slugs` means "has all of these tags" (FR-21).
- `quiz_list(published_only=True)` ignores `is_published`.
- Both attempt querysets annotate `resolved_count` (attempt questions whose
  outcome is not `pending`). Views always serialize an attempt loaded through
  `attempt_get_for_user`, so the annotation is always present.

### Services (`apps/quizzes/services.py`)

```python
_UNSET = object()   # "this argument was not supplied"

# Phase 2
def tag_create(*, name: str) -> Tag
def tag_update(*, tag: Tag, name: str) -> Tag
def tag_delete(*, tag: Tag) -> None

def question_create(*, actor, text: str, time_limit_seconds: int,
                    tag_ids: Sequence[int] | None = None) -> Question
def question_update(*, question: Question, text=_UNSET, time_limit_seconds=_UNSET,
                    tag_ids=_UNSET) -> Question
def question_delete(*, question: Question) -> None
def question_activate(*, question: Question) -> Question
def question_deactivate(*, question: Question) -> Question

def validate_choice_image(*, uploaded_file: UploadedFile) -> UploadedFile
def choice_create(*, question: Question, text: str | None = None,
                  image: UploadedFile | None = None, is_correct: bool = False,
                  position: int = 0) -> Choice
def choice_update(*, choice: Choice, text=_UNSET, image=_UNSET, is_correct=_UNSET,
                  position=_UNSET) -> Choice
def choice_delete(*, choice: Choice) -> None

def quiz_create(*, actor, title: str, difficulty: str, question_count: int,
                tag_ids: Sequence[int] | None = None) -> Quiz
def quiz_update(*, quiz: Quiz, title=_UNSET, difficulty=_UNSET, question_count=_UNSET,
                tag_ids=_UNSET) -> Quiz
def quiz_delete(*, quiz: Quiz) -> None
def quiz_publish(*, quiz: Quiz) -> Quiz
def quiz_unpublish(*, quiz: Quiz) -> Quiz
def quiz_questions_attach(*, quiz: Quiz, question_ids: Sequence[int]) -> Quiz
def quiz_question_detach(*, quiz: Quiz, question_id: int) -> None

# Phase 3
def attempt_select_question_ids(*, eligible_ids: Sequence[int], question_count: int,
                                previous_ids: Sequence[int] | None,
                                previous_was_abandoned: bool,
                                rng: random.Random | None = None) -> list[int]
def attempt_start(*, user, quiz: Quiz, rng: random.Random | None = None) -> AttemptStartResult
def attempt_serve_next_question(*, user, attempt_id: int) -> AttemptServeResult
def attempt_answer(*, user, attempt_id: int, question_id: int,
                   choice_id: int) -> AttemptAnswerResult
def attempt_abandon(*, user, attempt_id: int) -> QuizAttempt
```

Result types are frozen dataclasses defined in `services.py`:

| Dataclass | Fields |
| --- | --- |
| `AttemptStartResult` | `attempt: QuizAttempt`, `abandoned_attempt_id: int \| None` |
| `AttemptServeResult` | `attempt: QuizAttempt`, `attempt_question: QuizAttemptQuestion \| None`, `seconds_remaining: int \| None` |
| `AttemptAnswerResult` | `attempt: QuizAttempt`, `attempt_question: QuizAttemptQuestion`, `result: str` (`"recorded"` or `"timed_out"`), `resolved_count: int` |

Attempt services take `attempt_id` and `user` and load the attempt themselves
inside the transaction with `select_for_update()`. They raise
`QuizAttempt.DoesNotExist` when the attempt does not belong to the user.

### Response shapes

User shapes are in design section 7.4. Staff shapes:

| Object | Fields |
| --- | --- |
| Tag | `id`, `name`, `slug`, `created_at`, `updated_at` |
| Staff choice | `id`, `question_id`, `text`, `image_url`, `is_correct`, `position` |
| Staff question | `id`, `text`, `time_limit_seconds`, `is_active`, `tags` (list of Tag), `choices` (list of Staff choice), `quiz_ids`, `created_at`, `updated_at` |
| Staff quiz | `id`, `title`, `difficulty`, `question_count`, `is_published`, `tags` (list of Tag), `question_ids`, `active_question_count`, `created_at`, `updated_at` |
| User quiz | `id`, `title`, `difficulty`, `question_count`, `tags` (list of `id`, `name`, `slug`), `created_at`, `updated_at` |

- Every list endpoint returns `count`, `next`, `previous`, `results` and accepts
  `page` (default 1) and `page_size` (default 20, capped at 100).
- `activate` and `deactivate` return the Staff question. `publish`, `unpublish`
  and attaching questions return the Staff quiz.
- Starting an attempt returns the attempt detail shape (FR-38 to FR-40) plus
  `abandoned_attempt_id`.

Staff request bodies:

| Endpoint | Body |
| --- | --- |
| Tag create and update | `name` |
| Question create | `text`, `time_limit_seconds`, optional `tag_ids` |
| Question update | any of `text`, `time_limit_seconds`, `tag_ids` |
| Choice create | `text` or `image` (exactly one), optional `is_correct`, `position` |
| Choice update | any of `text`, `image`, `is_correct`, `position` (never both `text` and `image`) |
| Quiz create | `title`, `difficulty`, `question_count`, optional `tag_ids` |
| Quiz update | any of `title`, `difficulty`, `question_count`, `tag_ids` |
| Attach questions | `question_ids` (non-empty list) |

An ID in `tag_ids` or `question_ids` that does not exist is a `400` on that field.

## Tasks

### Phase 1: Foundation

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-01 01:24:30 UTC+1
**Phase Completed**: 2026-12-01 01:29:43 UTC+1

- [x] 1.0 Create the quizzes app, its data model and shared building blocks
  - **Relevant Documentation:**
    - `backend/apps/events/docs/architecture.md` - Closest existing app: model constraints, service and audit patterns, image handling
    - `backend/apps/events/docs/AGENTS.MD` - Layout of a domain app and its docs
    - `backend/config/docs/AGENTS.MD` - Settings modules, logger naming, schema scoping file
    - `backend/docs/AGENTS.MD` - Per-app file layout and commands
    - `backend/docs/architecture.md` - Routing, authentication defaults, Problem Details
    - `backend/docs/testing.md` - Pytest configuration and how tests are organized
    - `backend/docs/setup.md` - Settings selection for native commands
    - `docs/features/quiz-app/design.md` - Requirements and design decisions (sections 7.1 to 7.3, 7.5, 7.8)
    - `docs/AGENTS.MD` - Project orientation
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - [x] 1.1 Create the app skeleton and register it
    - Create `backend/apps/quizzes/__init__.py`, `migrations/__init__.py` and `tests/__init__.py` (all empty).
    - Create `backend/apps/quizzes/apps.py` with `QuizzesConfig`: `default_auto_field = "django.db.models.BigAutoField"`, `name = "apps.quizzes"`, `label = "quizzes"`.
    - In `backend/config/settings/base.py`: add `"apps.quizzes"` to `INSTALLED_APPS` after `"apps.events"`; add an `"apps.quizzes"` logger identical to the `"apps.events"` one; add `QUIZZES_ANSWER_GRACE_SECONDS = int(os.environ.get("QUIZZES_ANSWER_GRACE_SECONDS", "2"))` next to the `USERS_*` settings.
    - Check: `poetry run python manage.py check --settings=config.settings.test` reports no issues.
    - **Started**: 2026-12-01 01:24:30 UTC+1
    - **Completed**: 2026-12-01 01:25:02 UTC+1
    - **Duration**: 0m 32s
    - **Implementation notes**: App skeleton created, registered in INSTALLED_APPS and LOGGING; QUIZZES_ANSWER_GRACE_SECONDS added; manage.py check clean.
  - [x] 1.2 Write the models
    - Create `backend/apps/quizzes/models.py` exactly as design section 7.3 describes.
    - Choice classes: `QuizDifficulty` (`easy`, `intermediate`, `difficult`), `AttemptStatus` (`in_progress`, `completed`, `abandoned`), `AttemptQuestionOutcome` (`pending`, `correct`, `incorrect`, `timed_out`).
    - Models: `Tag`, `Question`, `Choice`, `Quiz`, `QuizQuestion`, `QuizAttempt`, `QuizAttemptQuestion`.
    - Class constants: `Tag.NAME_MAX_LENGTH = 50`, `Tag.SLUG_MAX_LENGTH = 60`, `Question.TEXT_MAX_LENGTH = 1000`, `Question.MIN_TIME_LIMIT_SECONDS = 5`, `Question.MAX_TIME_LIMIT_SECONDS = 3600`, `Choice.TEXT_MAX_LENGTH = 255`, `Quiz.TITLE_MAX_LENGTH = 255`, `Quiz.MIN_QUESTION_COUNT = 2`.
    - Constraint names: `quizzes_question_time_limit_range`, `quizzes_choice_text_xor_image`, `quizzes_choice_one_correct_per_question`, `quizzes_quiz_question_count_min`, `quizzes_quizquestion_unique`, `quizzes_attempt_one_in_progress`, `quizzes_attemptquestion_unique_position`, `quizzes_attemptquestion_unique_question`.
    - Add `clean()` to `Question`, `Choice` and `Quiz` that trims text and repeats the checks (FR-4, FR-5, FR-12), a `__str__` on every model, `help_text` on every field, and the orderings and index named in the design.
    - Use `settings.AUTH_USER_MODEL` for user foreign keys.
    - **Started**: 2026-12-01 01:25:03 UTC+1
    - **Completed**: 2026-12-01 01:25:48 UTC+1
    - **Duration**: 0m 45s
    - **Implementation notes**: Seven models and three TextChoices in models.py; XOR constraint treats '' as empty because ImageField stores ''.
  - [x] 1.3 Create the migration (after 1.2)
    - Run `poetry run python manage.py makemigrations quizzes --settings=config.settings.test`. It must create `backend/apps/quizzes/migrations/0001_initial.py`.
    - Check: `poetry run python manage.py makemigrations --check --dry-run --settings=config.settings.test` reports no changes.
    - **Started**: 2026-12-01 01:25:48 UTC+1
    - **Completed**: 2026-12-01 01:25:48 UTC+1
    - **Duration**: 0m 0s
    - **Implementation notes**: 0001_initial.py generated; makemigrations --check clean.
  - **Parallel Group A** (after 1.3 completes):
    - [x] 1.4 Add the conflict exception and the staff permission helper
      - Create `backend/apps/quizzes/exceptions.py` with `class Conflict(APIException)`: `status_code = 409`, `default_detail = "The request conflicts with the current state."`, `default_code = "conflict"`.
      - Create `backend/apps/quizzes/permissions.py` with `UNMAPPED_METHOD_PERMISSION = "quizzes.__unmapped__"`, `STAFF_PERMISSION_CLASSES = [IsStaffUser, HasPermission]` (imported from `apps.users.permissions`), and `class StaffModelPermissionMixin` holding `required_permissions: dict[str, str] = {}` and a `required_permission` property that returns `self.required_permissions.get(self.request.method, UNMAPPED_METHOD_PERMISSION)` (design section 7.8).
      - Create `backend/apps/quizzes/tests/test_permissions.py`: a mapped method returns its permission; an unmapped method returns the sentinel, never `None`.
      - **Started**: 2026-12-01 01:25:52 UTC+1
      - **Completed**: 2026-12-01 01:29:09 UTC+1
      - **Duration**: 3m 17s
      - **Implementation notes**: Conflict (409) and StaffModelPermissionMixin with fail-closed sentinel; 4 tests.
    - [x] 1.5 Add test factories and model tests
      - Create `backend/apps/quizzes/tests/factories.py` with `TagFactory`, `QuestionFactory`, `TextChoiceFactory`, `QuizFactory`, `QuizQuestionFactory`, `QuizAttemptFactory`, `QuizAttemptQuestionFactory`.
      - Add helpers: `make_ready_question(*, choice_count=4, active=True, time_limit_seconds=30)` (a question with text choices and exactly one correct), `make_published_quiz(*, question_count=3, pool_size=5)` (a published quiz whose pool is larger than its question count), and `choice_uploaded_image(*, name="choice.png", content_type="image/png")` (copy the 1x1 PNG approach from the events factories).
      - Create `backend/apps/quizzes/tests/test_models.py`: one test per database constraint in design section 7.3 (expect `IntegrityError` inside `transaction.atomic()`), plus `clean()` tests for text-or-image and trimming.
      - **Started**: 2026-12-01 01:25:52 UTC+1
      - **Completed**: 2026-12-01 01:29:09 UTC+1
      - **Duration**: 3m 17s
      - **Implementation notes**: Factories (+_TypedFactory base for mypy), 3 helpers, 37 model tests.
    - [x] 1.6 Classify the staff quiz API in the schema
      - In `backend/config/api_schema.py`, replace `_STAFF_PREFIX` with `_STAFF_PREFIXES = ("/api/v1/admin/users/", "/api/v1/admin/quizzes/")` and update `classify_endpoint_scope` to use it (`str.startswith` accepts a tuple).
      - Check: `poetry run pytest apps/users/tests/test_api_docs.py -q` still passes.
      - **Started**: 2026-12-01 01:25:52 UTC+1
      - **Completed**: 2026-12-01 01:29:09 UTC+1
      - **Duration**: 3m 17s
      - **Implementation notes**: _STAFF_PREFIXES tuple covers admin/users and admin/quizzes.
  - [x] 1.7 Create component documentation (after Parallel Group A completes)
    - Create `backend/apps/quizzes/docs/AGENTS.MD` - overview, quick reference, structure, key concepts, pointer to `architecture.md`. Copy the section layout of `backend/apps/events/docs/AGENTS.MD`.
    - Create `backend/apps/quizzes/docs/architecture.md` - data model, constraints, and the decisions made so far. Copy the section layout of `backend/apps/events/docs/architecture.md`.
    - Describe only what exists in the code at this point.
    - **Do NOT use README.md.** Keep the flat `docs/` layout the other apps use.
    - **Started**: 2026-12-01 01:29:12 UTC+1
    - **Completed**: 2026-12-01 01:29:30 UTC+1
    - **Duration**: 0m 18s
    - **Implementation notes**: AGENTS.MD and architecture.md created under backend/apps/quizzes/docs.
  - [x] 1.8 Create phase completion summary
    - Run `poetry run pytest apps/quizzes -q` and `poetry run ruff check apps/quizzes config` first; both must pass.
    - Create `docs/tasks/TASK-1.0-QUIZ-FOUNDATION-COMPLETION-SUMMARY.md`
    - Include: what was implemented, design decisions, key files created, testing done
    - **Started**: 2026-12-01 01:29:30 UTC+1
    - **Completed**: 2026-12-01 01:29:43 UTC+1
    - **Duration**: 0m 13s
    - **Implementation notes**: TASK-1.0 completion summary written.

### Phase 2: Authoring (staff API and Django admin)

**Status**: Completed
**Progress**: 12/12 tasks complete (100%)
**Phase Started**: 2026-12-01 01:29:43 UTC+1
**Phase Completed**: 2026-12-01 01:42:55 UTC+1

- [x] 2.0 Let site admins manage tags, questions, choices and quizzes
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/architecture.md` - Data model and constraints from Phase 1
    - `backend/apps/quizzes/docs/AGENTS.MD` - App orientation
    - `backend/apps/events/docs/architecture.md` - Service conventions (`_UNSET`, `full_clean`, transactions, logging) and image upload lifecycle
    - `backend/apps/organizations/docs/architecture.md` - Collection filtering, pagination envelope, multipart asset endpoints
    - `backend/apps/users/docs/architecture.md` - Staff API precedent, `IsStaffUser`, and the `HasPermission` claim limitation
    - `backend/apps/users/docs/AGENTS.MD` - Where the permission classes live
    - `backend/docs/AGENTS.MD` - Per-app file layout and commands
    - `backend/docs/architecture.md` - Routing, authentication defaults, Problem Details
    - `backend/docs/testing.md` - Pytest configuration and test conventions
    - `backend/docs/api/endpoints.md` - Format of the endpoint inventory
    - `docs/features/quiz-app/design.md` - FR-1 to FR-20, sections 7.4, 7.5, 7.8, 7.9, 7.10
    - `docs/tasks/TASK-1.0-QUIZ-FOUNDATION-COMPLETION-SUMMARY.md` - What Phase 1 delivered
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - [x] 2.1 Write the authoring contract and wire the routes
    - Create `backend/apps/quizzes/services.py` with `_UNSET`, a structlog logger, a `log_quiz_outcome(*, outcome, **fields)` helper, and every Phase 2 service from "Shared contracts" as a stub: full signature, docstring, body `raise NotImplementedError`.
    - Create `backend/apps/quizzes/selectors.py` with every Phase 2 selector as a stub in the same way. **Implement `quiz_eligible_question_ids` for real** (IDs of attached questions where `is_active` is true), because `quiz_publish` needs it.
    - Create `backend/apps/quizzes/urls.py` with empty lists `user_urlpatterns` and `admin_urlpatterns`, and `api_v1_urlpatterns` that includes them at `quizzes/` and `admin/quizzes/` (copy the structure of `backend/apps/users/urls.py`).
    - In `backend/config/urls.py`, import the list and add `path("", include((quizzes_api_v1_urlpatterns, "quizzes-v1")))` to `api_v1_module_urlpatterns`.
    - Check: `poetry run python manage.py check --settings=config.settings.test`.
    - **Started**: 2026-12-01 01:29:43 UTC+1
    - **Completed**: 2026-12-01 01:32:15 UTC+1
    - **Duration**: 2m 32s
    - **Implementation notes**: Service and selector stubs per Shared contracts; quiz_eligible_question_ids implemented; routes wired (empty).
  - **Parallel Group B** (after 2.1 completes):
    - [x] 2.2 Implement the authoring services and their tests
      - Owns `services.py` and `tests/test_services_authoring.py`.
      - Tags (FR-1 to FR-3): trim the name, build the slug with `django.utils.text.slugify`, reject an empty slug or a duplicate slug with a `400` on `name`.
      - Questions (FR-4, FR-8, FR-10, FR-11): create inactive, set `created_by`, replace tags when `tag_ids` is supplied, run `full_clean()`. `question_activate` checks at least two choices and exactly one correct. `question_deactivate` and `question_delete` check published quizzes. `question_delete` converts `ProtectedError` to `Conflict(code="in_use")`.
      - Choices (FR-5 to FR-7, FR-9, FR-11): exactly one of text and image. `validate_choice_image` enforces JPEG, PNG or WebP and 5 MiB. Store images as `<question_id>-<uuid4 hex>.<ext>`. Delete the old file when an image is replaced or removed. When `is_correct` becomes true, clear the other correct choice first, inside `transaction.atomic()`. When the question is active, reject any change that breaks FR-8.
      - Quizzes (FR-12 to FR-17): `quiz_publish` requires `len(quiz_eligible_question_ids(quiz=quiz)) > quiz.question_count`. While published, `quiz_update` with a different `question_count`, `quiz_questions_attach` and `quiz_question_detach` raise `Conflict(code="quiz_structure_frozen")`. `quiz_delete` converts `ProtectedError` to `Conflict(code="in_use")`.
      - Log every outcome with `log_quiz_outcome` (FR-44).
      - Tests: at least one passing case and one rejected case for every requirement FR-1 to FR-17. Image tests set `settings.MEDIA_ROOT = tmp_path`.
      - **Started**: 2026-12-01 01:32:15 UTC+1
      - **Completed**: 2026-12-01 01:36:36 UTC+1
      - **Duration**: 4m 21s
      - **Implementation notes**: Group B: services (84 tests), selectors (48), staff API (14 views), Django admin (32 tests).
    - [x] 2.3 Implement the authoring selectors and their tests
      - Owns `selectors.py` and `tests/test_selectors_authoring.py`.
      - Follow `organization_list` in the organizations app: trim `search`, use an allow-list for `ordering` (`title`, `-title`, `created_at`, `-created_at`), always add `"pk"` as the last ordering key.
      - `tag_slugs` filtering: apply one `.filter(tags__slug=slug)` per slug so that a result has all of them, then `.distinct()`.
      - Use `prefetch_related` for tags, choices and questions so serializers do not run a query per row.
      - Tests: every filter, the "all tags" rule, `published_only`, ordering fallback, and `DoesNotExist` for missing rows.
      - **Started**: 2026-12-01 01:32:15 UTC+1
      - **Completed**: 2026-12-01 01:36:36 UTC+1
      - **Duration**: 4m 21s
      - **Implementation notes**: Group B: services (84 tests), selectors (48), staff API (14 views), Django admin (32 tests).
    - [x] 2.4 Build the staff serializers, views and routes
      - Owns `serializers.py`, `apis.py` and `urls.py`.
      - Serializers: plain `serializers.Serializer` classes, separate input and output classes, shapes from "Shared contracts". Prefix staff classes with `Admin`.
      - Views: one `APIView` subclass per row group in the staff table of design section 7.4, named `Admin...Api`. Each uses `StaffModelPermissionMixin`, `permission_classes = STAFF_PERMISSION_CLASSES` and a `required_permissions` dictionary that covers **every** method the view implements.
      - Add one local helper that builds the pagination envelope (copy `_build_pagination_url` from the organizations app) and reuse it in every list view.
      - Choice views use `parser_classes = [JSONParser, MultiPartParser]`.
      - Annotate every method with `extend_schema` as the events views do.
      - Fill `admin_urlpatterns` with the 14 routes. Route names use the `admin-` prefix.
      - The services are still stubs while you work. Check with `poetry run python manage.py check --settings=config.settings.test` and `poetry run ruff check apps/quizzes`. API tests come in Parallel Group C.
      - **Started**: 2026-12-01 01:32:15 UTC+1
      - **Completed**: 2026-12-01 01:36:36 UTC+1
      - **Duration**: 4m 21s
      - **Implementation notes**: Group B: services (84 tests), selectors (48), staff API (14 views), Django admin (32 tests).
    - [x] 2.5 Register the models in the Django admin site
      - Owns `admin.py` and `tests/test_admin_site.py`.
      - Implement FR-18 as described in design section 7.9: `TagAdmin`; `QuestionAdmin` with a `ChoiceInline` whose formset `clean()` enforces FR-8 when the question is active; `QuizAdmin` with a `QuizQuestionInline` that cannot be added to, changed or deleted while the quiz is published, and `question_count` read-only while published; read-only `QuizAttemptAdmin` with a read-only `QuizAttemptQuestionInline`.
      - `is_active` and `is_published` are read-only fields. Add actions `activate_questions`, `deactivate_questions`, `publish_quizzes`, `unpublish_quizzes` that call the services and report each failure with `self.message_user(..., level=messages.ERROR)`.
      - `save_model` sets `created_by` when the object is new.
      - Tests (Django test client, `client.force_login` with a superuser): the four actions change state through the services; a failing action leaves the state unchanged; the attempt admin has no add, change or delete permission. Action tests need 2.2, so run them after Parallel Group B finishes if they fail on `NotImplementedError`.
      - **Started**: 2026-12-01 01:32:15 UTC+1
      - **Completed**: 2026-12-01 01:36:36 UTC+1
      - **Duration**: 4m 21s
      - **Implementation notes**: Group B: services (84 tests), selectors (48), staff API (14 views), Django admin (32 tests).
  - **Parallel Group C** (after Parallel Group B completes):
    - [x] 2.6 API tests for staff tags
      - Owns `tests/test_api_admin_tags.py`. Covers FR-1 to FR-3 through HTTP: list with `search` and pagination, create, rename, duplicate slug `400`, delete removes the tag from quizzes and questions.
      - **Started**: 2026-12-01 01:36:52 UTC+1
      - **Completed**: 2026-12-01 01:38:52 UTC+1
      - **Duration**: 2m 0s
      - **Implementation notes**: Group C API tests: tags 23, questions 58, quizzes 52, permissions 166 cases.
    - [x] 2.7 API tests for staff questions and choices
      - Owns `tests/test_api_admin_questions.py`. Covers FR-4 to FR-11 through HTTP: create (inactive, no choices), list filters, update, text choice, image choice (multipart, `MEDIA_ROOT = tmp_path`), both or neither of text and image `400`, bad image type and size `400`, switching the correct choice, activate and deactivate with their rejection codes, delete rejections.
      - Assert the `code` field of the Problem Details body for every coded error.
      - **Started**: 2026-12-01 01:36:52 UTC+1
      - **Completed**: 2026-12-01 01:38:52 UTC+1
      - **Duration**: 2m 0s
      - **Implementation notes**: Group C API tests: tags 23, questions 58, quizzes 52, permissions 166 cases.
    - [x] 2.8 API tests for staff quizzes
      - Owns `tests/test_api_admin_quizzes.py`. Covers FR-12 to FR-17 through HTTP: create, list filters (including unpublished quizzes), update, `question_count` below 2 `400`, attach and detach, publish with a pool that is too small `400` and exactly equal `400`, publish success, frozen structure `409`, title change while published allowed, unpublish, delete with attempts `409`.
      - **Started**: 2026-12-01 01:36:52 UTC+1
      - **Completed**: 2026-12-01 01:38:52 UTC+1
      - **Duration**: 2m 0s
      - **Implementation notes**: Group C API tests: tags 23, questions 58, quizzes 52, permissions 166 cases.
    - [x] 2.9 API tests for staff permissions
      - Owns `tests/test_api_admin_permissions.py`. Covers FR-19 and FR-20 with a parametrized table of all 23 staff operations: anonymous `401`; signed-in non-staff `403`; staff without the model permission `403`; staff with exactly the listed permission is not `401` or `403`; non-staff user who holds the permission `403`; superuser allowed.
      - Grant permissions with `user.user_permissions.add(Permission.objects.get(content_type__app_label="quizzes", codename=...))`.
      - **Started**: 2026-12-01 01:36:52 UTC+1
      - **Completed**: 2026-12-01 01:38:52 UTC+1
      - **Duration**: 2m 0s
      - **Implementation notes**: Group C API tests: tags 23, questions 58, quizzes 52, permissions 166 cases.
  - [x] 2.10 Integrate and fix (after Parallel Group C completes)
    - Fix every defect the test sub-tasks reported, in the application code.
    - Run `poetry run pytest apps/quizzes -q`, `poetry run ruff check apps/quizzes config` and `poetry run mypy .`. All must pass.
    - **Started**: 2026-12-01 01:38:52 UTC+1
    - **Completed**: 2026-12-01 01:39:04 UTC+1
    - **Duration**: 0m 12s
    - **Implementation notes**: No defects reported by Group C; reconciled serializer prefetch use (quiz_questions) with selectors. Full gates green.
  - [x] 2.11 Update component documentation
    - Update `backend/apps/quizzes/docs/architecture.md` - authoring rules (activation, publication, frozen structure, deletion), permissions, image lifecycle, Django admin behavior.
    - Update `backend/apps/quizzes/docs/AGENTS.MD` - entrypoints and structure.
    - Keep the flat `docs/` layout. Do not use README.md.
    - **Started**: 2026-12-01 01:39:04 UTC+1
    - **Completed**: 2026-12-01 01:42:55 UTC+1
    - **Duration**: 3m 51s
    - **Implementation notes**: Architecture and AGENTS docs updated.
  - [x] 2.12 Create phase completion summary
    - Create `docs/tasks/TASK-2.0-QUIZ-AUTHORING-COMPLETION-SUMMARY.md`
    - Include: what was implemented, design decisions, key files created, testing done
    - **Started**: 2026-12-01 01:42:55 UTC+1
    - **Completed**: 2026-12-01 01:42:55 UTC+1
    - **Duration**: 0m 0s
    - **Implementation notes**: TASK-2.0 summary written.

### Phase 3: Taking quizzes (browse, attempts, results)

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-01 01:42:55 UTC+1
**Phase Completed**: 2026-12-01 01:56:09 UTC+1

- [x] 3.0 Let authenticated users find quizzes, take them and see results
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/architecture.md` - Data model and authoring rules from Phases 1 and 2
    - `backend/apps/quizzes/docs/AGENTS.MD` - App orientation
    - `backend/apps/organizations/docs/architecture.md` - Collection filtering and pagination for the browse endpoints
    - `backend/apps/events/docs/architecture.md` - Transactional services and request-aware media URLs
    - `backend/docs/AGENTS.MD` - Per-app file layout and commands
    - `backend/docs/architecture.md` - Authentication defaults and Problem Details
    - `backend/docs/testing.md` - Pytest configuration and test conventions
    - `docs/features/quiz-app/design.md` - FR-21 to FR-45, sections 7.4 to 7.7
    - `docs/tasks/TASK-1.0-QUIZ-FOUNDATION-COMPLETION-SUMMARY.md` - What Phase 1 delivered
    - `docs/tasks/TASK-2.0-QUIZ-AUTHORING-COMPLETION-SUMMARY.md` - What Phase 2 delivered
    - `docs/architecture.md` - System-wide architecture
    - `AGENTS.md` - Project-wide constraints
  - [x] 3.1 Write the attempt contract
    - In `services.py`, add the three result dataclasses and the five Phase 3 services from "Shared contracts" as stubs (signature, docstring, `raise NotImplementedError`).
    - In `selectors.py`, add the three Phase 3 selectors as stubs. **Implement `attempt_get_latest_for_user` for real** (the user's newest attempt on the quiz by `started_at`, then `id`, or `None`), because `attempt_start` needs it.
    - **Started**: 2026-12-01 01:42:55 UTC+1
    - **Completed**: 2026-12-01 01:43:17 UTC+1
    - **Duration**: 0m 22s
    - **Implementation notes**: Result dataclasses and attempt stubs; attempt_get_latest_for_user implemented.
  - **Parallel Group D** (after 3.1 completes):
    - [x] 3.2 Implement the attempt services and their tests
      - Owns `services.py`, `tests/test_question_selection.py` and `tests/test_services_attempts.py`.
      - `attempt_select_question_ids`: a pure function that follows the pseudo-code in design section 7.6 exactly. Use `rng or random.Random()`.
      - `attempt_start` (FR-24 to FR-28): inside one transaction, check the pool (`Conflict(code="quiz_unavailable")`), abandon the user's in-progress attempt if there is one, find the previous attempt, select IDs, create the attempt and one `QuizAttemptQuestion` per ID with `position` starting at 1.
      - `attempt_serve_next_question` (FR-29, FR-32, FR-33, FR-35).
      - `attempt_answer` (FR-30 to FR-33, FR-35): read the grace period from `settings.QUIZZES_ANSWER_GRACE_SECONDS`.
      - `attempt_abandon` (FR-34, FR-35).
      - Every attempt service: `transaction.atomic()`, load with `select_for_update()` filtered by `user`, call `timezone.now()` once (design section 7.7). Share one private helper that completes the attempt and stores `correct_count` and `ended_at`.
      - Selection tests: fresh draw size and membership; reuse of the same set after abandonment; order always differs from the previous order (loop 50 times); replacement of questions that are no longer eligible; trimming when the previous set is larger than `question_count`; a seeded `rng` gives a repeatable result.
      - Service tests: every branch of FR-24 to FR-36. To simulate a missed deadline, move `deadline_at` into the past with `QuizAttemptQuestion.objects.filter(...).update(...)`. Do not sleep.
      - **Started**: 2026-12-01 01:43:17 UTC+1
      - **Completed**: 2026-12-01 01:49:52 UTC+1
      - **Duration**: 6m 35s
      - **Implementation notes**: Group D: attempt services (45 tests), attempt selectors (10), user API (9 views).
    - [x] 3.3 Implement the attempt selectors and their tests
      - Owns `selectors.py` and `tests/test_selectors_attempts.py`.
      - `attempt_list_for_user` and `attempt_get_for_user` filter by `user`, `select_related("quiz")` and annotate `resolved_count`. `attempt_get_for_user` also prefetches `attempt_questions` with their question, the question's choices and the selected choice.
      - Tests: only the caller's attempts are returned; another user's attempt raises `DoesNotExist`; `quiz_id` and `status` filters; newest first; `resolved_count` counts answered and timed-out questions.
      - **Started**: 2026-12-01 01:43:17 UTC+1
      - **Completed**: 2026-12-01 01:49:52 UTC+1
      - **Duration**: 6m 35s
      - **Implementation notes**: Group D: attempt services (45 tests), attempt selectors (10), user API (9 views).
    - [x] 3.4 Build the user serializers, views and routes
      - Owns `serializers.py`, `apis.py` and `urls.py`.
      - Add the nine user views from design section 7.4 with `permission_classes = [IsAuthenticated]`.
      - User serializers must be separate classes from the staff ones and must never declare `is_correct`. The attempt detail serializer returns `correct_count`, `score_percent` and `questions` only when `status` is `completed`, otherwise `null` (FR-39, FR-40).
      - `score_percent` is `round(100 * correct_count / total_questions)`.
      - The start view loads the quiz with `quiz_get_by_id(quiz_id=..., published_only=True)` and returns `404` when it is missing. After every attempt service call, re-load the attempt with `attempt_get_for_user` before serializing.
      - Fill `user_urlpatterns`. Put `tags/` and the `attempts/` routes before `<int:quiz_id>/`.
      - Check with `poetry run python manage.py check --settings=config.settings.test` and `poetry run ruff check apps/quizzes`.
      - **Started**: 2026-12-01 01:43:17 UTC+1
      - **Completed**: 2026-12-01 01:49:52 UTC+1
      - **Duration**: 6m 35s
      - **Implementation notes**: Group D: attempt services (45 tests), attempt selectors (10), user API (9 views).
  - **Parallel Group E** (after Parallel Group D completes):
    - [x] 3.5 API tests for browsing
      - Owns `tests/test_api_browse.py`. Covers FR-21 to FR-23 and FR-42: anonymous `401`; only published quizzes listed; `tags` (all of them), `difficulty`, `search`, `ordering`, pagination; tag list; detail `404` for unpublished; no question or choice data in any browse response.
      - **Started**: 2026-12-01 01:49:52 UTC+1
      - **Completed**: 2026-12-01 01:55:14 UTC+1
      - **Duration**: 5m 22s
      - **Implementation notes**: 36 tests, no defects.
    - [x] 3.6 API tests for the attempt flow
      - Owns `tests/test_api_attempt_flow.py`. Covers the whole loop through HTTP: start `201`; serve; repeat serve returns the same question without restarting the timer; answer `recorded`; last answer completes the attempt; completed detail has `correct_count`, `score_percent` and the review with `correct_choice_id` (FR-24, FR-29, FR-30, FR-33, FR-38, FR-39); attempt list with filters (FR-41); image choices appear with an absolute `image_url`.
      - **Started**: 2026-12-01 01:49:52 UTC+1
      - **Completed**: 2026-12-01 01:55:14 UTC+1
      - **Duration**: 5m 22s
      - **Implementation notes**: 26 tests, no defects.
    - [x] 3.7 API tests for attempt rules
      - Owns `tests/test_api_attempt_rules.py`. Covers: unpublished quiz `404` and `quiz_unavailable` `409` (FR-24); starting again abandons the old attempt and reports `abandoned_attempt_id` (FR-25); same question set and different order after abandonment (FR-27, FR-28); late answer `timed_out`, answer inside the grace period `recorded` (FR-30, FR-31); missed deadline does not abandon (FR-32, FR-36); `not_current_question`, `no_question_served`, `attempt_not_in_progress` (FR-30, FR-35); abandon (FR-34); another user's attempt `404` on all four attempt endpoints (FR-37).
      - Leak test (FR-40): for an in-progress and an abandoned attempt, walk the full JSON of every user endpoint response and assert that the keys `is_correct` and `correct_choice_id` never appear and that `questions`, `correct_count` and `score_percent` are `null`.
      - **Started**: 2026-12-01 01:49:52 UTC+1
      - **Completed**: 2026-12-01 01:55:14 UTC+1
      - **Duration**: 5m 22s
      - **Implementation notes**: 28 tests, no defects.
  - [x] 3.8 Integrate and fix (after Parallel Group E completes)
    - Fix every defect the test sub-tasks reported, in the application code.
    - Run `poetry run pytest apps/quizzes -q`, `poetry run ruff check apps/quizzes config` and `poetry run mypy .`. All must pass.
    - **Started**: 2026-12-01 01:55:14 UTC+1
    - **Completed**: 2026-12-01 01:55:28 UTC+1
    - **Duration**: 0m 14s
    - **Implementation notes**: 862 tests pass; ruff, mypy, migrations clean; no defects found.
  - [x] 3.9 Update component documentation
    - Update `backend/apps/quizzes/docs/architecture.md` - attempt lifecycle, question selection and ordering, timing and grace period, what is hidden until completion.
    - Update `backend/apps/quizzes/docs/AGENTS.MD` - user entrypoints and key concepts.
    - Keep the flat `docs/` layout. Do not use README.md.
    - **Started**: 2026-12-01 01:55:28 UTC+1
    - **Completed**: 2026-12-01 01:55:54 UTC+1
    - **Duration**: 0m 26s
    - **Implementation notes**: Updated quizzes AGENTS.MD and architecture.md.
  - [x] 3.10 Create phase completion summary
    - Create `docs/tasks/TASK-3.0-QUIZ-TAKING-COMPLETION-SUMMARY.md`
    - Include: what was implemented, design decisions, key files created, testing done
    - **Started**: 2026-12-01 01:55:54 UTC+1
    - **Completed**: 2026-12-01 01:56:09 UTC+1
    - **Duration**: 0m 15s
    - **Implementation notes**: Wrote TASK-3.0 summary.

### Phase 4: Contracts, documentation and quality gates

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-01 01:56:12 UTC+1
**Phase Completed**: 2026-12-01 01:59:13 UTC+1

- [x] 4.0 Publish the API contract, update project documentation and pass every gate
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/architecture.md` - Final behavior to describe elsewhere
    - `backend/apps/quizzes/docs/AGENTS.MD` - App orientation
    - `backend/config/docs/AGENTS.MD` - Schema scoping and URL wiring
    - `backend/docs/api/README.md` - Verification runbook and the OpenAPI regeneration script
    - `backend/docs/api/endpoints.md` - Endpoint inventory to extend
    - `backend/docs/api/deprecations.md` - Deprecation policy (no entry is needed for new routes)
    - `backend/docs/AGENTS.MD` - Backend orientation to extend
    - `backend/docs/architecture.md` - Backend architecture to extend
    - `backend/docs/testing.md` - Test inventory to extend
    - `backend/tests/docs/AGENTS.MD` - Repository-level tests that run in the full suite
    - `docs/features/quiz-app/design.md` - Full feature design
    - `docs/tasks/TASK-1.0-QUIZ-FOUNDATION-COMPLETION-SUMMARY.md` - What Phase 1 delivered
    - `docs/tasks/TASK-2.0-QUIZ-AUTHORING-COMPLETION-SUMMARY.md` - What Phase 2 delivered
    - `docs/tasks/TASK-3.0-QUIZ-TAKING-COMPLETION-SUMMARY.md` - What Phase 3 delivered
    - `docs/features.md` - Feature inventory to extend
    - `docs/architecture.md` - System architecture to extend
    - `docs/AGENTS.MD` - Project orientation
    - `AGENTS.md` - Project structure and documentation index to extend
  - **Parallel Group F** (no prerequisite inside this phase; Phase 3 must be complete):
    - [x] 4.1 Route and schema contract tests
      - Owns `backend/apps/quizzes/tests/test_api_versioning.py` and `test_api_docs.py`. Copy the shape of the events versions.
      - Versioning: every one of the 32 operations resolves under `/api/v1/` (status is not `404` or `405`); the same paths under `/api/` without `v1` return `404`.
      - Docs (FR-45): the internal schema contains every quiz path with exactly the expected methods; user paths have `x-access-scope` `authenticated`; staff paths have `staff`; the public schema contains none of them.
      - **Started**: 2026-12-01 01:56:12 UTC+1
      - **Completed**: 2026-12-01 01:57:15 UTC+1
      - **Duration**: 1m 3s
      - **Implementation notes**: 103 tests, no defects.
    - [x] 4.2 Update the API reference
      - Owns `backend/docs/api/endpoints.md` and `backend/docs/api/README.md`.
      - Add all 32 operations to the inventory table with scope, required access and docs visibility.
      - Add a "Quiz App" section to the runbook with the quiz test targets and the verification focus, in the same form as the "Events App" section.
      - **Started**: 2026-12-01 01:56:12 UTC+1
      - **Completed**: 2026-12-01 01:57:24 UTC+1
      - **Duration**: 1m 12s
      - **Implementation notes**: 32 operations in endpoints.md; README section 10.
    - [x] 4.3 Update backend and project documentation
      - Owns `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md`, `docs/features.md`, `docs/architecture.md` and `AGENTS.md`.
      - Add the quizzes app wherever the other domain apps are listed: structure, routing prefixes, data model summary, test locations, feature inventory, documentation links.
      - State clearly that there is no quiz frontend.
      - **Started**: 2026-12-01 01:56:12 UTC+1
      - **Completed**: 2026-12-01 01:57:24 UTC+1
      - **Duration**: 1m 12s
      - **Implementation notes**: Updated backend/project docs; no quiz frontend stated.
  - [x] 4.4 Regenerate the OpenAPI artifacts (after Parallel Group F completes)
    - Run the validation command and the regeneration script from section 4 of `backend/docs/api/README.md`.
    - Check: `backend/docs/api/openapi-internal.yaml` contains the quiz paths; `openapi-public.yaml` does not.
    - **Started**: 2026-12-01 01:57:24 UTC+1
    - **Completed**: 2026-12-01 01:58:22 UTC+1
    - **Duration**: 0m 58s
    - **Implementation notes**: Regenerated; 23 quiz paths in internal, none in public (public gains orphan component schemas, as with events).
  - [x] 4.5 Run the full quality gates
    - Run `poetry run ruff check .`, `poetry run mypy .` and `poetry run pytest` for the whole backend.
    - Fix anything this feature caused. Record anything that was already failing before this feature.
    - **Started**: 2026-12-01 01:58:22 UTC+1
    - **Completed**: 2026-12-01 01:58:41 UTC+1
    - **Duration**: 0m 19s
    - **Implementation notes**: 965 tests, ruff, mypy, migrations, deprecations clean; nothing pre-existing failing.
  - [x] 4.6 Finalize component documentation
    - Update `backend/apps/quizzes/docs/architecture.md` and `backend/apps/quizzes/docs/AGENTS.MD` so they match the final code, including the test files.
    - Update `docs/features/quiz-app/design.md`: record any decision that changed during implementation and add a "Last Updated" timestamp to each changed section.
    - Keep the flat `docs/` layout. Do not use README.md.
    - **Started**: 2026-12-01 01:58:41 UTC+1
    - **Completed**: 2026-12-01 01:59:12 UTC+1
    - **Duration**: 0m 31s
    - **Implementation notes**: Component docs and design.md finalized.
  - [x] 4.7 Create phase completion summary
    - Create `docs/tasks/TASK-4.0-QUIZ-CONTRACTS-AND-DOCS-COMPLETION-SUMMARY.md`
    - Include: what was implemented, design decisions, key files created, testing done
    - **Started**: 2026-12-01 01:59:13 UTC+1
    - **Completed**: 2026-12-01 01:59:13 UTC+1
    - **Duration**: 0m 0s
    - **Implementation notes**: Wrote TASK-4.0 summary.
