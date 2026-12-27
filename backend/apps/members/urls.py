"""URL configuration for the members app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/members/`

`me` is never a username, because usernames have at least 3 characters.
"""

from django.urls import path

from apps.members.apis import (
    MemberBlockApi,
    MemberDetailApi,
    MemberFollowApi,
    MemberFollowersApi,
    MemberFollowingApi,
    MemberQuizzesApi,
    MemberReportApi,
    MemberSearchApi,
    MyBlockedApi,
    MyFollowerApi,
    MyPrivacyApi,
    MyRequestAcceptApi,
    MyRequestDeclineApi,
    MyRequestsApi,
)

app_name = "members"

api_v1_urlpatterns: list = [
    path("", MemberSearchApi.as_view(), name="search"),
    path("me/privacy/", MyPrivacyApi.as_view(), name="me-privacy"),
    path("me/requests/", MyRequestsApi.as_view(), name="me-requests"),
    path(
        "me/requests/<str:username>/accept/",
        MyRequestAcceptApi.as_view(),
        name="me-request-accept",
    ),
    path(
        "me/requests/<str:username>/decline/",
        MyRequestDeclineApi.as_view(),
        name="me-request-decline",
    ),
    path("me/followers/<str:username>/", MyFollowerApi.as_view(), name="me-follower"),
    path("me/blocked/", MyBlockedApi.as_view(), name="me-blocked"),
    path("<str:username>/", MemberDetailApi.as_view(), name="detail"),
    path("<str:username>/quizzes/", MemberQuizzesApi.as_view(), name="quizzes"),
    path("<str:username>/following/", MemberFollowingApi.as_view(), name="following"),
    path("<str:username>/followers/", MemberFollowersApi.as_view(), name="followers"),
    path("<str:username>/follow/", MemberFollowApi.as_view(), name="follow"),
    path("<str:username>/block/", MemberBlockApi.as_view(), name="block"),
    path("<str:username>/report/", MemberReportApi.as_view(), name="report"),
]

urlpatterns = api_v1_urlpatterns
