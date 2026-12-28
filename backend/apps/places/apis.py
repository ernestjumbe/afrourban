"""API views for places."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.places.geoapify import AddressSearchUnavailable
from apps.places.selectors import address_search, place_search
from apps.places.serializers import (
    AddressListSerializer,
    AddressSearchInputSerializer,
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


class AddressSearchApi(APIView):
    """POST /api/v1/places/addresses/

    A POST, although it only reads: access logs keep the address of a request, and
    what people type here can be where they live.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "address_search"
    serializer_class = AddressListSerializer

    @extend_schema(
        operation_id="places_addresses_search",
        request=AddressSearchInputSerializer,
        responses={status.HTTP_200_OK: AddressListSerializer},
    )
    def post(self, request: Request) -> Response:
        """Find at most 5 addresses and venues, in every country."""

        body = AddressSearchInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            results = address_search(text=body.validated_data["search"])
            available = True
        except AddressSearchUnavailable:
            # Expected: people then enter the address by hand.
            results, available = [], False
        return Response(
            AddressListSerializer({"available": available, "results": results}).data,
            status=status.HTTP_200_OK,
        )
