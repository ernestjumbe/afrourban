"""API exceptions shared by the domain apps."""

from __future__ import annotations

from rest_framework.exceptions import APIException


class Conflict(APIException):
    """Raised when a request conflicts with the current resource state."""

    status_code = 409
    default_detail = "The request conflicts with the current state."
    default_code = "conflict"
