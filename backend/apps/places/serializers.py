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


class CoordinatesInputSerializer(serializers.Serializer):
    """Where an address is, for requests that save one. Base class."""

    latitude = serializers.FloatField(
        required=False,
        allow_null=True,
        min_value=-90,
        max_value=90,
        help_text=(
            "From the chosen address suggestion, together with `longitude`. Changing "
            "the address without new coordinates removes the saved ones."
        ),
    )
    longitude = serializers.FloatField(
        required=False,
        allow_null=True,
        min_value=-180,
        max_value=180,
        help_text="Goes together with `latitude`.",
    )


class AddressSearchInputSerializer(serializers.Serializer):
    """What somebody typed to find an address."""

    search = serializers.CharField(
        min_length=3,
        max_length=200,
        help_text="Start of a street, address or venue name, in any country.",
    )


class AddressSerializer(serializers.Serializer):
    """An address to choose, ready to fill in a form."""

    label = serializers.CharField(
        read_only=True, help_text="Street, town, postcode and country in one line."
    )
    venue = serializers.CharField(read_only=True, allow_null=True)
    street = serializers.CharField(read_only=True, allow_null=True)
    postcode = serializers.CharField(read_only=True, allow_null=True)
    state = serializers.CharField(read_only=True, allow_null=True)
    place = PlaceSerializer(
        read_only=True,
        allow_null=True,
        help_text="The town in the standard list. Null when none is near enough.",
    )
    place_is_nearest = serializers.BooleanField(
        read_only=True,
        help_text="The address is not in this town: it is the nearest one in the list.",
    )
    latitude = serializers.FloatField(read_only=True, allow_null=True)
    longitude = serializers.FloatField(read_only=True, allow_null=True)


class AddressListSerializer(serializers.Serializer):
    """Addresses to choose from."""

    available = serializers.BooleanField(
        read_only=True,
        help_text="False when addresses cannot be searched now. Not an error.",
    )
    results = AddressSerializer(many=True, read_only=True)


class PlaceSearchResponseSerializer(serializers.Serializer):
    """The places that match, at most 10."""

    results = PlaceSerializer(many=True, read_only=True)
