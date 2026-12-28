# Releasing direct image uploads

The steps of Phase 7 in the [task list](tasks.md). **Only the maintainer does or approves these steps.** Nothing here has been applied, published or released. Run commands from the repository root unless a step says otherwise.

Order matters: Terraform first, or browsers cannot send images to the new release.

## Before you start

- Production must exist. If it does not, follow the [first deploy](../../../infra/docs/deployment.md#one-time-manual-set-up-first-deploy). Steps 2 and 5 are then part of it or not needed.
- The branch is merged into `main` and CI is green.
- Frontend and backend go out together, which a `v*` tag does. A page that was open during the switch may show an error for an upload; loading it again helps.
- The daily cleanup needs Celery beat and the worker, which production already runs.

## 1. Publish the privacy text

Edit the Privacy Policy in `/cms/`. Proposed text, which has not had a legal review:

> **Pictures**
>
> When you add a picture to your profile, your Brand Space or an event, we make two smaller copies and delete the file you sent. The copies do not contain the details that cameras add, such as where a photo was taken. Pictures are stored with DigitalOcean, our hosting company. Anyone who has the address of a picture can open it.
>
> When you replace or remove a picture, it is no longer shown on our pages. We delete it after 7 days. If you delete your account, we delete your pictures within about a day of removing the account.
>
> If someone reports your profile picture, we keep that picture until our staff have dealt with the report, even if you replace it or delete your account.
>
> If you do not finish adding a picture, we delete the file within about two days.

Check that the text about account deletion on the same page agrees with it.

## 2. Apply Terraform

In `infra/terraform/`, first look at `spaces_cors_origins` in `production.tfvars`, if it is set. Every address there may send images, so it should hold only the site's own.

```bash
terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan
```

Expect the media bucket to change **in place**: its CORS rule gains `POST`, and it has rules for old versions (1 day under `tmp/`, 30 days under `media/`). Nothing may be destroyed or replaced. Stop if the plan says otherwise.

**This cannot be undone:** the 30-day rule permanently removes old versions of deleted and replaced files that exist today. If you need any of them, restore them first.

```bash
terraform apply tfplan
```

The running release is not affected.

## 3. Release

Push a `v*` tag, as in [deployment](../../../infra/docs/deployment.md). The release brings the 1 GB worker limit and the 45 MB limit for admin pages. During a release both copies of the app run at once. Afterwards look at the droplet's free memory: it has 4 GB, and the limits of one copy with everything around it add up to about 3.3 GB.

The same release adds Wagtail's search app ([#36](https://github.com/ernestjumbe/afrourban/pull/36)). Once the new release is live, fill its index **once**, or CMS search does not find the pages, images and documents that are there today. Find the live colour as in step 5, log in to the droplet, and replace `blue` if green is live:

```bash
docker exec -it "$(docker ps -qf name=afrourban-blue_backend | head -1)" /bin/sh /etc/afrourban/load-env.sh python manage.py update_index
```

## 4. Try it

With an ordinary account, add a profile picture, a Brand Space logo, a Brand Space cover and an event cover. Use a real phone photo of more than 5 MB. In Django admin, replace one of them. In `/cms/images/`, add an image, find it by its title and delete it.

- In the browser's network tab, the file goes to `…digitaloceanspaces.com` and is answered with 201 or 204. No other request carries it.
- The page shows the new picture within a few seconds, and its file name ends in `-large.webp` or `-small.webp`.
- `tmp/uploads/` in the bucket is empty afterwards.

If the browser reports a CORS error, step 2 was not applied, or the site's address is not in `spaces_cors_origins`.

## 5. Resize older images

Do this only when you no longer expect to roll back. Find the live colour:

```bash
DOCKER_HOST="ssh://afrourban@$(terraform -chdir=infra/terraform output -raw droplet_ip)" infra/swarm/deploy.sh status
```

Then log in to the droplet and run the command **in the worker container**, which has the memory for it. Replace `blue` if green is live. This only reports:

```bash
docker exec -it "$(docker ps -qf name=afrourban-blue_celery-worker | head -1)" /bin/sh /etc/afrourban/load-env.sh python manage.py images_resize_existing --dry-run
```

Run it again with `--limit 10` instead of `--dry-run`, and look at those images on the site. Then run it without either. It can be stopped and started again. Missing or unreadable files are listed with their row and left as they are.

The old files wait on the deletion list for 7 days. Nobody gets a notification.

## 6. Check afterwards

- **The next day:** in Django admin, open the deletion list. Rows with a date in the past should be gone, except pictures of open reports. Rows with attempts and an error need a look.
- **After 7 days:** the old files of step 5 are gone too.
- **Sentry:** no "An unused image could not be deleted" and no `image_not_prepared`.
- Compare with the success metrics in [design section 8](design.md), then write the Phase 7 summary.

## Going back

Roll back as [described there](../../../infra/docs/deployment.md#rolling-back). The database fits both releases.

- Images added by the new release stay visible in the old one.
- The old release has no daily cleanup. Files on the list stay in storage until the new release runs again.
- After step 5, a rollback also works, because the fields hold ordinary file names.
- Leave the Terraform rules in place. They do not affect the old release. Old versions that were already removed do not come back.

## Known limits

- Files that were left in storage before this feature are on no list. They are not deleted.
- The expiry rules were read back from a test bucket, but nobody has yet seen Spaces remove an old version by them.
- An unused picture can be opened by anyone with its exact address until it is deleted. Cloudflare or a browser may keep a copy for up to a day longer.
