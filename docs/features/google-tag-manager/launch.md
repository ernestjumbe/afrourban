# Google Tag Manager and the cookie banner

The site can load one Google Tag Manager container. It belongs to AfroUrban's own Tag Manager account and is not shared with any other project. The cookie banner comes with it: without a container ID there is nothing to consent to, so there is no banner and nothing from Google loads.

## How it works

- [tag-manager.tsx](../../../frontend/src/components/tag-manager.tsx) shows the banner. **The container loads only after the visitor accepts** analytics, marketing or both, and on later visits as long as they have not changed their mind.
- The banner is [Silktide Consent Manager](../../../frontend/src/vendor/silktide/README.md), served by our own site and unchanged. Texts and types of cookies are in [cookie-consent.ts](../../../frontend/src/lib/cookie-consent.ts), the design in [consent.css](../../../frontend/src/app/styles/consent.css).
- The choice is kept in the visitor's browser (`localStorage`, keys starting with `stcm.`), not in their account.
- "Cookie settings" in the footer opens the choice again. Switching something off that was on loads the page again, which stops the tags. Our own tags also check for a refusal before they send anything, so nothing goes out while the page loads again or from another open tab. Cookies that Google already set stay until they expire, and the random number that PostHog keeps in the browser stays, unused.
- There are two switches, both off at first. The container always loads as a whole, so each tag in it must follow its own switch:

| Switch | Google consent mode |
| --- | --- |
| Analytics | `analytics_storage` |
| Marketing | `ad_storage`, `ad_user_data`, `ad_personalization` |

- **Members under 15 are never offered analytics,** and neither are members without a date of birth. In Denmark, people can consent to online services themselves from that age. As they get no marketing either, they see no banner, and "Cookie settings" explains why. If analytics was accepted in the same browser before they logged in, it is switched off, and it stays off after they log out until someone turns it on again.
- **Members under 18 are never offered marketing,** and neither are members without a date of birth. If marketing was accepted in the same browser before they logged in, it is switched off, and it stays off after they log out until someone turns it on again. The banner waits until it knows who is logged in.
- Django puts the age into the access token and works it out again on every refresh. The Next.js server turns it into yes or no (`session.user.isAdult` and `session.user.mayChooseAnalytics`), so the browser never gets the age. A new date of birth, or a 15th or 18th birthday, counts from the next refresh, within the life of an access token.
- **Nothing loads when the visitor arrives with a one-time token** in the address: password reset, email verification and keeping an account. Tags send the address to Google. It starts again at the next full page load, so visits that begin from these emails are partly missing.
- There is no `<noscript>` frame, because it could not follow these rules.

## Turn it on

1. **Done.** AfroUrban's container is `GTM-KC7L74CC`. On 29 December 2026 its published version had no tags yet. Google Analytics, PostHog and Sentry are in the Default Workspace, tested in Preview and not published.
2. In the CMS, publish [version 1.1 of the Cookie Policy and the Privacy Policy](legal-texts-1.1.md). Version 1.0, published on 30 December 2026, says that the site uses no analytics.
3. Set `gtm_container_id = "GTM-KC7L74CC"` in `infra/terraform/production.tfvars` and apply. This creates the repository variable `NEXT_PUBLIC_GTM_ID`.
4. Publish the container in Tag Manager. Until then, visitors who accept get a container without tags.
5. Release a **new commit** with a `v*` tag. The ID is built into the image, and a commit's image is never built twice.

To try it locally, set `NEXT_PUBLIC_GTM_ID` in `infra/env/.env.local` and run `task up`.

To turn it off, empty the setting, apply, and release a new commit. To stop tags at once, pause them in Tag Manager and publish.

## Adding tags

