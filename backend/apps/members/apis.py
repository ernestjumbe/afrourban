"""API views for members (design 7.5). Who sees what is decided in ``selectors``."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.pagination import PageQuerySerializer, page_payload
from apps.members.block_services import member_block, member_unblock
from apps.members.models import Follow
from apps.members.report_services import profile_report_create
from apps.members.selectors import (
    PARTS,
    Direction,
    MemberAccess,
    member_access,
    member_get,
    member_list_for,
    member_requests_for,
    member_search,
    members_blocked_by,
    privacy_for,
)
from apps.members.serializers import (
    FollowStateSerializer,
    MemberListSerializer,
    MemberProfileSerializer,
    MemberSearchQuerySerializer,
    MemberSummarySerializer,
    PrivacySerializer,
    QuizKindQuerySerializer,
    QuizRowListSerializer,
    QuizRowSerializer,
    ReportInputSerializer,
    member_summaries,
)
from apps.members.services import (
    follow_create,
    follow_delete,
    follower_remove,
    privacy_update,
    request_accept,
    request_decline,
    require_member,
)
from apps.quizzes.profile_selectors import QuizKind, profile_quiz_page
from apps.users.models import CustomUser

MEMBERS_TAG = ["Members"]
FIRST_ITEMS = 5
QUIZ_PARTS: dict[QuizKind, str] = {"solo": "solo_quizzes", "together": "group_quizzes"}

NO_MEMBER = "409 code: `no_member_profile`, for accounts without a profile page."

_ERRORS = {
    400: "Invalid input.",
    401: "Authentication credentials were not provided.",
    404: "Unknown, without a profile page, blocked or hidden. Always the same body.",
    409: "The current state forbids the request. The body carries a `code`.",
    429: "Too many requests.",
}


def _responses(success: dict[int, Any], *errors: int) -> dict[int, Any]:
    return success | {
        code: OpenApiResponse(description=_ERRORS[code]) for code in (401, *errors)
    }


class _MemberApi(APIView):
    """Base view: signed-in users only, and one answer for everything not found."""

    permission_classes = [IsAuthenticated]
    serializer_class: type[Serializer] = MemberListSerializer

    def handle_exception(self, exc: Exception) -> Response:
        """Never tell why there is no such member."""

        if isinstance(exc, CustomUser.DoesNotExist | Follow.DoesNotExist):
            exc = NotFound("Member not found.")
        return super().handle_exception(exc)

    def people_page(
        self, people: QuerySet[CustomUser], *, query: dict[str, Any]
    ) -> Response:
        """Return one page of members."""

        page, page_size = query["page"], query["page_size"]
        start = (page - 1) * page_size
        summaries = member_summaries(
            people[start : start + page_size], request=self.request
        )
        return Response(
            page_payload(
                request=self.request,
                page=page,
                page_size=page_size,
                count=people.count(),
                results=MemberSummarySerializer(summaries, many=True).data,
            )
        )

    def query(
        self, serializer_class: type[Serializer] = PageQuerySerializer
    ) -> dict[str, Any]:
        """Return the checked query parameters."""

        serializer = serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class MemberSearchApi(_MemberApi):
    """GET /api/v1/members/"""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "member_search"

    @extend_schema(
        summary="Find members by name",
        description=(
            "Every word must start the username or a word of the shown name. Private "
            "members are found too. Email addresses are never searched. Exact username "
            "first, then people the caller follows, then by name."
        ),
        operation_id="members_list",
        parameters=[MemberSearchQuerySerializer],
        responses=_responses({200: MemberListSerializer}, 400, 429),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Find members."""

        query = self.query(MemberSearchQuerySerializer)
        return self.people_page(
            member_search(viewer=request.user, search=query["search"]), query=query
        )


class MemberDetailApi(_MemberApi):
    """GET /api/v1/members/{username}/"""

    @extend_schema(
        summary="Get a profile page",
        description=(
            "The profile as the caller may see it, with the first 5 items of each "
            "part. A hidden bio or part is null."
        ),
        operation_id="members_retrieve",
        responses=_responses({200: MemberProfileSerializer}, 404),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request, username: str) -> Response:
        """Return the profile."""

        member = member_get(viewer=request.user, username=username)
        access = member_access(viewer=request.user, member=member)
        profile = member.profile
        payload = {
            **member_summaries([member], request=request)[0],
            "bio": profile.bio if access.can_see_details else None,
            **{part: self._part(member, access, part) for part in PARTS},
            "settings": {
                f"show_{part}": getattr(profile, f"show_{part}") for part in PARTS
            }
            if access.is_self
            else None,
        }
        return Response(MemberProfileSerializer(payload).data)

    def _part(
        self, member: CustomUser, access: MemberAccess, part: str
    ) -> dict[str, Any] | None:
        if part not in access.parts:
            return None
        for kind, quiz_part in QUIZ_PARTS.items():
            if part == quiz_part:
                count, rows = profile_quiz_page(
                    user=member, kind=kind, offset=0, limit=FIRST_ITEMS
                )
                return {"count": count, "results": rows}
        direction: Direction = "following" if part == "following" else "followers"
        people = member_list_for(
            viewer=self.request.user, member=member, direction=direction
        )
        return {
            "count": people.count(),
            "results": member_summaries(people[:FIRST_ITEMS], request=self.request),
        }


