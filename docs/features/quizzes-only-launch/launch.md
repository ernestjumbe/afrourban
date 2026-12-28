# Launching with quizzes only

Events and Brand Spaces are built but switched off. People can use quizzes (alone and live with others), member profiles, following, notifications and search for quizzes and people. No data is deleted.

## What "off" means

| Part | While off |
| --- | --- |
| Pages | `/events`, `/brand-spaces`, `/account/events`, `/account/hosting`, `/account/brand-spaces` and everything below them answer 404 |
| Share images | None for these pages |
| Menus, homepage, search, account and texts | Do not mention them. Search has only words, and ignores a place, date or type in an old link |
| API | `/api/v1/events/`, `/api/v1/places/` and `/api/v1/organizations/` do not exist and are not in the schema |
| Notifications | News about events is hidden and not counted |
| Picture uploads | Event covers and Brand Space logos and covers are refused |
| Django admin | Unchanged: staff can still see and edit events and Brand Spaces |

**One exception:** the owner of a Brand Space can still delete it, on `/settings/account` and with `DELETE /api/v1/organizations/{id}/`. It blocks the deletion of their account, so without this they could not leave.

## The switch

There is one switch for both features, in two places. Both are off unless they are set to `true`:

- Django: `EVENTS_AND_BRAND_SPACES_ENABLED`, in [base.py](../../../backend/config/settings/base.py). Read when Django starts.
- Next.js: `NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED`, in [features.ts](../../../frontend/src/lib/features.ts). Read when the frontend is **built**.

**To work on the features locally,** put both in `infra/env/.env.local` and run `task up` again.

**To open them in production,** change both defaults in the code and release that with a `v*` tag, so that both sides change together. Production does not pass on these variables: they are not in `infra/swarm/env/backend.keys`, and the image build does not set the frontend's. Before that, publish legal texts that cover them ([addresses](../address-search/launch.md#4-publish-the-privacy-text), [bookmarks](../event-bookmarks/design.md)).

Automated tests of the two features run with the switch on. [test_quizzes_only.py](../../../backend/tests/test_quizzes_only.py) and [quizzes-only.test.tsx](../../../frontend/tests/unit/lib/quizzes-only.test.tsx) test it off. Playwright uses the variable from its own environment and skips the specs of both features while it is off.

## Legal texts to publish

**Only the maintainer can do this.** The published pages are in the CMS at `/cms/`, not in the code. A release does not change them. The texts below have not had a legal review.

On all three pages, remove everything about events, Brand Spaces, bookmarks, hosting and address search. Geoapify gets no data while the features are off.

Give the Terms a **new version label**. Everyone who already has an account must then accept them at their next visit. The Cookie Policy needs no new text for this.

Fill in what only you know before publishing: who runs AfroUrban, a contact address, and which law applies.

### Terms of Service

> **About these terms**
>
> These terms apply when you create an AfroUrban account or play a quiz on the site.
>
> **Your account**
>
> You must be at least 13 years old to have an account. If the law where you live asks for a higher age, or for a parent's consent, that applies too. You must give your real date of birth. We may close an account that belongs to someone under 13.
>
> Keep your sign-in details private. You are responsible for what happens under your account. Choose a username that does not impersonate anyone.
>
> **Quizzes and your profile**
>
> Play fairly, and be kind to the people you play with. You keep ownership of what you add to your profile, and you give AfroUrban permission to show it on the site. We can remove names, pictures and texts that break these terms.
>
> **Ending your account**
>
> You can delete your account at any time from your settings. We remove it after 30 days, and until then you can change your mind.

### Privacy Policy

> **What we collect**
>
> Your email address, username, date of birth and profile details, the quizzes you play with your answers and scores, whom you follow and block, and the games you are invited to.
>
> **Your profile**
>
> Every member has a profile page. Anyone signed in can find your name, username and picture. If your profile is public, they can also see your bio. You choose whether others see the quizzes you have played, whom you follow and who follows you. All of these are off until you turn them on. If your profile is private, only followers you have accepted see your bio and the parts you turn on.
>
> **Playing with others**
>
> When you play a quiz with others, everyone in that game sees your name and score.
>
> **Your date of birth**
>
> We ask for it to check that you are at least 13, and to keep the profiles of members under 18 private. We never show it, or your age, to other members.
>
> **Following, invites and notifications**
>
> We store whom you follow, who follows you, requests to follow, and invites to games. We use them to show you notifications on the site. Notifications are deleted after 90 days.
>
> **Blocking and reporting**
>
> We store whom you have blocked until you unblock them or one of the accounts is deleted. We do not tell them. If you report a profile, our staff see your report, your name, and the profile's name, username, bio and picture as they were. We do not tell the person you reported. We keep a report until the reported account is deleted.
>
> **Pictures**
>
> When you add a picture to your profile, we make two smaller copies and delete the file you sent. The copies do not contain the details that cameras add, such as where a photo was taken. Pictures are stored with DigitalOcean, our hosting company. Anyone who has the address of a picture can open it.
>
> When you replace or remove a picture, it is no longer shown on our pages. We delete it after 7 days. If someone reports your profile picture, we keep that picture until our staff have dealt with the report, even if you replace it or delete your account. If you do not finish adding a picture, we delete the file within about two days.
>
> **Emails**
>
> We send emails about your account, such as to confirm your address, reset your password or cancel a deletion.
>
> **When you delete your account**
>
> We remove your account 30 days after you ask, and until then you can change your mind. Your profile, quiz history, follows, blocks, invites and notifications are deleted with it, and your pictures within about a day. In games you played with others, your place in the ranking stays, without your name. A report you made about someone else is kept without your name.

The profile, following, reporting and picture texts come from the [member profiles](../../tasks/TASK-6.0-MEMBER-PROFILES-CLOSEOUT-COMPLETION-SUMMARY.md) and [image uploads](../image-uploads/launch.md) drafts, without events and Brand Spaces.

The sample pages for local development ([seeds.py](../../../backend/apps/legal/seeds.py)) have a shorter version of the same. `task seed` brings older sample pages up to date and leaves any other text alone.

## Before release

- Publish the legal texts above.
- If production already has Brand Spaces or events, tell their owners: they can no longer see or edit them.
