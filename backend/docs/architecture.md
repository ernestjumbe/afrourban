# Backend architecture

## Overview

[urls.py](../config/urls.py) assembles the `apps/<domain>` Django apps under `/api/v1/`.
Following the HackSoft styleguide, `*Api` classes in each app's `apis.py`
coordinate serializers, selectors for reads, and services for mutations.
Shared framework behavior lives in `config/`; domain rules stay in their owning apps.
Helpers that several apps use are in `apps/common/`, a plain package with no models
(`search.py` splits a search into words, `pagination.py` builds the list envelope,
`exceptions.py` has the `409` error).

## Key design decisions

1. **Explicit versioning**: app `api_v1_urlpatterns` are included centrally.
   Health and auth mount directly under the version prefix; profiles,
   organizations, and events have domain prefixes. Quizzes are included under
   the `quizzes-v1` namespace and carry their own prefixes: `/api/v1/quizzes/`
   (authenticated users) and `/api/v1/admin/quizzes/` (staff with Django model
   permissions). The Django admin site at `/admin/` is separate and also
   registers the quiz models.
2. **Default authenticated API**: [base settings](../config/settings/base.py) select
   JWT authentication and `IsAuthenticated`. Public views explicitly opt out.
   SimpleJWT rotates refresh tokens and blacklists replaced tokens; this backend
   behavior is not a frontend session implementation.
3. **Scoped documentation**: [api_schema.py](../config/api_schema.py) filters paths by
   public/authenticated/staff scope and adds `x-access-scope`. Public docs are
   anonymous; internal schema/UI require Django session authentication, not
   the API's default JWT authenticator.
4. **Central DRF errors**: [exceptions.py](../config/exceptions.py) converts errors handled
   by DRF into `application/problem+json`. Unhandled exceptions return `None` to
   framework handling; this is not a universal Django middleware error envelope.

## Component relationships

```text
config.urls -> apps.<domain>.urls -> apis.*Api -> serializer
                                               -> selectors -> ORM
                                               -> services  -> ORM/storage/email
```

[API governance](../config/api_governance.py) validates the existing
[deprecation registry](api/deprecations.yaml), including required
metadata and the default 90-day minimum notice. Internal schemas expose validated
deprecation metadata. See [existing policy](api/deprecations.md).

[Celery](../config/celery.py) reads namespaced Django settings and autodiscovers app tasks.
Base settings share a Redis-compatible URL for cache, broker, and result backend.
[Compose](../../infra/docs/setup.md) defines supporting processes, not workloads.

## Data model

- [CustomUser, EmailVerificationToken, WebAuthnCredential](../apps/users/models.py)
  own authentication records; `AUTH_USER_MODEL` is `users.CustomUser`.
- [Profile](../apps/profiles/models.py) is one-to-one with the user; policies attach
  to Django groups through `GroupPolicy`.
- [Follow, Block, ProfileReport](../apps/members/models.py) connect two users. The
  [members app](../apps/members/docs/architecture.md) decides who sees which profile.
- [Notification](../apps/notifications/models.py) tells one user what another did,
  or that a bookmarked event changed or was removed. A daily
  task deletes old ones.
- [Organization](../apps/organizations/models.py) belongs to a user.
- [Event](../apps/events/models.py) belongs to exactly one user or organization.
  Database constraints also enforce end after start; `EventAuditEntry` stores
  selected changes.
- [Quizzes](../apps/quizzes/models.py): `Tag` and `Question` (with `Choice`) form a
  shared bank; `Quiz` links to questions through `QuizQuestion`. A user's
  `QuizAttempt` of a quiz holds `QuizAttemptQuestion` rows that snapshot order,
  timing, selected choice, and outcome. See the
  [quizzes architecture](../apps/quizzes/docs/architecture.md).
- [ImageUpload, ImageDeletion](../apps/images/models.py) are an image on its way and an image
  that nothing uses. The [images app](../apps/images/docs/architecture.md) stores and deletes the
  files of every image field.
- [Health](../apps/health/models.py) has no database-backed model.

The `config` package itself defines no domain models. Follow each app's documentation for
validation, visibility, and ownership rules.

## Patterns in use

- **Separate input/output contracts**: serializers at app boundaries, for example
  [organizations](../apps/organizations/serializers.py).
- **Transactional mutations and read selectors**: see
  [event services](../apps/events/services.py) and [selectors](../apps/events/selectors.py).
- **Problem Details**: `type`, `title`, `status`, `instance`, and `detail`;
  field-validation failures add `errors`, and supported DRF detail codes add `code`.
- **Structured outcomes**: structlog in domain services and
  [health evaluation](../apps/health/services.py); logging configuration is in base settings.
- **Environment overlays**: see [setup](setup.md); test settings replace database,
  email, cache, and password hashing for isolated backend tests.
