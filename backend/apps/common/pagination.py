"""The `count`, `next`, `previous`, `results` envelope of lists."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers
from rest_framework.request import Request

MAX_PAGE_SIZE = 100


class PageQuerySerializer(serializers.Serializer):
    """Query parameters of a list. Page sizes above 100 are clamped."""

    page = serializers.IntegerField(required=False, default=1, min_value=1)
    page_size = serializers.IntegerField(required=False, default=20, min_value=1)

    def validate_page_size(self, value: int) -> int:
        """Clamp page size to the maximum."""

        return min(value, MAX_PAGE_SIZE)


class PageSerializer(serializers.Serializer):
    """Envelope fields. Subclasses add `results`."""

    count = serializers.IntegerField(read_only=True)
    next = serializers.CharField(read_only=True, allow_null=True)
    previous = serializers.CharField(read_only=True, allow_null=True)


def _page_url(request: Request, page: int) -> str:
    query = request.query_params.copy()
    query["page"] = str(page)
    return request.build_absolute_uri(f"{request.path}?{query.urlencode()}")


def page_payload(
    *, request: Request, page: int, page_size: int, count: int, results: Any
) -> dict[str, Any]:
    """Wrap the results of one page."""

    return {
        "count": count,
        "next": _page_url(request, page + 1) if page * page_size < count else None,
        "previous": _page_url(request, page - 1) if page > 1 else None,
        "results": results,
    }