def _require_part(*, viewer: CustomUser, username: str, part: str) -> CustomUser:
    """Return the member, or fail as for an unknown one when the part is hidden."""

    member = member_get(viewer=viewer, username=username)
    if part not in member_access(viewer=viewer, member=member).parts:
        raise CustomUser.DoesNotExist
    return member


class MemberQuizzesApi(_MemberApi):
    """GET /api/v1/members/{username}/quizzes/"""

    @extend_schema(
        summary="List the quizzes on a profile",
        description="Quizzes played alone (`solo`) or with others (`together`).",
        operation_id="members_quizzes_list",
        parameters=[QuizKindQuerySerializer],
        responses=_responses({200: QuizRowListSerializer}, 400, 404),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request, username: str) -> Response:
        """Return one page of quizzes, the last played first."""

        query = self.query(QuizKindQuerySerializer)
        page, page_size, kind = query["page"], query["page_size"], query["kind"]
        member = _require_part(
            viewer=request.user, username=username, part=QUIZ_PARTS[kind]
        )
        count, rows = profile_quiz_page(
            user=member, kind=kind, offset=(page - 1) * page_size, limit=page_size
        )
        return Response(
            page_payload(
                request=request,
                page=page,
                page_size=page_size,
                count=count,
                results=QuizRowSerializer(rows, many=True).data,
            )
        )


class _MemberPeopleApi(_MemberApi):
    direction: Direction

    def people_response(self, username: str) -> Response:
        """Return one page of the list in this view's direction."""

        query = self.query()
        viewer = self.request.user
        member = _require_part(viewer=viewer, username=username, part=self.direction)
        return self.people_page(
            member_list_for(viewer=viewer, member=member, direction=self.direction),
            query=query,
        )


_LIST_DESCRIPTION = (
    "Private members are left out of other people's lists and counts, unless the "
    "caller follows them."
)


class MemberFollowingApi(_MemberPeopleApi):
    """GET /api/v1/members/{username}/following/"""

    direction = "following"

    @extend_schema(
        summary="List who a member follows",
        description=_LIST_DESCRIPTION,
        operation_id="members_following_list",
        parameters=[PageQuerySerializer],
        responses=_responses({200: MemberListSerializer}, 400, 404),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request, username: str) -> Response:
        """Return one page of people."""

        return self.people_response(username)


class MemberFollowersApi(_MemberPeopleApi):
    """GET /api/v1/members/{username}/followers/"""

    direction = "followers"

    @extend_schema(
        summary="List who follows a member",
        description=_LIST_DESCRIPTION,
        operation_id="members_followers_list",
        parameters=[PageQuerySerializer],
        responses=_responses({200: MemberListSerializer}, 400, 404),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request, username: str) -> Response:
        """Return one page of people."""

        return self.people_response(username)


class MemberFollowApi(_MemberApi):
    """POST and DELETE /api/v1/members/{username}/follow/"""

    serializer_class = FollowStateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "member_follow"

    @extend_schema(
        summary="Follow a member",
        description=(
            "Following a private member asks them first (`requested`). Doing it twice "
            f"changes nothing. 400 code: `cannot_follow_self`. {NO_MEMBER}"
        ),
        operation_id="members_follow",
        request=None,
        responses=_responses({200: FollowStateSerializer}, 400, 404, 409, 429),
        tags=MEMBERS_TAG,
    )
    def post(self, request: Request, username: str) -> Response:
        """Follow, or ask to."""

        return Response(
            {"follow_state": follow_create(user=request.user, username=username)}
        )

    @extend_schema(
        summary="Stop following a member",
        description=(
            "Also withdraws a request. 400 code: `cannot_follow_self`. " + NO_MEMBER
        ),
        operation_id="members_unfollow",
        responses=_responses({200: FollowStateSerializer}, 400, 404, 409, 429),
        tags=MEMBERS_TAG,
    )
    def delete(self, request: Request, username: str) -> Response:
        """Stop following, or withdraw the request."""

        return Response(
            {"follow_state": follow_delete(user=request.user, username=username)}
        )


