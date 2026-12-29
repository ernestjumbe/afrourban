"""User API views for registration and authentication."""

from typing import Any

import structlog
from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView as BaseTokenRefreshView,
    TokenVerifyView as BaseTokenVerifyView,
)

from apps.legal.utils import get_client_ip, get_user_agent
from apps.users.permissions import (
    STAFF_PERMISSION_CLASSES,
    IsSuperUser,
    StaffModelPermissionMixin,
)
from apps.users.selectors import (
    account_deletion_blockers,
    account_deletion_request_get_pending,
    role_get_by_id,
    role_list,
    user_get_by_id,
    user_list,
    user_permissions_get,
)
from apps.users.serializers import (
    AccountDeletionCancelInputSerializer,
    AccountDeletionCancelOutputSerializer,
    AccountDeletionRequestInputSerializer,
    AccountDeletionRequestOutputSerializer,
    AccountDeletionStatusOutputSerializer,
    AdminUserDetailSerializer,
    AdminUserListSerializer,
    AdminUserUpdateInputSerializer,
    CustomTokenObtainPairSerializer,
    CustomTokenRefreshSerializer,
    LogoutSerializer,
    PasskeyAddCompleteInputSerializer,
    PasskeyAddOptionsInputSerializer,
    PasskeyAuthenticateCompleteInputSerializer,
    PasskeyAuthenticateOptionsOutputSerializer,
    PasskeyCredentialListOutputSerializer,
    PasskeyRegisterCompleteInputSerializer,
    PasskeyRegisterOptionsInputSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PermissionsInputSerializer,
    PermissionsOutputSerializer,
    RegisterInputSerializer,
    ResendVerificationEmailInputSerializer,
    RoleCreateInputSerializer,
    RoleDetailSerializer,
    RoleListSerializer,
    RoleUpdateInputSerializer,
    UsernameChangeInputSerializer,
    UsernameChangeOutputSerializer,
    UserActivationOutputSerializer,
    UserOutputSerializer,
    VerifyEmailInputSerializer,
)
from apps.users.conf import app_settings
from apps.users.services import (
    account_deletion_admin_cancel,
    account_deletion_cancel,
    account_deletion_request,
    email_verification_resend,
    email_verification_verify,
    log_email_visibility_outcome,
    log_username_cooldown_outcome,
    log_username_outcome,
    role_create,
    role_delete,
    role_update,
    user_activate,
    user_change_check,
    username_change,
    user_create,
    user_deactivate,
    user_permissions_set,
    user_update,
)

User = get_user_model()
logger = structlog.get_logger(__name__)


def log_username_api_outcome(
    *,
    request: Request,
    outcome: str,
    username: str | None = None,
    user_id: int | None = None,
    reason: str | None = None,
) -> None:
    """Log API-layer username outcomes with request context."""

    request_user_id = getattr(request.user, "pk", None)
    effective_user_id = user_id if user_id is not None else request_user_id

    log_username_outcome(
        outcome=outcome,
        username=username,
        user_id=effective_user_id,
        reason=reason,
    )
    logger.info(
        "username_api_outcome",
        outcome=outcome,
        username=username,
        user_id=effective_user_id,
        method=request.method,
        path=request.path,
    )


def log_username_cooldown_api_outcome(
    *,
    request: Request,
    outcome: str,
    cooldown_days: int | None = None,
    next_allowed_at: Any | None = None,
) -> None:
    """Log API-layer username cooldown outcomes with request context."""

    request_user_id = getattr(request.user, "pk", None)
    username_changed_at = getattr(request.user, "username_changed_at", None)

    log_username_cooldown_outcome(
        outcome=outcome,
        user_id=request_user_id,
        cooldown_days=cooldown_days,
        username_changed_at=username_changed_at,
        next_allowed_at=next_allowed_at,
    )
    logger.info(
        "username_cooldown_api_outcome",
        outcome=outcome,
        user_id=request_user_id,
        cooldown_days=cooldown_days,
        next_allowed_at=next_allowed_at,
        method=request.method,
        path=request.path,
    )


