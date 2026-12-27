"""API views for multiplayer quiz games (design 7.4)."""

from __future__ import annotations

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.pagination import page_payload
from apps.members.serializers import member_identity
from apps.quizzes.apis import (
    BAD_REQUEST,
    CONFLICT,
    NOT_FOUND,
    _get_published_quiz_or_404,
    _user_responses,
)
from apps.quizzes.game_invite_serializers import (
    InviteeListSerializer,
    InviteeSerializer,
    InviteesQuerySerializer,
    InviteInputSerializer,
    InviteStateSerializer,
)
from apps.quizzes.game_selectors import game_get_by_code, game_state
from apps.quizzes.game_serializers import (
    GAME_VIEW_SCHEMA,
    GamePreviewSerializer,
    GameStateSerializer,
)
from apps.quizzes.game_services import (
    game_answer,
    game_create,
    game_id_for_code,
    game_invite_create,
    game_invitees,
    game_join,
    game_leave,
    game_name_report,
    game_player_remove,
    game_start,
    game_sync,
)
from apps.quizzes.models import QuizGame, QuizGamePlayer
from apps.quizzes.serializers import AnswerInputSerializer
from apps.users.models import CustomUser

GAMES_TAG = ["Quiz Games"]

_TOO_MANY = {
    status.HTTP_429_TOO_MANY_REQUESTS: OpenApiResponse(
        description="Too many games looked up in the last minute."
    )
}


def _forbidden(codes: str) -> dict[int, Any]:
    return {
        status.HTTP_403_FORBIDDEN: OpenApiResponse(description=f"Error code: {codes}.")
    }


class _GameApi(APIView):
    """Base view: signed-in users only, and unknown games and players are a 404."""

    permission_classes = [IsAuthenticated]
    serializer_class = GameStateSerializer

    def handle_exception(self, exc: Exception) -> Response:
        """Answer the same for an unknown code and for a game of other people."""

        if isinstance(exc, QuizGame.DoesNotExist | QuizGamePlayer.DoesNotExist):
            exc = NotFound("Game not found.")
        elif isinstance(exc, CustomUser.DoesNotExist):
            exc = NotFound("Member not found.")
        return super().handle_exception(exc)

    def game_response(
        self, *, game: QuizGame, status_code: int = status.HTTP_200_OK
    ) -> Response:
        """Return what the caller may see of a game from ``game_get_by_code``."""

        state = game_state(
            game=game,
            user=self.request.user,
            now=timezone.now(),
        )
        serializer_class = (
            GameStateSerializer if state["view"] == "player" else GamePreviewSerializer
        )
        serializer = serializer_class(state, context={"request": self.request})
        return Response(serializer.data, status=status_code)


class _GameLookupApi(_GameApi):
    """Views that accept any code are limited, to stop guessing (FR-10)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "quiz_game_lookup"


class GameCreateApi(_GameApi):
    """POST /api/v1/quizzes/{quiz_id}/games/"""

    @extend_schema(
        summary="Create a multiplayer game",
        description=(
            "Opens a lobby with the caller as host and closes their earlier open "
            "lobby. 409 code: `quiz_unavailable`."
        ),
        operation_id="quizzes_games_create",
        request=None,
        responses=_user_responses(
            {status.HTTP_201_CREATED: GameStateSerializer}, NOT_FOUND, CONFLICT
        ),
        tags=GAMES_TAG,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Create a game of a published quiz."""

        quiz = _get_published_quiz_or_404(quiz_id=quiz_id)
        game = game_create(user=request.user, quiz=quiz)
        return self.game_response(
            game=game_get_by_code(code=game.code), status_code=status.HTTP_201_CREATED
        )


class GameDetailApi(_GameLookupApi):
    """GET /api/v1/quizzes/games/{code}/"""

    @extend_schema(
        summary="Get a game",
        description=(
            "Players get the full state (`view` is `player`). Everyone else gets a "
            "preview, with names only while the game is in the lobby. Reading never "
            "joins the game."
        ),
        operation_id="quizzes_games_retrieve",
        responses={
            **_user_responses({status.HTTP_200_OK: GAME_VIEW_SCHEMA}, NOT_FOUND),
            **_TOO_MANY,
        },
        tags=GAMES_TAG,
    )
    def get(self, request: Request, code: str) -> Response:
        """Return the game."""

        game_id_for_code(code=code, now=timezone.now())
        return self.game_response(game=game_get_by_code(code=code))


