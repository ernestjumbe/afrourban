"""API views for organizations."""

from __future__ import annotations

import structlog
from drf_spectacular.utils import extend_schema
from django.http import QueryDict
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from apps.images.serializers import ImageUploadIdSerializer
from apps.organizations.models import Organization
from apps.organizations.serializers import (
    OrganizationBrandingOutputSerializer,
    OrganizationCreateInputSerializer,
    OrganizationDeleteInputSerializer,
    OrganizationDeletionSummarySerializer,
    OrganizationDetailSerializer,
    OrganizationListQuerySerializer,
    OrganizationListResponseSerializer,
    OrganizationPlaceListSerializer,
    OrganizationPublicSerializer,
    OrganizationSummarySerializer,
    OrganizationUpdateInputSerializer,
)
from apps.organizations.permissions import IsOrganizationOwnerOrSuperuser
from apps.organizations.selectors import (
    organization_deletion_summary,
    organization_get_by_id,
    organization_list,
    organization_place_list,
)
from apps.organizations.services import (
    organization_branding_delete,
    organization_branding_set,
    organization_create,
    organization_delete,
    organization_update,
)

logger = structlog.get_logger(__name__)


def log_organization_api_outcome(
    *,
    request: Request,
    outcome: str,
    organization_name: str | None,
    organization_id: int | None = None,
    reason: str | None = None,
) -> None:
    """Log API-layer organization mutation outcomes."""

    logger.info(
        "organization_api_outcome",
        outcome=outcome,
        request_user_id=getattr(request.user, "pk", None),
        organization_name=organization_name,
        organization_id=organization_id,
        reason=reason,
        method=request.method,
        path=request.path,
    )


def log_organization_branding_api_outcome(
    *,
    request: Request,
    outcome: str,
    organization_id: int | None,
    asset_kind: str,
    reason: str | None = None,
) -> None:
    """Log API-layer organization branding outcomes."""

    logger.info(
        "organization_branding_api_outcome",
        outcome=outcome,
        request_user_id=getattr(request.user, "pk", None),
        organization_id=organization_id,
        asset_kind=asset_kind,
        reason=reason,
        method=request.method,
        path=request.path,
    )


