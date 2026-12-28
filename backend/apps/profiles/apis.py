"""Profile API views.

Provides endpoints for profile management including:
- GET/PATCH /me/ - View and update own profile
- POST/DELETE /me/avatar/ - Set and remove the avatar
- GET /{user_id}/ - View public profile
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from django.utils import timezone

from apps.images.serializers import ImageUploadIdSerializer
from apps.members.selectors import member_access, members_visible_to
from apps.profiles.models import Policy, Profile
from apps.profiles.selectors import profile_get_by_user, profile_get_by_user_id
from apps.profiles.serializers import (
    AvatarOutputSerializer,
    PolicyCheckOutputSerializer,
    ProfileInputSerializer,
    ProfileOutputSerializer,
    ProfilePublicOutputSerializer,
)
from apps.profiles.services import (
    avatar_delete,
    avatar_set,
    policy_evaluate,
    profile_update,
)
from apps.users.models import CustomUser


class ProfileMeApi(APIView):
    """View for authenticated user's own profile.

    GET: Retrieve current user's profile.
    PATCH: Update current user's profile fields.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ProfileOutputSerializer

    def get(self, request: Request) -> Response:
        """Get the authenticated user's profile.

        Args:
            request: HTTP request.

        Returns:
            Profile data with all fields.
        """
        profile = profile_get_by_user(user=request.user)
        serializer = ProfileOutputSerializer(profile, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request: Request) -> Response:
        """Update the authenticated user's profile.

        Args:
            request: HTTP request with update data.

        Returns:
            Updated profile data.
        """
        input_serializer = ProfileInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        profile = profile_get_by_user(user=request.user)
        updated_profile = profile_update(
            profile=profile,
            **input_serializer.validated_data,
        )

        output_serializer = ProfileOutputSerializer(
            updated_profile, context={"request": request}
        )
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class ProfileAvatarApi(APIView):
    """View for setting and removing the avatar.

    POST: Use a finished upload (`/api/v1/images/uploads/`) as the avatar.
    DELETE: Remove current avatar.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ImageUploadIdSerializer

    @extend_schema(
        request=ImageUploadIdSerializer, responses={200: AvatarOutputSerializer}
    )
    def post(self, request: Request) -> Response:
        """Use a finished upload as the avatar.

        Args:
            request: HTTP request with the ID of the upload.

        Returns:
            Avatar URL and success message.
        """
        serializer = ImageUploadIdSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile = profile_get_by_user(user=request.user)
        avatar_url = avatar_set(
            profile=profile,
            user=request.user,
            upload_id=serializer.validated_data["upload_id"],
        )

        # Build full URL
        full_url = request.build_absolute_uri(avatar_url)
        output = AvatarOutputSerializer(
            {"avatar": full_url, "message": "Profile picture updated successfully."}
        )
        return Response(output.data, status=status.HTTP_200_OK)

    def delete(self, request: Request) -> Response:
        """Delete the current avatar.

        Args:
            request: HTTP request.

        Returns:
            Empty response with 204 status.
        """
        profile = profile_get_by_user(user=request.user)
        avatar_delete(profile=profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfilePublicApi(APIView):
    """View for public profile (other users).

    GET: Retrieve limited public profile data, under the rules of the members app.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ProfilePublicOutputSerializer

    def get(self, request: Request, user_id: int) -> Response:
        """Get a user's profile as the caller may see it (FR-52).

        Args:
            request: HTTP request.
            user_id: The user ID to look up.

        Returns:
            Public profile data (limited fields).
        """
        can_see_details = True
        try:
            if request.user.pk != user_id:
                member = members_visible_to(request.user).get(pk=user_id)
                access = member_access(viewer=request.user, member=member)
                can_see_details = access.can_see_details
            profile = profile_get_by_user_id(user_id=user_id)
        except (Profile.DoesNotExist, CustomUser.DoesNotExist) as exc:
            raise NotFound("User profile not found.") from exc

        serializer = ProfilePublicOutputSerializer(
            profile, context={"request": request, "can_see_details": can_see_details}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class PolicyCheckApi(APIView):
    """Check if the authenticated user passes a specific policy.

    GET: Evaluate a policy against the current user.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PolicyCheckOutputSerializer

    REASON_MESSAGES = {
        "minimum_age_not_met": "You must be at least {min_age} years old to access this feature.",
        "age_unknown": "Please provide your date of birth to access this feature.",
    }

    def get(self, request: Request, policy_id: int) -> Response:
        """Check if the authenticated user passes the given policy.

        Args:
            request: HTTP request.
            policy_id: The policy ID to evaluate.

        Returns:
            Policy check result with pass/fail and reason.
        """
        try:
            policy = Policy.objects.get(pk=policy_id)
        except Policy.DoesNotExist:
            raise NotFound("Policy not found.")

        profile = profile_get_by_user(user=request.user)
        passed, reason = policy_evaluate(policy=policy, profile=profile)

        result = {
            "policy_id": policy.pk,
            "policy_name": policy.name,
            "passed": passed,
            "reason": reason,
            "message": self._get_message(reason, policy),
            "evaluated_at": timezone.now(),
        }

        serializer = PolicyCheckOutputSerializer(result)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def _get_message(self, reason: str | None, policy: Policy) -> str | None:
        """Get human-readable message for a failure reason.

        Args:
            reason: The failure reason code.
            policy: The policy being evaluated.

        Returns:
            Human-readable message or None if passed.
        """
        if reason is None:
            return None

        template = self.REASON_MESSAGES.get(reason)
        if template is None:
            return reason

        min_age = (policy.conditions or {}).get("minimum_age", 0)
        return template.format(min_age=min_age)
