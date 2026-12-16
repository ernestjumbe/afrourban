"""URL configuration for users app.

Exported route groups:
- `api_v1_urlpatterns` for canonical inclusion under `/api/v1/`
"""

from django.urls import include, path

from apps.users.apis import (
    AccountDeletionApi,
    AccountDeletionCancelApi,
    AdminRoleDetailApi,
    AdminRoleListApi,
    AdminUserActivateApi,
    AdminUserDeactivateApi,
    AdminUserDeletionApi,
    AdminUserDetailApi,
    AdminUserListApi,
    AdminUserPermissionsApi,
    CustomTokenObtainPairApi,
    LogoutApi,
    PasskeyAddCompleteApi,
    PasskeyAddOptionsApi,
    PasskeyAuthenticateCompleteApi,
    PasskeyAuthenticateOptionsApi,
    PasskeyListApi,
    PasskeyRegisterCompleteApi,
    PasskeyRegisterOptionsApi,
    PasskeyRemoveApi,
    PasswordChangeApi,
    PasswordResetConfirmApi,
    PasswordResetRequestApi,
    RegisterApi,
    ResendVerificationEmailApi,
    TokenRefreshApi,
    TokenVerifyApi,
    UsernameChangeApi,
    VerifyEmailApi,
)

app_name = "users"

# Public authentication URLs (mounted at /api/v1/auth/)
public_auth_urlpatterns: list = [
    path("register/", RegisterApi.as_view(), name="register"),
    path("token/", CustomTokenObtainPairApi.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshApi.as_view(), name="token_refresh"),
    path("token/verify/", TokenVerifyApi.as_view(), name="token_verify"),
    # Email verification
    path(
        "email-verification/verify/",
        VerifyEmailApi.as_view(),
        name="email_verification_verify",
    ),
    path(
        "email-verification/resend/",
        ResendVerificationEmailApi.as_view(),
        name="email_verification_resend",
    ),
    # Password management
    path(
        "password/reset/",
        PasswordResetRequestApi.as_view(),
        name="password_reset_request",
    ),
    path(
        "password/reset/confirm/",
        PasswordResetConfirmApi.as_view(),
        name="password_reset_confirm",
    ),
    # Passkey registration
    path(
        "passkey/register/options/",
        PasskeyRegisterOptionsApi.as_view(),
        name="passkey_register_options",
    ),
    path(
        "passkey/register/complete/",
        PasskeyRegisterCompleteApi.as_view(),
        name="passkey_register_complete",
    ),
    # Passkey authentication
    path(
        "passkey/authenticate/options/",
        PasskeyAuthenticateOptionsApi.as_view(),
        name="passkey_authenticate_options",
    ),
    path(
        "passkey/authenticate/complete/",
        PasskeyAuthenticateCompleteApi.as_view(),
        name="passkey_authenticate_complete",
    ),
    # Account deletion cancel link (from email)
    path(
        "account/deletion/cancel/",
        AccountDeletionCancelApi.as_view(),
        name="account_deletion_cancel",
    ),
]

# Authenticated authentication URLs (mounted at /api/v1/auth/)
authenticated_auth_urlpatterns: list = [
    path("logout/", LogoutApi.as_view(), name="logout"),
    path("password/change/", PasswordChangeApi.as_view(), name="password_change"),
    path("username/", UsernameChangeApi.as_view(), name="username_change"),
    path("account/deletion/", AccountDeletionApi.as_view(), name="account_deletion"),
    # Passkey add to existing account
    path(
        "passkey/add/options/",
        PasskeyAddOptionsApi.as_view(),
        name="passkey_add_options",
    ),
    path(
        "passkey/add/complete/",
        PasskeyAddCompleteApi.as_view(),
        name="passkey_add_complete",
    ),
    # Passkey management
    path(
        "passkey/",
        PasskeyListApi.as_view(),
        name="passkey_list",
    ),
    path(
        "passkey/<int:credential_id>/",
        PasskeyRemoveApi.as_view(),
        name="passkey_remove",
    ),
]

auth_urlpatterns: list = [
    *public_auth_urlpatterns,
    *authenticated_auth_urlpatterns,
]

# Admin user management URLs (mounted at /api/v1/admin/users/)
admin_urlpatterns: list = [
    path("", AdminUserListApi.as_view(), name="admin-user-list"),
    path("roles/", AdminRoleListApi.as_view(), name="admin-role-list"),
    path(
        "roles/<int:role_id>/", AdminRoleDetailApi.as_view(), name="admin-role-detail"
    ),
    path("<int:user_id>/", AdminUserDetailApi.as_view(), name="admin-user-detail"),
    path(
        "<int:user_id>/activate/",
        AdminUserActivateApi.as_view(),
        name="admin-user-activate",
    ),
    path(
        "<int:user_id>/deactivate/",
        AdminUserDeactivateApi.as_view(),
        name="admin-user-deactivate",
    ),
    path(
        "<int:user_id>/deletion/",
        AdminUserDeletionApi.as_view(),
        name="admin-user-deletion",
    ),
    path(
        "<int:user_id>/permissions/",
        AdminUserPermissionsApi.as_view(),
        name="admin-user-permissions",
    ),
]

api_v1_auth_urlpatterns: list = [
    path("auth/", include((auth_urlpatterns, "auth"))),
]

api_v1_admin_urlpatterns: list = [
    path("admin/users/", include((admin_urlpatterns, "admin-users"))),
]

api_v1_urlpatterns: list = [
    *api_v1_auth_urlpatterns,
    *api_v1_admin_urlpatterns,
]

# Canonical versioned routes for module-level includes.
urlpatterns = api_v1_urlpatterns
