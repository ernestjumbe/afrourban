# Testing images

```bash
poetry run pytest apps/images tests/test_image_attachment.py tests/test_image_admin.py -q
```

- The `image_folders` fixture (in the backend's `conftest.py`) gives each test empty folders for images and originals.
- [test_api.py](../tests/test_api.py) goes the whole way of an upload. The task runs at once in tests, inside `django_capture_on_commit_callbacks(execute=True)`.
- [test_processing.py](../tests/test_processing.py) covers formats, rotation, colours, metadata, limits and damaged files.
- [test_storage.py](../tests/test_storage.py) checks the S3 requests with botocore's `Stubber`. Nothing is sent.
- [test_image_attachment.py](../../../tests/test_image_attachment.py) runs the same cases for every image field, and [test_image_admin.py](../../../tests/test_image_admin.py) for every admin form.
- [test_concurrency.py](../tests/test_concurrency.py) needs row locks and only runs on PostgreSQL. See [backend testing](../../../docs/testing.md).

Tests cannot show how much memory resizing takes, or whether Spaces keeps to the signed form. Both were measured by hand; the results are in the [design](../../../../docs/features/image-uploads/design.md).
