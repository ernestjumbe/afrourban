# PostHog

PostHog shows which pages people visit, where they come from and how long they stay. AfroUrban needs its own PostHog account, with data kept in the EU. **Never use the accounts of another project.**

It is not in the site's code: [posthog-tag.html](posthog-tag.html) is a tag in Google Tag Manager, so it follows the [cookie banner](launch.md). **Visitors who did not accept analytics are not counted,** nor are visits that begin with a one-time token. The numbers are lower than the real ones: use them to compare, not to count everyone.

## What it does

- It sends a visit for every page, also when Next.js changes the page without loading it again, and how far down and how long someone read. Campaign names in an address (`utm_source` and so on) are kept.
- Nobody gets a profile and nothing ties a visit to an account. PostHog keeps a random number in the browser (`localStorage`, a key starting with `ph_`) to see that someone came back. It sets no cookies.
- PostHog keeps visits for one year on the free plan. The legal texts promise this: see the [launch guide](launch.md#how-long-each-service-keeps-data) before you change plan.
- Before a visit leaves the browser, the tag takes out usernames, game codes, numbers of quiz attempts, email addresses, page titles, and everything after `?` or `#` in an address. Search words are never sent.
- **Clicks, replays, heatmaps, surveys and feature flags are off.** Members can be 13 years old; clicks hold the text that was clicked, and a replay records what people do. The tag never asks PostHog for settings, so a switch in PostHog cannot turn them on. Errors go to [Sentry](sentry.md).
- PostHog sees the IP address of every request, and works out a rough place from it: country, region, city, postcode and coordinates, which can be many kilometres off. It stores that place with the visit. Step 2 below stops it from storing the address itself.
- The version is fixed and checked by the browser. Our tests check the file here, not what is in Tag Manager, so change the file first and paste it again.

## Turn it on

Steps 1 to 6 were done on 29 December 2026. The tag is in the Default Workspace and is not published.

1. **Done.** AfroUrban has its own organization in the **EU** region, "Afrourban", with one project, "AfroUrban" (ID 402009).
2. **Done.** In the project's settings, "Discard client IP data" is on. Session replay, autocapture, heatmaps, web vitals, console logs and performance capture are off. The tag does not depend on these switches, but leave them like this.
3. **Done.** The **project token** (`phc_…`) is in `TOKEN` in [posthog-tag.html](posthog-tag.html). It is public. Never use a personal API key (`phx_…`) here. Without a token the tag does nothing.
4. **Done.** Tag Manager: Tags, New, **Custom HTML**. Paste the whole file. Leave "Support document.write" off.
5. **Done.** Advanced settings, Consent settings: "Require additional consent for tag to fire", `analytics_storage`.
6. **Done.** Trigger: **All Pages**, once per page. Name it "PostHog" and try it in Preview: a `$pageview` should appear under Activity in PostHog. It can take five minutes, and PostHog waits until the Preview window is visible.
7. Publish "Visits, errors and approximate location" from the [Privacy Policy text](../quizzes-only-launch/launch.md#privacy-policy) in the CMS, publish the cookie text in [launch.md](launch.md), and then publish the container.

Visits from any address other than `afrourban.co` carry `environment: development`. Filter on `environment` = `production` in PostHog.

To stop it, pause the tag and publish.

## Update the version

Change `VERSION` in the tag, and `INTEGRITY` to `sha384-` and the result of:

```bash
curl -fsSL https://eu-assets.i.posthog.com/static/VERSION/array.js | openssl dgst -sha384 -binary | openssl base64 -A
```
