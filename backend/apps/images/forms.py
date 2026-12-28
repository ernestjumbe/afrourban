"""Images in Django admin forms (design 7.5).

The file passes through Django here, but the worker resizes it: a large image needs more
memory than a web container has. The form waits for the finished file.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from celery.exceptions import TimeoutError as CeleryTimeoutError
from django import forms
from django.contrib.admin.widgets import AdminFileWidget
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Field
from django.http import HttpRequest
from kombu.exceptions import OperationalError

from apps.images.kinds import (
    ALLOWED_CONTENT_TYPES,
    FAILURE_MESSAGES,
    IMAGE_HINT,
    MAX_IMAGE_BYTES,
    FailureCode,
    ImageKind,
)
from apps.images.storage import ImageStorageError, original_delete, original_save

# For all images of one page together. Gunicorn stops a request after 30 seconds.
WAIT_SECONDS = 20.0
NOT_FINISHED = "The upload did not finish. Try again."

_deadline: ContextVar[float | None] = ContextVar("image_form_deadline", default=None)


@contextmanager
def shared_wait() -> Iterator[None]:
    """Let all image fields that are checked inside share the 20 seconds."""

    token = _deadline.set(time.monotonic() + WAIT_SECONDS)
    try:
        yield
    finally:
        _deadline.reset(token)


class ProcessedImageField(forms.FileField):
    """A file field that gives the model the name of a finished image."""

    widget = AdminFileWidget

    def __init__(self, *, kind: ImageKind, **kwargs: Any) -> None:
        kwargs["help_text"] = IMAGE_HINT
        super().__init__(**kwargs)
        self.kind = kind

    def widget_attrs(self, widget: forms.Widget) -> dict[str, Any]:
        """Let the file dialog offer only our formats."""

        return {
            **super().widget_attrs(widget),
            "accept": ",".join(ALLOWED_CONTENT_TYPES),
        }

    def clean(self, data: Any, initial: Any = None) -> Any:
        """Return a file name for a new image, and leave the other cases as they are.

        The model takes a name as a stored file, so it does not save the file again.
        """

        cleaned = super().clean(data, initial)
        if not isinstance(cleaned, UploadedFile):
            return cleaned
        if cleaned.size is None or cleaned.size > MAX_IMAGE_BYTES:
            raise _refused(FailureCode.TOO_LARGE)
        if cleaned.content_type not in ALLOWED_CONTENT_TYPES:
            raise _refused(FailureCode.WRONG_TYPE)
        return self._process(cleaned)

    def _process(self, file: UploadedFile) -> str:
        from apps.images.tasks import process_original

        deadline = _deadline.get() or time.monotonic() + WAIT_SECONDS
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValidationError(NOT_FINISHED, code="timeout")

        upload_id = uuid.uuid4()
        try:
            original_save(upload_id=upload_id, file=file)
            task = process_original.apply_async(
                (str(upload_id), self.kind.value), expires=remaining
            )
            result = task.get(timeout=remaining, propagate=False)
        except (ImageStorageError, CeleryTimeoutError, OperationalError) as error:
            _forget(upload_id)
            raise ValidationError(NOT_FINISHED, code="timeout") from error
        if not task.successful():
            # The worker was stopped, or found the task too late.
            _forget(upload_id)
            raise ValidationError(NOT_FINISHED, code="timeout")
        if not result["file_name"]:
            code = result["failure_code"]
            raise _refused(code) if code else ValidationError(NOT_FINISHED)
        return result["file_name"]


def _refused(code: str) -> ValidationError:
    return ValidationError(FAILURE_MESSAGES[code], code=code)


def _forget(upload_id: uuid.UUID) -> None:
    try:
        original_delete(upload_id=upload_id)
    except ImageStorageError:
        # The bucket's rule for `tmp/` removes it.
        pass


class ProcessedImagesMixin:
    """For ``ModelAdmin`` and inlines: use ``ProcessedImageField`` for image fields.

    Set ``image_kinds`` to the kind of each image field.
    """

    image_kinds: dict[str, ImageKind] = {}

    def formfield_for_dbfield(
        self, db_field: Field, request: HttpRequest, **kwargs: Any
    ) -> Any:
        """Replace the form field of the listed model fields."""

        kind = self.image_kinds.get(db_field.name)
        if kind is None:
            return super().formfield_for_dbfield(  # type: ignore[misc]
                db_field, request, **kwargs
            )
        return ProcessedImageField(
            kind=kind,
            required=not db_field.blank,
            label=str(db_field.verbose_name).capitalize(),
        )

    def changeform_view(self, *args: Any, **kwargs: Any) -> Any:
        """Give all images of the page 20 seconds together, inlines included."""

        with shared_wait():
            return super().changeform_view(*args, **kwargs)  # type: ignore[misc]
