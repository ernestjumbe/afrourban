"""Store the two sizes of images that were uploaded before the images app."""

from __future__ import annotations

from collections import Counter
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.images.resize_services import ResizeResult, images_resize_existing

QUIET = (ResizeResult.RESIZED, ResizeResult.SKIPPED)


class Command(BaseCommand):
    """Resize older images. Run it in the worker container. It can be run again."""

    help = (
        "Resize images that do not have two sizes yet. The old files go to the deletion "
        "list. Can be run again."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Read and check the images, but change nothing.",
        )
        parser.add_argument(
            "--limit", type=int, help="Stop after this many images that need resizing."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        counts: Counter[ResizeResult] = Counter()
        for label, pk, result in images_resize_existing(
            dry_run=options["dry_run"], limit=options["limit"]
        ):
            counts[result] += 1
            if result not in QUIET:
                self.stdout.write(f"{label} #{pk}: {result}")
        if options["dry_run"]:
            self.stdout.write("Dry run: nothing was changed.")
        self.stdout.write(
            ", ".join(f"{result}: {counts[result]}" for result in ResizeResult)
        )
