"""API views for events."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import page_payload
from apps.events.bookmark_services import event_bookmark_add, event_bookmark_remove
from apps.events.models import Event
from apps.events.selectors import (
    bookmarked_event_list,
    event_address_list,
    event_get_by_id,
    event_list,
    event_place_list,
    with_bookmarked,
)
from apps.events.serializers import (
    EventBookmarkListSerializer,
    EventBookmarkSerializer,
    EventCoverOutputSerializer,
    EventCoverUploadSerializer,
    EventCreateInputSerializer,
    EventDetailSerializer,
    EventListQuerySerializer,
    EventListResponseSerializer,
    EventOwnListQuerySerializer,
    EventOwnListSerializer,
    EventPlaceListSerializer,
    EventSummarySerializer,
    EventUpdateInputSerializer,
)
from apps.events.services import (
    event_cover_delete,
    event_cover_upload,
    event_create,
    event_update,
)
from apps.places.serializers import AddressListSerializer

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)


def log_event_api_outcome(
    *,
    request: Request,
    outcome: str,
    event_title: str | None,
    event_id: int | None = None,
    organization_id: int | None = None,
    reason: str | None = None,
) -> None:
    """Log API-layer event mutation outcomes."""

    logger.info(
        "event_api_outcome",
        outcome=outcome,
        request_user_id=getattr(request.user, "pk", None),
        event_title=event_title,
        event_id=event_id,
        organization_id=organization_id,
        reason=reason,
        method=request.method,
        path=request.path,
    )


def log_event_cover_api_outcome(
    *,
    request: Request,
    outcome: str,
    event_id: int | None,
    reason: str | None = None,
) -> None:
    """Log API-layer event cover-image mutation outcomes."""

    logger.info(
        "event_cover_api_outcome",
        outcome=outcome,
        request_user_id=getattr(request.user, "pk", None),
        event_id=event_id,
        reason=reason,
        method=request.method,
        path=request.path,
    )


class EventPlaceCollectionApi(APIView):
    """GET /api/v1/events/places/"""

    permission_classes = [IsAuthenticated]
    serializer_class = EventPlaceListSerializer

    @extend_schema(
        operation_id="events_places_list",
        responses={status.HTTP_200_OK: EventPlaceListSerializer},
    )
    def get(self, request: Request) -> Response:
        """List the places with events that have not ended, for filtering the list."""

        serializer = EventPlaceListSerializer({"results": event_place_list()})
        return Response(serializer.data, status=status.HTTP_200_OK)


class EventCollectionApi(APIView):
    """Authenticated event collection view."""

    permission_classes = [IsAuthenticated]
    serializer_class = EventCreateInputSerializer

    @extend_schema(
        operation_id="events_list",
        parameters=[EventListQuerySerializer],
        responses={status.HTTP_200_OK: EventListResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        """List upcoming events (the default) or past ones."""

        query = EventListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        page = query.validated_data["page"]
        page_size = query.validated_data["page_size"]

        queryset = event_list(
            past=query.validated_data["when"] == "past",
            organization_id=query.validated_data.get("organization_id"),
            category=query.validated_data.get("category"),
            location_type=query.validated_data.get("location_type"),
            country=query.validated_data.get("country"),
            city=query.validated_data.get("city"),
            search=query.validated_data.get("search"),
            place=query.validated_data.get("place"),
            date_from=query.validated_data.get("date_from"),
            date_to=query.validated_data.get("date_to"),
        )
        count = queryset.count()
        start = (page - 1) * page_size
        end = start + page_size

        def page_url(number: int) -> str:
            params = request.query_params.copy()
            params["page"] = str(number)
            params["page_size"] = str(page_size)
            return f"{request.build_absolute_uri(request.path)}?{params.urlencode()}"

        serializer = EventDetailSerializer(
            with_bookmarked(queryset, viewer=request.user)[start:end],
            many=True,
            context={"request": request},
        )
        return Response(
            {
                "count": count,
                "next": page_url(page + 1) if end < count else None,
                "previous": page_url(page - 1) if page > 1 else None,
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=EventCreateInputSerializer,
        responses={status.HTTP_201_CREATED: EventDetailSerializer},
    )
    def post(self, request: Request) -> Response:
        """Create a new personal or organization-owned event."""

        input_serializer = EventCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        event_title = input_serializer.validated_data["title"]
        organization_id = input_serializer.validated_data.get("organization_id")

        try:
            event = event_create(
                owner=request.user,
                organization_id=organization_id,
                title=event_title,
                description=input_serializer.validated_data["description"],
                category=input_serializer.validated_data.get("category"),
                start_at=input_serializer.validated_data.get("start_at"),
                end_at=input_serializer.validated_data.get("end_at"),
                start_local=input_serializer.validated_data.get("start_local"),
                end_local=input_serializer.validated_data.get("end_local"),
                timezone=input_serializer.validated_data.get("timezone"),
                location=input_serializer.validated_data["location"],
                tickets_url=input_serializer.validated_data.get("tickets_url"),
            )
        except PermissionDenied:
            log_event_api_outcome(
                request=request,
                outcome="create_permission_denied",
                event_title=event_title,
                organization_id=organization_id,
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_event_api_outcome(
                request=request,
                outcome="create_validation_failed",
                event_title=event_title,
                organization_id=organization_id,
                reason="validation_error",
            )
            raise

        log_event_api_outcome(
            request=request,
            outcome="create_success",
            event_title=event.title,
            event_id=event.pk,
            organization_id=event.organization_id,
        )
        output_serializer = EventDetailSerializer(
            event,
            context={"request": request},
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class EventSummaryApi(APIView):
    """GET /api/v1/events/{event_id}/summary/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = EventSummarySerializer

    @extend_schema(
        summary="Get what anyone may see of an event",
        description=(
            "Public, so a shared link can say which event it is. The host, "
            "description, address and links need an account."
        ),
        operation_id="events_summary_retrieve",
        responses={status.HTTP_200_OK: EventSummarySerializer},
    )
    def get(self, request: Request, event_id: int) -> Response:
        """Return the name, kind, time and city of one event."""

        serializer = EventSummarySerializer(get_event_or_404(event_id=event_id))
        return Response(serializer.data, status=status.HTTP_200_OK)


