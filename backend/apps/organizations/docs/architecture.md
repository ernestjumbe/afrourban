# Organization architecture

## Overview

The organizations app owns organization profiles independently of person profiles. [Routes](../urls.py) are mounted at `/api/v1/organizations/` by [project URLs](../../../config/urls.py). Collection/detail browsing and metadata/branding mutations are authenticated. Refer to [project architecture](../../../../docs/architecture.md) for system context and the existing [endpoint inventory](../../../docs/api/endpoints.md) for the complete HTTP surface.

## Key design decisions

- **Ownership comes from the caller.** [OrganizationCollectionApi](../apis.py) passes `request.user` as owner on creation. [Input serializers](../serializers.py) expose no ownership-transfer field. This is not a membership/team-management model.
- **Names are owner-scoped.** [Services](../services.py) trim names and check case-insensitive conflicts for the same owner. The [model](../models.py) reinforces this with a unique constraint on owner and `Lower(name)`. Another owner may reuse the name.
- **Presence mode controls address.** [validate_presence_mode](../services.py) trims addresses, requires a non-blank address for physical organizations, and clears it for online-only organizations. Updates validate the resulting combination, so switching back to physical mode needs an address. [Model clean](../models.py) independently checks the physical-address requirement.
- **Read and write access differ.** All [views](../apis.py) require authentication; any authenticated user may read another owner's organization. Update/upload/delete services enforce owner or staff/superuser access through [permission helpers](../permissions.py). The views use `IsAuthenticated`, so service checks are essential rather than relying on automatic object-permission dispatch.
- **Branding is a separate lifecycle.** Logo and cover mutations are multipart POST/DELETE operations, not metadata PATCH fields. [Validation](../services.py) checks declared JPEG/PNG/WebP content type and a 5 MiB size limit; it does not decode image content. [Serializers](../serializers.py) use `FileField`, not `ImageField`.

## Component relationships

1. [Views](../apis.py) validate inputs, use [selectors](../selectors.py) for reads, and call [services](../services.py) for writes. Services run model `full_clean` on metadata creation/update.
2. [Collection queries](../selectors.py) support all/mine owner scope, category, online-only mode, case-insensitive name/description search, and allowlisted ordering. [Views and query serialization](../serializers.py) implement page-number pagination with default size 20 and maximum 100.
3. Organization ownership points to [CustomUser](../../users/models.py), not [Profile](../../profiles/models.py).
4. [Event organizer resolution](../../events/services.py) reuses the organization selector and owner predicate. Creating an organization-owned event requires actual ownership even for staff; later event writes allow staff/superusers. See [event architecture](../../events/docs/architecture.md).

## Data model

[Organization](../models.py) stores one required owner, name, description, category, online-only flag, nullable physical address, optional logo/cover references, and timestamps. Owner deletion cascades to organizations; [organization-owned events](../../events/models.py) also cascade when their organization is deleted.

Indexes support owner/creation-time access and category/presence filtering. Name uniqueness is database-enforced; physical-address validation is model/service logic rather than a database check constraint.

## Patterns in use

- [Partial update services](../services.py) use an `_UNSET` sentinel to distinguish omitted values from explicit null addresses and recompute presence invariants before saving changed fields.
- [Asset services](../services.py) authorize, validate, delete the prior file, then save an organization-ID/asset-kind/UUID filename under `organizations/logos/` or `organizations/covers/`. Deleting a missing asset is a no-op. These storage operations are not rollback-safe with database changes.
- [Output serializers](../serializers.py) return owner ID rather than owner email, and build absolute asset URLs when request context exists.
- [Service tests](../tests/test_services.py), [detail tests](../tests/test_api_detail.py), and [branding tests](../tests/test_api_branding.py) verify normalization, duplicate/address rejection, cross-owner write denial, and asset mutations. [Selector tests](../tests/test_selectors.py) cover browsing filters. Existing [API release checks](../../../docs/api/README.md) contain the domain test targets; no separate runbook is duplicated here.
