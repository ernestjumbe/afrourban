"""API views for legal pages and Terms of Service acceptance."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.legal.exceptions import terms_version_outdated
from apps.legal.models import LegalDocumentType
from apps.legal.selectors import (
    legal_page_get_live,
    terms_version_current,
    user_terms_status,
)
from apps.legal.serializers import (
    LegalPageOutputSerializer,
    TermsAcceptInputSerializer,
    TermsAcceptOutputSerializer,
    TermsStatusOutputSerializer,
)
from apps.legal.services import terms_accept
from apps.legal.utils import get_client_ip, get_user_agent


class LegalPageDetailApi(APIView):
    """GET /api/v1/legal/pages/<document_type>/ - a published legal page."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(
        tags=["legal"],
        responses={
            status.HTTP_200_OK: LegalPageOutputSerializer,
            status.HTTP_404_NOT_FOUND: OpenApiResponse(description="Not published."),
        },
    )
    def get(self, request: Request, document_type: str) -> Response:
        if document_type not in LegalDocumentType.values:
            raise NotFound("Unknown legal document.")
        page = legal_page_get_live(document_type=document_type)
        if page is None:
            raise NotFound("This legal document has not been published.")
        return Response(LegalPageOutputSerializer(page).data)


class TermsStatusApi(APIView):
    """GET /api/v1/legal/terms/status/ - the user's Terms of Service status."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["legal"], responses={status.HTTP_200_OK: TermsStatusOutputSerializer})
    def get(self, request: Request) -> Response:
        data = user_terms_status(user=request.user)
        return Response(TermsStatusOutputSerializer(data).data)


class TermsAcceptApi(APIView):
    """POST /api/v1/legal/terms/accept/ - accept the current Terms of Service."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["legal"],
        request=TermsAcceptInputSerializer,
        responses={
            status.HTTP_201_CREATED: TermsAcceptOutputSerializer,
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="`terms_version_outdated`: the version is not current."
            ),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = TermsAcceptInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        current = terms_version_current()
        if current is None:
            raise ValidationError(
                {"version": ["No Terms of Service version has been published."]}
            )
        if serializer.validated_data["version"] != current.version:
            raise terms_version_outdated()

        acceptance = terms_accept(
            user=request.user,
            terms_version=current,
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
            source="reaccept",
        )
        return Response(
            TermsAcceptOutputSerializer(acceptance).data, status=status.HTTP_201_CREATED
        )
