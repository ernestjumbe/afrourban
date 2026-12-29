# Members architecture

## Overview

Members follow each other. A private member approves followers first. Each member chooses which of four parts of their page others see: quizzes played alone, quizzes played with others, following, and followers.

## Key design decisions

1. **One place decides.** [selectors.py](../selectors.py) holds all rules, for this app and for `profiles`, `notifications` and `quizzes`:
   - `member_queryset()`: who has a page.
   - `members_visible_to(viewer)`: the same without anyone blocked, in either direction.
   - `member_access(viewer, member)`: whether the viewer sees the bio, which parts, and the follow state.
   - `member_list_for(viewer, member, direction)`: people in a list. **Private members are left out of other people's lists and counts**, unless the viewer follows them.
2. **Privacy in force** comes from `profile_is_private` in the [profiles app](../../profiles/docs/architecture.md): the member's choice, or under 18, or no date of birth.
3. **Staff have no page.** They can open profiles like any signed-in user, with `follow_state` null. A follow from before they became staff gives them nothing.
4. **Search never helps to test an email address.** It matches the username and the shown name. A display name with `@` is never shown, so it is not searched. A search needs one word of two characters.
5. **Quiet endings.** Nobody is told about a declined request, a removed follower, a block or a report. Unblocking answers `204` even without a block or for an unknown username.
6. **Reports are copies.** `ProfileReport` stores the name, username, bio and picture file name as they were. Staff can only mark a report as handled. The report page shows the picture. While a report is open, the [images app](../../images/docs/architecture.md) keeps that file.

## Changes and locks

Every service calls `lock_profiles()` for the people involved, in order of user ID, and then reads the state again. Without that, a follow and a block at the same moment could both succeed. A game's lock always comes before these locks, as when a host [invites](../../quizzes/docs/architecture.md) a follower. SQLite ignores row locks, so this is tested on [PostgreSQL](../../../docs/testing.md).

- Following creates the [notification](../../notifications/docs/architecture.md) in the same transaction.
- Opening a private profile accepts all waiting requests.
- Blocking deletes follows, requests and lobby invites between the two. It reaches invites through `user.quiz_game_invites`, because this app must not import `quizzes`.
- A block does not change games: both people can still join the same one.

## Component relationships

```text
members/apis -> members/{services,selectors} -> profiles, notifications/services
members/apis -> quizzes/profile_selectors (quizzes on a profile)
quizzes, notifications, profiles -> members/selectors
```

The tags of a quiz on a profile have `id`, `name`, `kind` and `colour`. The site takes the colour of the row from them.

## Limits

`member_search` 60 a minute, `member_follow` 60 an hour, `profile_report` 10 an hour, for each user.
