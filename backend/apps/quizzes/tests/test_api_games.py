"""HTTP API tests for multiplayer games (design 7.4)."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import pytest
from django.core.cache import cache
from django.db import connection
from django.db.models import F
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.profiles.models import Profile
from apps.quizzes.models import (
    Choice,
    GameStatus,
    Quiz,
    QuizAttemptQuestion,
    QuizGame,
    QuizNameReport,
)
from apps.quizzes.tests.factories import (
    QuizFactory,
    make_game_finished,
    make_game_lobby,
    make_game_playing,
    make_published_quiz,
    make_question_image,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/quizzes/"
FORBIDDEN_WHILE_PLAYING = ("is_correct", "correct_choice", "outcome", "correct_count")


@pytest.fixture(autouse=True)
def _clear_throttle():
    cache.clear()
    yield
    cache.clear()


def _client(user: Any = None) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user or UserFactory())
    return client


def _player(game: QuizGame, seat: int) -> APIClient:
    return _client(game.players.get(seat=seat).user)


def _url(game: QuizGame | str, action: str = "") -> str:
    code = game if isinstance(game, str) else game.code
    return f"{BASE}games/{code}/{action}"


def _skip_countdown(game: QuizGame) -> None:
    game.refresh_from_db()
    delta = timedelta(seconds=6)
    QuizGame.objects.filter(pk=game.pk).update(
        opens_at=F("opens_at") - delta, deadline_at=F("deadline_at") - delta
    )
    QuizAttemptQuestion.objects.filter(
        attempt__game=game, position=game.current_position
    ).update(served_at=F("served_at") - delta, deadline_at=F("deadline_at") - delta)


def _expect(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.content
    assert response.json()["code"] == code


def test_three_people_play_a_whole_game_without_leaks() -> None:
    """Create, join, start, answer and review, checking every response for leaks."""

    quiz = make_published_quiz()
    names = ["Amina", "Leo", "Sara"]
    users = []
    for name in names:
        user = UserFactory(
            email=f"{name.lower()}@secret.example",
            username=f"handle_{name.lower()}",
            is_email_verified=True,
        )
        Profile.objects.update_or_create(user=user, defaults={"display_name": name})
        users.append(user)
    clients = [_client(user) for user in users]

    created = clients[0].post(f"{BASE}{quiz.pk}/games/")
    assert created.status_code == 201
    code = created.json()["code"]
    preview = clients[1].get(_url(code)).json()
    assert preview == {
        "view": "preview",
        "code": code,
        "status": "lobby",
        "quiz": {
            "id": quiz.pk,
            "title": quiz.title,
            "question_count": 3,
            "tags": [],
        },
        "host_name": "Amina",
        "player_count": 1,
        "max_players": 6,
        "can_join": True,
        "my_status": None,
        "my_name": "Leo",
    }
    for client in clients[1:]:
        assert client.post(_url(code.lower(), "join/")).status_code == 200

    seen: list[dict[str, Any]] = []

    def record(response: Any) -> dict[str, Any]:
        assert response.status_code == 200, response.content
        body = response.json()
        text = json.dumps(body)
        assert "secret.example" not in text
        if body["status"] != "finished":
            assert not [word for word in FORBIDDEN_WHILE_PLAYING if word in text]
            assert body["results"] is None
            assert "handle_" not in text and "username" not in text
        assert "user_id" not in text
        if body["phase"] != "question":
            assert body["question"] is None
        seen.append(body)
        return body  # type: ignore[no-any-return]

    state = record(clients[0].post(_url(code, "start/")))
    assert state["phase"] == "countdown"
    assert 0 < state["phase_ends_in_ms"] <= 5000
    game = QuizGame.objects.get(code=code)

    for position in (1, 2, 3):
        _skip_countdown(game)
        questions = [
            record(client.post(_url(code, "sync/")))["question"] for client in clients
        ]
        assert questions[0]["id"] == questions[1]["id"] == questions[2]["id"]
        right = Choice.objects.get(question_id=questions[0]["id"], is_correct=True)
        wrong = Choice.objects.filter(
            question_id=questions[0]["id"], is_correct=False
        ).first()
        assert wrong is not None
        # Amina is always right, Leo once, Sara never.
        picks = [right, right if position == 1 else wrong, wrong]
        for client, pick in zip(clients, picks, strict=True):
            body = record(
                client.post(
                    _url(code, "answers/"),
                    {"question_id": pick.question_id, "choice_id": pick.pk},
                )
            )
            if client is not clients[-1]:
                assert body["me"]["has_answered"] is True
                assert body["me"]["selected_choice_id"] == pick.pk

    final = [record(client.post(_url(code, "sync/"))) for client in clients]
    assert [row["name"] for row in final[0]["results"]] == names
    assert [row["correct_count"] for row in final[0]["results"]] == [3, 1, 0]
    usernames = [
        [row["member"] and row["member"]["username"] for row in state["results"]]
        for state in final
    ]
    assert usernames == [
        [None, "handle_leo", "handle_sara"],
        ["handle_amina", None, "handle_sara"],
        ["handle_amina", "handle_leo", None],
    ]
    for state in final:
        for row in state["results"]:
            del row["member"]
    assert final[0]["results"] == final[1]["results"] == final[2]["results"]

    leo_attempt = final[1]["me"]["attempt_id"]
    review = clients[1].get(f"{BASE}attempts/{leo_attempt}/").json()
    assert review["game_code"] == code
    assert len(review["questions"]) == 3
    assert clients[2].get(f"{BASE}attempts/{leo_attempt}/").status_code == 404
    listed = clients[1].get(f"{BASE}attempts/?quiz_id={quiz.pk}").json()["results"]
    assert [item["game_code"] for item in listed] == [code]


def test_all_routes_need_a_login_and_hide_other_games() -> None:
    game = make_game_lobby()
    target = game.players.get(seat=2).pk
    routes = [
        ("get", ""),
        ("post", "join/"),
        ("post", "sync/"),
        ("post", "start/"),
        ("post", "answers/"),
        ("post", "leave/"),
        ("get", "invitees/"),
        ("post", "invites/"),
        ("post", f"players/{target}/remove/"),
        ("post", f"players/{target}/report-name/"),
    ]
    stranger = _client()
    answer = {"question_id": 1, "choice_id": 1, "username": "someone"}
    for method, action in routes:
        assert getattr(APIClient(), method)(_url(game, action)).status_code == 401
        unknown = getattr(stranger, method)(_url("AAAAAA", action), answer)
        assert unknown.status_code == 404
        if action not in ("", "join/"):
            response = getattr(stranger, method)(_url(game, action), answer)
            assert response.status_code == 404
            assert response.json()["detail"] == unknown.json()["detail"]
    assert APIClient().post(f"{BASE}{game.quiz_id}/games/").status_code == 401


def test_creating_needs_a_published_quiz_with_enough_questions() -> None:
    client = _client()
    assert client.post(f"{BASE}{QuizFactory().pk}/games/").status_code == 404
    quiz = make_published_quiz()
    Quiz.objects.filter(pk=quiz.pk).update(question_count=5)
    _expect(client.post(f"{BASE}{quiz.pk}/games/"), 409, "quiz_unavailable")


def test_join_error_codes() -> None:
    _expect(
        _client().post(_url(make_game_lobby(player_count=6), "join/")),
        409,
        "game_full",
    )
    _expect(
        _client().post(_url(make_game_playing(), "join/")),
        409,
        "game_already_started",
    )
    _expect(_client().post(_url(make_game_finished(), "join/")), 409, "game_closed")


def test_removed_and_departed_players() -> None:
    game = make_game_lobby(player_count=3)
    host, guest = _player(game, 1), _player(game, 2)
    target = game.players.get(seat=2).pk
    _expect(guest.post(_url(game, f"players/{target}/remove/")), 403, "not_host")
    body = host.post(_url(game, f"players/{target}/remove/")).json()
    assert [player["seat"] for player in body["players"]] == [1, 3]
    for action in ("join/", "sync/"):
        _expect(guest.post(_url(game, action)), 403, "removed_from_game")
    preview = guest.get(_url(game)).json()
    assert (preview["my_status"], preview["can_join"]) == ("removed", False)

    playing = make_game_playing(player_count=3)
    leaver = _player(playing, 3)
    assert leaver.post(_url(playing, "leave/")).status_code == 204
    _expect(leaver.post(_url(playing, "sync/")), 409, "left_game")
    _expect(leaver.post(_url(playing, "join/")), 409, "left_game")
    assert leaver.get(_url(playing)).json()["my_status"] == "left"
    host_response = _player(playing, 1).post(
        _url(playing, f"players/{playing.players.get(seat=2).pk}/remove/")
    )
    _expect(host_response, 409, "game_not_in_lobby")


@pytest.mark.parametrize("make", [make_game_playing, make_game_finished])
def test_previews_show_no_names_after_the_lobby(make: Any) -> None:
    game = make()
    preview = _client().get(_url(game)).json()
    assert preview["status"] == game.status
    assert preview["can_join"] is False
    assert preview["host_name"] is None
    assert preview["player_count"] is None
    assert preview["my_name"] is None
    assert "results" not in preview


def test_a_display_name_that_is_an_email_address_is_never_shown() -> None:
    game = make_game_lobby()
    assert game.host is not None
    Profile.objects.create(user=game.host, display_name=game.host.email)
    body = _client().get(_url(game)).json()
    assert body["host_name"] == game.host.username


def test_opening_an_expired_lobby_closes_it() -> None:
    game = make_game_lobby()
    QuizGame.objects.update(created_at=timezone.now() - timedelta(hours=3))
    body = _player(game, 2).get(_url(game)).json()
    assert (body["phase"], body["closed_reason"]) == ("closed", "expired")


def test_leaving_during_play() -> None:
    """The host can leave, nobody waits for them, and the last one closes the game."""

    game = make_game_playing(player_count=3)
    clients = [_player(game, seat) for seat in (1, 2, 3)]
    question = clients[1].post(_url(game, "sync/")).json()["question"]
    answer = {
        "question_id": question["id"],
        "choice_id": question["choices"][0]["id"],
    }
    clients[1].post(_url(game, "answers/"), answer)
    clients[2].post(_url(game, "answers/"), answer)

    assert clients[0].post(_url(game, "leave/")).status_code == 204

    state = clients[1].post(_url(game, "sync/")).json()
    assert (state["phase"], state["position"]) == ("countdown", 2)
    assert [player["seat"] for player in state["players"]] == [2, 3]
    assert not any(player["is_host"] for player in state["players"])

    clients[1].post(_url(game, "leave/"))
    clients[2].post(_url(game, "leave/"))
    game.refresh_from_db()
    assert (game.status, game.closed_reason) == ("closed", "everyone_left")


def test_whoever_left_comes_last_in_the_results() -> None:
    game = make_game_finished(player_count=3)
    game.players.filter(seat=3).update(
        status="left", place=None, correct_count=None, answer_time_ms=None
    )
    body = _player(game, 1).get(_url(game)).json()
    assert [row["has_left"] for row in body["results"]] == [False, False, True]
    assert body["results"][2]["correct_count"] is None


def test_answer_and_start_error_codes() -> None:
    game = make_game_playing()
    client = _player(game, 1)
    question = client.post(_url(game, "sync/")).json()["question"]
    good = {"question_id": question["id"], "choice_id": question["choices"][0]["id"]}
    assert client.post(_url(game, "answers/"), {}).status_code == 400
    bad_choice = {**good, "choice_id": 999_999}
    assert client.post(_url(game, "answers/"), bad_choice).status_code == 400
    assert client.post(_url(game, "answers/"), good).status_code == 200
    _expect(client.post(_url(game, "answers/"), good), 409, "already_answered")
    other = {**good, "question_id": 999_999}
    _expect(client.post(_url(game, "answers/"), other), 409, "not_current_question")
    _expect(client.post(_url(game, "start/")), 409, "game_not_in_lobby")

    attempt = f"{BASE}attempts/{client.get(_url(game)).json()['me']['attempt_id']}/"
    _expect(client.post(f"{attempt}next-question/"), 409, "attempt_in_game")

    alone = make_game_lobby(player_count=1)
    _expect(_player(alone, 1).post(_url(alone, "start/")), 409, "not_enough_players")
    pair = make_game_lobby()
    _expect(_player(pair, 2).post(_url(pair, "start/")), 403, "not_host")


def test_reporting_a_name() -> None:
    game = make_game_lobby()
    target = game.players.select_related("user").get(seat=2)
    assert target.user is not None
    target.user.username = "rude_name"
    target.user.save()
    host = _player(game, 1)
    players = host.post(_url(game, "sync/")).json()["players"]
    assert [player["can_be_reported"] for player in players] == [False, True]
    guest_view = _player(game, 2).post(_url(game, "sync/")).json()["players"]
    assert not any(player["can_be_reported"] for player in guest_view)

    url = _url(game, f"players/{target.pk}/report-name/")
    assert host.post(url).status_code == 204
    assert host.post(url).status_code == 204
    assert QuizNameReport.objects.get().reported_name == "rude_name"
    _expect(_player(game, 2).post(url), 403, "not_host")

    playing = make_game_playing()
    url = _url(playing, f"players/{playing.players.get(seat=2).pk}/report-name/")
    _expect(_player(playing, 1).post(url), 409, "report_not_available")


def test_lookups_are_limited_for_each_user_but_syncs_are_not() -> None:
    game = make_game_lobby()
    client = _player(game, 1)
    for _ in range(25):
        assert client.post(_url(game, "sync/")).status_code == 200
    for _ in range(19):
        assert client.get(_url("AAAAAA")).status_code == 404
    assert client.post(_url(game, "join/")).status_code == 200
    assert client.get(_url(game)).status_code == 429
    assert client.post(_url(game, "join/")).status_code == 429
    assert client.post(_url(game, "sync/")).status_code == 200
    assert _player(game, 2).get(_url(game)).status_code == 200


def test_sync_queries_do_not_grow_with_the_players() -> None:
    counts = []
    for player_count in (2, 6):
        game = make_game_playing(player_count=player_count)
        client = _player(game, 1)
        with CaptureQueriesContext(connection) as queries:
            assert client.post(_url(game, "sync/")).status_code == 200
        counts.append(len(queries))
    assert counts[0] == counts[1] <= 14
    assert QuizGame.objects.filter(status=GameStatus.PLAYING).count() == 2


@pytest.mark.usefixtures("image_folders")
def test_the_image_shows_with_the_question_and_never_before() -> None:
    quiz = make_published_quiz()
    quiz.questions.update(**make_question_image())
    game = make_game_playing(quiz=quiz)
    client = _player(game, 1)
    QuizGame.objects.filter(pk=game.pk).update(
        opens_at=timezone.now() + timedelta(seconds=4)
    )

    countdown = client.post(_url(game, "sync/"))
    assert countdown.json()["phase"] == "countdown"
    assert b"quiz_question" not in countdown.content
    assert b"A tower" not in countdown.content

    _skip_countdown(game)
    opened = client.post(_url(game, "sync/"))
    assert opened.json()["phase"] == "question"
    question = opened.json()["question"]
    assert question["image_url"].startswith(
        "http://testserver/media/images/quiz_question/"
    )
    assert question["image_small_url"].endswith("-small.webp")
    assert question["image_description"] == "A tower beside a river"
    # The credit can hint at the answer (FR-20).
    assert b"Ama Mensah" not in opened.content and b"credit" not in opened.content