- Use the normal "All Pages" trigger. Google's own tags follow the two switches by themselves. Do not use the "Google tag" for Analytics: [here is why](analytics.md).
- **Give every other tag a consent requirement** in Tag Manager (Advanced settings, Consent settings, "Require additional consent"): `analytics_storage` for analytics, and all three ad settings for ads (a Meta or TikTok pixel, for example). Without it, an ad tag also runs for people who accepted only analytics.
- Of visitors who are not logged in we do not know the age, so some who accept marketing can be under 18, and some who accept analytics under 15. Check what applies to your ads.
- Errors in the browser go to Sentry through a tag too: [sentry.md](sentry.md). Visits go to Google Analytics and PostHog the same way: [analytics.md](analytics.md) and [posthog.md](posthog.md).
- Page addresses can hold usernames (`/members/…`), search words (`/search?q=…`), game codes (`/quizzes/games/…`), and numbers that belong to one member (`/quizzes/attempts/…`, and the edit pages of events and Brand Spaces). Our own tags remove them. Any other tag must do so too, before it is published.

## Cookie Policy text to publish

A draft without a legal review. Name the tools you really use, and how long their cookies last. The times come from the settings in [How long each service keeps data](#how-long-each-service-keeps-data).

> **Essential**
>
> We use an encrypted cookie to keep you logged in. In your browser we also remember your light or dark theme and your cookie choice. The login cookie lasts until 24 hours after you last used the site. Your theme and your choice stay until you delete them. The site does not work without the login cookie, so you cannot switch these off.
>
> **Analytics**
>
> If you are logged in and under 15, this is always off. If you accept, we use Google Tag Manager and Google Analytics to see how people use AfroUrban. Google then receives the kind of pages you visit, how long you stay, the site you came from and details about your device. It works out roughly where you are from your IP address, and sets cookies that last up to two years. Google deletes the details of a visit after about 2 months, and what belongs to the number in your cookie about 14 months after your last visit. Totals, such as the number of visits in a month, are kept longer. We use PostHog for the same purpose. It receives the kind of pages you visit, how long you stay, and details about your device and the site you came from. It also works out roughly where you are, such as your country, town and postcode, and keeps that with the visit, but not the IP address itself. It sets no cookies, but keeps a random number in your browser to recognise it on your next visit, until you delete it. PostHog keeps the details of a visit for one year, and deletes them some time after that. It does not learn who you are on AfroUrban. We also use Sentry to find errors on the site. When something goes wrong, Sentry receives the error, the kind of page and details about your browser. It does not keep your IP address or where you are, sets no cookies, and deletes the report after 90 days at most.
>
> **Marketing**
>
> If you accept, Google and the other ad services we use can see what you do on AfroUrban, measure our ads and choose ads for you, here and on other sites. They set cookies for this. If you are logged in and under 18, this is always off.
>
> Nothing is loaded from any of these companies before you accept.
>
> **Changing your mind**
>
> Choose "Cookie settings" at the bottom of any page. What is already in your browser stays there until it expires or you delete it, but we no longer use it.

## How long each service keeps data

Checked on 29 December 2026. The cookie text and the [Privacy Policy text](../quizzes-only-launch/launch.md#privacy-policy) promise these times. **Before you change a setting or a plan, change both texts.**

| Service | How long | Where it comes from |
| --- | --- | --- |
| Google Analytics, details of visits | 2 months | Admin, Data retention, "Event data" |
| Google Analytics, what belongs to a cookie number | 14 months after the last visit | The same page, "User data", with "Reset on new user activity" on |
| Google Analytics, totals in standard reports | No end date | [Google](https://support.google.com/analytics/answer/7667196?hl=en): the setting does not cover them |
| PostHog | 1 year | The free plan. A paid plan starts at [2 years](https://posthog.com/blog/events-data-retention-update) |
| Sentry, browser and servers | 90 days during the trial, 30 days on the free Developer plan | [The plan](https://docs.sentry.io/security-legal-pii/security/data-retention-periods/). The trial ends on 12 January 2027. Reports keep the time they arrived with |

- Google deletes once a month, so data can stay a few weeks longer. PostHog deletes in batches and names no date.
- For less data about one browser, set "User data" to 2 months as well, and change the 14 months in both texts.
- The texts say "90 days at most" for Sentry. That stays true on the free, Team and Business plans.
- Ad services are not in this table. Add each one, with its times, before its tag is published.
