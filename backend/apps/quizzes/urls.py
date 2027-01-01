"""URL configuration for the quizzes app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/`
"""

from django.urls import include, path

from apps.quizzes.apis import (
    AttemptAbandonApi,
    AttemptAnswerApi,
    AttemptCollectionApi,
    AttemptDetailApi,
    AttemptNextQuestionApi,
    QuestionOfTheDayAnswerApi,
    QuestionOfTheDayEventApi,
    QuestionOfTheDayApi,
    QuizAttemptStartApi,
    QuizCollectionApi,
    QuizDetailApi,
    QuizFilterOptionsApi,
    QuizTagCollectionApi,
    AdminChoiceCollectionApi,
    AdminChoiceDetailApi,
    AdminQuestionActivateApi,
    AdminQuestionCollectionApi,
    AdminQuestionDeactivateApi,
    AdminQuestionDetailApi,
    AdminQuizCollectionApi,
    AdminQuizDetailApi,
    AdminQuizPublishApi,
    AdminQuizQuestionCollectionApi,
    AdminQuizQuestionDetailApi,
    AdminQuizUnpublishApi,
    AdminTagCollectionApi,
    AdminTagDetailApi,
)
from apps.quizzes.bookmark_apis import QuizBookmarkApi, QuizBookmarkCollectionApi
from apps.quizzes.game_apis import (
    GameAnswerApi,
    GameCreateApi,
    GameDetailApi,
    GameInviteApi,
    GameInviteesApi,
    GameJoinApi,
    GameLeaveApi,
    GamePlayerRemoveApi,
    GamePlayerReportNameApi,
    GameStartApi,
    GameSyncApi,
)

app_name = "quizzes"

# User-facing quiz URLs (mounted at /api/v1/quizzes/)
user_urlpatterns: list = [
    path("", QuizCollectionApi.as_view(), name="quiz-list"),
    path("filters/", QuizFilterOptionsApi.as_view(), name="quiz-filters"),
    path("tags/", QuizTagCollectionApi.as_view(), name="tag-list"),
    path(
        "question-of-the-day/",
        QuestionOfTheDayApi.as_view(),
        name="question-of-the-day",
    ),
    path(
        "question-of-the-day/answers/",
        QuestionOfTheDayAnswerApi.as_view(),
        name="question-of-the-day-answer",
    ),
    path(
        "question-of-the-day/events/",
        QuestionOfTheDayEventApi.as_view(),
        name="question-of-the-day-event",
    ),
    path("bookmarks/", QuizBookmarkCollectionApi.as_view(), name="bookmark-list"),
    path("attempts/", AttemptCollectionApi.as_view(), name="attempt-list"),
    path(
        "attempts/<int:attempt_id>/",
        AttemptDetailApi.as_view(),
        name="attempt-detail",
    ),
    path(
        "attempts/<int:attempt_id>/next-question/",
        AttemptNextQuestionApi.as_view(),
        name="attempt-next-question",
    ),
    path(
        "attempts/<int:attempt_id>/answers/",
        AttemptAnswerApi.as_view(),
        name="attempt-answer",
    ),
    path(
        "attempts/<int:attempt_id>/abandon/",
        AttemptAbandonApi.as_view(),
        name="attempt-abandon",
    ),
    path("<int:quiz_id>/", QuizDetailApi.as_view(), name="quiz-detail"),
    path("<int:quiz_id>/bookmark/", QuizBookmarkApi.as_view(), name="bookmark"),
    path(
        "<int:quiz_id>/attempts/",
        QuizAttemptStartApi.as_view(),
        name="quiz-attempt-start",
    ),
    path("<int:quiz_id>/games/", GameCreateApi.as_view(), name="game-create"),
    path("games/<str:code>/", GameDetailApi.as_view(), name="game-detail"),
    path("games/<str:code>/join/", GameJoinApi.as_view(), name="game-join"),
    path("games/<str:code>/sync/", GameSyncApi.as_view(), name="game-sync"),
    path("games/<str:code>/start/", GameStartApi.as_view(), name="game-start"),
    path("games/<str:code>/answers/", GameAnswerApi.as_view(), name="game-answer"),
    path("games/<str:code>/invitees/", GameInviteesApi.as_view(), name="game-invitees"),
    path("games/<str:code>/invites/", GameInviteApi.as_view(), name="game-invites"),
    path("games/<str:code>/leave/", GameLeaveApi.as_view(), name="game-leave"),
    path(
        "games/<str:code>/players/<int:player_id>/remove/",
        GamePlayerRemoveApi.as_view(),
        name="game-player-remove",
    ),
    path(
        "games/<str:code>/players/<int:player_id>/report-name/",
        GamePlayerReportNameApi.as_view(),
        name="game-player-report-name",
    ),
]

# Staff quiz authoring URLs (mounted at /api/v1/admin/quizzes/)
admin_urlpatterns: list = [
    path("tags/", AdminTagCollectionApi.as_view(), name="admin-tag-list"),
    path("tags/<int:tag_id>/", AdminTagDetailApi.as_view(), name="admin-tag-detail"),
    path(
        "questions/",
        AdminQuestionCollectionApi.as_view(),
        name="admin-question-list",
    ),
    path(
        "questions/<int:question_id>/",
        AdminQuestionDetailApi.as_view(),
        name="admin-question-detail",
    ),
    path(
        "questions/<int:question_id>/activate/",
        AdminQuestionActivateApi.as_view(),
        name="admin-question-activate",
    ),
    path(
        "questions/<int:question_id>/deactivate/",
        AdminQuestionDeactivateApi.as_view(),
        name="admin-question-deactivate",
    ),
    path(
        "questions/<int:question_id>/choices/",
        AdminChoiceCollectionApi.as_view(),
        name="admin-choice-list",
    ),
    path(
        "questions/<int:question_id>/choices/<int:choice_id>/",
        AdminChoiceDetailApi.as_view(),
        name="admin-choice-detail",
    ),
    path("", AdminQuizCollectionApi.as_view(), name="admin-quiz-list"),
    path("<int:quiz_id>/", AdminQuizDetailApi.as_view(), name="admin-quiz-detail"),
    path(
        "<int:quiz_id>/publish/",
        AdminQuizPublishApi.as_view(),
        name="admin-quiz-publish",
    ),
    path(
        "<int:quiz_id>/unpublish/",
        AdminQuizUnpublishApi.as_view(),
        name="admin-quiz-unpublish",
    ),
    path(
        "<int:quiz_id>/questions/",
        AdminQuizQuestionCollectionApi.as_view(),
        name="admin-quiz-question-list",
    ),
    path(
        "<int:quiz_id>/questions/<int:question_id>/",
        AdminQuizQuestionDetailApi.as_view(),
        name="admin-quiz-question-detail",
    ),
]

api_v1_urlpatterns: list = [
    path("quizzes/", include((user_urlpatterns, "quizzes"))),
    path("admin/quizzes/", include((admin_urlpatterns, "admin-quizzes"))),
]

# Canonical versioned routes for module-level includes.
urlpatterns = api_v1_urlpatterns
