"""URL configuration for the events app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/events/`
"""

from django.urls import path

from apps.events.apis import (
    EventAddressCollectionApi,
    EventBookmarkApi,
    EventBookmarkCollectionApi,
    EventCollectionApi,
    EventCoverApi,
    EventDetailApi,
    EventMineCollectionApi,
    EventPlaceCollectionApi,
    EventSummaryApi,
)

app_name = "events"

api_v1_urlpatterns: list = [
    path("", EventCollectionApi.as_view(), name="collection"),
    path("places/", EventPlaceCollectionApi.as_view(), name="places"),
    path("mine/", EventMineCollectionApi.as_view(), name="mine"),
    path("addresses/", EventAddressCollectionApi.as_view(), name="addresses"),
    path("bookmarks/", EventBookmarkCollectionApi.as_view(), name="bookmarks"),
    path("<int:event_id>/", EventDetailApi.as_view(), name="detail"),
    path("<int:event_id>/summary/", EventSummaryApi.as_view(), name="summary"),
    path("<int:event_id>/cover/", EventCoverApi.as_view(), name="cover"),
    path("<int:event_id>/bookmark/", EventBookmarkApi.as_view(), name="bookmark"),
]

# Canonical versioned routes for module-level includes.
urlpatterns = api_v1_urlpatterns
