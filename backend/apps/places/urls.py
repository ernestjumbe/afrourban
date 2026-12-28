"""URL configuration for the places app, included under `/api/v1/places/`."""

from django.urls import path

from apps.places.apis import AddressSearchApi, PlaceSearchApi

app_name = "places"

api_v1_urlpatterns: list = [
    path("", PlaceSearchApi.as_view(), name="collection"),
    path("addresses/", AddressSearchApi.as_view(), name="addresses"),
]

# Canonical versioned routes for module-level includes.
urlpatterns = api_v1_urlpatterns
