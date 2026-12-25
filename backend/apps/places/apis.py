"""API views for places."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.places.selectors import place_search
from apps.places.serializers import (
    PlaceSearchQuerySerializer,
    PlaceSearchResponseSerializer,
)


class PlaceSearchApi(APIView):
    """GET /api/v1/places/"""

    permission_classes = [IsAuthenticated]
    serializer_class = PlaceSearchResponseSerializer

    @extend_schema(
        operation_id="places_list",
        parameters=[PlaceSearchQuerySerializer],
        responses={status.HTTP_200_OK: PlaceSearchResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        """Find towns by name: whole-name matches first, then the largest."""

        query = PlaceSearchQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        places = place_search(search=query.validated_data["search"])
        return Response(
            PlaceSearchResponseSerializer({"results": places}).data,
            status=status.HTTP_200_OK,
        )