class EventDetailApi(APIView):
    """Authenticated event detail read and mutation view."""

    permission_classes = [IsAuthenticated]
    serializer_class = EventUpdateInputSerializer

    @extend_schema(
        responses={status.HTTP_200_OK: EventDetailSerializer},
    )
    def get(self, request: Request, event_id: int) -> Response:
        """Return one event for any authenticated viewer."""

        event = get_event_or_404(event_id=event_id, viewer=request.user)
        serializer = EventDetailSerializer(
            event,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        request=EventUpdateInputSerializer,
        responses={status.HTTP_200_OK: EventDetailSerializer},
    )
    def patch(self, request: Request, event_id: int) -> Response:
        """Update event metadata for the authorized actor."""

        input_serializer = EventUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        event = get_event_or_404(event_id=event_id, viewer=request.user)

        try:
            updated_event = event_update(
                event=event,
                actor=request.user,
                **input_serializer.validated_data,
            )
        except PermissionDenied:
            log_event_api_outcome(
                request=request,
                outcome="update_permission_denied",
                event_title=event.title,
                event_id=event.pk,
                organization_id=event.organization_id,
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_event_api_outcome(
                request=request,
                outcome="update_validation_failed",
                event_title=event.title,
                event_id=event.pk,
                organization_id=event.organization_id,
                reason="validation_error",
            )
            raise

        log_event_api_outcome(
            request=request,
            outcome="update_success",
            event_title=updated_event.title,
            event_id=updated_event.pk,
            organization_id=updated_event.organization_id,
        )
        output_serializer = EventDetailSerializer(
            updated_event,
            context={"request": request},
        )
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class EventCoverApi(APIView):
    """Authenticated event cover-image mutation view."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    serializer_class = EventCoverUploadSerializer

    @extend_schema(
        request=EventCoverUploadSerializer,
        responses={status.HTTP_200_OK: EventCoverOutputSerializer},
    )
    def post(self, request: Request, event_id: int) -> Response:
        """Upload or replace an event cover image."""

        input_serializer = EventCoverUploadSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        event = get_event_or_404(event_id=event_id)

        try:
            asset_url = event_cover_upload(
                event=event,
                actor=request.user,
                uploaded_file=input_serializer.validated_data["cover_image"],
            )
        except PermissionDenied:
            log_event_cover_api_outcome(
                request=request,
                outcome="cover_permission_denied",
                event_id=event.pk,
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_event_cover_api_outcome(
                request=request,
                outcome="cover_validation_failed",
                event_id=event.pk,
                reason="validation_error",
            )
            raise

        log_event_cover_api_outcome(
            request=request,
            outcome="cover_upload_success",
            event_id=event.pk,
        )
        output = EventCoverOutputSerializer(
            {
                "asset_url": request.build_absolute_uri(asset_url),
                "message": "Cover image updated successfully.",
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)

    def delete(self, request: Request, event_id: int) -> Response:
        """Delete an event cover image."""

        event = get_event_or_404(event_id=event_id)

        try:
            event_cover_delete(
                event=event,
                actor=request.user,
            )
        except PermissionDenied:
            log_event_cover_api_outcome(
                request=request,
                outcome="cover_permission_denied",
                event_id=event.pk,
                reason="not_owner",
            )
            raise

        log_event_cover_api_outcome(
            request=request,
            outcome="cover_delete_success",
            event_id=event.pk,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventMineCollectionApi(APIView):
    """GET /api/v1/events/mine/"""

    permission_classes = [IsAuthenticated]
    serializer_class = EventOwnListSerializer

    @extend_schema(
        summary="List the events the caller hosts",
        description="Their own events and those of the businesses they own.",
        operation_id="events_mine_list",
        parameters=[EventOwnListQuerySerializer],
        responses={status.HTTP_200_OK: EventOwnListSerializer},
    )
    def get(self, request: Request) -> Response:
        """List the caller's upcoming events (the default) or past ones."""

        query = EventOwnListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return _event_page_response(
            request=request,
            queryset=with_bookmarked(
                event_list(
                    host=request.user, past=query.validated_data["when"] == "past"
                ),
                viewer=request.user,
            ),
            page=query.validated_data["page"],
            page_size=query.validated_data["page_size"],
        )


class EventAddressCollectionApi(APIView):
    """GET /api/v1/events/addresses/

    Not logged: where somebody holds events is private.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = AddressListSerializer

    @extend_schema(
        summary="List the addresses the caller used before",
        description=(
            "From their events and businesses, latest first, at most 5. There is no "
            "way to ask for someone else's. `available` is always true."
        ),
        operation_id="events_addresses_list",
        responses={status.HTTP_200_OK: AddressListSerializer},
    )
    def get(self, request: Request) -> Response:
        """List addresses to use again for another event."""

        serializer = AddressListSerializer(
            {"available": True, "results": event_address_list(user=request.user)}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class EventBookmarkCollectionApi(APIView):
    """GET /api/v1/events/bookmarks/"""

    permission_classes = [IsAuthenticated]
    serializer_class = EventBookmarkListSerializer

    @extend_schema(
        summary="List the events the caller has bookmarked",
        description="Bookmarks are private: there is no way to ask for someone else's.",
        operation_id="events_bookmarks_list",
        parameters=[EventOwnListQuerySerializer],
        responses={status.HTTP_200_OK: EventBookmarkListSerializer},
    )
    def get(self, request: Request) -> Response:
        """List the caller's upcoming bookmarks (the default) or past ones."""

        query = EventOwnListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return _event_page_response(
            request=request,
            queryset=bookmarked_event_list(
                user=request.user, past=query.validated_data["when"] == "past"
            ),
            page=query.validated_data["page"],
            page_size=query.validated_data["page_size"],
        )


class EventBookmarkApi(APIView):
    """POST and DELETE /api/v1/events/{event_id}/bookmark/

    Neither is logged: who bookmarked what is private.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = EventBookmarkSerializer

    @extend_schema(
        summary="Bookmark an event",
        description="Bookmarking twice changes nothing and succeeds.",
        operation_id="events_bookmark_create",
        request=None,
        responses={status.HTTP_200_OK: EventBookmarkSerializer},
    )
    def post(self, request: Request, event_id: int) -> Response:
        """Bookmark one event, upcoming or past."""

        event_bookmark_add(
            user=request.user, event=get_event_or_404(event_id=event_id)
        )
        return Response(EventBookmarkSerializer({"is_bookmarked": True}).data)

    @extend_schema(
        summary="Remove a bookmark",
        description="Succeeds too when there is no such bookmark or event.",
        operation_id="events_bookmark_destroy",
        request=None,
        responses={status.HTTP_200_OK: EventBookmarkSerializer},
    )
    def delete(self, request: Request, event_id: int) -> Response:
        """Remove the caller's bookmark of one event."""

        event_bookmark_remove(user=request.user, event_id=event_id)
        return Response(EventBookmarkSerializer({"is_bookmarked": False}).data)


def get_event_or_404(*, event_id: int, viewer: CustomUser | None = None) -> Event:
    """Load one event or raise a 404 error."""

    try:
        return event_get_by_id(event_id=event_id, viewer=viewer)
    except Event.DoesNotExist as exc:
        raise NotFound("Event not found.") from exc


def _event_page_response(
    *, request: Request, queryset: QuerySet[Event], page: int, page_size: int
) -> Response:
    """Answer with one page of full events. Load them with their viewer."""

    start = (page - 1) * page_size
    serializer = EventDetailSerializer(
        queryset[start : start + page_size], many=True, context={"request": request}
    )
    return Response(
        page_payload(
            request=request,
            page=page,
            page_size=page_size,
            count=queryset.count(),
            results=serializer.data,
        ),
        status=status.HTTP_200_OK,
    )
