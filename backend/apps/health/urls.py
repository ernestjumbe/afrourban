"""URL configuration for the health app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/`
"""

from django.urls import path

from apps.health.apis import HealthApi

app_name = "health"

api_v1_urlpatterns: list = [
    path("health/", HealthApi.as_view(), name="health"),
]

urlpatterns = api_v1_urlpatterns
