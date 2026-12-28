"""URL configuration for the organizations app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/organizations/`
- `closed_api_v1_urlpatterns` instead of it while Brand Spaces are switched off
"""

from django.urls import path

from apps.organizations.apis import (
    OrganizationCollectionApi,
    OrganizationCoverApi,
    OrganizationDeleteApi,
    OrganizationDeletionSummaryApi,
    OrganizationDetailApi,
    OrganizationLogoApi,
    OrganizationPlaceCollectionApi,
    OrganizationSummaryApi,
)

app_name = "organizations"

api_v1_urlpatterns: list = [
    path("", OrganizationCollectionApi.as_view(), name="collection"),
    path("places/", OrganizationPlaceCollectionApi.as_view(), name="places"),
    path("<int:organization_id>/", OrganizationDetailApi.as_view(), name="detail"),
    path(
        "<int:organization_id>/summary/",
        OrganizationSummaryApi.as_view(),
        name="summary",
    ),
    path(
        "<int:organization_id>/deletion-summary/",
        OrganizationDeletionSummaryApi.as_view(),
        name="deletion-summary",
    ),
    path("<int:organization_id>/logo/", OrganizationLogoApi.as_view(), name="logo"),
    path(
        "<int:organization_id>/cover/",
        OrganizationCoverApi.as_view(),
        name="cover",
    ),
]

# Owners must still be able to delete theirs, or they could not delete their account.
closed_api_v1_urlpatterns: list = [
    path("<int:organization_id>/", OrganizationDeleteApi.as_view(), name="detail"),
]

# Canonical versioned routes for module-level includes.
urlpatterns = api_v1_urlpatterns
