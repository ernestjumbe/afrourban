# Google Analytics

Google Analytics shows how many people visit, which pages they open and which campaigns bring them. AfroUrban has its own property, with the measurement ID `G-7DSB0CJF80`. **Never use the property of another project.**

It is not in the site's code: [analytics-tag.html](analytics-tag.html) is a tag in Google Tag Manager, so it follows the [cookie banner](launch.md). **Visitors who did not accept analytics are not counted,** nor are visits that begin with a one-time token.

## What it does

- It sends a visit for every page, also when Next.js changes the page without loading it again, and how long someone stayed. Campaign names in an address (`utm_source` and so on) are kept.
- Before a visit leaves the browser, the tag takes out usernames, game codes, numbers of quiz attempts, email addresses, and everything else after `?` or `#`. The page title becomes the cleaned path, because titles hold names of members.
- Google Signals and ad personalisation are off, whatever the visitor chose for marketing. Ads need their own tags.
- Analytics sets two cookies, `_ga` and `_ga_7DSB0CJF80`, for up to two years.
- Google keeps details of visits for 2 months, and what belongs to a cookie number for 14 months after the last visit. The legal texts promise this: see the [launch guide](launch.md#how-long-each-service-keeps-data) before you change it.

## Do not use Tag Manager's own "Google tag"

It is the usual way, but it would send usernames and search words. On 29 December 2026 we tried Google's script with this property: it starts by itself with the real address and title, ignores the ones we set, and "Enhanced measurement" sends the real address again at every page change.

So the tag uses Google's own switch to stop a property (`ga-disable-G-7DSB0CJF80`). The switch is on all the time, except for the moment in which the tag sends a cleaned visit, or Analytics sends the time spent on a page. Because of this:

- **"Enhanced measurement" has no effect:** no scrolling, clicks on links, searches, forms or videos. A switch in Analytics cannot turn them on.
- Google's script has no fixed version, so Google can change how it works. Look at the addresses in Analytics now and then: there should be `/members/[username]`, never a real username.

## Turn it on

Steps 1 to 5 were done on 29 December 2026. The tag is in the Default Workspace and is not published.

1. **Done.** Tag Manager, container `GTM-KC7L74CC`: Tags, New, **Custom HTML**. Paste the whole file. Leave "Support document.write" off.
2. **Done.** Advanced settings, Consent settings: "Require additional consent for tag to fire", `analytics_storage`.
3. **Done.** Trigger: **All Pages**, once per page. Name it "Google Analytics". Tag Manager warns about gtag commands in custom HTML. That is fine here: the tag does not use Tag Manager's data layer.
4. **Done.** Try it in Preview with `https://localhost:3443`. A `page_view` should appear in Analytics under Admin, DebugView. Preview only connects if analytics was already accepted in that browser: accept it in the banner, and then start Preview again. Do not start on `/login` while logged in, because it redirects.
5. **Done.** Analytics, Admin, Data filters: "Internal Traffic" is active. The tag marks visits from any address other than `afrourban.co` and its subdomains as internal, and Analytics throws them away for good. To test the tag on your computer again, set the filter to "Testing" first and back to "Active" afterwards.
6. Publish the [cookie text](launch.md#cookie-policy-text-to-publish) and the [Privacy Policy text](../quizzes-only-launch/launch.md#privacy-policy), and then the container.

To stop it, pause the tag and publish.
