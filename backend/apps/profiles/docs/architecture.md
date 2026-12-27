# Profile architecture

## Overview

Profiles separate editable person data from [authentication identity](../../users/docs/architecture.md). [Routes](../urls.py), mounted by [project URLs](../../../config/urls.py), serve self-service data, avatars, limited profile reads, and an explicit policy-check operation under `/api/v1/profiles/`. See [project architecture](../../../../docs/architecture.md) for the wider system and the [endpoint inventory](../../../docs/api/endpoints.md) for HTTP details.

## Key design decisions

- **Profile creation is explicit.** [User registration services](../../users/services.py) create `Profile` alongside the user. The [profile selectors](../selectors.py) expect an existing row; direct user-manager creation does not guarantee one.
- **Privacy depends on projection and viewer.** [Owner output](../serializers.py) includes DOB, phone, preferences, and verification metadata. Limited profile output excludes those private fields. For everyone but the owner, `age` is null, `age_verified` is false, and `bio` is empty when the caller may not see it; the [members app](../../members/docs/architecture.md) decides that, and who gets `404`. All [views](../apis.py) require authentication. Email is removed for non-owned profiles, including staff viewing the limited projection; staff privilege is not a blanket profile-email override.
- **Only self-declaration is implemented.** [AgeVerificationStatus](../models.py) implements `unverified` and `self_declared`; `pending`, `verified`, and `failed` are reserved for future document verification. The `age_verified` property merely tests that status is not `unverified`, so it is not evidence that documents were checked or approved.
- **One function sets a date of birth.** [date_of_birth_set](../services.py) refuses anyone under 13, moves `unverified` to `self_declared`, refreshes `age_verified_at`, and never opens a profile: it stores `is_private = True` when the profile was private in force before the change or is afterwards. A new, unsaved profile has no "before", so an adult starts public. Registration, `PATCH profiles/me/` and the [admin](../admin.py) all use it.
- **A member sets the date once.** `profile_update` raises `409 date_of_birth_locked` for another date or `null`, because one edit would otherwise undo the rule for members under 18. Staff correct it in the admin.
- **The privacy in force is not the stored field.** It is `is_private`, or no date of birth, or under 18. Ask `profile_is_private` or, for a queryset of users, `with_privacy` (adds `is_private_now`) in [selectors.py](../selectors.py); a test keeps both equal to `Profile.age`. [age.py](../age.py) holds 13, 18 and the rule for 29 February. The five settings also have a `db_default`, because the previous release inserts profiles without them during a blue/green deployment.
- **Policy evaluation is explicit, not middleware.** [policy_evaluate](../services.py) supports time windows, IP whitelists, MFA context, and minimum age. Inactive policies pass; minimum age uses computed DOB age, not a document-verification status. The [policy-check view](../apis.py) passes the user's profile but no IP/MFA context and can check a policy without requiring group assignment.

## Component relationships

1. [Views](../apis.py) use [selectors](../selectors.py) to load `Profile` with its user, validate [input serializers](../serializers.py), and call mutation services.
2. Profile serializers reuse [users email-redaction helpers](../../users/serializers.py); preserve request context when serializing.
3. [apps/users/claims.py](../../users/claims.py) reads DOB-derived age, status, and timestamp for JWT snapshots, but never includes raw DOB. It also reads active group-policy names without evaluating policy conditions.
4. [policies_evaluate_for_user](../services.py) follows active `GroupPolicy` rows and collects failures. It does not pass a profile into `policy_evaluate`, so minimum-age conditions through that helper fail with `age_unknown`; this differs from the direct policy-check view. IP whitelist checks also skip enforcement if no client IP is supplied.

## Data model

- [Profile](../models.py) uses its one-to-one user relation as the primary key and cascades with user deletion. It stores display name, bio, avatar reference, phone, nullable DOB, age status/timestamp, JSON preferences, and timestamps.
- Age is calculated in completed years using today's date. Age status is stored separately and is not inferred automatically from every model save.
- [Policy](../models.py) stores a unique name, description, JSON conditions, active flag, and timestamps.
- [GroupPolicy](../models.py) joins Django groups to policies with a unique group/policy pair. The models do not provide a document-review workflow.

## Patterns in use

- [profile_update](../services.py) is transactional, ignores omitted/`None` fields, shallow-merges preferences, and updates `updated_at` only when fields are supplied.
- [Avatar validation](../serializers.py) uses DRF `ImageField` plus JPEG/PNG/WebP content-type and 5 MiB size checks. [Avatar services](../services.py) delete the previous file and save a user-ID/UUID filename under `avatars/`. Database transactions do not roll back external file-storage operations.
- [Privacy tests](../tests/test_api_email_visibility.py) cover owner email retention and non-owner omission; [route tests](../tests/test_api_versioning.py) and [schema tests](../tests/test_api_docs.py) cover surface registration and public/internal documentation separation. They are not document-verification tests. See [user testing](../../users/docs/testing.md) for shared factories and focused privacy commands.
