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

On all three pages, remove everything about events, Brand Spaces, event bookmarks, hosting and address search. Bookmarks of quizzes stay in. Geoapify gets no data while the features are off.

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
> Your email address, username, date of birth and profile details, the quizzes you play with your answers and scores, the quizzes you bookmark, whom you follow and block, and the games you are invited to.
>
> **Your profile**
>
> Every member has a profile page. Anyone signed in can find your name, username and picture. If your profile is public, they can also see your bio. You choose whether others see the quizzes you have played, whom you follow and who follows you. All of these are off until you turn them on. If your profile is private, only followers you have accepted see your bio and the parts you turn on.
>
> **Playing with others**
>
> When you play a quiz with others, everyone in that game sees your name and score.
>
> **Quizzes you bookmark**
>
> When you bookmark a quiz, we save that you did, so that we can show you your list. Other members cannot see it. You can remove a bookmark at any time. If you delete your account, your bookmarks are deleted with it, after the 30 days in which you can still cancel.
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
> **Visits, errors and approximate location**
>
> Nothing in your browser is sent to Google, PostHog or Sentry until you accept it in the cookie banner. You can change your choice at any time with "Cookie settings" at the bottom of any page.
>
> If you are logged in and under 15, or we do not have your date of birth, analytics is always off.
>
> *Google.* If you accept analytics cookies, we use Google Tag Manager and Google Analytics to see how people use AfroUrban. Google receives the kind of pages you visit, how long you stay, the site you came from, and details about your device. We take out usernames, game codes and the words you searched for first. Google works out roughly where you are from your IP address, and it sets cookies that last up to two years. If you accept marketing cookies, Google also uses what you do here to measure our ads and choose ads for you. If you are logged in and under 18, marketing is always off. Google may handle this information outside the EU, also in the United States. Google deletes the details of a visit after about 2 months, and what belongs to the number in your cookie about 14 months after your last visit. Totals, such as the number of visits in a month, are kept longer and do not show single visitors.
>
> *PostHog.* If you accept analytics cookies, we also use PostHog to see how people use AfroUrban. It receives the kind of pages you visit, how long you stay, the site you came from, and details about your device and browser. It also works out roughly where you are from your IP address: your country, region, town and postcode, and coordinates that can be many kilometres off. PostHog keeps that place with the visit, but not the IP address itself.
>
> PostHog does not learn who you are on AfroUrban. It gets no names, usernames or search words. It keeps a random number in your browser to recognise it on your next visit. The information is stored in the EU. PostHog keeps it for one year, and deletes it some time after that.
>
> *Sentry.* We use Sentry to find and fix errors. If you accept analytics cookies and something goes wrong in your browser, Sentry receives the error, the kind of page, and details about your browser. It sees your IP address when it receives the report, but does not keep the address or where you are. We take out usernames, game codes and email addresses first. When something goes wrong on our servers, we send Sentry a report whatever you chose, because we need it to keep the site working. We leave out passwords and who was logged in, but a report can still hold some information about what you were doing. The information is stored in the EU and deleted after 90 days at most.
>
> **When you delete your account**
>
> We remove your account 30 days after you ask, and until then you can change your mind. Your profile, quiz history, bookmarks, follows, blocks, invites and notifications are deleted with it, and your pictures within about a day. In games you played with others, your place in the ranking stays, without your name. What Google, PostHog and Sentry received is not tied to your account, so it is not deleted with it, but after the times above. A report you made about someone else is kept without your name.

"Visits, errors and approximate location" describes [Google Tag Manager](../google-tag-manager/launch.md), [Google Analytics](../google-tag-manager/analytics.md), [PostHog](../google-tag-manager/posthog.md) and [Sentry](../google-tag-manager/sentry.md). It must be published before the container is:

- If you publish this page while Tag Manager is still off, keep only the part about errors on our servers, and only if the server's Sentry is on.
- It says how long Google, PostHog and Sentry keep data. [These are the settings behind it](../google-tag-manager/launch.md#how-long-each-service-keeps-data).
- Name only the tools you use. The text expects Google Analytics and Google's ads; add any other ad service.
- It says that Google gets no usernames or search words. That is true for our Analytics tag. Before you add an ad tag, check what it sends, and change the text if needed.

"Quizzes you bookmark" comes from the [quiz bookmarks design](../quiz-bookmarks/design.md) and must be published before the release that has them.

The profile, following, reporting and picture texts come from the [member profiles](../../tasks/TASK-6.0-MEMBER-PROFILES-CLOSEOUT-COMPLETION-SUMMARY.md) and [image uploads](../image-uploads/launch.md) drafts, without events and Brand Spaces.

The sample pages for local development ([seeds.py](../../../backend/apps/legal/seeds.py)) have a shorter version of the same. `task seed` brings older sample pages up to date and leaves any other text alone.

## Before release

- Publish the legal texts above.
- If production already has Brand Spaces or events, tell their owners: they can no longer see or edit them.
