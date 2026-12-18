"""Health serializers."""

from rest_framework import serializers


class HealthStatusSerializer(serializers.Serializer):
    """Serializer for the health endpoint response contract."""

    status = serializers.ChoiceField(
        choices=("healthy", "unhealthy"),
        read_only=True,
    )


class DependencyCheckSerializer(serializers.Serializer):
    """One dependency probe: ok, plus an exception class name when it failed."""

    ok = serializers.BooleanField(read_only=True)
    error = serializers.CharField(read_only=True, required=False)


class HealthReadySerializer(serializers.Serializer):
    """Serializer for the readiness endpoint response contract."""

    status = serializers.ChoiceField(choices=("ok", "unavailable"), read_only=True)
    checks = serializers.DictField(child=DependencyCheckSerializer(), read_only=True)
