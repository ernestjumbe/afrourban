"""URL configuration for the legal app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/legal/`
"""

from django.urls import path

from apps.legal.apis import LegalPageDetailApi, TermsAcceptApi, TermsStatusApi

app_name = "legal"

api_v1_urlpatterns: list = [
    path("pages/<str:document_type>/", LegalPageDetailApi.as_view(), name="page-detail"),
    path("terms/status/", TermsStatusApi.as_view(), name="terms-status"),
    path("terms/accept/", TermsAcceptApi.as_view(), name="terms-accept"),
]

urlpatterns = api_v1_urlpatterns
