# Member pages

A page for each member at `/members/[username]`, and everything one member can do about another. See the [design](../../../../../docs/features/member-profiles/design.md) and the [backend rules](../../../../../backend/apps/members/docs/AGENTS.MD).

## Quick reference

- Entrypoints: [the profile](../[username]/page.tsx) and its lists `quizzes/`, `following/` and `followers/`.
- [actions.ts](../actions.ts): follow, block, report, and answering requests. Used here, on the account pages, in notifications and in games.
- [lib/members](../../../lib/members/schemas.ts): what Django answers, and `memberPath()` for every link to a member.
- [components/members](../../../components/members/MemberRow.tsx): `FollowButton`, `MemberRow`, `CopyLink`, `PeopleSection`.
- Tests: `tests/unit/members/`, `tests/e2e/member-profiles.spec.ts`.

## Rules to keep

- Django decides what a viewer sees and sends `null` for the rest. The page never works it out again.
- A blocked, unknown or staff username gives the same 404. Do not tell them apart.
- Saved quizzes and events are on one's own page only, from endpoints that know only the caller. Request nothing about bookmarks on anyone else's page.
- Never put an email address, a date of birth or an age on these pages.
- In a game, give `FollowButton` the game's queue with `send`.

## Documentation

- [Implementation](implementation.md)