class GameJoinApi(_GameLookupApi):
    """POST /api/v1/quizzes/games/{code}/join/"""

    @extend_schema(
        summary="Join a game",
        description=(
            "Joining again changes nothing. 409 codes: `game_full`, "
            "`game_already_started`, `game_closed`, `left_game`."
        ),
        operation_id="quizzes_games_join",
        request=None,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: GameStateSerializer}, NOT_FOUND, CONFLICT
            ),
            **_forbidden("`removed_from_game`"),
            **_TOO_MANY,
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Take a free seat."""

        game_join(user=request.user, code=code)
        return self.game_response(game=game_get_by_code(code=code))


class GameSyncApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/sync/"""

    @extend_schema(
        summary="Sync with a game",
        description=(
            "Records that the player is here, moves the game on when that is due and "
            "returns the state. Clients call it every 1.5 to 2 seconds and once more "
            "after `phase_ends_in_ms`. 409 code: `left_game`."
        ),
        operation_id="quizzes_games_sync",
        request=None,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: GameStateSerializer}, NOT_FOUND, CONFLICT
            ),
            **_forbidden("`removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Sync the caller with the game."""

        game = game_sync(user=request.user, code=code)
        return self.game_response(game=game)


class GameStartApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/start/"""

    @extend_schema(
        summary="Start a game",
        description=(
            "Host only. 409 codes: `game_not_in_lobby`, `not_enough_players`, "
            "`quiz_unavailable`."
        ),
        operation_id="quizzes_games_start",
        request=None,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: GameStateSerializer}, NOT_FOUND, CONFLICT
            ),
            **_forbidden("`not_host`, `removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Start the game for everyone in the lobby."""

        game = game_start(user=request.user, code=code)
        return self.game_response(game=game)


class GameAnswerApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/answers/"""

    @extend_schema(
        summary="Answer the open question",
        description=(
            "The response never says whether the answer was right. 409 codes: "
            "`not_current_question`, `already_answered`, `game_closed`, `left_game`."
        ),
        operation_id="quizzes_games_answer",
        request=AnswerInputSerializer,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: GameStateSerializer},
                BAD_REQUEST,
                NOT_FOUND,
                CONFLICT,
            ),
            **_forbidden("`removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Record the caller's answer."""

        serializer = AnswerInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        game = game_answer(
            user=request.user,
            code=code,
            question_id=serializer.validated_data["question_id"],
            choice_id=serializer.validated_data["choice_id"],
        )
        return self.game_response(game=game)


class GameLeaveApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/leave/"""

    @extend_schema(
        summary="Leave a game",
        description=(
            "In the lobby the player can join again; if the host leaves, the lobby "
            "closes. During play leaving is final. 409 code: `left_game`."
        ),
        operation_id="quizzes_games_leave",
        request=None,
        responses={
            **_user_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
            **_forbidden("`removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Leave the game."""

        game_leave(user=request.user, code=code)
        return Response(status=status.HTTP_204_NO_CONTENT)


class GamePlayerRemoveApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/players/{player_id}/remove/"""

    @extend_schema(
        summary="Remove a player from the lobby",
        description=(
            "Host only. The player cannot join this game again. 409 code: "
            "`game_not_in_lobby`."
        ),
        operation_id="quizzes_games_players_remove",
        request=None,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: GameStateSerializer},
                BAD_REQUEST,
                NOT_FOUND,
                CONFLICT,
            ),
            **_forbidden("`not_host`, `removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str, player_id: int) -> Response:
        """Remove a player."""

        game_player_remove(user=request.user, code=code, player_id=player_id)
        return self.game_response(game=game_get_by_code(code=code))


class GamePlayerReportNameApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/players/{player_id}/report-name/"""

    @extend_schema(
        summary="Report a player's name to staff",
        description=(
            "Host only, in the lobby or after the game. Reporting the same player "
            "again changes nothing. 409 code: `report_not_available`."
        ),
        operation_id="quizzes_games_players_report_name",
        request=None,
        responses={
            **_user_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
            **_forbidden("`not_host`, `removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str, player_id: int) -> Response:
        """Report a name."""

        game_name_report(user=request.user, code=code, player_id=player_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


_INVITE_ERRORS = "409 codes: `game_not_in_lobby`, `no_member_profile`"


class GameInviteesApi(_GameApi):
    """GET /api/v1/quizzes/games/{code}/invitees/"""

    serializer_class = InviteeListSerializer

    @extend_schema(
        summary="List the followers the host can invite",
        description=(
            "Host only, in the lobby. People the host removed from the game are left "
            f"out. {_INVITE_ERRORS}."
        ),
        operation_id="quizzes_games_invitees_list",
        parameters=[InviteesQuerySerializer],
        responses={
            **_user_responses(
                {status.HTTP_200_OK: InviteeListSerializer},
                BAD_REQUEST,
                NOT_FOUND,
                CONFLICT,
            ),
            **_forbidden("`not_host`, `removed_from_game`"),
        },
        tags=GAMES_TAG,
    )
    def get(self, request: Request, code: str) -> Response:
        """Return one page of followers."""

        serializer = InviteesQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = serializer.validated_data
        page, page_size = query["page"], query["page_size"]
        people = game_invitees(user=request.user, code=code, search=query["search"])
        start = (page - 1) * page_size
        results = [
            {
                **member_identity(person, request=request),
                "invite_state": person.invite_state,
            }
            for person in people[start : start + page_size]
        ]
        return Response(
            page_payload(
                request=request,
                page=page,
                page_size=page_size,
                count=people.count(),
                results=InviteeSerializer(results, many=True).data,
            )
        )


class GameInviteApi(_GameApi):
    """POST /api/v1/quizzes/games/{code}/invites/"""

    serializer_class = InviteStateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "quiz_game_invite"

    @extend_schema(
        summary="Invite a follower to a game",
        description=(
            "Host only, in the lobby, at most 20 for one game. The follower gets a "
            "notification, but no seat. Inviting twice changes nothing. "
            f"{_INVITE_ERRORS}, `not_a_follower`, `too_many_invites`, "
            "`removed_from_game`."
        ),
        operation_id="quizzes_games_invite",
        request=InviteInputSerializer,
        responses={
            **_user_responses(
                {status.HTTP_200_OK: InviteStateSerializer},
                BAD_REQUEST,
                NOT_FOUND,
                CONFLICT,
            ),
            **_forbidden("`not_host`, `removed_from_game`"),
            status.HTTP_429_TOO_MANY_REQUESTS: OpenApiResponse(
                description="Too many invites in the last hour."
            ),
        },
        tags=GAMES_TAG,
    )
    def post(self, request: Request, code: str) -> Response:
        """Invite."""

        serializer = InviteInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        state = game_invite_create(
            user=request.user, code=code, username=serializer.validated_data["username"]
        )
        return Response({"invite_state": state})
