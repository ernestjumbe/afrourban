# Rebuilding production

What to do when the droplet is broken, when a new host image must go live, or when
production has to be rebuilt or removed. Read [deployment](deployment.md) and
[DigitalOcean](digitalocean.md) first. Every command needs the credentials loaded as in
[deployment, step 2](deployment.md#2-load-the-credentials-into-your-shell), and runs
from the repository root unless it says otherwise.

## Where the data lives

The droplet holds **no data that can't be rebuilt**. Everything worth keeping is in
managed services that a droplet rebuild never touches:

| Data | Where | Survives a droplet rebuild? | Protection |
| --- | --- | --- | --- |
| Accounts, organizations, events, quizzes | Managed PostgreSQL 17 (`afrourban-production-postgres`) | Yes | DigitalOcean's daily backups (7 days, point-in-time restore); `prevent_destroy` in Terraform |
| Uploaded media | Spaces bucket (`media/` prefix) | Yes | Versioning on (old versions are kept for 30 days); `prevent_destroy` in Terraform. Images removed by the daily cleanup are gone for good |
| Settings and secrets | Terraform state (Spaces bucket `afrourban-terraform-state`) and the GitHub `production` environment | Yes | Versioned state bucket |
| Release images | GHCR (`afrourban-backend`, `afrourban-frontend`) | Yes | Never rebuilt; `sha-<commit>` tags |
| Celery queue and cache | Valkey, in the swarm on the droplet | **No** | None: queued tasks and cached values are lost |
| Swarm state (stacks, secrets, which colour is live) | The droplet | **No** | Recreated by the first deploy |

The address (`droplet_ip`) is a DigitalOcean reserved IP, so it stays the same across a
rebuild. The droplet's **SSH host key does not**: it is generated on first boot, so it
has to be pinned again.

## Which procedure?

| Situation | Do |
| --- | --- |
| A deploy failed | Nothing here. The live colour was not touched; fix the cause and tag again ([deployment](deployment.md#how-a-deploy-works)). |
| A release is bad | [Rolling back](deployment.md#rolling-back), not a rebuild. |
| The droplet is broken, unreachable or compromised, or a new host image must go live | [Replace the droplet](#replace-the-droplet). |
| The database is damaged or data was deleted by mistake | [Restore the database](#restore-the-database). |
| Remove production completely | [Tearing down](#tearing-down). |

## Replace the droplet

**Downtime:** the site is down from when the old droplet is destroyed until the deploy
in step 6 finishes, usually 15–20 minutes. Terraform destroys the old droplet before
creating the new one. If the site is up, pick a quiet time.

1. **(Only for a new host image.)** Build it, as in
   [deployment, step 4](deployment.md#4-build-the-host-image):

   ```bash
   cd infra/packer && packer build droplet.pkr.hcl
   ```

   Terraform uses the newest `afrourban-hardened-*` snapshot. Without a new build, the
   new droplet uses the same image as the old one.

2. **Replace the droplet.** Plan, read it, then apply:

   ```bash
   cd infra/terraform
   terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -replace=digitalocean_droplet.app -out=tfplan
   ```

   The plan must replace **only** `digitalocean_droplet.app` and update the resources
   that point at it: the reserved IP assignment, the project, the firewalls' droplet
   lists. Nothing in the database, Spaces or Cloudflare may be destroyed. If it looks
   right, apply:

   ```bash
   terraform apply tfplan
   ```

3. **Pin the new host key.** Forget the old one on your machine, read the new one, put
   it in `production.tfvars` as `ssh_known_hosts`, and apply again:

   ```bash
   ssh-keygen -R "$(terraform output -raw droplet_ip)"
   ```

   ```bash
   ssh-keyscan -t ed25519 "$(terraform output -raw droplet_ip)"
   ```

   ```bash
   terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan && terraform apply tfplan
   ```

4. **Prepare the droplet** (as in [deployment, step 7](deployment.md#7-prepare-the-droplet-ansible)):

   ```bash
   cd ../ansible
   terraform -chdir=../terraform output -raw ansible_inventory > inventory/production.ini
   ansible-playbook hardening.yml --tags hardening_fail2ban
   ```

   ```bash
   export AFROURBAN_DEPLOY_SSH_PUBLIC_KEY="$(terraform -chdir=../terraform output -raw deploy_ssh_public_key)"
   ansible-playbook swarm.yml
   ```

   Don't run `init-database.sh`: the database was not touched.

5. **Check the deploy runner can connect.** Open **GitHub → Settings → Environments →
   production** and check `SSH_KNOWN_HOSTS` shows the new key (step 3 wrote it).

6. **Deploy the live release again.** Open **Actions → CD → Run workflow**. Under **Use
   workflow from**, pick the `v*` tag that was live (the newest one, unless you had
   rolled back). CD finds that release's images in GHCR, builds nothing, and deploys
   them. On the fresh swarm, **blue** becomes live.

7. **Check** with the list in
   [deployment, step 11](deployment.md#11-check-production): status, the site, the
   admin host, an email, an upload. The superuser and all data are still there.

Celery tasks that were queued on the old droplet are lost. The daily jobs (such as the
account-deletion purge) simply run at their next scheduled time.

## Restore the database

DigitalOcean keeps daily backups of the managed cluster for 7 days, with point-in-time
recovery. A restore always creates a **new** cluster; it never overwrites the old one.

1. Decide the restore point. Anything written after it (new accounts, uploads'
   database rows, edits) is lost when the app moves to the restored cluster, so tell
   users first if the site is public.
2. In the dashboard, open **Databases → afrourban-production-postgres → Backups**, and
   restore to the point just before the damage. Name the new cluster
   `afrourban-production-postgres-restored`, in the same region and VPC.
3. Move Terraform to the new cluster. The old one keeps existing until you delete it.
   Find the new cluster's ID in the dashboard (it is in the URL), then:

   ```bash
   cd infra/terraform
   terraform state rm digitalocean_database_cluster.postgres digitalocean_database_db.app digitalocean_database_user.app digitalocean_database_firewall.postgres
   ```

   ```bash
   terraform import digitalocean_database_cluster.postgres <new cluster id>
   ```

   Then import the database, user and firewall the same way. The import IDs are listed
   on each resource's page in the
   [DigitalOcean provider docs](https://registry.terraform.io/providers/digitalocean/digitalocean/latest/docs).
4. Plan. It should show only in-place changes, such as the name, the firewall rules and
   the GitHub variables for the new host. **Stop if it wants to replace the cluster.**
   Apply it, then run [Replace the droplet, step 6](#replace-the-droplet) so the app
   picks up the new host.
5. When the site works, delete the old cluster in the dashboard.

This is rare and fiddly; do it slowly, and keep the plan output.

## Tearing down

To remove production completely (for example, to rebuild it from nothing in another
region):

1. **Back up first.** Take a manual database backup, or a `pg_dump` through the droplet,
   and download the media bucket:

   ```bash
   aws s3 sync s3://<media bucket> ./afrourban-media-backup --endpoint-url https://ams3.digitaloceanspaces.com
   ```

   The bucket name is `terraform -chdir=infra/terraform output -raw spaces_bucket`.
2. The database cluster and the media bucket have `prevent_destroy`, so
   `terraform destroy` refuses to run. Remove the two `lifecycle { prevent_destroy =
   true }` blocks (`databases.tf`, `spaces.tf`) **in a local change you never commit**.
   Then empty the media bucket, because `force_destroy` is off:

   ```bash
   aws s3 rm s3://<media bucket> --recursive --endpoint-url https://ams3.digitaloceanspaces.com
   ```

3. Destroy, reading the plan first:

   ```bash
   terraform plan -destroy -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan && terraform apply tfplan
   ```

   This removes the droplet, the database, Spaces, the tunnel and its DNS records,
   Access, and the GitHub environment. The DNS records Terraform **adopted** (the mail
   records) are deleted too. Remove them from `dns_records` and `email_dns_record_ids`
   first, then `terraform state rm` them, if mail must keep working.
4. Restore the two `lifecycle` blocks (`git checkout infra/terraform/databases.tf
   infra/terraform/spaces.tf`).
5. Things Terraform doesn't own stay behind and cost little or nothing: the
   `afrourban-hardened-*` snapshots, the state bucket, the GHCR images and the tokens.
   Delete them by hand if they are no longer wanted.

To rebuild from nothing afterwards, follow
[One-time manual set-up](deployment.md#one-time-manual-set-up-first-deploy), then
restore the database dump and sync the media back into the new bucket.
