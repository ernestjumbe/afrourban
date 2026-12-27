# TASK 6.0: Proof, shared docs and release notes — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 6)
**Date:** 2026-12-26

**Status:** Completed. Built, not released.

## Before release

1. **The site owner approves both texts below**, and staff publish them in `/cms/`. A new Terms version makes every member accept again at their next visit.
2. **The site owner checks the age of consent.** Some countries ask for a parent's consent above the age of 13. In the EU each country sets it, from 13 to 16. The site has one limit, 13, and no parental consent.
3. **`createsuperuser` now needs a username.** Local setups that create one on start need `DJANGO_SUPERUSER_USERNAME` in `infra/env/.env.local`.
4. **Know what a rollback does.** The previous release works on the new database and can register people. It cannot delete an account that follows, is followed, or has other rows in the new tables. Such an account's purge fails until the release goes forward again. People registered by the previous release have no date of birth, so they are private until they add one.

## What was checked

- **Browser test** `member-profiles.spec.ts`: ask to follow, accept, invite, play, quiz on the profile, block. Also a member under 18, and the login prompts. The other browser specs pass too, with and without Django.
- **Nobody is signed out.** One person used four tabs on two copies of the frontend for a minute, with logins that had to be renewed after 10 seconds: 31 page visits, 5 renewals, 1,009 requests for the count, and no sign-out. 242 of those requests came with an expired login, and none renewed it.
- **Previous release on the new database**, with its real code: registering works, and deleting a member with follows is refused by the database.
- By hand: both themes, keyboard only, a phone and 320 pixels, and a name of 100 characters.

## Speed

Measured on a MacBook (M3 Pro, 11 cores). Django ran in Docker with production's 3 workers, on PostgreSQL 17, with a production build of the frontend. The database had 5,022 members, 103,514 follows, 51,016 notifications and 101,008 attempts.

| What | 95% faster than | Target |
|---|---|---|
| Count, 500 tabs in 30 seconds (twice the real rate) | 28 ms | 200 ms |
| Count, 500 tabs in 5 seconds | 25 ms | 200 ms |
| Profile page with 1,000 attempts | 74 ms | 500 ms |

**All 500 within one second is slower:** 95% took up to 1.35 seconds, and none failed. Tabs do not do this by themselves, because each has its own minute.

The production server is smaller, so repeat this on a copy of production before a large launch. With [autocannon](https://github.com/mcollina/autocannon) and the session cookie of a signed-in member, at the rate of 500 tabs:

```bash
npx autocannon --overallRate 9 --connections 9 --duration 60 --renderStatusCodes --headers "Cookie: $SESSION_COOKIE" https://<copy>/api/notifications/count
```

Then the same for `/members/<username>` with `--connections 1 --overallRate 1`. A `204` means the login has expired: take a new cookie.

## Draft for the privacy policy (FR-53)

Not published. For the site owner to change and approve.

> **Your profile.** Every member has a profile page. Anyone signed in can find your name, username and picture. If your profile is public, they can also see your bio. You choose whether others see the quizzes you have played, whom you follow and who follows you. All of these are off until you turn them on. If your profile is private, only followers you have accepted see your bio and the parts you turn on. When you play a quiz with others, everyone in that game sees your name and score.
>
> **Your date of birth.** We ask for it to check that you are at least 13, and to keep the profiles of members under 18 private. We never show it, or your age, to other members.
>
> **Following, invites and notifications.** We store whom you follow, who follows you, requests to follow, and invites to games. We use them to show you notifications on the site. Notifications are deleted after 90 days.
>
> **Blocking and reporting.** We store whom you have blocked until you unblock them or one of the accounts is deleted. We do not tell them. If you report a profile, our staff see your report, your name, and the profile's name, username, bio and picture as they were. We do not tell the person you reported. We keep a report until the reported account is deleted.
>
> **When you delete your account,** your profile, follows, blocks, invites and notifications are deleted with it. A report you made about someone else is kept without your name.

## Draft for the Terms (FR-60)

Not published. For the site owner to change and approve.

> **Your age.** You must be at least 13 years old to have an account. If the law where you live asks for a higher age, or for a parent's consent, that applies too. You must give your real date of birth. We may close an account that belongs to someone under 13.
