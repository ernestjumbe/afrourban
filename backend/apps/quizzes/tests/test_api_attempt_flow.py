"""HTTP API tests for the whole attempt loop: start, serve, answer, review, list."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.quizzes.models import Choice, Quiz
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizFactory,
    make_image_choice,
    make_question_image,
    make_published_quiz,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/quizzes/"
ATTEMPTS_URL = f"{BASE}attempts/"

CHOOSE_CORRECT = "correct"
CHOOSE_WRONG = "wrong"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.MEDIA_URL = "/media/"
    return tmp_path


@pytest.fixture
def user():
    return UserFactory()


@pytest.fixture
def client(user) -> APIClient:
    api_client = APIClient()
    api_client.force_authenticate(user=user)
    return api_client


def _start_url(quiz_id: int) -> str:
    return f"{BASE}{quiz_id}/attempts/"


def _detail_url(attempt_id: int) -> str:
    return f"{ATTEMPTS_URL}{attempt_id}/"


def _next_url(attempt_id: int) -> str:
    return f"{ATTEMPTS_URL}{attempt_id}/next-question/"


def _answers_url(attempt_id: int) -> str:
    return f"{ATTEMPTS_URL}{attempt_id}/answers/"


def _start(client: APIClient, quiz: Quiz) -> dict[str, Any]:
    response = client.post(_start_url(quiz.id), format="json")
    assert response.status_code == 201, response.content
    return response.json()


def _pick_choice_id(question_id: int, mode: str) -> int:
    """Choose a choice from the database, never from the API response."""

    choices = Choice.objects.filter(question_id=question_id)
    if mode == CHOOSE_CORRECT:
        return choices.get(is_correct=True).id
    return choices.filter(is_correct=False).first().id  # type: ignore[union-attr]


def _answer_current(
    client: APIClient, attempt_id: int, mode: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Serve the current question and answer it. Return (served, answer) bodies."""

    served = client.post(_next_url(attempt_id), format="json")
    assert served.status_code == 200, served.content
    served_body = served.json()
    question_id = served_body["question"]["id"]
    answer = client.post(
        _answers_url(attempt_id),
        {
            "question_id": question_id,
            "choice_id": _pick_choice_id(question_id, mode),
        },
        format="json",
    )
    assert answer.status_code == 200, answer.content
    return served_body, answer.json()


def _play(
    client: APIClient, attempt_id: int, total: int, modes: list[str]
) -> list[dict[str, Any]]:
    assert len(modes) == total
    return [_answer_current(client, attempt_id, mode)[1] for mode in modes]


def _expected_score(correct: int, total: int) -> int:
    return round(100 * correct / total)


class TestStartAttempt:
    def test_start_returns_201_with_in_progress_detail(self, client, user):
        quiz = make_published_quiz(question_count=3, pool_size=5)

        body = _start(client, quiz)

        assert set(body) == {
            "id",
            "quiz",
            "status",
            "total_questions",
            "resolved_count",
            "started_at",
            "ended_at",
            "correct_count",
            "score_percent",
            "game_code",
            "questions",
            "abandoned_attempt_id",
        }
        assert body["quiz"] == {"id": quiz.id, "title": quiz.title}
        assert body["status"] == "in_progress"
        assert body["total_questions"] == quiz.question_count == 3
        assert body["resolved_count"] == 0
        assert body["started_at"] is not None
        assert body["ended_at"] is None
        assert body["abandoned_attempt_id"] is None
        assert body["questions"] is None
        assert body["correct_count"] is None
        assert body["score_percent"] is None
        assert quiz.attempts.get(id=body["id"]).user == user

    def test_start_requires_authentication(self):
        quiz = make_published_quiz()

        response = APIClient().post(_start_url(quiz.id), format="json")

        assert response.status_code == 401

    def test_attempt_endpoints_require_authentication(self):
        anonymous = APIClient()
        attempt = QuizAttemptFactory(quiz=QuizFactory(is_published=True))

        assert anonymous.get(ATTEMPTS_URL).status_code == 401
        assert anonymous.get(_detail_url(attempt.id)).status_code == 401
        assert anonymous.post(_next_url(attempt.id), format="json").status_code == 401
        assert (
            anonymous.post(_answers_url(attempt.id), {}, format="json").status_code
            == 401
        )


