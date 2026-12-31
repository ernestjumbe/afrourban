# Images architecture

## The flow

```text
browser -> POST uploads/            Django makes an ImageUpload and signs a form
browser -> storage (tmp/uploads/)   the file never passes through Django
browser -> POST uploads/{id}/finish Django checks the size and queues the task
worker                              checks, resizes, writes two files, deletes the original
browser -> GET uploads/{id}/        until the status is ready or failed
browser -> POST .../avatar/ etc.    {upload_id}: the field gets the file name
```

An upload is `pending`, `processing`, `ready` or `failed`, and `used` after it was attached. Only its owner can see or use it; for everybody else it does not exist (`404`).

- [image_upload_start](../upload_services.py) refuses a wrong type or size before anything is sent. Quiz pictures (`QUIZ_KINDS`) are for staff who may change questions. The limit is 30 uploads an hour (`image_upload` throttle).
- [original_sign](../storage.py) signs a form for one key, one type and 1 to 10,485,760 bytes, valid for 10 minutes. Spaces enforces all of it ([test](../../../../docs/tasks/TASK-1.0-IMAGE-UPLOADS-SPACES-TEST-COMPLETION-SUMMARY.md)).
- [image_upload_use](../upload_services.py) locks the upload, so it is used once. Call it in the transaction that saves the field: when saving fails, the upload stays usable. It answers `409 upload_not_ready` or `400 upload_not_usable`. The caller checks who may change the field.
- In local development and tests (`IMAGE_UPLOAD_DIRECT = False`) the file goes to `uploads/{id}/file/` instead of a bucket. In production that address answers `404`.

## Checking and resizing

[image_process](../processing.py) decides by the content, never by the name or the declared type. It accepts JPEG, PNG and WebP up to 25 million pixels (JPEG: 50 million, decoded at a reduced size). It turns the image upright, converts it to sRGB, drops all metadata (also the place where a photo was taken) and never enlarges. The sizes are in [kinds.py](../kinds.py).

[processing_lock](../tasks.py) lets one image through at a time across all worker processes. A task that finds the lock taken tries again after a second. The lock ends after 90 seconds, a task after 60.

## Django admin

[ProcessedImagesMixin](../forms.py) replaces the form field of each field in `image_kinds`. The form stores the original, waits for the worker, and gives the model a finished file name. All images of one page share 20 seconds, because gunicorn stops a request after 30. When time runs out, nothing is saved. An inline needs the mixin too, and so does the page it is on, for the shared time.

The CMS stores what editors upload as it is, with its metadata, at a public address. Only its limits are ours (`WAGTAILIMAGES_*` in the base settings).

## Deleting

1. A field changes, or its row is deleted: [signals.py](../signals.py) puts the old name on the list, in the same transaction. Images wait 7 days; those of a purged account go in the next cleanup.
2. `images.cleanup` runs daily at 04:00 UTC. It forgets uploads older than 24 hours, and lists the files of those that were never used.
3. For each image that is due, it checks again that no field uses it and that no open profile report names it. Then it deletes both files, with every stored version.

A failed deletion stays on the list. From the fifth attempt it is logged as an error, which reaches Sentry. Staff can make an image due at once in Django admin, but cannot add or delete rows: without its row, nobody would ever delete the file.

Until it is deleted, an unused image can still be opened by anyone who has its exact address.

When an editor replaces the file of a CMS image, Wagtail deletes the old one at once. On Spaces that leaves an old version, which the cleanup removes after 7 days.

## Older images

`python manage.py images_resize_existing` gives images from before this app their two sizes. Run it in the worker container, which has the memory. `--dry-run` only reports, `--limit 100` stops after 100, and it can be run again. It sends no signals, so nobody gets news about an event and `updated_at` stays. Missing and unreadable files are reported and left alone.

## Adding an image field

1. Add a kind with its sizes to `kinds.py`, and the field to `IMAGE_FIELDS`. A test fails for a field that is missing there.
2. In the service, check access, then call `image_upload_use` and save the field in one transaction.
3. Return `small_image_url` beside the large address.
4. Use `ProcessedImagesMixin` in the admin class.
5. Add the field to [test_image_attachment.py](../../../tests/test_image_attachment.py).
