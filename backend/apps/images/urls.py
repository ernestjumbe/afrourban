"""URL configuration for the images app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/images/`
"""

from django.urls import path

from apps.images.apis import (
    ImageUploadDetailApi,
    ImageUploadFileApi,
    ImageUploadFinishApi,
    ImageUploadStartApi,
)

app_name = "images"

_UPLOAD = "uploads/<uuid:upload_id>/"

api_v1_urlpatterns: list = [
    path("uploads/", ImageUploadStartApi.as_view(), name="upload-start"),
    path(_UPLOAD, ImageUploadDetailApi.as_view(), name="upload-detail"),
    path(f"{_UPLOAD}finish/", ImageUploadFinishApi.as_view(), name="upload-finish"),
    path(f"{_UPLOAD}file/", ImageUploadFileApi.as_view(), name="upload-file"),
]

urlpatterns = api_v1_urlpatterns
