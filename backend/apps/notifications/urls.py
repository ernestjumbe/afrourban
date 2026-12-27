"""URL configuration for the notifications app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/notifications/`
"""

from django.urls import path

from apps.notifications.apis import (
    NotificationListApi,
    NotificationReadApi,
    NotificationUnreadCountApi,
)

app_name = "notifications"

api_v1_urlpatterns: list = [
    path("", NotificationListApi.as_view(), name="list"),
    path("unread-count/", NotificationUnreadCountApi.as_view(), name="unread-count"),
    path("read/", NotificationReadApi.as_view(), name="read"),
]

urlpatterns = api_v1_urlpatterns
