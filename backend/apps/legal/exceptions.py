"""Legal API exceptions."""

from rest_framework.exceptions import APIException


class Conflict(APIException):
    """Raised when a request conflicts with the current resource state."""

    status_code = 409
    default_detail = "The request conflicts with the current state."
    default_code = "conflict"


TERMS_VERSION_OUTDATED_CODE = "terms_version_outdated"


def terms_version_outdated() -> Conflict:
    """Build the 409 raised when a client sends an outdated Terms version."""
    return Conflict(
        "The Terms of Service have changed. Reload and review the current version.",
        code=TERMS_VERSION_OUTDATED_CODE,
    )
