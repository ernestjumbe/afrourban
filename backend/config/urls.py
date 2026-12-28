"""URL configuration for afrourban project.

API routes are centrally registered in ``api_urlpatterns`` and included under
the ``/api/`` path prefix.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from config.api_schema import (
    InternalSchemaAPIView,
    InternalSchemaSwaggerView,
    PublicSchemaAPIView,
    PublicSchemaSwaggerView,
)
from apps.events.urls import api_v1_urlpatterns as events_api_v1_urlpatterns
from apps.images.urls import api_v1_urlpatterns as images_api_v1_urlpatterns
from apps.legal.urls import api_v1_urlpatterns as legal_api_v1_urlpatterns
from apps.health.urls import api_v1_urlpatterns as health_api_v1_urlpatterns
from apps.members.urls import api_v1_urlpatterns as members_api_v1_urlpatterns
from apps.notifications.urls import (
    api_v1_urlpatterns as notifications_api_v1_urlpatterns,
)
from apps.organizations.urls import api_v1_urlpatterns as organizations_api_v1_urlpatterns
from apps.organizations.urls import (
    closed_api_v1_urlpatterns as organizations_closed_api_v1_urlpatterns,
)
from apps.places.urls import api_v1_urlpatterns as places_api_v1_urlpatterns
from apps.profiles.urls import api_v1_urlpatterns as profiles_api_v1_urlpatterns
from apps.quizzes.urls import api_v1_urlpatterns as quizzes_api_v1_urlpatterns
from apps.users.urls import api_v1_urlpatterns as users_api_v1_urlpatterns

# The standard place list and address search only serve events and Brand Spaces.
_listing_urlpatterns = (
    [
        path("events/", include((events_api_v1_urlpatterns, "events-v1"))),
        path(
            "organizations/",
            include((organizations_api_v1_urlpatterns, "organizations-v1")),
        ),
        path("places/", include((places_api_v1_urlpatterns, "places-v1"))),
    ]
    if settings.EVENTS_AND_BRAND_SPACES_ENABLED
    else [
        path(
            "organizations/",
            include((organizations_closed_api_v1_urlpatterns, "organizations-v1")),
        ),
    ]
)

api_v1_module_urlpatterns = [
    path("", include((health_api_v1_urlpatterns, "health-v1"))),
    path("", include((users_api_v1_urlpatterns, "users-v1"))),
    path("", include((quizzes_api_v1_urlpatterns, "quizzes-v1"))),
    *_listing_urlpatterns,
    path("images/", include((images_api_v1_urlpatterns, "images-v1"))),
    path("profiles/", include((profiles_api_v1_urlpatterns, "profiles-v1"))),
    path("members/", include((members_api_v1_urlpatterns, "members-v1"))),
    path(
        "notifications/",
        include((notifications_api_v1_urlpatterns, "notifications-v1")),
    ),
    path("legal/", include((legal_api_v1_urlpatterns, "legal-v1"))),
]

api_v1_docs_urlpatterns = [
    path(
        "docs/public/schema/",
        PublicSchemaAPIView.as_view(),
        name="api-schema-public",
    ),
    path(
        "docs/public/",
        PublicSchemaSwaggerView.as_view(url_name="api-schema-public"),
        name="api-docs-public",
    ),
    path(
        "docs/internal/schema/",
        InternalSchemaAPIView.as_view(),
        name="api-schema-internal",
    ),
    path(
        "docs/internal/",
        InternalSchemaSwaggerView.as_view(url_name="api-schema-internal"),
        name="api-docs-internal",
    ),
]

api_v1_urlpatterns = [
    *api_v1_module_urlpatterns,
    *api_v1_docs_urlpatterns,
]

api_urlpatterns = [
    path("v1/", include(api_v1_urlpatterns)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    # Wagtail admin for legal page editing. wagtail.urls (HTML page serving) is
    # intentionally not mounted: legal content is delivered headless via the API.
    path("cms/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("api/", include(api_urlpatterns)),
]

if settings.DEBUG:
    from django.conf.urls.static import static

    # Serve static and media files from development server
    # urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    import debug_toolbar

    urlpatterns = [
        path("__debug__/", include(debug_toolbar.urls)),
    ] + urlpatterns
