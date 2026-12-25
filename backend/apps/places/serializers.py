"""Serializers for places."""

from __future__ import annotations

from rest_framework import serializers


class PlaceSearchQuerySerializer(serializers.Serializer):
    """Query serializer for finding a place by name."""

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=200,
        help_text=(
            "Start of a town's name, in any language in the list. Add a comma and a "
            "country or region to narrow it. Fewer than 2 characters finds nothing."
        ),
    )


class PlaceSerializer(serializers.Serializer):
    """A town or city from the standard list."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    region = serializers.CharField(
        read_only=True, help_text="State or region. Blank when it has none."
    )
    country = serializers.CharField(source="country.name", read_only=True)


class PlaceSearchResponseSerializer(serializers.Serializer):
    """The places that match, at most 10."""

    results = PlaceSerializer(many=True, read_only=True)
