# Task 5.0: Infrastructure for direct image uploads

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) sections 7.5, 7.8 and 7.10

Files only. Nothing was planned against real state or applied; that is Phase 7.

## What changed

| File | Change |
| --- | --- |
| `infra/terraform/spaces.tf` | CORS allows `POST` from the site's own address. Old versions go after 1 day under `tmp/` and 30 days under `media/`. Comments rewritten. |
| `infra/terraform/variables.tf` | The description of `spaces_cors_origins` says that these addresses may upload. |
| `infra/terraform/tests/plan.tftest.hcl` | Checks the CORS rule, both old-version rules, and that current files outside `tmp/` never expire. |
| `infra/swarm/app.stack.yml` | Worker memory 512 MB → 1 GB. |
| `infra/swarm/nginx/gateway.conf.template` | Admin body limit 11 MB → 45 MB. The public limit stays at 11 MB. |
| `infra/tests/` | Memory limits, and real requests of 10 to 46 MB through the gateway. |
| `infra/docs/` | `digitalocean.md`, `architecture.md`, `deployment.md`, `rebuild-production.md` |

## Decisions

- `media/` has a rule for old versions only. An `expiration` there would delete images in use, so a test forbids it.
- No new settings or secrets. The app's existing key and `MEDIA_S3_*` values are enough, so the allow-lists do not change.
- The worker's number of processes stays at Celery's default (one per CPU, two on the droplet). The lock in `apps/images`
  keeps resizing to one image at a time.

## Checks

Every command of `task infra:validate` passes: Terraform format, validate and 6 tests with mocked providers, shellcheck, and 55 infra tests
with Docker. Adding an `expiration` to the `media/` rule in a copy made the new test fail, as it should.
On the scratch bucket, a CORS preflight for `POST` answered 200 for the allowed address and 403 for another one.

## Before applying (Phase 7)

- The 30-day rule permanently removes old versions that exist today.
- The plan must change the bucket in place, never replace it.
- If `production.tfvars` sets `spaces_cors_origins`, those addresses may upload too. It should hold only the site's own.
