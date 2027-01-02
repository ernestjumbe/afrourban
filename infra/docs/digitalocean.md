# DigitalOcean infrastructure (Packer, Ansible, Terraform)

Provisioning for AfroUrban production (https://afrourban.co) on DigitalOcean.
Releasing the app onto the droplet (GitHub Actions, Docker Swarm blue/green,
Cloudflare Tunnel) is described in `deployment.md` (added in Phase 6). Three tools,
each with one job:

| Directory | Tool | Job |
| --- | --- | --- |
| `infra/packer/` | Packer | Build a hardened Ubuntu 24.04 snapshot (`afrourban-hardened-<YYYYMMDD-hhmm>`). |
| `infra/ansible/` | Ansible | What Packer runs inside the snapshot; also re-applies hardening and prepares Swarm on the live droplet. |
| `infra/terraform/` | Terraform | VPC, firewalls, droplet, managed PostgreSQL, Spaces, Cloudflare (tunnel, DNS, Access), the GitHub environment. |

Names use the `afrourban` prefix: `project = "afrourban"` in Packer (and Terraform),
`hardening_admin_user: afrourban` in Ansible. The DigitalOcean team is shared with
another project, so every resource name must carry the prefix and AfroUrban uses its
own tokens (see "Account boundaries" in the
[design](../../docs/features/infrastructure/design.md)).

## What gets created

```text
Browser ──► Cloudflare (Access while pre-launch) ──► Tunnel ──► cloudflared ─┐
                                                                             │ on the droplet
Cloud firewall: SSH from trusted_ssh_cidrs only, no 80/443                   ▼
Droplet afrourban-production-app (reserved IP)            Docker Swarm: gateway, both colours,
  │ UFW, fail2ban, auditd… (Ansible)                      Celery, Valkey
  └── VPC 10.120.32.0/20 ──► Managed PostgreSQL 17 (db + user "afrourban")
                             Spaces bucket afrourban-production-media (media, public-read objects)
```

- **Droplet** (`droplet.tf`): from the newest `afrourban-hardened-*` snapshot, tagged
  `afrourban-production-app`, `s-2vcpu-4gb`, monitoring on, reserved IP, no backups
  (`droplet_backups`). A newer snapshot never replaces it by itself.
- **Firewalls** (`network.tf`, `deploy.tf`): the main one allows inbound SSH from
  `trusted_ssh_cidrs` only. Outbound: HTTP(S), SMTP submission (2587, Resend), DNS, NTP,
  the tunnel (7844) and PostgreSQL (25060) inside the VPC. The deploy firewall starts
  empty; the deploy workflow adds its runner's address for the length of a deploy.
- **PostgreSQL** (`databases.tf`): version 17, `db-s-1vcpu-1gb`, private network; its
  firewall admits only the droplet tag plus `trusted_database_cidrs`.
- **Spaces** (`spaces.tf`): bucket `afrourban-production-media`. The bucket is private
  (nobody can list it), with versioning on and a key that can use this bucket only.
  - `media/` holds what the site shows, each file `public-read`. Files never expire; old
    versions of replaced or deleted files go after 30 days.
  - `tmp/uploads/` holds images exactly as people sent them. They are private, and the
    Celery worker deletes them once they are resized. As a safety net, anything under
    `tmp/` expires after 2 days, and its old versions 1 day later.
  - CORS allows GET, HEAD and POST from the site's own address only. POST is there
    because the browser sends images straight to the bucket, with a form Django signed.
  - The app's daily image cleanup removes every version of an image it deletes, so those
    cannot be recovered from old versions
    ([design](../../docs/features/image-uploads/design.md)).
- **Cloudflare** (`cloudflare.tf`, `access.tf`, `passkeys.tf`, `admin_access.tf`, `content_access.tf`, `site_access.tf`,
  `email_dns.tf`): a tunnel whose routes send `afrourban.co`, `www` and `admin` to the
  gateway; their CNAME records; zone settings (SSL Full, Always Use HTTPS, TLS 1.2+);
  Access applications for the admin host, the quiz tool's API paths and, before launch,
  the whole site; passkeys as the login for people; a service token that lets deploy checks through and one for the quiz
  tool; the Resend DNS records for `mail.afrourban.co`.
- **GitHub** (`github.tf`): the `production` environment (no reviewers; only `v*` tags,
  no branch, may enter it), with every secret and variable the deploy needs, including
  generated `SECRET_KEY`, `AUTH_SECRET` and the Valkey password.

## Prerequisites

| Tool | Version | Check |
| --- | --- | --- |
| Packer | ≥ 1.10 (tested 1.16.3) | `packer version` |
| Ansible (core) | ≥ 2.15 (tested 2.22) | `ansible --version` |
| Terraform | ≥ 1.17 (tested 1.17.3) | `terraform version` |
| doctl (optional) | any | `doctl version` |

- Ansible collections: `ansible-galaxy collection install -r infra/ansible/requirements.yml`.
- `DIGITALOCEAN_TOKEN`: AfroUrban's own read/write API token in the shared team (never
  the other project's token). Keep it in the macOS keychain and load it per shell:

  ```bash
  export DIGITALOCEAN_TOKEN="$(security find-generic-password -a "$USER" -s AFROURBAN_DIGITALOCEAN_TOKEN -w)"
  ```

- The admin SSH key pair `~/.ssh/afrourban_admin` (create it with
  `ssh-keygen -t ed25519 -f ~/.ssh/afrourban_admin -C afrourban-admin`). Only the public
  half is baked into the image. Point `AFROURBAN_ADMIN_SSH_PUBLIC_KEY` at another `.pub`
  file to use a different key.

## 1. Build the hardened image

```bash
cd infra/packer
packer init droplet.pkr.hcl
packer build droplet.pkr.hcl
```

Packer boots a temporary droplet (`afrourban-image-build`, tagged `afrourban` and
`packer`) in `ams3`, waits for cloud-init, then runs `infra/ansible/site.yml` with
`hardening_image_build=true`:

1. `do_agent` role: the DigitalOcean metrics agent (first, because it repairs the
   agent's apt source, which would otherwise break apt).
2. `docker` role: Docker CE and the Compose plugin from Docker's apt repository;
   `daemon.json` with log rotation, `no-new-privileges`, no userland proxy, and
   `live-restore` off (Swarm refuses to start with it on).
3. `hardening` role (shared with other projects; never edit it here): SSH, UFW,
   fail2ban, auditd, AIDE, ClamAV, AppArmor, unattended upgrades, sysctl, PAM
   faillock, systemd-resolved, OpenSCAP. In image mode it defers the sshd restart and
   AIDE baseline to first boot, then resets cloud-init, the machine id, logs and
   Packer's temporary root key so the snapshot is safe to clone.

The run fails, and no snapshot is made, if the `afrourban` admin user cannot log in
with a key. Packer writes `infra/packer/manifest.json` (git-ignored) with the snapshot
ID. Terraform picks the newest `afrourban-hardened-*` snapshot in the region.

Options:

- `packer build -var size=s-1vcpu-2gb droplet.pkr.hcl`: build on a smaller droplet
  (the snapshot works on any size at least as large).
- `-var playbook=../ansible/hardening.yml`: hardening only, no Docker or agent.

Hardening options are documented in `infra/ansible/roles/hardening/defaults/main.yml`;
AfroUrban's values are in `infra/ansible/group_vars/all.yml`.

## 2. Provision with Terraform

### Credentials

Every credential is AfroUrban's own; never export the other project's tokens in the
same shell. Load them from the keychain (service names are the ones you stored them
under):

```bash
k() { security find-generic-password -a "$USER" -s "$1" -w; }
export DIGITALOCEAN_TOKEN="$(k AFROURBAN_DIGITALOCEAN_TOKEN)"
export SPACES_ACCESS_KEY_ID="$(k AFROURBAN_SPACES_ACCESS_KEY_ID)"
export SPACES_SECRET_ACCESS_KEY="$(k AFROURBAN_SPACES_SECRET_ACCESS_KEY)"
export GITHUB_TOKEN="$(k AFROURBAN_GITHUB_TOKEN)"
export TF_VAR_cloudflare_api_token="$(k AFROURBAN_CLOUDFLARE_API_TOKEN)"
# Remote state (the s3 backend reads these names):
export AWS_ACCESS_KEY_ID="$SPACES_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$SPACES_SECRET_ACCESS_KEY"
```

| Token | Where | Scopes |
| --- | --- | --- |
| DigitalOcean API | Shared team → API, named for AfroUrban | full access |
| Spaces key | Shared team → Spaces keys | full access (Terraform manages the bucket) |
| Firewall token (`deploy_firewall_token`) | Shared team → API | `firewall:read`, `firewall:update` only |
| GitHub fine-grained token | `ernestjumbe/afrourban` only | Administration, Environments, Secrets, Variables: read and write |
| Cloudflare API token | AfroUrban's Cloudflare account | Account: Cloudflare Tunnel edit, Access: Apps and Policies edit, Access: Service Tokens edit, Access: Organizations, Identity Providers, and Groups edit; Zone `afrourban.co`: DNS edit, Zone Settings edit |

### Remote state

State contains the database password, the Spaces key, the deploy key and every
generated secret, so it never goes in git. Keep it in the private, versioned Spaces
bucket `afrourban-terraform-state` (create it once by hand, versioning on):

```bash
cd infra/terraform
cp backend.hcl.example backend.hcl     # git-ignored
terraform init -backend-config=backend.hcl
```

`*.tfvars`, `backend.hcl`, `tfplan`, `.terraform/` and state files are git-ignored.
`.terraform.lock.hcl` is committed (it pins provider versions for macOS and Linux).

### Fill in the variables

```bash
cp production.tfvars.example production.tfvars                 # placeholders → real values
cp secrets.tfvars.example production.secrets.tfvars             # Resend key, Sentry DSNs, firewall token
```

You need, from the dashboards: the Cloudflare account ID, the Zero Trust team domain,
the Resend DKIM value for `mail.afrourban.co`, your
public IP for `trusted_ssh_cidrs`, and the emails for `admin_access_emails` and
`site_access_emails`. Real emails stay in `production.tfvars` only.

### Adopt the DNS records that already exist

`afrourban.co` already has a verification TXT and a DMARC record. Terraform must adopt
them, not create duplicates. On 2026-12-29 public DNS showed no Resend records, and no MX
or SPF record on the apex. List what is there now:

```bash
export AFROURBAN_CLOUDFLARE_API_TOKEN="$TF_VAR_cloudflare_api_token"
scripts/list-dns-records.sh afrourban.co
```

The script prints every record as a `dns_records` entry with its `id`.

- Copy the apex records you want Terraform to own (MX, SPF, DMARC, verification TXT)
  into `dns_records`.
- Leave `email_dns_record_ids` empty, so Terraform creates the three Resend records
  (`resend._domainkey.mail`, CNAMEs on `send.mail` and `rsend.mail`); then verify the domain in
  Resend. Compare them with the domain's page in Resend first: it can list other targets
  (`send_target` and `rsend_target`). Only if the script lists the records, put their IDs
  there as `resend_dkim`, `resend_send` and `resend_rsend`.
- If `afrourban.co`, `www` or `admin` already have A, AAAA or CNAME records, delete them in
  the dashboard first: Terraform creates the tunnel CNAMEs for those names.

### Plan and apply

```bash
terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan
terraform apply tfplan
```

Read the first plan before applying: existing DNS records must show as **import**
(with at most a comment or TTL change), never as create or destroy. The apply creates
the droplet from the newest snapshot, so build the image first (section 1).

After the first apply:

1. Pin the host key (from a trusted network), add it to `production.tfvars` as
   `ssh_known_hosts`, and apply again so the deploy workflow trusts the droplet:

   ```bash
   ssh-keyscan -t ed25519 "$(terraform output -raw droplet_ip)"
   ```

2. Run Ansible (section 3): `swarm.yml`, and the hardening tags if needed.
3. Grant the app user its schema rights (once):

   ```bash
   scripts/init-database.sh
   ```

To roll a new snapshot onto the droplet deliberately:
`terraform apply -var-file=… -replace=digitalocean_droplet.app` (the Valkey queue on the
droplet is lost; everything else lives in managed services).

### Launch: open the site

While `site_access_enabled = true` only `site_access_emails` (and the deploy token) get
through Cloudflare Access. To launch, set `site_access_enabled = false` in
`production.tfvars`, plan and apply. The admin host stays behind Access. The full
steps and checks are in [deployment, Launch](deployment.md#launch).

### How the outputs reach the app

Terraform writes the GitHub `production` environment itself (`github.tf`): the
database host and user, the Spaces bucket and key, Valkey URLs, the Access AUD and team
domain, the tunnel token, the deploy key and firewall ID, and every public URL. The
deploy workflow passes them to the Swarm stacks. Nothing is copied by hand; check them
under the repository's Settings → Environments → production. Useful outputs:

| Output | Use |
| --- | --- |
| `droplet_ip` | SSH, `ssh-keyscan` |
| `ansible_inventory` | `> ../ansible/inventory/production.ini` |
| `deploy_ssh_public_key` | `AFROURBAN_DEPLOY_SSH_PUBLIC_KEY` for `swarm.yml` |
| `admin_access_aud` | the backend's `CF_ACCESS_ADMIN_AUD` (already in GitHub) |
| `media_base_url` | where uploaded files are served from |
| `deploy_access_client_id`, `deploy_access_client_secret` | the deploy service token, for checking the site by hand while it is behind Access (the secret prints only with `-raw`) |
| `content_access_client_id`, `content_access_client_secret`, `content_access_expires_at` | the quiz tool's service token and its end date ([quiz tool access](deployment.md#quiz-tool-access)) |

## 3. Re-apply hardening to the live droplet

After `terraform apply`, write the inventory from Terraform (it includes the admin
user, the key and the addresses fail2ban never bans), then run the playbook you need:

```bash
cd infra/ansible
terraform -chdir=../terraform output -raw ansible_inventory > inventory/production.ini
ansible-playbook hardening.yml                                   # everything
ansible-playbook hardening.yml --tags hardening_ssh,hardening_ufw  # just SSH and UFW
ansible-playbook security_audit.yml                             # reports to /var/log/security-hardening
```

Without Terraform, copy `inventory/production.ini.example` to `production.ini` and fill
in `<droplet_ip>` and `<trusted cidrs>`. `production.ini` and `reports/` are git-ignored.

Prepare Docker Swarm once after the first apply, and again whenever the deploy key
changes (it restarts Docker if `daemon.json` changes, so not while serving traffic):

```bash
export AFROURBAN_DEPLOY_SSH_PUBLIC_KEY="$(terraform -chdir=../terraform output -raw deploy_ssh_public_key)"
ansible-playbook swarm.yml
```

`swarm.yml` initialises a single-node Swarm advertising the VPC address, uses the
overlay pool `10.200.0.0/16` (outside AfroUrban's VPC `10.120.32.0/20`), creates the
`deploy` user whose key can only run `docker system dial-stdio`, installs a weekly
prune of unused images, and re-renders the sshd configuration so `deploy` is allowed.

### Virus scanner

The hardening role installs ClamAV, and `ansible/roles/clamav_on_demand` changes how it
runs. clamd needs 1 to 1.4 GB, so it runs only during the daily scan (`clamav-scan.timer`,
starting between 00:00 and 04:00 UTC, about half an hour) and is stopped the rest of the
day: `inactive` is normal. The role also turns off the hardening role's systemd sandbox for
clamd, which made AppArmor block its socket ("Not listening on any interfaces"). Apply only
this part with:

```bash
ansible-playbook swarm.yml -i inventory/production.ini --tags hardening_clamav
```

Scans skip Docker's directories, so they cover the host and not the containers. Results are
in `/var/log/clamav/scan-*.log`; nobody is notified.

### File integrity check

AIDE compares the host's files with a baseline once a day (`aide-check.timer`, between
00:00 and 01:00 UTC, about 10 minutes). `ansible/roles/aide_check` gives the hardening
role's check the configuration file it lacks, skips folders that change every day, and
turns off Ubuntu's duplicate check. Apply only this part with
`--tags hardening_aide`.

A `failed` `aide-check.service` means that files changed, or that the check could not run.
You get an email (next section). Read the report:

```bash
sudo journalctl -u aide-check --since yesterday -o cat
```

Security updates and our own playbooks change files too, so the check stays `failed` until
you accept the changes. When every line of the report is explained, make a new baseline
(about 5 minutes), also after setting up a new droplet:

```bash
sudo sh -c 'aideinit --yes --force && cp -p /var/lib/aide/aide.db.new /var/lib/aide/aide.db'
```

### Alerts about failed checks

`ansible/roles/failure_alert` sends an email when the virus scan, the file integrity check
or the weekly OpenSCAP scan fails, and when the virus scan finds something. The email says
what happened, but holds no file names. It goes through Resend's HTTPS API, because
DigitalOcean blocks the usual mail ports. A failed attempt is repeated every 5 minutes for
about an hour.

It needs a **Sending access** key of its own, restricted to `mail.afrourban.co`, and an
address. Neither belongs in this repository. With both in your keychain:

```bash
export AFROURBAN_ALERT_EMAIL="$(security find-generic-password -a "$USER" -s AFROURBAN_ALERT_EMAIL -w)"
export AFROURBAN_ALERT_RESEND_KEY="$(security find-generic-password -a "$USER" -s AFROURBAN_ALERT_RESEND_KEY -w)"
cd infra/ansible && ansible-playbook -i inventory/production.ini swarm.yml --tags failure_alert
```

Later runs keep the address and key on the server when these are not set. Send a test:

```bash
sudo systemctl start failure-alert@test.service
```

After a virus alert, the newest `/var/log/clamav/scan-*.log` names the files. Nothing was
moved or deleted.

No email is sent when a check never starts, or when the server is down.

## Checks

From the repository root:

```bash
for p in site hardening swarm security_audit; do
  ansible-playbook --syntax-check -i infra/ansible/inventory/production.ini.example infra/ansible/$p.yml
done
(cd infra/packer && packer init droplet.pkr.hcl && packer validate -syntax-only droplet.pkr.hcl && packer fmt -check .)
diff -r <lostapp>/infra/ansible/roles/hardening infra/ansible/roles/hardening   # must print nothing
task infra:validate   # terraform fmt, init -backend=false, validate, test; shellcheck; infra tests
```

`terraform test` (`infra/terraform/tests/plan.tftest.hcl`) runs offline with mocked
cloud providers. It checks resource names, the firewall, the tunnel hostnames, the
GitHub secret names against Shared contracts, the Valkey database numbers, the
pre-launch switch, the bucket's expiry and CORS rules, and the input validations.
