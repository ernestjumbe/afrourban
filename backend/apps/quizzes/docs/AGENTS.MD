# Quizzes

Staff author quizzes from a shared question bank, and authenticated users take them, alone or in a live game of up to six players. See the [project orientation](../../../../docs/AGENTS.MD) the [feature design](../../../../docs/features/quiz-app/design.md) and the [multiplayer design](../../../../docs/features/multiplayer-quiz/design.md).

## Quick reference

- Stack: Django ORM, DRF, Django file storage, drf-spectacular, and structlog.
- Entrypoints: [routes](../urls.py) mount the staff authoring API at `/api/v1/admin/quizzes/` (14 route paths, 23 operations) and the user API at `/api/v1/quizzes/` (browse and filter published quizzes, start, resume, answer and abandon attempts, review results, bookmark quizzes). Both are authenticated, except the question of the day (`question-of-the-day/`) and a published quiz's details (`<quiz_id>/`), which are public; the frontend plays quizzes in [`/quizzes`](../../../../frontend/src/app/docs/AGENTS.MD).
- Patterns: HackSoft layout (`apis.py`, `services.py`, `selectors.py`, `serializers.py`) as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [seeds.py](../seeds.py): the quizzes of `seed_dev`, tagged for every filter.
- [models.py](../models.py): `Tag`, `Question`, `Choice`, `Quiz`, `QuizQuestion`, `QuizAttempt`, `QuizAttemptQuestion`, `QuizBookmark` and their choice enums.
- [services.py](../services.py): tag, question, choice and quiz writes, outcome logging, and the attempt services (`attempt_start`, `attempt_serve_next_question`, `attempt_answer`, `attempt_abandon`).
- [selectors.py](../selectors.py): filtered, prefetched reads for tags, questions, quizzes and attempts.
- [serializers.py](../serializers.py), [apis.py](../apis.py), [urls.py](../urls.py): the staff API (`Admin*Api` views, `Admin*` serializers) and the user API (`Quiz*Api` and `Attempt*Api` views).
- [sample_question_services.py](../sample_question_services.py): totals of the question of the day, and chosen against automatic ([design](../../../../docs/features/sample-questions/design.md)).
- [bookmark_services.py](../bookmark_services.py), [bookmark_apis.py](../bookmark_apis.py): adding, removing and listing the caller's own bookmarks ([design](../../../../docs/features/quiz-bookmarks/design.md)).
- Multiplayer games:
  - [game_rules.py](../game_rules.py): limits, code letters, locking, expiry and closing.
  - [game_services.py](../game_services.py): create, join, leave and remove. It also exports every other game service, so import from here.
  - [game_play.py](../game_play.py): start, sync, answer, advance and finish. [game_reports.py](../game_reports.py): name reports. [game_invites.py](../game_invites.py): inviting followers.
  - [game_selectors.py](../game_selectors.py): names, lookups and `game_state()`, the only place that decides what a player may see.
  - [game_serializers.py](../game_serializers.py), [game_apis.py](../game_apis.py): the API under `/api/v1/quizzes/games/`.
- [profile_selectors.py](../profile_selectors.py): the quizzes on a profile page.
- [admin.py](../admin.py): Django admin site for every model but `QuizBookmark`, which is private.
- [exceptions.py](../exceptions.py): `Conflict`, the `409` API exception.
- [permissions.py](../permissions.py): `StaffModelPermissionMixin` and `STAFF_PERMISSION_CLASSES`.
- [migrations](../migrations/): `0004` adds tag kinds, countries and regions; `0005` turns existing tags into topics and creates "General" and the periods; `0006` adds bookmarks; `0008` adds question images; `0009` adds sample questions and their results.
- [tests](../tests/): factories, model, permission-helper, service, selector, admin-site, question-selection, attempt service and selector, staff API, and user API (browse, attempt flow, attempt rules) tests.

## Documentation

- [Architecture](architecture.md): data model, authoring rules, topics and filters, permissions, Django admin behavior, and the attempt lifecycle, selection, timing and result visibility, and multiplayer games.

## Key concepts

- A question belongs to a shared bank and can be attached to many quizzes.
- A tag is a topic, a time period or something else (`kind`). Countries and regions are not tags: they come from the [places app](../../places/docs/AGENTS.MD).
- Every published quiz has a topic. `quizzes_ensure_topic` gives "General" when there is no other: call it after every change that can take a topic away. The Django admin saves without the services, so it calls the same function.
- Filters use subqueries, never joins. "Not played yet" is about the caller only and is never logged.
- Staff who tag quizzes read [how to tag a quiz](../../../../docs/features/quiz-filters/tagging.md).
- A choice is text or an image, never both and never neither.
- A question always has text, and can have one image beside it. An image needs a description, which the database enforces ([design](../../../../docs/features/question-images/design.md)).
- `Question.image_credit` can hint at the answer. Only staff, the review of a finished attempt and the result of the question of the day may have it. Show the other image fields with `QuestionImageSerializer`, which leaves it out.
- A question has at most one correct choice. It starts inactive and can only be activated with at least two choices and exactly one correct.
- A quiz presents `question_count` questions drawn at random from its larger pool. Publishing needs more active questions than `question_count`.
- While a quiz is published, its `question_count` and question pool are frozen.
- A user has at most one in-progress attempt per quiz. Starting again abandons the old one; the new attempt uses the same question set in a different order. A new attempt after completion draws a fresh random set.
- `Question.review_notes` is staff only and can reveal the answer. Never add it to a user-facing serializer.
- Questions are served one at a time with a server-enforced time limit. Correct answers and scores are hidden until the attempt is completed.
- Bookmarks are private to the user who made them: never in the public quiz, the members API, the admin, a count, a log or an error report. New code that handles them goes in the two bookmark files, because `config/sentry.py` knows those.
- Users only ever see their own attempts; another user's attempt is a `404`.
- A multiplayer game gives every player an attempt with the same questions. Solo endpoints refuse those attempts (`409 attempt_in_game`), and solo rules ignore them.
- Nothing moves a game forward by itself: a player's sync or answer does.
- Staff access needs `is_staff` plus the Django model permission for the method. An HTTP method without a mapped permission is denied.
