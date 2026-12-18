"""Serializers for the legal API."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from wagtail.rich_text import expand_db_html


def serialize_body(body: Any) -> list[dict[str, Any]]:
    """Convert a legal page StreamField into JSON with rich text as HTML.

    Internal Wagtail links are expanded to real URLs by ``expand_db_html``.
    """
    blocks: list[dict[str, Any]] = []
    for child in body:
        value = child.value
        if child.block_type == "heading":
            data: Any = str(value)
        elif child.block_type == "paragraph":
            data = expand_db_html(value.source)
        elif child.block_type == "section":
            data = {
                "anchor": value["anchor"],
                "title": value["title"],
                "body": expand_db_html(value["body"].source),
            }
        else:  # pragma: no cover - guarded by LegalBodyBlock
            continue
        blocks.append({"type": child.block_type, "value": data, "id": child.id})
    return blocks


class LegalBlockSerializer(serializers.Serializer):
    """Schema-only description of one body block."""

    type = serializers.ChoiceField(choices=["heading", "paragraph", "section"])
    value = serializers.JSONField(
        help_text=(
            "heading: string; paragraph: HTML string; "
            "section: {anchor, title, body (HTML)}."
        )
    )
    id = serializers.CharField()


class LegalPageOutputSerializer(serializers.Serializer):
    """A published legal page."""

    title = serializers.CharField()
    document_type = serializers.CharField()
    version = serializers.CharField()
    effective_date = serializers.DateField()
    summary_of_changes = serializers.CharField()
    last_published_at = serializers.DateTimeField()
    body = serializers.SerializerMethodField()

    @extend_schema_field(LegalBlockSerializer(many=True))
    def get_body(self, obj: Any) -> list[dict[str, Any]]:
        return serialize_body(obj.body)


class TermsStatusOutputSerializer(serializers.Serializer):
    """The signed-in user's Terms of Service status."""

    current_version = serializers.CharField(allow_null=True)
    accepted_version = serializers.CharField(allow_null=True)
    accepted_at = serializers.DateTimeField(allow_null=True)
    needs_acceptance = serializers.BooleanField()


class TermsAcceptInputSerializer(serializers.Serializer):
    """Accept a Terms of Service version."""

    version = serializers.CharField(max_length=50)


class TermsAcceptOutputSerializer(serializers.Serializer):
    """A recorded acceptance."""

    version = serializers.CharField(source="terms_version.version")
    accepted_at = serializers.DateTimeField()
