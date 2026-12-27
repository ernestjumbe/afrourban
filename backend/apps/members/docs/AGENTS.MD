# Members

Profile pages, following, blocking and profile reports. This app decides who sees what of whom. See the [feature design](../../../../docs/features/member-profiles/design.md) and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Django ORM, DRF, structlog.
- **Entrypoints**: [routes](../urls.py) under `/api/v1/members/` (signed-in users only) and profile reports in the Django admin.
- **Patterns**: HackSoft layout, as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [models.py](../models.py): `Follow` (`requested` or `accepted`), `Block`, `ProfileReport`.
- [selectors.py](../selectors.py): every access rule. Start from `members_visible_to(viewer)`, `member_get()` and `member_access()`.
- [services.py](../services.py): follow, requests, removing followers, privacy. [block_services.py](../block_services.py) and [report_services.py](../report_services.py): the rest.
- [locks.py](../locks.py): `lock_profiles()`, for every change to the relation between two people.
- [serializers.py](../serializers.py): `member_summaries()` makes the summary used in every list of people, in other apps too.
- [seeds.py](../seeds.py): follows for `seed_dev`.
- [tests](../tests/): `factories.py` has `MemberFactory`, `PrivateMemberFactory`, `YoungMemberFactory`, `FollowFactory` and `BlockFactory`.

## Documentation

- [Architecture](architecture.md): who has a page, what each viewer sees, locks and imports.

## Key concepts

- A **member** is active, verified, not staff, and has a `Profile`. Everyone else has no profile page (`404`) and gets `409 no_member_profile` when they try to follow.
- Never repeat an access rule in a view, serializer or other app. Ask the selectors.
- Every reason for "not found" gives the same `404` body.
- Answers name people by username. Never send a user ID or an email address.
- `services.py` and `selectors.py` must not import from `quizzes`. Only `apis.py` may.
- Log IDs only: no names, notes or search words.
