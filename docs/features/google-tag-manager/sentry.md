# Sentry

AfroUrban has its own Sentry organization, `afrourban`, with data kept in the EU. It is not shared with any other project.

| Project | Reports errors of | Turned on by |
| --- | --- | --- |
| `afrourban-backend` | Django and Celery ([sentry.py](../../../backend/config/sentry.py)) | the secret `SENTRY_DSN` |
| `afrourban-frontend` | the Next.js server ([instrumentation.ts](../../../frontend/src/instrumentation.ts)) | the secret `SENTRY_FRONTEND_DSN` |
| `afrourban-browser` | the pages in the visitor's browser ([sentry-tag.html](sentry-tag.html)) | a tag in Google Tag Manager |

The browser has its own project because its DSN is public. The server DSNs stay secret, and false reports sent with the public one do not mix with the server's errors.

## What the browser part does

- It is not in the site's code. Tag Manager loads it, so it follows the [cookie banner](launch.md): **no errors are reported from visitors who did not accept analytics,** nor after arriving with a one-time token. Errors before the tag has loaded are missing too. Use it to find problems, not to count them.
- It reports errors only. There is no tracing, no session replay and no visit count: members can be 13 years old, and a replay would record what they do.
- Sentry keeps reports for 90 days at most. The legal texts promise this: see the [launch guide](launch.md#how-long-each-service-keeps-data).
- Before a report leaves the browser, the tag takes out usernames, game codes, numbers of quiz attempts, email addresses, and everything after `?` or `#` in an address. It never sends clicks, console messages, cookies or who is logged in, and tells Sentry not to store the IP address.
- Sentry works out a rough place (city and country) from the connection, but does not store it. All three projects have two rules for this, in the project's settings under Security & Privacy, Advanced Data Scrubbing: remove anything from `$user.geo.**` and from `contexts.culture.timezone`, since a time zone such as `Europe/Copenhagen` names a city too. A new project needs both rules. Checked with a test error from a browser on 29 December 2026. Reports from before that day still hold the place.
- The Sentry version is fixed and checked by the browser. Our tests check the file here, not what is in Tag Manager, so change the file first and paste it again.

## Turn it on

The server parts:

1. Put `SENTRY_DSN` and `SENTRY_FRONTEND_DSN` in `infra/terraform/production.secrets.tfvars` (Sentry: project settings, Client Keys) and apply. `SENTRY_ENVIRONMENT` and the release are set already. Tracing is off unless `SENTRY_TRACES_SAMPLE_RATE` is set.
2. Deploy.

The browser part, once the [container](launch.md) works. Steps 1 to 3 and 5 were done on 29 December 2026. The tag is in the Default Workspace and is not published.

1. **Done.** Tag Manager: Tags, New, **Custom HTML**. Paste all of [sentry-tag.html](sentry-tag.html). Leave "Support document.write" off.
2. **Done.** Advanced settings, Consent settings: "Require additional consent for tag to fire", `analytics_storage`.
3. **Done.** Trigger: **All Pages**. Name it "Sentry" and try it in Preview.
4. Publish "Visits, errors and approximate location" from the [Privacy Policy text](../quizzes-only-launch/launch.md#privacy-policy) in the CMS, publish the cookie text in [launch.md](launch.md), and then publish the container.
5. **Done.** In Sentry, Allowed Domains of `afrourban-browser` is `afrourban.co`, so errors from your own computer are refused. Sentry still answers 200 for a refused error. To test the tag locally, add `localhost` for a while. A change can take a few minutes to work everywhere. If the site gets another address, add it here too, or its errors are lost.

To stop it, pause the tag and publish.

## Update the Sentry version

Change `VERSION` in the tag, and `INTEGRITY` to `sha384-` and the result of:

```bash
curl -fsSL https://browser.sentry-cdn.com/VERSION/bundle.min.js | openssl dgst -sha384 -binary | openssl base64 -A
```

Then check in a browser that a report shows our own files and code lines: this file does not know Next.js's name for the source map IDs (`_debugIds`), so the tag passes them on. Also check that a report holds no clicks and no console messages. In version 11 console messages come from a part of their own (`Console`), which the tag has to switch off by name.

## Readable code lines

The built Next.js code is minified. Sentry needs its source maps to show our own files and lines. Django's are readable as they are.

- `next build` writes the maps, and puts the same ID in each file and its map ([next.config.ts](../../../frontend/next.config.ts)).
- The [release workflow](../../../.github/workflows/cd.yml) uploads them before it pushes the image: the browser's to `afrourban-browser`, the server's to `afrourban-frontend`. Sentry then holds a copy of our frontend source code.
- The image has no source maps, so visitors cannot download them.
- If the upload fails, the release goes on and the workflow shows the failed step. Without the secret below it shows a notice.
- A commit whose image exists already is not built again, so its maps are not uploaded again either. Add the secret before the first release that needs it.

**To turn it on,** give GitHub a Sentry token that can only upload:

1. In Sentry, as `afrourban`: Settings, Organization Tokens, Create New Token. Name it "GitHub releases".
2. In GitHub: the repository's Settings, Secrets and variables, Actions, New repository secret. Name it `SENTRY_AUTH_TOKEN` and paste the token. It must be a repository secret: the build job is outside the `production` environment.

Checked on 29 December 2026 with the production image on a local machine: an error in the browser and one on the server both showed our own files and lines. The workflow itself has not run yet.
