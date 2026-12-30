"""Form validation shared by the Django admin and the CMS."""

from django.core.exceptions import ValidationError
from rest_framework.exceptions import ValidationError as ApiValidationError

from apps.users.services import username_is_taken, validate_username_format


def username_clean(username: str, *, user_id: int | None) -> str:
    """Apply the rules of registration to a username that staff typed in a form."""
    try:
        username = validate_username_format(username=username)
    except ApiValidationError as error:
        raise ValidationError(
            [str(message) for message in error.detail["username"]]  # type: ignore[call-overload,index]
        ) from error
    if username_is_taken(username=username, exclude_user_id=user_id):
        raise ValidationError("This username is already in use.")
    return username