class MemberBlockApi(_MemberApi):
    """POST and DELETE /api/v1/members/{username}/block/"""

    @extend_schema(
        summary="Block a member",
        description=(
            "Ends follows, requests and open invites between the two. Neither then "
            f"finds the other. 400 code: `cannot_block_self`. {NO_MEMBER}"
        ),
        operation_id="members_block",
        request=None,
        responses=_responses({204: None}, 400, 404, 409),
        tags=MEMBERS_TAG,
    )
    def post(self, request: Request, username: str) -> Response:
        """Block."""

        member_block(user=request.user, username=username)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        summary="Unblock a member",
        description=(
            f"Brings no follows back. Succeeds without a block too. {NO_MEMBER}"
        ),
        operation_id="members_unblock",
        responses=_responses({204: None}, 409),
        tags=MEMBERS_TAG,
    )
    def delete(self, request: Request, username: str) -> Response:
        """Unblock."""

        member_unblock(user=request.user, username=username)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberReportApi(_MemberApi):
    """POST /api/v1/members/{username}/report/"""

    serializer_class = ReportInputSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "profile_report"

    @extend_schema(
        summary="Report a profile to staff",
        description=(
            "Reporting again while a report is open changes nothing. 400 code: "
            "`cannot_report_self`."
        ),
        operation_id="members_report",
        request=ReportInputSerializer,
        responses=_responses({204: None}, 400, 404, 429),
        tags=MEMBERS_TAG,
    )
    def post(self, request: Request, username: str) -> Response:
        """Report."""

        serializer = ReportInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile_report_create(
            user=request.user, username=username, **serializer.validated_data
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyPrivacyApi(_MemberApi):
    """GET and PATCH /api/v1/members/me/privacy/"""

    serializer_class = PrivacySerializer

    @extend_schema(
        summary="Get the caller's privacy settings",
        description=NO_MEMBER,
        operation_id="members_me_privacy_retrieve",
        responses=_responses({200: PrivacySerializer}, 409),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return the settings."""

        require_member(request.user)
        return Response(PrivacySerializer(privacy_for(user=request.user)).data)

    @extend_schema(
        summary="Change the caller's privacy settings",
        description=(
            "Opening a private profile accepts all waiting requests. 409 codes: "
            "`private_until_18`, `no_member_profile`."
        ),
        operation_id="members_me_privacy_update",
        request=PrivacySerializer(partial=True),
        responses=_responses({200: PrivacySerializer}, 400, 409),
        tags=MEMBERS_TAG,
    )
    def patch(self, request: Request) -> Response:
        """Save the settings that were sent."""

        serializer = PrivacySerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        privacy_update(user=request.user, **serializer.validated_data)
        return Response(PrivacySerializer(privacy_for(user=request.user)).data)


class MyRequestsApi(_MemberApi):
    """GET /api/v1/members/me/requests/"""

    @extend_schema(
        summary="List who asks to follow the caller",
        description=NO_MEMBER,
        operation_id="members_me_requests_list",
        parameters=[PageQuerySerializer],
        responses=_responses({200: MemberListSerializer}, 400, 409),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return one page of requests."""

        require_member(request.user)
        return self.people_page(
            member_requests_for(user=request.user), query=self.query()
        )


class MyRequestAcceptApi(_MemberApi):
    """POST /api/v1/members/me/requests/{username}/accept/"""

    @extend_schema(
        summary="Accept a request",
        description=(
            f"Accepting twice changes nothing. 404 after it was withdrawn. {NO_MEMBER}"
        ),
        operation_id="members_me_requests_accept",
        request=None,
        responses=_responses({204: None}, 404, 409),
        tags=MEMBERS_TAG,
    )
    def post(self, request: Request, username: str) -> Response:
        """Accept."""

        request_accept(user=request.user, username=username)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyRequestDeclineApi(_MemberApi):
    """POST /api/v1/members/me/requests/{username}/decline/"""

    @extend_schema(
        summary="Decline a request",
        description=f"The asker is not told. {NO_MEMBER}",
        operation_id="members_me_requests_decline",
        request=None,
        responses=_responses({204: None}, 404, 409),
        tags=MEMBERS_TAG,
    )
    def post(self, request: Request, username: str) -> Response:
        """Decline."""

        request_decline(user=request.user, username=username)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyFollowerApi(_MemberApi):
    """DELETE /api/v1/members/me/followers/{username}/"""

    @extend_schema(
        summary="Remove a follower",
        description=f"The follower is not told. {NO_MEMBER}",
        operation_id="members_me_followers_remove",
        responses=_responses({204: None}, 404, 409),
        tags=MEMBERS_TAG,
    )
    def delete(self, request: Request, username: str) -> Response:
        """Remove the follower."""

        follower_remove(user=request.user, username=username)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyBlockedApi(_MemberApi):
    """GET /api/v1/members/me/blocked/"""

    @extend_schema(
        summary="List who the caller blocked",
        description=NO_MEMBER,
        operation_id="members_me_blocked_list",
        parameters=[PageQuerySerializer],
        responses=_responses({200: MemberListSerializer}, 400, 409),
        tags=MEMBERS_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return one page of blocked people."""

        require_member(request.user)
        return self.people_page(
            members_blocked_by(user=request.user), query=self.query()
        )