class TestServeQuestion:
    def test_next_question_serves_question_with_choices_and_timer(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        response = client.post(_next_url(attempt["id"]), format="json")

        assert response.status_code == 200
        body = response.json()
        assert set(body) == {
            "attempt_id",
            "status",
            "position",
            "total_questions",
            "question",
            "served_at",
            "deadline_at",
            "seconds_remaining",
        }
        assert body["attempt_id"] == attempt["id"]
        assert body["status"] == "in_progress"
        assert body["position"] == 1
        assert body["total_questions"] == 3
        question = body["question"]
        assert set(question) == {
            "id",
            "text",
            "time_limit_seconds",
            "choices",
            "image_url",
            "image_small_url",
            "image_description",
        }
        assert question["image_url"] is None
        assert question["image_small_url"] is None
        assert question["image_description"] is None
        assert question["time_limit_seconds"] == 30
        assert len(question["choices"]) == 4
        for choice in question["choices"]:
            assert set(choice) == {"id", "text", "image_url", "image_small_url"}
            assert choice["text"] is not None
            assert choice["image_url"] is None
        assert [c["text"] for c in question["choices"]] == [
            f"Choice {i}" for i in range(4)
        ]
        assert 0 < body["seconds_remaining"] <= 30
        served_at = datetime.fromisoformat(body["served_at"])
        deadline_at = datetime.fromisoformat(body["deadline_at"])
        assert (deadline_at - served_at).total_seconds() == 30
        assert "is_correct" not in response.content.decode()
        assert "correct_choice_id" not in response.content.decode()

    def test_repeated_next_question_returns_same_question_and_deadline(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        first = client.post(_next_url(attempt["id"]), format="json").json()
        second = client.post(_next_url(attempt["id"]), format="json").json()

        assert second["question"] == first["question"]
        assert second["position"] == first["position"] == 1
        assert second["served_at"] == first["served_at"]
        assert second["deadline_at"] == first["deadline_at"]
        assert second["seconds_remaining"] <= first["seconds_remaining"]

    def test_next_question_serves_next_position_after_answer(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        first, _ = _answer_current(client, attempt["id"], CHOOSE_CORRECT)
        second = client.post(_next_url(attempt["id"]), format="json").json()

        assert second["position"] == 2
        assert second["question"]["id"] != first["question"]["id"]


class TestAnswerQuestion:
    def test_answer_reports_recorded_and_resolved_count(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        served, answer = _answer_current(client, attempt["id"], CHOOSE_CORRECT)

        assert answer == {
            "attempt_id": attempt["id"],
            "status": "in_progress",
            "position": 1,
            "result": "recorded",
            "resolved_count": 1,
            "total_questions": 3,
        }
        assert served["question"]["id"]

    def test_answer_never_reveals_correctness(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        _, answer = _answer_current(client, attempt["id"], CHOOSE_WRONG)

        assert answer["result"] == "recorded"
        assert "outcome" not in answer
        assert "is_correct" not in answer
        assert "correct_choice_id" not in answer

    def test_in_progress_detail_after_answer_shows_progress_only(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)
        _answer_current(client, attempt["id"], CHOOSE_CORRECT)

        body = client.get(_detail_url(attempt["id"])).json()

        assert body["status"] == "in_progress"
        assert body["resolved_count"] == 1
        assert body["questions"] is None
        assert body["correct_count"] is None
        assert body["score_percent"] is None
        assert "abandoned_attempt_id" not in body


class TestCompleteAttempt:
    def test_last_answer_completes_the_attempt(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        answers = _play(client, attempt["id"], 3, [CHOOSE_CORRECT] * 3)

        assert [a["status"] for a in answers] == [
            "in_progress",
            "in_progress",
            "completed",
        ]
        assert [a["resolved_count"] for a in answers] == [1, 2, 3]
        assert [a["position"] for a in answers] == [1, 2, 3]
        detail = client.get(_detail_url(attempt["id"])).json()
        assert detail["status"] == "completed"
        assert detail["ended_at"] is not None

    def test_next_question_after_completion_is_409(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)
        _play(client, attempt["id"], 3, [CHOOSE_CORRECT] * 3)

        response = client.post(_next_url(attempt["id"]), format="json")

        assert response.status_code == 409
        assert response.json()["code"] == "attempt_not_in_progress"

    def test_perfect_run(self, client):
        quiz = make_published_quiz(question_count=4, pool_size=6)
        attempt = _start(client, quiz)

        _play(client, attempt["id"], 4, [CHOOSE_CORRECT] * 4)
        body = client.get(_detail_url(attempt["id"])).json()

        assert body["status"] == "completed"
        assert body["total_questions"] == 4
        assert body["resolved_count"] == 4
        assert body["correct_count"] == 4
        assert body["score_percent"] == 100
        assert len(body["questions"]) == 4
        for entry in body["questions"]:
            assert entry["outcome"] == "correct"
            assert entry["selected_choice_id"] == entry["correct_choice_id"]

    def test_all_wrong_run(self, client):
        quiz = make_published_quiz(question_count=4, pool_size=6)
        attempt = _start(client, quiz)

        _play(client, attempt["id"], 4, [CHOOSE_WRONG] * 4)
        body = client.get(_detail_url(attempt["id"])).json()

        assert body["status"] == "completed"
        assert body["correct_count"] == 0
        assert body["score_percent"] == 0
        assert len(body["questions"]) == 4
        for entry in body["questions"]:
            assert entry["outcome"] == "incorrect"
            assert entry["selected_choice_id"] is not None
            assert entry["selected_choice_id"] != entry["correct_choice_id"]

    def test_mixed_run_review_matches_database(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)
        modes = [CHOOSE_CORRECT, CHOOSE_WRONG, CHOOSE_CORRECT]

        _play(client, attempt["id"], 3, modes)
        body = client.get(_detail_url(attempt["id"])).json()

        assert body["status"] == "completed"
        assert body["total_questions"] == 3
        assert body["resolved_count"] == 3
        assert body["correct_count"] == 2
        assert body["score_percent"] == _expected_score(2, 3) == 67
        assert set(body) == {
            "id",
            "quiz",
            "status",
            "total_questions",
            "resolved_count",
            "started_at",
            "ended_at",
            "correct_count",
            "score_percent",
            "game_code",
            "questions",
        }
        assert [q["position"] for q in body["questions"]] == [1, 2, 3]
        assert [q["outcome"] for q in body["questions"]] == [
            "correct",
            "incorrect",
            "correct",
        ]
        for entry in body["questions"]:
            assert set(entry) == {
                "position",
                "question_id",
                "text",
                "outcome",
                "selected_choice_id",
                "correct_choice_id",
                "choices",
                "image_url",
                "image_small_url",
                "image_description",
                "image_credit",
            }
            assert entry["image_url"] is None and entry["image_credit"] is None
            correct = Choice.objects.get(
                question_id=entry["question_id"], is_correct=True
            )
            assert entry["correct_choice_id"] == correct.id
            assert [c["id"] for c in entry["choices"]] == list(
                Choice.objects.filter(question_id=entry["question_id"]).values_list(
                    "id", flat=True
                )
            )
            for choice in entry["choices"]:
                assert set(choice) == {"id", "text", "image_url", "image_small_url"}
        wrong_entry = body["questions"][1]
        assert wrong_entry["selected_choice_id"] != wrong_entry["correct_choice_id"]
        assert not Choice.objects.get(id=wrong_entry["selected_choice_id"]).is_correct

    def test_score_percent_is_rounded_to_whole_number(self, client):
        quiz = make_published_quiz(question_count=3, pool_size=5)
        attempt = _start(client, quiz)

        _play(client, attempt["id"], 3, [CHOOSE_CORRECT, CHOOSE_WRONG, CHOOSE_WRONG])
        body = client.get(_detail_url(attempt["id"])).json()

        assert body["correct_count"] == 1
        assert body["score_percent"] == _expected_score(1, 3) == 33
        assert isinstance(body["score_percent"], int)


class TestQuestionImages:
    def test_the_credit_comes_only_with_the_review(self, client):
        quiz = make_published_quiz(question_count=2, pool_size=3)
        quiz.questions.update(**make_question_image())
        image = quiz.questions.first().image.name
        attempt = _start(client, quiz)

        served = client.post(_next_url(attempt["id"]), format="json")

        question = served.json()["question"]
        assert question["image_url"] == f"http://testserver/media/{image}"
        small = image.replace("-large", "-small")
        assert question["image_small_url"] == f"http://testserver/media/{small}"
        assert question["image_description"] == "A tower beside a river"
        # It can hint at the answer (FR-20).
        assert b"Ama Mensah" not in served.content
        assert b"image_credit" not in served.content
        assert b"Ama Mensah" not in client.get(_detail_url(attempt["id"])).content

        _play(client, attempt["id"], 2, [CHOOSE_WRONG, CHOOSE_WRONG])
        for entry in client.get(_detail_url(attempt["id"])).json()["questions"]:
            assert entry["image_url"] == question["image_url"]
            assert entry["image_small_url"] == question["image_small_url"]
            assert entry["image_description"] == "A tower beside a river"
            assert entry["image_credit"] == "Photo: Ama Mensah"


class TestImageChoices:
    @pytest.fixture
    def image_quiz(self) -> Quiz:
        quiz = make_published_quiz(question_count=2, pool_size=3)
        for question in quiz.questions.all():
            make_image_choice(question=question, is_correct=False, position=10)
        return quiz

    @staticmethod
    def _assert_image_choice(choice: dict[str, Any]) -> None:
        assert choice["text"] is None
        assert choice["image_url"].startswith(
            "http://testserver/media/images/quiz_choice/"
        )
        assert choice["image_url"].endswith("-large.webp")

    def test_served_question_includes_absolute_image_url(self, client, image_quiz):
        attempt = _start(client, image_quiz)

        body = client.post(_next_url(attempt["id"]), format="json").json()

        choices = body["question"]["choices"]
        assert len(choices) == 5
        image_choices = [c for c in choices if c["image_url"] is not None]
        text_choices = [c for c in choices if c["image_url"] is None]
        assert len(image_choices) == 1
        assert len(text_choices) == 4
        self._assert_image_choice(image_choices[0])
        assert choices[-1] == image_choices[0]
        assert all(set(c) == {"id", "text", "image_url", "image_small_url"} for c in choices)

    def test_review_includes_absolute_image_url(self, client, image_quiz):
        attempt = _start(client, image_quiz)
        _play(client, attempt["id"], 2, [CHOOSE_WRONG, CHOOSE_WRONG])

        body = client.get(_detail_url(attempt["id"])).json()

        assert body["status"] == "completed"
        choices = body["questions"][0]["choices"]
        image_choices = [c for c in choices if c["image_url"] is not None]
        assert len(image_choices) == 1
        self._assert_image_choice(image_choices[0])


class TestAttemptList:
    @pytest.fixture
    def quiz_a(self) -> Quiz:
        return make_published_quiz(question_count=2, pool_size=4)

    @pytest.fixture
    def quiz_b(self) -> Quiz:
        return make_published_quiz(question_count=2, pool_size=4)

    def test_list_returns_only_callers_attempts_newest_first(
        self, client, user, quiz_a, quiz_b
    ):
        other = UserFactory()
        mine = [
            QuizAttemptFactory(quiz=quiz_a, user=user, status="abandoned"),
            QuizAttemptFactory(quiz=quiz_b, user=user, status="abandoned"),
            QuizAttemptFactory(quiz=quiz_a, user=user),
        ]
        QuizAttemptFactory(quiz=quiz_a, user=other)

        response = client.get(ATTEMPTS_URL)

        assert response.status_code == 200
        body = response.json()
        assert set(body) == {"count", "next", "previous", "results"}
        assert body["count"] == 3
        assert body["next"] is None
        assert body["previous"] is None
        assert [r["id"] for r in body["results"]] == [a.id for a in reversed(mine)]
        for item in body["results"]:
            assert set(item) == {
                "id",
                "quiz",
                "status",
                "total_questions",
                "resolved_count",
                "started_at",
                "ended_at",
                "correct_count",
                "score_percent",
                "game_code",
            }

    def test_list_is_empty_for_user_without_attempts(self, client):
        response = client.get(ATTEMPTS_URL)

        assert response.status_code == 200
        assert response.json()["count"] == 0
        assert response.json()["results"] == []

    def test_list_filters_by_quiz_id(self, client, user, quiz_a, quiz_b):
        wanted = QuizAttemptFactory(quiz=quiz_a, user=user, status="abandoned")
        QuizAttemptFactory(quiz=quiz_b, user=user)

        response = client.get(ATTEMPTS_URL, {"quiz_id": quiz_a.id})

        body = response.json()
        assert response.status_code == 200
        assert body["count"] == 1
        assert [r["id"] for r in body["results"]] == [wanted.id]
        assert body["results"][0]["quiz"] == {"id": quiz_a.id, "title": quiz_a.title}

    def test_list_filters_by_status(self, client, user, quiz_a, quiz_b):
        QuizAttemptFactory(quiz=quiz_a, user=user, status="abandoned")
        in_progress = QuizAttemptFactory(quiz=quiz_b, user=user)
        completed_attempt = _start(client, make_published_quiz(question_count=2))
        _play(client, completed_attempt["id"], 2, [CHOOSE_CORRECT] * 2)

        def ids(status: str) -> list[int]:
            response = client.get(ATTEMPTS_URL, {"status": status})
            assert response.status_code == 200
            return [r["id"] for r in response.json()["results"]]

        assert ids("in_progress") == [in_progress.id]
        assert ids("completed") == [completed_attempt["id"]]
        assert len(ids("abandoned")) == 1

    def test_list_combines_filters(self, client, user, quiz_a, quiz_b):
        QuizAttemptFactory(quiz=quiz_a, user=user, status="abandoned")
        wanted = QuizAttemptFactory(quiz=quiz_a, user=user)
        QuizAttemptFactory(quiz=quiz_b, user=user)

        response = client.get(
            ATTEMPTS_URL, {"quiz_id": quiz_a.id, "status": "in_progress"}
        )

        assert [r["id"] for r in response.json()["results"]] == [wanted.id]

    def test_list_rejects_invalid_status(self, client):
        response = client.get(ATTEMPTS_URL, {"status": "bogus"})

        assert response.status_code == 400

    def test_list_paginates(self, client, user, quiz_a):
        attempts = [
            QuizAttemptFactory(quiz=quiz_a, user=user, status="abandoned")
            for _ in range(5)
        ]
        newest_first = [a.id for a in reversed(attempts)]

        page_one = client.get(ATTEMPTS_URL, {"page_size": 2}).json()
        page_two = client.get(ATTEMPTS_URL, {"page_size": 2, "page": 2}).json()
        page_three = client.get(ATTEMPTS_URL, {"page_size": 2, "page": 3}).json()

        assert page_one["count"] == 5
        assert [r["id"] for r in page_one["results"]] == newest_first[:2]
        assert page_one["previous"] is None
        assert "page=2" in page_one["next"]
        assert [r["id"] for r in page_two["results"]] == newest_first[2:4]
        assert page_two["previous"] is not None
        assert page_two["next"] is not None
        assert [r["id"] for r in page_three["results"]] == newest_first[4:]
        assert page_three["next"] is None

    def test_list_entries_never_include_questions(self, client):
        quiz = make_published_quiz(question_count=2, pool_size=4)
        attempt = _start(client, quiz)
        _play(client, attempt["id"], 2, [CHOOSE_CORRECT, CHOOSE_WRONG])

        response = client.get(ATTEMPTS_URL)

        item = response.json()["results"][0]
        assert item["status"] == "completed"
        assert item["correct_count"] == 1
        assert item["score_percent"] == 50
        assert item["resolved_count"] == 2
        assert "questions" not in item
        assert "correct_choice_id" not in response.content.decode()

    def test_in_progress_list_entry_hides_results(self, client):
        quiz = make_published_quiz(question_count=2, pool_size=4)
        _start(client, quiz)

        item = client.get(ATTEMPTS_URL).json()["results"][0]

        assert item["status"] == "in_progress"
        assert item["correct_count"] is None
        assert item["score_percent"] is None
        assert item["ended_at"] is None
