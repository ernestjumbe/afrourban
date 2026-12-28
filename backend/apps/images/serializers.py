"""Request and answer formats of the images API (design 7.4)."""

from __future__ import annotations

from django.conf import settings
from rest_framework import serializers

from apps.images.kinds import FAILURE_MESSAGES, KIND_CHOICES, LISTING_KINDS
from apps.images.models import UploadStatus


class ImageUploadStartSerializer(serializers.Serializer):
    """What the browser knows about the file it wants to send."""

    kind = serializers.ChoiceField(choices=KIND_CHOICES)
    content_type = serializers.CharField(
        max_length=100, help_text="`image/jpeg`, `image/png` or `image/webp`."
    )
    size = serializers.IntegerField(help_text="Bytes, at most 10485760.")

    def validate_kind(self, value: str) -> str:
        """Refuse pictures for features that are switched off."""

        if value in LISTING_KINDS and not settings.EVENTS_AND_BRAND_SPACES_ENABLED:
            raise serializers.ValidationError("This kind of picture is not in use.")
        return value


class ImageUploadTargetSerializer(serializers.Serializer):
    """Where to send the file."""

    id = serializers.UUIDField()
    url = serializers.CharField(help_text="Address for a multipart POST.")
    fields = serializers.DictField(  # type: ignore[assignment]
        child=serializers.CharField(),
        help_text="Form fields to send before `file`.",
    )
    expires_at = serializers.DateTimeField()
    max_bytes = serializers.IntegerField()


class ImageUploadStateSerializer(serializers.Serializer):
    """How far an upload has come."""

    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=UploadStatus.choices)
    failure_code = serializers.ChoiceField(
        choices=list(FAILURE_MESSAGES.items()), allow_blank=True
    )


class ImageUploadFileSerializer(serializers.Serializer):
    """The file itself. Local development only."""

    file = serializers.FileField(allow_empty_file=False)


class ImageUploadIdSerializer(serializers.Serializer):
    """The body of every endpoint that attaches an image."""

    upload_id = serializers.UUIDField(help_text="An upload that is `ready`.")
