"""API views for uploading images (design 7.4)."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.images.kinds import FAILURE_MESSAGES, MAX_IMAGE_BYTES, FailureCode
from apps.images.models import ImageUpload, UploadStatus
from apps.images.serializers import (
    ImageUploadFileSerializer,
    ImageUploadStartSerializer,
    ImageUploadStateSerializer,
    ImageUploadTargetSerializer,
)
from apps.images.services import image_upload_finish, image_upload_start
from apps.images.storage import original_save

IMAGES_TAG = ["Images"]

_UNAUTHORIZED = {
    401: OpenApiResponse(description="Authentication credentials were not provided.")
}
_NOT_FOUND = {404: OpenApiResponse(description="No such upload of the caller.")}


def _own_upload(*, request: Request, upload_id: uuid.UUID) -> ImageUpload:
    """Return the caller's upload. Somebody else's does not exist for them."""

    return get_object_or_404(ImageUpload, pk=upload_id, owner=request.user)


class ImageUploadStartApi(APIView):
    """POST /api/v1/images/uploads/"""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "image_upload"
    serializer_class = ImageUploadStartSerializer

    @extend_schema(
        summary="Start an image upload",
        description=(
            "Returns an address and form fields for one file. Send them as a multipart "
            "POST with the fields first and `file` last, without credentials, within "
            "10 minutes. Then call `finish/`. At most 30 an hour."
        ),
        operation_id="images_uploads_start",
        request=ImageUploadStartSerializer,
        responses={
            201: ImageUploadTargetSerializer,
            400: OpenApiResponse(description="Wrong type, size or kind."),
            403: OpenApiResponse(description="This kind is for staff."),
            429: OpenApiResponse(description="Too many uploads."),
            **_UNAUTHORIZED,
        },
        tags=IMAGES_TAG,
    )
    def post(self, request: Request) -> Response:
        """Create the upload."""

        body = ImageUploadStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        upload, form = image_upload_start(user=request.user, **body.validated_data)
        answer = {
            "id": upload.pk,
            "url": form.url,
            "fields": form.fields,
            "expires_at": form.expires_at,
            "max_bytes": MAX_IMAGE_BYTES,
        }
        return Response(
            ImageUploadTargetSerializer(answer).data, status=status.HTTP_201_CREATED
        )


class ImageUploadFinishApi(APIView):
    """POST /api/v1/images/uploads/{id}/finish/"""

    permission_classes = [IsAuthenticated]
    serializer_class = ImageUploadStateSerializer

    @extend_schema(
        summary="Say that the file was sent",
        description=(
            "Checks the file and queues the resizing. Calling it again is harmless."
        ),
        operation_id="images_uploads_finish",
        request=None,
        responses={
            202: ImageUploadStateSerializer,
            409: OpenApiResponse(description="`upload_missing`: no file arrived."),
            **_NOT_FOUND,
            **_UNAUTHORIZED,
        },
        tags=IMAGES_TAG,
    )
    def post(self, request: Request, upload_id: uuid.UUID) -> Response:
        """Finish the upload."""

        upload = image_upload_finish(
            upload=_own_upload(request=request, upload_id=upload_id)
        )
        return Response(
            ImageUploadStateSerializer(upload).data, status=status.HTTP_202_ACCEPTED
        )


class ImageUploadDetailApi(APIView):
    """GET /api/v1/images/uploads/{id}/"""

    permission_classes = [IsAuthenticated]
    serializer_class = ImageUploadStateSerializer

    @extend_schema(
        summary="Read how far an upload has come",
        operation_id="images_uploads_retrieve",
        responses={200: ImageUploadStateSerializer, **_NOT_FOUND, **_UNAUTHORIZED},
        tags=IMAGES_TAG,
    )
    def get(self, request: Request, upload_id: uuid.UUID) -> Response:
        """Return the state."""

        upload = _own_upload(request=request, upload_id=upload_id)
        return Response(ImageUploadStateSerializer(upload).data)


class ImageUploadFileApi(APIView):
    """POST /api/v1/images/uploads/{id}/file/

    Stands in for storage in local development and tests. In production files never
    pass through Django, and this does not exist.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    serializer_class = ImageUploadFileSerializer

    @extend_schema(
        summary="Send the file (local development only)",
        description="Answers 404 in production, where files go straight to storage.",
        operation_id="images_uploads_file",
        request=ImageUploadFileSerializer,
        responses={
            204: None,
            400: OpenApiResponse(description="Empty or too large."),
            **_NOT_FOUND,
            **_UNAUTHORIZED,
        },
        tags=IMAGES_TAG,
    )
    def post(self, request: Request, upload_id: uuid.UUID) -> Response:
        """Store the original."""

        if settings.IMAGE_UPLOAD_DIRECT:
            raise Http404
        upload = _own_upload(request=request, upload_id=upload_id)
        if upload.status != UploadStatus.PENDING:
            raise Http404
        body = ImageUploadFileSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        file = body.validated_data["file"]
        if file.size > MAX_IMAGE_BYTES:
            raise ValidationError({"file": [FAILURE_MESSAGES[FailureCode.TOO_LARGE]]})
        original_save(upload_id=upload.pk, file=file)
        return Response(status=status.HTTP_204_NO_CONTENT)
