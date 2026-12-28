# Organization architecture

## Overview

The organizations app owns organization profiles independently of person profiles. [Routes](../urls.py) are mounted at `/api/v1/organizations/` by [project URLs](../../../config/urls.py). Collection/detail browsing and metadata/branding mutations are authenticated. Refer to [project architecture](../../../../docs/architecture.md) for system context and the existing [endpoint inventory](../../../docs/api/endpoints.md) for the complete HTTP surface.

## Key design decisions

- **Ownership comes from the caller.** [OrganizationCollectionApi](../apis.py) passes `request.user` as owner on creation. [Input serializers](../serializers.py) expose no ownership-transfer field. This is not a membership/team-management model.
- **Names are owner-scoped.** [Services](../services.py) trim names and check case-insensitive conflicts for the same owner. The [model](../models.py) reinforces this with a unique constraint on owner and `Lower(name)`. Another owner may reuse the name.
- **Presence mode controls address.** [validate_presence_mode](../services.py) trims addresses, requires a non-blank address for physical organizations, and clears it for online-only organizations. Updates validate the resulting combination, so switching back to physical mode needs an address. [Model clean](../models.py) independently checks the physical-address requirement.
- **An address has parts, or is one text.** `address_street` and `address_postcode` are saved apart, and [resolve_address](../services.py) builds `physical_address` from them. A client that sends only `physical_address` still works, and removes the parts. Older organizations have only the text. Sending both is an error.
- **Coordinates belong to one address.** They come from an address suggestion. When the street, postcode, town or whole address changes without new ones, the saved ones are removed. The [admin form](../admin.py) follows the same rules.
- **The town comes from a standard list.** `place` links to [Place](../../places/models.py). It may be empty, so older organizations keep working, and is always empty for online-only ones. [validate_place](../services.py) refuses unknown and hidden places, but lets an organization keep a place that was hidden later.
- **Place search has a fallback.** An organization with no saved place matches by whole words in its address ([_place_filter](../selectors.py)). This can be wrong ("Bristol Road, Birmingham") and stops once a place is saved. The pattern spells out its separators because `\b` means something else in PostgreSQL.
- **Contact details are optional and need an account.** Website, contact email and phone are nullable. Only detail responses carry them and the parts of the address, not collections, and the public [summary](../apis.py) has just the name, description and category. The [model](../models.py) accepts only `http`/`https` websites because pages link to them.
- **Read and write access differ.** All [views](../apis.py) except the public summary require authentication; any authenticated user may read another owner's organization. Update/upload/branding-delete services enforce owner or staff/superuser access through [permission helpers](../permissions.py). The views use `IsAuthenticated`, so service checks are essential rather than relying on automatic object-permission dispatch.
- **Deletion is stricter than editing.** [organization_delete](../services.py) allows only the owner or a superuser ([can_delete_organization](../permissions.py)); plain staff may edit but not delete. The caller must type the organization name (compared case-insensitively after trimming). Deletion is immediate and permanent with no grace period: the database cascade removes organization events and their audit entries. The [deletion summary](../selectors.py) reports total and upcoming event counts so the UI can warn first. Owners use this to clear the "owns organizations" blocker before deleting their own account (see the [account deletion design](../../../../docs/features/account-deletion/design.md)).
- **Branding is a separate lifecycle.** Logo and cover mutations are multipart POST/DELETE operations, not metadata PATCH fields. [Validation](../services.py) checks declared JPEG/PNG/WebP content type and a 5 MiB size limit; it does not decode image content. [Serializers](../serializers.py) use `FileField`, not `ImageField`.

## Component relationships

1. [Views](../apis.py) validate inputs, use [selectors](../selectors.py) for reads, and call [services](../services.py) for writes. Services run model `full_clean` on metadata creation/update.
2. [Collection queries](../selectors.py) support all/mine owner scope, category, kind (a group of categories, `ORGANIZATION_KIND_TYPES` in [models](../models.py)), online-only mode, the `place` filter, case-insensitive search (every word in the name, description, address, town or country, or naming the category or kind), and allowlisted ordering. [Views and query serialization](../serializers.py) implement page-number pagination with default size 20 and maximum 100.
3. Organization ownership points to [CustomUser](../../users/models.py), not [Profile](../../profiles/models.py).
4. [Event organizer resolution](../../events/services.py) reuses the organization selector and owner predicate. Creating an organization-owned event requires actual ownership even for staff; later event writes allow staff/superusers. See [event architecture](../../events/docs/architecture.md).

## Data model

[Organization](../models.py) stores one required owner, name, description, category, online-only flag, nullable physical address with optional street, postcode and coordinates, optional place, optional website, contact email and phone, optional logo/cover references, and timestamps. Owner deletion cascades to organizations; [organization-owned events](../../events/models.py) also cascade when their organization is deleted.

Indexes support owner/creation-time access and category/presence filtering. Name uniqueness is database-enforced; physical-address validation is model/service logic rather than a database check constraint. A check constraint does require both coordinates or neither.

After a rollback, the release from before the address parts changes only `physical_address`. The parts of an address that is edited there stay behind, and have to be corrected after the next upgrade.

## Patterns in use

- [Partial update services](../services.py) use an `_UNSET` sentinel to distinguish omitted values from explicit null addresses and recompute presence invariants before saving changed fields.
- [Asset services](../services.py) authorize, validate, delete the prior file, then save an organization-ID/asset-kind/UUID filename under `organizations/logos/` or `organizations/covers/`. Deleting a missing asset is a no-op. These storage operations are not rollback-safe with database changes. Organization deletion is the exception: it collects logo, cover and event cover paths and deletes them in a `transaction.on_commit` callback, so a rolled-back delete keeps its files.
- [Output serializers](../serializers.py) return owner ID rather than owner email, and build absolute asset URLs when request context exists.
- [Service tests](../tests/test_services.py), [detail tests](../tests/test_api_detail.py), [branding tests](../tests/test_api_branding.py), [deletion service tests](../tests/test_services_delete.py), and [deletion API tests](../tests/test_api_delete.py) verify normalization, duplicate/address rejection, cross-owner write denial, asset mutations, and deletion access, confirmation, cascade and file cleanup. [Selector tests](../tests/test_selectors.py) cover browsing filters. Existing [API release checks](../../../docs/api/README.md) contain the domain test targets; no separate runbook is duplicated here.
