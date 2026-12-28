"""Django admin for the deletion list (FR-27, FR-28).

``ImageUpload`` is not registered: it names people.
"""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.core.files.storage import default_storage
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html

from apps.images.models import ImageDeletion
from apps.images.selectors import image_is_held
from apps.images.services import image_deletions_expedite
from apps.images.storage import small_image_name


@admin.register(ImageDeletion)
class ImageDeletionAdmin(admin.ModelAdmin):
    """Images that nothing uses. Staff can only have them deleted sooner."""

    actions = ("delete_at_next_cleanup",)
    fields = (
        "picture",
        "reason",
        "source",
        "listed_at",
        "delete_after",
        "kept_by_report",
        "attempts",
        "last_error",
    )
    readonly_fields = fields
    list_display = fields
    list_display_links = ("reason",)
    list_filter = ("reason", "listed_at")
    search_fields = ("source",)
    list_per_page = 50

    @admin.display(description="Picture")
    def picture(self, obj: ImageDeletion) -> str:
        """Show the small file, with a link to the large one."""

        small = small_image_name(obj.file_name) or obj.file_name
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">'
            '<img src="{}" alt="Open the picture" loading="lazy" '
            'style="max-width: 120px; max-height: 120px"></a>',
            default_storage.url(obj.file_name),
            default_storage.url(small),
        )

    @admin.display(description="Kept by an open report", boolean=True)
    def kept_by_report(self, obj: ImageDeletion) -> bool:
        """Say why the cleanup leaves an image that is due."""

        return image_is_held(name=obj.file_name)

    @admin.action(description="Delete at the next cleanup", permissions=["change"])
    def delete_at_next_cleanup(
        self, request: HttpRequest, queryset: QuerySet[ImageDeletion]
    ) -> None:
        """Make the chosen images due. An open report still keeps its picture."""

        names = list(queryset.values_list("file_name", flat=True))
        image_deletions_expedite(names=names)
        self.message_user(
            request,
            f"Images that go at the next cleanup: {len(names)}. "
            "Pictures in an open report stay until the report is handled.",
        )

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Only a change of an image adds a row."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Without its row, nobody would ever delete the file."""

        return False
