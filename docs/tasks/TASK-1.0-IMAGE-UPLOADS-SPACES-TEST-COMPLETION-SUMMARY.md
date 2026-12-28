# Task 1.0: Spaces test for direct image uploads

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) section 7.9

## Result

DigitalOcean Spaces does everything the design needs, so uploads use a presigned POST form. The fallback (a presigned PUT) is not needed.

Tested on the scratch bucket `afrourban-scratch-uploads` (`ams3`, private, versioning on) from a page on `http://localhost:8765` in the
Claude desktop app's built-in browser (Chromium). Forms were signed with boto3 1.45.1: signature version 4, virtual addressing, `acl: private`,
`Content-Type: image/jpeg`, and `content-length-range` 1 to 10,485,760.

| Sent | Expected | Answer from Spaces | File stored |
| --- | --- | --- | --- |
| 1 byte | accepted | 204 | yes; opening it unsigned gives 403 |
| 10,485,760 bytes | accepted | 204 | yes; opening it unsigned gives 403 |
| 10,485,761 bytes | refused | 400 `EntityTooLarge` | no |
| Empty file | refused | 400 `EntityTooSmall` | no |
| Another content type | refused | 403, policy check failed on `Content-Type` | no |
| Another key | refused | 403, policy check failed on `key` | no |
| Public ACL | refused | 403, policy check failed on `acl` | no |
| Form signed for 2 seconds, sent after 8 | refused | 403 `Policy expired` | no |

| Bucket check | Result |
| --- | --- |
| A key with `readwrite` on one bucket lists and deletes every version and delete marker | yes, under `tmp/uploads/` and `media/images/` |
| Rules for old versions are kept for the prefixes `tmp/` (1 day) and `media/` (30 days) | yes, read back unchanged |
| The same key can read the lifecycle rules | no (`AccessDenied`). The app does not need this. |

Whether the rules really remove old versions after their days have passed was not observed, only that Spaces accepts and keeps them.

## Good to know

- Refusals carry CORS headers, so the browser can read their status.
- A scoped key cannot create or configure a bucket. Terraform's full-access key does that.

## Left over

The bucket had its own key, `afrourban-scratch-uploads-app`. Both were deleted on 2026-12-28, after the maintainer approved it.
The test script was never added to the repository.
