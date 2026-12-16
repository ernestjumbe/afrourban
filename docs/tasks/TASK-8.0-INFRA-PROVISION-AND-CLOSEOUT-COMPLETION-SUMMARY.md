# TASK 8.0: Provisioning, first deploy and closeout — Completion Summary

**Feature:** [Infrastructure](../features/infrastructure/design.md) ·
[task list](../features/infrastructure/tasks.md) (Phase 8)
**Date:** 2026-12-16
**Status:** **In progress.** The agent work (8.1, 8.7, 8.8) is done. Provisioning
(8.2–8.6) is waiting on the maintainer, and this summary is finished after it.

## What was done (agent)

### 8.1 One-time set-up checklist

`infra/docs/deployment.md` has a new section, "One-time manual set-up (first deploy)",
with 11 ordered steps. Each step has copy-pasteable commands and every token's scopes:

1. Accounts, tokens and keys, stored in the macOS keychain with a prompt so values
   never reach shell history.
2. Loading the credentials into a shell.
3. The state bucket: created and versioned with the `aws` CLI against Spaces.
4. The Packer image.
5. Terraform: tfvars, DNS adoption, plan review, apply.
6. Pinning the host key.
7. Ansible: fail2ban never-ban list, then `swarm.yml`.
8. `init-database.sh`.
9. The first deploy: merge, `main` ruleset, `v0.1.0`.
10. The superuser.
11. A check-production checklist, including the blue/green curl loop and a `swap`
    rollback.

A "Launch" section follows.

Checking every command against the code found three problems. All three are fixed:

| Problem | Fix |
| --- | --- |
| `ansible.cfg` loaded the whole `inventory/` folder, so `production.ini.example` was read after `production.ini`, and its placeholder `ansible_host=<droplet_ip>` replaced the real address. Every playbook in step 7 would have failed to connect. Reproduced with `ansible-inventory`. | `inventory = ./inventory/production.ini`. Re-tested: the real address wins, and all four playbooks pass `--syntax-check`. |
| The docs asked the maintainer to uncomment `backend "s3" {}` in `versions.tf` by hand, leaving a permanent uncommitted change. | Enabled in the committed file. CI and `task infra:validate` already use `init -backend=false`. |
| The manual check behind Access needed the deploy service token, which no output exposed. | New outputs `deploy_access_client_id` and `deploy_access_client_secret`. The secret is sensitive and prints only with `-raw`. |

A local preflight check, run without reading any secret values:

- Installed: Packer 1.16.3, Terraform 1.17.3, Ansible core 2.22.1, the three Ansible
  collections, doctl, jq, the `aws` CLI.
- `~/.ssh/afrourban_admin` exists.
- Keychain: only `AFROURBAN_CLOUDFLARE_API_TOKEN` is stored. The DigitalOcean, Spaces
  and GitHub entries still need adding (step 1).

### 8.7 Documentation

- **New `infra/docs/rebuild-production.md`:**
  - where each kind of data lives, and whether it survives a droplet rebuild
  - replacing the droplet (with a new image, re-pinning the host key, redeploying the
    live tag)
  - restoring the database from DigitalOcean's backups
  - tearing down
- **`prevent_destroy` on the PostgreSQL cluster.** It had none, unlike the media
  bucket, so a `terraform destroy`, or a change that forces a new cluster, could have
  deleted production data.
- **Updated docs:**
  - `infra/docs/AGENTS.MD`
  - `infra/docs/digitalocean.md`: the launch link and the new outputs
  - root `AGENTS.md`: Recent Changes, Active Technologies, structure, commands,
    documentation and a key concept
  - `docs/architecture.md`: a new Production section with the edge topology and the
    BFF boundary
  - `docs/AGENTS.MD`

### 8.8 Design document

`design.md` §10, "Decisions changed during implementation", has 18 rows covering
phases 1–8. Each row gives what the design said, what was built, why, and the phase.

## Validation

- `task infra:validate`: Terraform fmt, validate and test (6 passed), ShellCheck, and
  the infra tests (40 passed).
- `ansible-playbook --syntax-check`: site, hardening, swarm and security_audit pass.
- `ansible-inventory` with a stand-in `production.ini` resolves the real host.

## Provisioned (to fill in after 8.6)

Names only, never secrets.

- Snapshot:
- Droplet / reserved IP:
- PostgreSQL cluster:
- Media bucket:
- Tunnel:
- First release and live colour:

## Verification results (to fill in after 8.6)

- [ ] `deploy.sh status`: blue live
- [ ] Site behind Access, loads after PIN; footer `v0.1.0`
- [ ] `/admin/` 404 on the public host; Django login on the admin host
- [ ] Verification email from `noreply@mail.afrourban.co`
- [ ] Upload served from Spaces
- [ ] `v0.1.1` switches to green with no errors; Rollback `swap` returns to blue

## Follow-ups

- Launch: set `site_access_enabled = false` ([deployment, Launch](../../infra/docs/deployment.md#launch)).
- Optional: an image vulnerability scan in CD (Phase 7, decision 2).
- Optional: a staging environment (out of scope in the design).
- Playwright upgrade, so the e2e job can return to `ubuntu-latest`.
