# Switching on address search

Everything in the [design](design.md) can be released without a Geoapify key. Event pages, used addresses and local times then work, and people enter addresses by hand. This list is for switching on the suggestions afterwards.

**Only the maintainer can do these steps.** Nothing here has been sent, published or bought.

## 1. Open the account

- Create a Geoapify account that belongs to AfroUrban only. Do not share it with another project.
- Create one project and copy its key. Start on the free plan.

## 2. Ask Geoapify

Wait for a written answer to both before going on. Suggested message:

> We run a website where people publish events and businesses. Our server uses your address autocomplete API.
>
> 1. When a person chooses a suggestion, may we store that address and its coordinates in our database for good, and show it on public pages? Your documentation says that results can be stored and cached, but your terms and conditions do not mention it.
> 2. May we use the free plan in production, with your attribution shown? Your terms mention some limitations. Which ones are they?

- **If results may not be kept:** do not set the key.
- **If the free plan is not allowed:** the next one was $59 a month for 10,000 credits a day on 2026-12-28. Set `GEOAPIFY_DAILY_LIMIT` a little below the plan's limit.

## 3. Try the key locally (task 4.7): done on 2026-12-28

The key is in `infra/env/.env.local`, which Git ignores. Results and corrections are in the [phase 4 summary](../../tasks/TASK-4.0-ADDRESS-SEARCH-BUSINESS-FORM-COMPLETION-SUMMARY.md).

With this key the local stack asks Geoapify for real. `account-organizations.spec.ts` and `account-hosting.spec.ts` need a backend **without** the key: empty it and restart the backend before running them there.

## 4. Publish the privacy text

The privacy page must name Geoapify **before** the key is set in production (FR-42). Decide whether a data processing agreement with Geoapify is needed. Then edit the Privacy Policy in `/cms/`. Proposed text, which has not had a legal review:

> **Address search**
>
> When you look up an address for an event or a Brand Space, we send the text you typed to Geoapify, a company that finds addresses. The request comes from our server. We do not send your name, email address, account or IP address. We keep the addresses that were found for up to 24 hours, without a link to you, so that we do not have to ask again.
>
> The address you save is stored with your event or Brand Space and shown on its page. When you create another event, we offer you the addresses you used before. Nobody else gets that list.

The privacy text for bookmarks ([FR-28 there](../event-bookmarks/design.md)) and for members ([FR-53 there](../member-profiles/design.md)) is needed before the release itself.

## 5. Switch it on

1. Add `GEOAPIFY_API_KEY` to `app_secrets` in `infra/terraform/production.secrets.tfvars`, which Git ignores.
2. Plan and apply Terraform, as in [Settings and secrets](../../../infra/docs/deployment.md#settings-and-secrets). It writes the key into the GitHub `production` environment. Do not type it into GitHub.
3. Deploy with a `v*` tag.
4. On the site, open "Create an event" and look up an address. Suggestions show, and "Powered by Geoapify" stands above the field.
5. After a day, look at the number of requests in Geoapify's dashboard. All accounts together stop at 2,800 a day.

## Switching it off

Make `GEOAPIFY_API_KEY` blank, apply and deploy. The forms then say that search is not available. Saved addresses and used addresses stay.

A wrong key or a full quota does not need any action: after a 401 or 429, search pauses for everyone for 5 minutes and people enter addresses by hand.
