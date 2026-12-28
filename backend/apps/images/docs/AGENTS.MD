# Images

Every image that people or staff upload: taking it in, storing it in two sizes, and deleting it when nothing uses it. See the [feature design](../../../../docs/features/image-uploads/design.md) and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Pillow (WebP), Celery, Valkey for the lock, DigitalOcean Spaces through django-storages.
- **Entrypoints**: `/api/v1/images/uploads/` (signed-in only), three Celery tasks, the deletion list in Django admin, and the command `images_resize_existing`.
- **Patterns**: HackSoft layout. Other apps may import `images`; `images` names their models only as text, except the user model.

## Structure

- [kinds.py](../kinds.py): the kinds and their sizes, the limits, the messages, `IMAGE_FIELDS` (every image field of the project) and `HOLDS` (what keeps an unused image).
- [models.py](../models.py): `ImageUpload` (one file on its way, kept for a day) and `ImageDeletion` (images that nothing uses).
- [processing.py](../processing.py): checks a file and makes the two sizes. Knows nothing about Django models or storage.
- [storage.py](../storage.py): the only code that signs uploads and reads, writes or deletes image files.
- [upload_services.py](../upload_services.py), [deletion_services.py](../deletion_services.py) and [resize_services.py](../resize_services.py): the writes. Import the first two through [services.py](../services.py).
- [signals.py](../signals.py): puts replaced and deleted images on the list.
- [forms.py](../forms.py): `ProcessedImageField` and `ProcessedImagesMixin` for Django admin.
- [tasks.py](../tasks.py): resizing, one image at a time, and the daily cleanup.
- [tests/factories.py](../tests/factories.py): `image_file()`, `stored_image()` and `ready_upload()`, for the tests of other apps too.

## Documentation

- [Architecture](architecture.md): the flow, the sizes, deleting, and how to add an image field.
- [Testing](testing.md): what is covered, and what needs PostgreSQL or a real bucket.

## Key concepts

- A field holds the name of the large file. The small one has the same name with `-small`. Older images have no small file, so its address can be `null`.
- Nothing outside this app writes, reads or deletes an image file. To change an image, change the field.
- `QuerySet.update()` sends no signals. Code that changes an image field that way must call `image_deletion_list` itself.
- Large images are resized in the worker only. A web container has too little memory.
- Never log a file name, an address or who owns an image.