class OrganizationPlaceCollectionApi(APIView):
    """GET /api/v1/organizations/places/"""

    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationPlaceListSerializer

    @extend_schema(
        operation_id="organizations_places_list",
        responses={status.HTTP_200_OK: OrganizationPlaceListSerializer},
    )
    def get(self, request: Request) -> Response:
        """List the towns that have organizations, for suggesting places."""

        serializer = OrganizationPlaceListSerializer(
            {"results": organization_place_list()}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrganizationCollectionApi(APIView):
    """Authenticated organization collection view."""

    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationCreateInputSerializer

    @extend_schema(
        parameters=[OrganizationListQuerySerializer],
        responses={status.HTTP_200_OK: OrganizationListResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        """List organizations with filtering, ordering, and pagination."""

        query_serializer = OrganizationListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        page = query_serializer.validated_data["page"]
        page_size = query_serializer.validated_data["page_size"]
        queryset = organization_list(
            owner=request.user,
            owner_scope=query_serializer.validated_data["owner_scope"],
            organization_type=query_serializer.validated_data.get("organization_type"),
            kind=query_serializer.validated_data.get("kind"),
            is_online_only=query_serializer.validated_data.get("is_online_only"),
            search=query_serializer.validated_data.get("search"),
            place=query_serializer.validated_data.get("place"),
            ordering=query_serializer.validated_data["ordering"],
        )

        count = queryset.count()
        start = (page - 1) * page_size
        end = start + page_size
        organizations = queryset[start:end]

        serializer = OrganizationSummarySerializer(
            organizations,
            many=True,
            context={"request": request},
        )
        return Response(
            {
                "count": count,
                "next": _build_pagination_url(
                    request=request,
                    page=page + 1,
                    page_size=page_size,
                )
                if end < count
                else None,
                "previous": _build_pagination_url(
                    request=request,
                    page=page - 1,
                    page_size=page_size,
                )
                if page > 1
                else None,
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=OrganizationCreateInputSerializer,
        responses={status.HTTP_201_CREATED: OrganizationDetailSerializer},
    )
    def post(self, request: Request) -> Response:
        """Create a new organization owned by the authenticated user."""

        input_serializer = OrganizationCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        organization_name = input_serializer.validated_data["name"]

        try:
            organization = organization_create(
                owner=request.user,
                name=organization_name,
                description=input_serializer.validated_data["description"],
                organization_type=input_serializer.validated_data[
                    "organization_type"
                ],
                is_online_only=input_serializer.validated_data["is_online_only"],
                physical_address=input_serializer.validated_data.get(
                    "physical_address"
                ),
                address_street=input_serializer.validated_data.get("address_street"),
                address_postcode=input_serializer.validated_data.get(
                    "address_postcode"
                ),
                latitude=input_serializer.validated_data.get("latitude"),
                longitude=input_serializer.validated_data.get("longitude"),
                website_url=input_serializer.validated_data.get("website_url"),
                contact_email=input_serializer.validated_data.get("contact_email"),
                contact_phone=input_serializer.validated_data.get("contact_phone"),
                place_id=input_serializer.validated_data.get("place_id"),
            )
        except ValidationError:
            log_organization_api_outcome(
                request=request,
                outcome="create_validation_failed",
                organization_name=organization_name,
                reason="validation_error",
            )
            raise

        log_organization_api_outcome(
            request=request,
            outcome="create_success",
            organization_name=organization.name,
            organization_id=organization.pk,
        )
        output_serializer = OrganizationDetailSerializer(
            organization,
            context={"request": request},
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class OrganizationDeleteApi(APIView):
    """Deletion only. The one organization route while Brand Spaces are switched off."""

    permission_classes = [IsAuthenticated]
    serializer_class: type[Serializer] = OrganizationDeleteInputSerializer

    @extend_schema(
        request=OrganizationDeleteInputSerializer,
        responses={status.HTTP_204_NO_CONTENT: None},
        description=(
            "Permanently delete the organization, its events and their files. "
            "Only the owner or a superuser may delete. `confirm_name` must match "
            "the organization name (case-insensitive). There is no undo."
        ),
    )
    def delete(self, request: Request, organization_id: int) -> Response:
        """Delete the organization after a typed-name confirmation."""

        input_serializer = OrganizationDeleteInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        organization = get_organization_or_404(organization_id=organization_id)
        organization_name = organization.name

        try:
            organization_delete(
                organization=organization,
                actor=request.user,
                confirm_name=input_serializer.validated_data["confirm_name"],
            )
        except PermissionDenied:
            log_organization_api_outcome(
                request=request,
                outcome="delete_permission_denied",
                organization_name=organization_name,
                organization_id=organization_id,
                reason="not_owner_or_superuser",
            )
            raise
        except ValidationError:
            log_organization_api_outcome(
                request=request,
                outcome="delete_validation_failed",
                organization_name=organization_name,
                organization_id=organization_id,
                reason="validation_error",
            )
            raise

        log_organization_api_outcome(
            request=request,
            outcome="delete_success",
            organization_name=organization_name,
            organization_id=organization_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizationDetailApi(OrganizationDeleteApi):
    """Authenticated organization detail read and mutation view."""

    serializer_class = OrganizationUpdateInputSerializer

    @extend_schema(
        responses={status.HTTP_200_OK: OrganizationDetailSerializer},
    )
    def get(self, request: Request, organization_id: int) -> Response:
        """Return one organization for any authenticated viewer."""

        organization = get_organization_or_404(organization_id=organization_id)
        serializer = OrganizationDetailSerializer(
            organization,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        request=OrganizationUpdateInputSerializer,
        responses={status.HTTP_200_OK: OrganizationDetailSerializer},
    )
    def patch(self, request: Request, organization_id: int) -> Response:
        """Update organization metadata for the owner."""

        input_serializer = OrganizationUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        organization = get_organization_or_404(organization_id=organization_id)

        try:
            updated_organization = organization_update(
                organization=organization,
                actor=request.user,
                **input_serializer.validated_data,
            )
        except PermissionDenied:
            log_organization_api_outcome(
                request=request,
                outcome="update_permission_denied",
                organization_name=organization.name,
                organization_id=organization.pk,
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_organization_api_outcome(
                request=request,
                outcome="update_validation_failed",
                organization_name=organization.name,
                organization_id=organization.pk,
                reason="validation_error",
            )
            raise

        log_organization_api_outcome(
            request=request,
            outcome="update_success",
            organization_name=updated_organization.name,
            organization_id=updated_organization.pk,
        )
        output_serializer = OrganizationDetailSerializer(
            updated_organization,
            context={"request": request},
        )
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class OrganizationSummaryApi(APIView):
    """GET /api/v1/organizations/{organization_id}/summary/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = OrganizationPublicSerializer

    @extend_schema(
        summary="Get what anyone may see of an organization",
        description=(
            "Public, so a shared link can say which organization it is. The "
            "address, contact details and events need an account."
        ),
        operation_id="organizations_summary_retrieve",
        responses={status.HTTP_200_OK: OrganizationPublicSerializer},
    )
    def get(self, request: Request, organization_id: int) -> Response:
        """Return the name, description and type of one organization."""

        organization = get_organization_or_404(organization_id=organization_id)
        return Response(
            OrganizationPublicSerializer(organization).data,
            status=status.HTTP_200_OK,
        )


class OrganizationDeletionSummaryApi(APIView):
    """Report what deleting an organization would remove."""

    permission_classes = [IsOrganizationOwnerOrSuperuser]
    serializer_class = OrganizationDeletionSummarySerializer

    @extend_schema(
        responses={status.HTTP_200_OK: OrganizationDeletionSummarySerializer},
    )
    def get(self, request: Request, organization_id: int) -> Response:
        """Return event counts for the owner or a superuser."""

        organization = get_organization_or_404(organization_id=organization_id)
        self.check_object_permissions(request, organization)
        summary = organization_deletion_summary(organization=organization)
        return Response(
            OrganizationDeletionSummarySerializer(summary).data,
            status=status.HTTP_200_OK,
        )


class OrganizationLogoApi(APIView):
    """Authenticated organization logo mutation view."""

    permission_classes = [IsAuthenticated]
    serializer_class = ImageUploadIdSerializer

    @extend_schema(
        request=ImageUploadIdSerializer,
        responses={status.HTTP_200_OK: OrganizationBrandingOutputSerializer},
    )
    def post(self, request: Request, organization_id: int) -> Response:
        """Use a finished upload as the logo."""

        input_serializer = ImageUploadIdSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        organization = get_organization_or_404(organization_id=organization_id)

        try:
            asset_url = organization_branding_set(
                organization=organization,
                actor=request.user,
                asset_kind="logo",
                upload_id=input_serializer.validated_data["upload_id"],
            )
        except PermissionDenied:
            log_organization_branding_api_outcome(
                request=request,
                outcome="logo_permission_denied",
                organization_id=organization.pk,
                asset_kind="logo",
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_organization_branding_api_outcome(
                request=request,
                outcome="logo_validation_failed",
                organization_id=organization.pk,
                asset_kind="logo",
                reason="validation_error",
            )
            raise

        log_organization_branding_api_outcome(
            request=request,
            outcome="logo_upload_success",
            organization_id=organization.pk,
            asset_kind="logo",
        )
        output = OrganizationBrandingOutputSerializer(
            {
                "asset_url": request.build_absolute_uri(asset_url),
                "message": "Logo updated successfully.",
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)

    def delete(self, request: Request, organization_id: int) -> Response:
        """Delete the organization logo."""

        organization = get_organization_or_404(organization_id=organization_id)

        try:
            organization_branding_delete(
                organization=organization,
                actor=request.user,
                asset_kind="logo",
            )
        except PermissionDenied:
            log_organization_branding_api_outcome(
                request=request,
                outcome="logo_permission_denied",
                organization_id=organization.pk,
                asset_kind="logo",
                reason="not_owner",
            )
            raise

        log_organization_branding_api_outcome(
            request=request,
            outcome="logo_delete_success",
            organization_id=organization.pk,
            asset_kind="logo",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizationCoverApi(APIView):
    """Authenticated organization cover-image mutation view."""

    permission_classes = [IsAuthenticated]
    serializer_class = ImageUploadIdSerializer

    @extend_schema(
        request=ImageUploadIdSerializer,
        responses={status.HTTP_200_OK: OrganizationBrandingOutputSerializer},
    )
    def post(self, request: Request, organization_id: int) -> Response:
        """Use a finished upload as the cover image."""

        input_serializer = ImageUploadIdSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        organization = get_organization_or_404(organization_id=organization_id)

        try:
            asset_url = organization_branding_set(
                organization=organization,
                actor=request.user,
                asset_kind="cover_image",
                upload_id=input_serializer.validated_data["upload_id"],
            )
        except PermissionDenied:
            log_organization_branding_api_outcome(
                request=request,
                outcome="cover_permission_denied",
                organization_id=organization.pk,
                asset_kind="cover_image",
                reason="not_owner",
            )
            raise
        except ValidationError:
            log_organization_branding_api_outcome(
                request=request,
                outcome="cover_validation_failed",
                organization_id=organization.pk,
                asset_kind="cover_image",
                reason="validation_error",
            )
            raise

        log_organization_branding_api_outcome(
            request=request,
            outcome="cover_upload_success",
            organization_id=organization.pk,
            asset_kind="cover_image",
        )
        output = OrganizationBrandingOutputSerializer(
            {
                "asset_url": request.build_absolute_uri(asset_url),
                "message": "Cover image updated successfully.",
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)

    def delete(self, request: Request, organization_id: int) -> Response:
        """Delete the organization cover image."""

        organization = get_organization_or_404(organization_id=organization_id)

        try:
            organization_branding_delete(
                organization=organization,
                actor=request.user,
                asset_kind="cover_image",
            )
        except PermissionDenied:
            log_organization_branding_api_outcome(
                request=request,
                outcome="cover_permission_denied",
                organization_id=organization.pk,
                asset_kind="cover_image",
                reason="not_owner",
            )
            raise

        log_organization_branding_api_outcome(
            request=request,
            outcome="cover_delete_success",
            organization_id=organization.pk,
            asset_kind="cover_image",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


def get_organization_or_404(*, organization_id: int) -> Organization:
    """Load one organization or raise a 404 error."""

    try:
        return organization_get_by_id(organization_id=organization_id)
    except Organization.DoesNotExist as exc:
        raise NotFound("Organization not found.") from exc


def _build_pagination_url(
    *,
    request: Request,
    page: int,
    page_size: int,
) -> str:
    """Build a pagination URL while preserving active collection filters."""

    query_params: QueryDict = request.query_params.copy()
    query_params["page"] = str(page)
    query_params["page_size"] = str(page_size)
    return f"{request.build_absolute_uri(request.path)}?{query_params.urlencode()}"