def log_email_visibility_api_outcome(
    *,
    request: Request,
    outcome: str,
    subject_user_id: int | None,
    is_owned: bool,
    email_visible: bool,
) -> None:
    """Log API-layer email-visibility outcomes with request context."""

    request_user_id = getattr(request.user, "pk", None)
    request_user_is_staff = bool(getattr(request.user, "is_staff", False))

    log_email_visibility_outcome(
        outcome=outcome,
        viewer_user_id=request_user_id,
        subject_user_id=subject_user_id,
        viewer_is_staff=request_user_is_staff,
        is_owned=is_owned,
        email_visible=email_visible,
        source="apps.users.apis",
    )
    logger.info(
        "email_visibility_api_outcome",
        outcome=outcome,
        viewer_user_id=request_user_id,
        subject_user_id=subject_user_id,
        is_owned=is_owned,
        email_visible=email_visible,
        method=request.method,
        path=request.path,
    )


class RegisterApi(APIView):
    """API view for user registration.

    POST /api/v1/auth/register/
    Creates a new user account with an associated profile.
    """

    permission_classes = [AllowAny]
    serializer_class = RegisterInputSerializer

    def post(self, request: Request) -> Response:
        """Handle user registration.

        Args:
            request: DRF request with registration data.

        Returns:
            Response with created user data or validation errors.
        """
        serializer = RegisterInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = user_create(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            username=serializer.validated_data["username"],
            date_of_birth=serializer.validated_data["date_of_birth"],
            display_name=serializer.validated_data.get("display_name", ""),
            terms_version=serializer.validated_data.get("terms_version_obj"),
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
        )

        output_serializer = UserOutputSerializer(
            user,
            context={
                "request": request,
                "email_visibility_viewer": user,
            },
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class VerifyEmailApi(APIView):
    """API view for email verification.

    POST /api/v1/auth/email-verification/verify/
    Validates a verification token and marks the user's email as verified.
    """

    permission_classes = [AllowAny]
    serializer_class = VerifyEmailInputSerializer

    def post(self, request: Request) -> Response:
        serializer = VerifyEmailInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email_verification_verify(token=serializer.validated_data["token"])

        return Response({"status": "ok"})


class ResendVerificationEmailApi(APIView):
    """API view for resending a verification email.

    POST /api/v1/auth/email-verification/resend/
    Always returns 200 OK to prevent user enumeration.
    """

    permission_classes = [AllowAny]
    serializer_class = ResendVerificationEmailInputSerializer

    def post(self, request: Request) -> Response:
        serializer = ResendVerificationEmailInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email_verification_resend(email=serializer.validated_data["email"])

        return Response({"status": "ok"})


class CustomTokenObtainPairApi(TokenObtainPairView):
    """Custom JWT token obtain view.

    POST /api/v1/auth/token/
    Returns access and refresh tokens along with user data and policies.
    """

    serializer_class = CustomTokenObtainPairSerializer


class TokenRefreshApi(BaseTokenRefreshView):
    """JWT token refresh view.

    POST /api/v1/auth/token/refresh/
    Returns new access token (and rotated refresh token). The
    ``terms_needs_acceptance`` claim is recomputed on every refresh.
    """

    serializer_class = CustomTokenRefreshSerializer


class TokenVerifyApi(BaseTokenVerifyView):
    """JWT token verification view.

    POST /api/v1/auth/token/verify/
    Verifies that a token is valid.
    """

    pass


class LogoutApi(APIView):
    """API view for user logout.

    POST /api/v1/auth/logout/
    Blacklists the provided refresh token.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request: Request) -> Response:
        """Handle user logout by blacklisting refresh token.

        Args:
            request: DRF request with refresh token.

        Returns:
            Empty response with 205 Reset Content status.
        """
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except Exception:
            # Token already blacklisted or invalid - still return success
            pass

        return Response(status=status.HTTP_205_RESET_CONTENT)


# =============================================================================
# Admin Views (Phase 6: User Story 4)
# =============================================================================


class AdminUserListApi(StaffModelPermissionMixin, APIView):
    """Admin view for listing users.

    GET /api/v1/admin/users/
    List all users with pagination, filtering, and search.
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"GET": "users.view_customuser"}
    serializer_class = AdminUserListSerializer

    def get(self, request: Request) -> Response:
        """List users with optional filters.

        Query Parameters:
            - page: Page number (default: 1)
            - page_size: Items per page (default: 20, max: 100)
            - is_active: Filter by active status
            - is_staff: Filter by staff status
            - search: Search in email or display name
            - ordering: Sort field (default: -date_joined)

        Returns:
            Paginated list of users.
        """
        # Parse query params
        page = int(request.query_params.get("page", 1))
        page_size = min(int(request.query_params.get("page_size", 20)), 100)
        is_active = request.query_params.get("is_active")
        is_staff = request.query_params.get("is_staff")
        search = request.query_params.get("search")
        ordering = request.query_params.get("ordering", "-date_joined")

        # Convert string booleans
        if is_active is not None:
            is_active = is_active.lower() == "true"
        if is_staff is not None:
            is_staff = is_staff.lower() == "true"

        # Get queryset
        queryset = user_list(
            is_active=is_active,
            is_staff=is_staff,
            search=search,
            ordering=ordering,
        )

        # Paginate
        count = queryset.count()
        start = (page - 1) * page_size
        end = start + page_size
        users = queryset[start:end]

        # Build pagination URLs
        base_url = request.build_absolute_uri(request.path)
        next_url = None
        prev_url = None

        if end < count:
            next_url = f"{base_url}?page={page + 1}&page_size={page_size}"
        if page > 1:
            prev_url = f"{base_url}?page={page - 1}&page_size={page_size}"

        serializer = AdminUserListSerializer(
            users,
            many=True,
            context={"request": request},
        )
        return Response(
            {
                "count": count,
                "next": next_url,
                "previous": prev_url,
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class AdminUserDetailApi(StaffModelPermissionMixin, APIView):
    """Admin view for user detail and updates.

    GET /api/v1/admin/users/{user_id}/
    PATCH /api/v1/admin/users/{user_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "users.view_customuser",
        "PATCH": "users.change_customuser",
    }
    serializer_class = AdminUserDetailSerializer

    def get(self, request: Request, user_id: int) -> Response:
        """Get detailed user information.

        Args:
            request: The HTTP request.
            user_id: The user's ID.

        Returns:
            User detail data.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        serializer = AdminUserDetailSerializer(user, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request: Request, user_id: int) -> Response:
        """Update user account settings.

        Args:
            request: The HTTP request with update data.
            user_id: The user's ID.

        Returns:
            Updated user data.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        input_serializer = AdminUserUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        data = input_serializer.validated_data
        updated_user = user_update(
            actor=request.user,
            user=user,
            is_staff=data.get("is_staff"),
            group_ids=data.get("roles"),
        )

        # Refresh user to get updated relations
        updated_user = user_get_by_id(user_id=updated_user.pk)
        output_serializer = AdminUserDetailSerializer(
            updated_user, context={"request": request}
        )
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class AdminUserActivateApi(StaffModelPermissionMixin, APIView):
    """Admin view for activating user accounts.

    POST /api/v1/admin/users/{user_id}/activate/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "users.change_customuser"}
    serializer_class = UserActivationOutputSerializer

    def post(self, request: Request, user_id: int) -> Response:
        """Activate a user account.

        Args:
            request: The HTTP request.
            user_id: The user's ID.

        Returns:
            Activation confirmation.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        user_change_check(actor=request.user, user=user)
        activated_user = user_activate(user=user)
        serializer = UserActivationOutputSerializer(
            {
                "id": activated_user.pk,
                "email": activated_user.email,
                "is_active": activated_user.is_active,
                "message": "User account activated successfully.",
            },
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminUserDeactivateApi(StaffModelPermissionMixin, APIView):
    """Admin view for deactivating user accounts.

    POST /api/v1/admin/users/{user_id}/deactivate/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "users.change_customuser"}
    serializer_class = UserActivationOutputSerializer

    def post(self, request: Request, user_id: int) -> Response:
        """Deactivate a user account.

        Args:
            request: The HTTP request.
            user_id: The user's ID.

        Returns:
            Deactivation confirmation.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        # Prevent self-deactivation
        if user.pk == request.user.pk:
            raise ValidationError({"detail": "You cannot deactivate your own account."})

        user_change_check(actor=request.user, user=user)
        deactivated_user = user_deactivate(user=user)
        serializer = UserActivationOutputSerializer(
            {
                "id": deactivated_user.pk,
                "email": deactivated_user.email,
                "is_active": deactivated_user.is_active,
                "message": "User account deactivated successfully.",
            },
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminUserPermissionsApi(StaffModelPermissionMixin, APIView):
    """Admin view for managing user permissions.

    GET /api/v1/admin/users/{user_id}/permissions/
    PUT /api/v1/admin/users/{user_id}/permissions/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "users.view_customuser",
        "PUT": "users.change_customuser",
    }
    serializer_class = PermissionsOutputSerializer

    def get(self, request: Request, user_id: int) -> Response:
        """Get user's effective permissions.

        Args:
            request: The HTTP request.
            user_id: The user's ID.

        Returns:
            User permissions data.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        permissions_data = user_permissions_get(user=user)
        serializer = PermissionsOutputSerializer(permissions_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request: Request, user_id: int) -> Response:
        """Set user's direct permissions.

        Args:
            request: The HTTP request with permission IDs.
            user_id: The user's ID.

        Returns:
            Updated permissions data.
        """
        try:
            user = user_get_by_id(user_id=user_id)
        except User.DoesNotExist:
            raise NotFound("User not found.")

        input_serializer = PermissionsInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        permissions = user_permissions_set(
            actor=request.user,
            user=user,
            permission_ids=input_serializer.validated_data["permission_ids"],
        )

        # Return updated permissions
        output_data = {
            "user_id": user.pk,
            "direct_permissions": [
                {"id": p.id, "codename": p.codename} for p in permissions
            ],
            "message": "Permissions updated successfully.",
        }
        return Response(output_data, status=status.HTTP_200_OK)


# =============================================================================
# Admin Role Views (Phase 7: User Story 5)
# =============================================================================


class AdminRoleListApi(StaffModelPermissionMixin, APIView):
    """Admin view for listing and creating roles.

    GET /api/v1/admin/users/roles/
    POST /api/v1/admin/users/roles/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "auth.view_group",
        "POST": "auth.add_group",
    }
    serializer_class = RoleListSerializer

    def get(self, request: Request) -> Response:
        """List all available roles.

        Returns:
            List of roles with user and permission counts.
        """
        roles = role_list()
        serializer = RoleListSerializer(roles, many=True)
        return Response({"results": serializer.data}, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        """Create a new role.

        Args:
            request: The HTTP request with role data.

        Returns:
            Created role data.
        """
        input_serializer = RoleCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        role = role_create(
            actor=request.user,
            name=input_serializer.validated_data["name"],
            permission_ids=input_serializer.validated_data.get("permission_ids"),
        )

        # Refresh to get permissions
        role.refresh_from_db()
        output_data = {
            "id": role.id,
            "name": role.name,
            "permissions": [
                {"id": p.id, "codename": p.codename, "name": p.name}
                for p in role.permissions.all()
            ],
        }
        return Response(output_data, status=status.HTTP_201_CREATED)


class AdminRoleDetailApi(StaffModelPermissionMixin, APIView):
    """Admin view for role detail, update, and deletion.

    GET /api/v1/admin/users/roles/{role_id}/
    PATCH /api/v1/admin/users/roles/{role_id}/
    DELETE /api/v1/admin/users/roles/{role_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "auth.view_group",
        "PATCH": "auth.change_group",
        "DELETE": "auth.delete_group",
    }
    serializer_class = RoleDetailSerializer

    def get(self, request: Request, role_id: int) -> Response:
        """Get role details.

        Args:
            request: The HTTP request.
            role_id: The role's ID.

        Returns:
            Role detail data with permissions and policies.
        """
        from django.contrib.auth.models import Group

        try:
            role_data = role_get_by_id(role_id=role_id)
        except Group.DoesNotExist:
            raise NotFound("Role not found.")

        serializer = RoleDetailSerializer(role_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request: Request, role_id: int) -> Response:
        """Update a role.

        Args:
            request: The HTTP request with update data.
            role_id: The role's ID.

        Returns:
            Updated role data.
        """
        from django.contrib.auth.models import Group

        try:
            role = Group.objects.prefetch_related("permissions").get(pk=role_id)
        except Group.DoesNotExist:
            raise NotFound("Role not found.")

        input_serializer = RoleUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        data = input_serializer.validated_data

        # Check name uniqueness if changing
        if data.get("name") and data["name"] != role.name:
            if Group.objects.filter(name__iexact=data["name"]).exists():
                raise ValidationError({"name": "A role with this name already exists."})

        updated_role = role_update(
            actor=request.user,
            role=role,
            name=data.get("name"),
            permission_ids=data.get("permission_ids"),
        )

        # Refresh to get updated permissions
        updated_role.refresh_from_db()
        output_data = {
            "id": updated_role.id,
            "name": updated_role.name,
            "permissions": [
                {"id": p.id, "codename": p.codename, "name": p.name}
                for p in updated_role.permissions.all()
            ],
        }
        return Response(output_data, status=status.HTTP_200_OK)

    def delete(self, request: Request, role_id: int) -> Response:
        """Delete a role.

        Args:
            request: The HTTP request.
            role_id: The role's ID.

        Returns:
            Empty response with 204 status.
        """
        from django.contrib.auth.models import Group

        try:
            role = Group.objects.get(pk=role_id)
        except Group.DoesNotExist:
            raise NotFound("Role not found.")

        # Check for force delete query param
        force = request.query_params.get("force", "").lower() == "true"

        try:
            role_delete(role=role, force=force)
        except ValueError as e:
            raise ValidationError({"detail": str(e)})

        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# Password Management Views (Phase 8: User Story 6)
# =============================================================================


class PasswordResetRequestApi(APIView):
    """API view for password reset request.

    POST /api/v1/auth/password/reset/
    Requests a password reset link via email.
    """

    permission_classes = [AllowAny]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request: Request) -> Response:
        """Request password reset.

        The response is the same whether or not the account exists.

        Args:
            request: DRF request with email.

        Returns:
            Response with generic success message.
        """
        from apps.users.serializers import PasswordResetRequestSerializer
        from apps.users.services import password_reset_request

        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        password_reset_request(email=serializer.validated_data["email"])

        return Response(
            {
                "detail": "If an account exists with this email, a password reset link has been sent."
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmApi(APIView):
    """API view for password reset confirmation.

    POST /api/v1/auth/password/reset/confirm/
    Completes password reset with token from email.
    """

    permission_classes = [AllowAny]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request: Request) -> Response:
        """Complete password reset.

        Args:
            request: DRF request with token and new password.

        Returns:
            Response with success message or error.
        """
        from apps.users.serializers import PasswordResetConfirmSerializer
        from apps.users.services import password_reset_confirm

        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            password_reset_confirm(
                token=serializer.validated_data["token"],
                password=serializer.validated_data["password"],
            )
        except ValueError as e:
            raise ValidationError({"token": str(e)})

        return Response(
            {"detail": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )


class PasswordChangeApi(APIView):
    """API view for authenticated password change.

    POST /api/v1/auth/password/change/
    Changes password for authenticated user.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PasswordChangeSerializer

    def post(self, request: Request) -> Response:
        """Change password for the authenticated user.

        Args:
            request: DRF request with old and new passwords.

        Returns:
            Response with success message or error.
        """
        from apps.users.serializers import PasswordChangeSerializer
        from apps.users.services import password_change

        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            password_change(
                user=request.user,
                old_password=serializer.validated_data["old_password"],
                new_password=serializer.validated_data["new_password"],
            )
        except ValueError as e:
            raise ValidationError({"old_password": str(e)})

        return Response(
            {"detail": "Password has been changed successfully."},
            status=status.HTTP_200_OK,
        )


class UsernameChangeApi(APIView):
    """API view for authenticated username changes.

    PATCH /api/v1/auth/username/
    Changes the authenticated user's username when cooldown allows it.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = UsernameChangeInputSerializer

    @extend_schema(
        request=UsernameChangeInputSerializer,
        responses={status.HTTP_200_OK: UsernameChangeOutputSerializer},
    )
    def patch(self, request: Request) -> Response:
        """Change the authenticated user's username."""

        input_serializer = UsernameChangeInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        result = username_change(
            user=request.user,
            username=input_serializer.validated_data["username"],
        )

        log_username_api_outcome(
            request=request,
            outcome="success",
            username=str(result["username"]),
            user_id=int(result["id"]),
        )
        log_username_cooldown_api_outcome(
            request=request,
            outcome="cooldown_started",
            cooldown_days=int(result["cooldown_days"]),
            next_allowed_at=result["next_allowed_at"],
        )

        output_serializer = UsernameChangeOutputSerializer(result)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


# =============================================================================
# Passkey Views (US1: Registration)
# =============================================================================


class PasskeyRegisterOptionsApi(APIView):
    """API view for passkey registration options.

    POST /api/v1/auth/passkey/register/options/
    Initiates the passkey registration ceremony.
    """

    permission_classes = [AllowAny]
    serializer_class = PasskeyRegisterOptionsInputSerializer

    def post(self, request: Request) -> Response:
        from apps.users.serializers import (
            PasskeyRegisterOptionsInputSerializer,
            PasskeyRegisterOptionsOutputSerializer,
        )
        from apps.users.services import passkey_register_options

        serializer = PasskeyRegisterOptionsInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        import json

        result = passkey_register_options(
            email=serializer.validated_data["email"],
            username=serializer.validated_data["username"],
            date_of_birth=serializer.validated_data["date_of_birth"],
            display_name=serializer.validated_data.get("display_name", ""),
        )

        output = PasskeyRegisterOptionsOutputSerializer(
            {
                "challenge_id": result["challenge_id"],
                "options": json.loads(result["options"]),
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)


class PasskeyRegisterCompleteApi(APIView):
    """API view for passkey registration completion.

    POST /api/v1/auth/passkey/register/complete/
    Completes registration, creates user, triggers email verification.
    """

    permission_classes = [AllowAny]
    serializer_class = PasskeyRegisterCompleteInputSerializer

    def post(self, request: Request) -> Response:
        from apps.users.serializers import (
            PasskeyRegisterCompleteInputSerializer,
            PasskeyRegisterCompleteOutputSerializer,
        )
        from apps.users.services import passkey_register_complete

        serializer = PasskeyRegisterCompleteInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = passkey_register_complete(
            challenge_id=str(serializer.validated_data["challenge_id"]),
            credential=serializer.validated_data["credential"],
        )

        output = PasskeyRegisterCompleteOutputSerializer(
            {
                "id": user.pk,
                "email": user.email,
                "is_email_verified": user.is_email_verified,
                "message": "Account created. Please verify your email address.",
            }
        )
        return Response(output.data, status=status.HTTP_201_CREATED)


# =============================================================================
# Passkey Views (US2: Authentication)
# =============================================================================


class PasskeyAuthenticateOptionsApi(APIView):
    """API view for passkey authentication options.

    POST /api/v1/auth/passkey/authenticate/options/
    Initiates the passkey authentication ceremony (discoverable credentials).
    """

    permission_classes = [AllowAny]
    serializer_class = PasskeyAuthenticateOptionsOutputSerializer

    def post(self, request: Request) -> Response:
        import json

        from apps.users.serializers import PasskeyAuthenticateOptionsOutputSerializer
        from apps.users.services import passkey_authenticate_options

        result = passkey_authenticate_options()

        output = PasskeyAuthenticateOptionsOutputSerializer(
            {
                "challenge_id": result["challenge_id"],
                "options": json.loads(result["options"]),
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)


class PasskeyAuthenticateCompleteApi(APIView):
    """API view for passkey authentication completion.

    POST /api/v1/auth/passkey/authenticate/complete/
    Verifies assertion and returns JWT tokens.
    """

    permission_classes = [AllowAny]
    serializer_class = PasskeyAuthenticateCompleteInputSerializer

    def post(self, request: Request) -> Response:
        from apps.users.serializers import (
            PasskeyAuthenticateCompleteInputSerializer,
            PasskeyAuthenticateCompleteOutputSerializer,
        )
        from apps.users.services import passkey_authenticate_complete

        serializer = PasskeyAuthenticateCompleteInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tokens = passkey_authenticate_complete(
            challenge_id=str(serializer.validated_data["challenge_id"]),
            credential=serializer.validated_data["credential"],
        )

        output = PasskeyAuthenticateCompleteOutputSerializer(tokens)
        return Response(output.data, status=status.HTTP_200_OK)


# =============================================================================
# Passkey Views (US3: Add Passkey to Existing Account)
# =============================================================================


class PasskeyAddOptionsApi(APIView):
    """API view for adding a passkey to an existing account.

    POST /api/v1/auth/passkey/add/options/
    Initiates passkey addition for an authenticated user.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PasskeyAddOptionsInputSerializer

    def post(self, request: Request) -> Response:
        import json

        from apps.users.serializers import (
            PasskeyAddOptionsInputSerializer,
            PasskeyAddOptionsOutputSerializer,
        )
        from apps.users.services import passkey_add_options

        serializer = PasskeyAddOptionsInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = passkey_add_options(
            user=request.user,
            device_label=serializer.validated_data.get("device_label", ""),
        )

        output = PasskeyAddOptionsOutputSerializer(
            {
                "challenge_id": result["challenge_id"],
                "options": json.loads(result["options"]),
            }
        )
        return Response(output.data, status=status.HTTP_200_OK)


class PasskeyAddCompleteApi(APIView):
    """API view for completing passkey addition.

    POST /api/v1/auth/passkey/add/complete/
    Completes passkey addition for an authenticated user.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PasskeyAddCompleteInputSerializer

    def post(self, request: Request) -> Response:
        from apps.users.serializers import (
            PasskeyAddCompleteInputSerializer,
            PasskeyAddCompleteOutputSerializer,
        )
        from apps.users.services import passkey_add_complete

        serializer = PasskeyAddCompleteInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        credential = passkey_add_complete(
            user=request.user,
            challenge_id=str(serializer.validated_data["challenge_id"]),
            credential=serializer.validated_data["credential"],
        )

        output = PasskeyAddCompleteOutputSerializer(credential)
        return Response(output.data, status=status.HTTP_201_CREATED)


class PasskeyListApi(APIView):
    """API view for listing a user's passkey credentials.

    GET /api/v1/auth/passkey/
    Returns the authenticated user's registered passkeys.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PasskeyCredentialListOutputSerializer

    def get(self, request: Request) -> Response:
        from apps.users.selectors import passkey_credentials_list
        from apps.users.serializers import PasskeyCredentialListOutputSerializer

        credentials = passkey_credentials_list(user=request.user)
        serializer = PasskeyCredentialListOutputSerializer(credentials, many=True)
        return Response(
            {"results": serializer.data, "count": len(serializer.data)},
            status=status.HTTP_200_OK,
        )


class PasskeyRemoveApi(APIView):
    """API view for removing a passkey credential.

    DELETE /api/v1/auth/passkey/<credential_id>/
    Removes a passkey credential from the authenticated user's account.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PasskeyCredentialListOutputSerializer

    def delete(self, request: Request, credential_id: int) -> Response:
        from apps.users.services import passkey_credential_remove

        passkey_credential_remove(user=request.user, credential_id=credential_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# Account Deletion Views
# =============================================================================


def _account_deletion_status_payload(*, user: Any) -> dict[str, Any]:
    """Build the self-service deletion status for the signed-in user."""
    blockers = account_deletion_blockers(user=user)
    if user.is_staff or user.is_superuser:
        blockers = [{"code": "admin_managed"}, *blockers]

    pending = account_deletion_request_get_pending(user=user)
    return {
        "can_delete": not blockers and pending is None,
        "blockers": blockers,
        "grace_days": app_settings.ACCOUNT_DELETION_GRACE_DAYS,
        "status": str(pending.status) if pending is not None else None,
        "scheduled_purge_at": pending.scheduled_purge_at if pending else None,
    }


class AccountDeletionApi(APIView):
    """Self-service account deletion.

    GET  /api/v1/auth/account/deletion/  - can the account be deleted, and why not
    POST /api/v1/auth/account/deletion/  - schedule deletion after the grace period
    """

    permission_classes = [IsAuthenticated]
    serializer_class = AccountDeletionRequestInputSerializer

    @extend_schema(responses={status.HTTP_200_OK: AccountDeletionStatusOutputSerializer})
    def get(self, request: Request) -> Response:
        """Report whether the signed-in account can be deleted."""
        payload = _account_deletion_status_payload(user=request.user)
        return Response(
            AccountDeletionStatusOutputSerializer(payload).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=AccountDeletionRequestInputSerializer,
        responses={status.HTTP_202_ACCEPTED: AccountDeletionRequestOutputSerializer},
        description=(
            "Deactivate the account now, revoke its refresh tokens, and purge it "
            "after the grace period. Members only; staff accounts get 403. "
            "Errors use the codes `deletion_blocked` and `deletion_already_pending`."
        ),
    )
    def post(self, request: Request) -> Response:
        """Schedule the signed-in account for deletion."""
        serializer = AccountDeletionRequestInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        request_obj = account_deletion_request(
            user=request.user,
            requested_by=request.user,
            password=serializer.validated_data["password"],
        )
        return Response(
            AccountDeletionRequestOutputSerializer(request_obj).data,
            status=status.HTTP_202_ACCEPTED,
        )


class AccountDeletionCancelApi(APIView):
    """Cancel a pending deletion with the emailed token.

    POST /api/v1/auth/account/deletion/cancel/
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []
    serializer_class = AccountDeletionCancelInputSerializer

    @extend_schema(
        request=AccountDeletionCancelInputSerializer,
        responses={status.HTTP_200_OK: AccountDeletionCancelOutputSerializer},
        description=(
            "Reactivate an account scheduled for deletion. Unknown, used and "
            "expired tokens all return 400 with code `deletion_link_invalid`."
        ),
    )
    def post(self, request: Request) -> Response:
        """Cancel the deletion that the token belongs to."""
        serializer = AccountDeletionCancelInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account_deletion_cancel(token=serializer.validated_data["token"])
        return Response(
            AccountDeletionCancelOutputSerializer({"status": "cancelled"}).data,
            status=status.HTTP_200_OK,
        )


class AdminUserDeletionApi(APIView):
    """Superuser-managed account deletion.

    POST   /api/v1/admin/users/{user_id}/deletion/  - schedule deletion
    DELETE /api/v1/admin/users/{user_id}/deletion/  - cancel a pending deletion
    """

    permission_classes = [IsSuperUser]
    serializer_class = AccountDeletionRequestOutputSerializer

    @staticmethod
    def _get_user(user_id: int) -> Any:
        try:
            return user_get_by_id(user_id=user_id)
        except User.DoesNotExist as exc:
            raise NotFound("User not found.") from exc

    @extend_schema(
        request=None,
        responses={status.HTTP_202_ACCEPTED: AccountDeletionRequestOutputSerializer},
        description=(
            "Schedule any other account (member, staff or superuser) for deletion. "
            "Your own account returns 403; blockers return 400 `deletion_blocked`."
        ),
    )
    def post(self, request: Request, user_id: int) -> Response:
        """Schedule the user's account for deletion."""
        user = self._get_user(user_id)
        request_obj = account_deletion_request(
            user=user, requested_by=request.user, password=None
        )
        return Response(
            AccountDeletionRequestOutputSerializer(request_obj).data,
            status=status.HTTP_202_ACCEPTED,
        )

    @extend_schema(
        request=None,
        responses={status.HTTP_200_OK: AccountDeletionCancelOutputSerializer},
        description="Cancel a pending deletion. Nothing pending returns 400 `deletion_not_pending`.",
    )
    def delete(self, request: Request, user_id: int) -> Response:
        """Cancel the user's pending deletion."""
        user = self._get_user(user_id)
        account_deletion_admin_cancel(user=user, cancelled_by=request.user)
        return Response(
            AccountDeletionCancelOutputSerializer({"status": "cancelled"}).data,
            status=status.HTTP_200_OK,
        )

