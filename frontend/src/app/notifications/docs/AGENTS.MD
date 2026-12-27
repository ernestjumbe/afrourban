# Notifications

`/notifications`: invites to games, follow requests and new followers, and the bell in the header. See the [design](../../../../../docs/features/member-profiles/design.md) and the [backend rules](../../../../../backend/apps/notifications/docs/AGENTS.MD).

## Quick reference

- Entrypoints: [the page](../page.tsx), [the bell](../../../components/notification-bell.tsx) and [its count](../../api/notifications/count/route.ts).
- [actions.ts](../actions.ts) marks as read. Accepting, declining and following use the shared [member actions](../../members/actions.ts).
- Tests: `tests/unit/notifications/`, `tests/e2e/member-profiles.spec.ts`.

## Rules to keep

- **The count never refreshes the login.** Use `peekDjangoAccessToken()` there, not `djangoGet`, and keep its path out of the proxy's `matcher`.
- Never mark anything while the server draws the page: Next.js may load a page before anyone opens it.
- The bell asks nothing on `/quizzes/games/`.

## Documentation

- [Implementation](implementation.md)
