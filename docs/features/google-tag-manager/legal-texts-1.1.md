# Cookie and Privacy Policy, version 1.1

Changes to the pages published on 30 December 2026 (version 1.0), needed before the cookie banner and Google Tag Manager go live. Published on 30 December 2026, without a legal review.

On both pages, set **Version** to `1.1` and **Effective date** to the day you publish. Sections that are not named here stay as they are. The Terms do not change.

The text describes the three tags in the container today: Google Analytics, PostHog and Sentry in the browser. There are no ad tags, and error reports from our servers are off. If either changes, change the text first.

## Cookie Policy

### 1. Section "What we keep in your browser" (`essential`): two changes

Change the first sentence to "The site needs these to work:". The old one, "We use only what the site needs to work", is no longer true.

After "Light or dark theme", add:

> **Your cookie choice.** Your browser remembers what you chose in the cookie banner until you delete it.

### 2. Section "Analytics and ads" (`analytics-and-ads`): replace with three sections

**Section 1.** Anchor `analytics`, title "Analytics, only if you accept"

> If you accept analytics, we use these tools to see how people use AfroUrban and what goes wrong. None of them is loaded before you accept.
>
> - **Google Tag Manager** loads the other tools. Google sees your IP address when it does.
> - **Google Analytics** counts visits. It sets two cookies, `_ga` and `_ga_7DSB0CJF80`, which last up to two years.
> - **PostHog** also counts visits. It sets no cookies, but keeps a random number in your browser, under a name that starts with `ph_`, to recognise the browser on your next visit. It stays until you delete it.
> - **Sentry** tells us about errors on the page. It keeps nothing in your browser.
>
> Our Privacy Policy explains what each of them receives and how long they keep it.
>
> If you are logged in and under 15, or we do not have your date of birth, analytics is always off.

**Section 2.** Anchor `marketing`, title "Marketing, only if you accept"

> We use no ad services today, so there are no marketing cookies. If you accept marketing, Google Tag Manager is loaded, but it loads no ad tools. Before we start to use any, we name them here and ask you again.
>
> If you are logged in and under 18, or we do not have your date of birth, marketing is always off.

**Section 3.** Anchor `changing-your-mind`, title "Changing your mind"

> Choose "Cookie settings" at the bottom of any page. You can switch analytics and marketing on or off there at any time. Saying no does not limit what you can do on AfroUrban.
>
> When you switch something off, we stop using it. What is already in your browser stays there until it expires or you delete it.

## Privacy Policy

### 1. Section "Why we may use it" (`why`): add one item to the list

> **To see how people use the site and find errors in it,** but only if you accept analytics in the cookie banner. This is your consent. You can take it back at any time with "Cookie settings" at the bottom of any page. What happened before then stays lawful.

### 2. Section "Your date of birth" (`date-of-birth`): change the first sentence

> We ask for it to check that you are at least 13, to keep the profiles of members under 18 private, and to decide whether we may ask you about analytics (from 15) and marketing (from 18).

### 3. New section, after "Emails"

Anchor `visits-and-errors`, title "Visits, errors and approximate location"

> Your browser sends nothing to Google, PostHog or Sentry until you accept it in the cookie banner. If you accept analytics, we use the three tools below. Before anything is sent to them, we take usernames, game codes, email addresses and search words out of the page addresses. None of them is told who you are on AfroUrban.
>
> If you are logged in and under 15, or we do not have your date of birth, analytics is always off, and none of these tools is loaded.
>
> **Google Analytics,** loaded with Google Tag Manager, receives the kind of pages you visit, how long you stay, the site you came from and details about your device. Google works out roughly where you are from your IP address. It recognises your browser by a number in a cookie. Google deletes the details of a visit after about 2 months, and what belongs to the number in your cookie about 14 months after your last visit. Totals, such as the number of visits in a month, are kept longer and do not show single visitors. We have switched off Google's use of these visits for ads.
>
> **PostHog** receives the kind of pages you visit, how long you stay and how far down you read, the site you came from and details about your device. It works out roughly where you are from your IP address: country, region, town, postcode and coordinates, which can be many kilometres off. It keeps that place with the visit, but not the IP address. It recognises your browser by a random number. PostHog stores this in the EU for one year, and deletes it some time after that.
>
> **Sentry** receives a report when something goes wrong on a page: the error, the kind of page and details about your browser. It sees your IP address when the report arrives, but does not keep it or where you are. Sentry stores reports in the EU and deletes them after 90 days at most.
>
> We use no ad services today.

### 4. Section "Companies that help us" (`who-helps-us`): add to the list

> - **Google** counts visits with Google Analytics, only if you accept. It can handle this data outside the EU, also in the United States.
> - **PostHog** counts visits, only if you accept. The data is stored in the EU.
> - **Sentry** receives reports of errors on our pages, only if you accept. The data is stored in the EU.

### 5. Section "How long we keep it" (`how-long`): add at the end

> How long Google, PostHog and Sentry keep data is under "Visits, errors and approximate location".

### 6. Section "When you delete your account" (`deleting-your-account`): add at the end

> What Google, PostHog and Sentry received is not tied to your account, so it is not deleted with it, but after the times given above.

## Check before you publish

- **The release with the age limit.** The texts say that analytics is off for members under 15. That is true once the release with `mayChooseAnalytics` is live.
- **Visitors who are not logged in.** We do not know their age, so the banner also asks people under 15 who have no account or are logged out. Ask a lawyer whether that is enough.
- **"We tell you before it takes effect".** Version 1.0 of the Privacy Policy promises this for important changes. If anyone besides you has an account already, tell them before the release.
- **Google's own use of the data.** "Companies that help us" says that companies may use data only to provide their service. In Google Analytics, under Admin, Account details, check that the data sharing settings are off and that the data processing terms are accepted.
- **The other two agreements.** Check that you have accepted the data processing agreements of PostHog and Sentry.
