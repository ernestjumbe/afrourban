# TASK-4.0: Infrastructure Phase 4 (hardened host image: Packer and Ansible): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 4 of 8 · **Branch:** `feature/infrastructure`
- **Completed:** 2026-12-16 · **Status:** all 7 sub-tasks done

## What was implemented

| Area | Change | Files |
| --- | --- | --- |
| Hardening role | copied byte-identical from lostapp (shared; never edited here) | `infra/ansible/roles/hardening/` |
| Other roles | `docker`, `do_agent`, `swarm_host`, renamed for AfroUrban | `infra/ansible/roles/{docker,do_agent,swarm_host}/` |
| Playbooks | `site.yml` (image build / full host), `hardening.yml`, `swarm.yml`, `security_audit.yml` | `infra/ansible/*.yml` |
| Settings | admin user `afrourban`, deploy user allowed in sshd, fail2ban trusted CIDRs, Docker without live-restore | `infra/ansible/group_vars/all.yml` |
| Inventory | placeholder template (real file git-ignored) | `infra/ansible/inventory/production.ini.example` |
| Packer | `afrourban-hardened-<YYYYMMDD-hhmm>` snapshot in `ams3` on `s-2vcpu-4gb` | `infra/packer/droplet.pkr.hcl` |
| Config | `ansible.cfg`, `requirements.yml`, report templates | `infra/ansible/` |

## How it was ported

- Copied from `lostapp/infra/{ansible,packer}` as templates. Not copied or opened:
  lostapp's real `inventory/production.ini`, `packer/manifest.json` and `reports/`.
- One rename pass outside the hardening role: `veyndra` → `afrourban`,
  `Veyndra` → `AfroUrban`, `VEYNDRA` → `AFROURBAN` (host group, admin user, key paths,
  env variable names, comments).
- Comments that described the other project were rewritten: the VPC range in
  `swarm_host` (now AfroUrban's `10.120.32.0/20`), its staging doc in `docker`, and
  "staging" in `group_vars` and the playbook usage lines.

## Design decisions

1. **The hardening role stays identical.** Its `meta/main.yml` still says
   `author: veyndra`; changing it would break the byte-for-byte check that keeps the
   shared role in sync.
2. **Swarm overlay pool `10.200.0.0/16` is kept.** It does not overlap the AfroUrban
   VPC or any VPC in the shared team (`10.110.*`, `10.0.0.0/24`).
3. **The admin key is set in `group_vars`, not Packer.** `AFROURBAN_ADMIN_SSH_PUBLIC_KEY`
   (default `~/.ssh/afrourban_admin.pub`, which exists on the maintainer's machine).

## Validation

| Check | Result |
| --- | --- |
| `diff -r` hardening role vs lostapp | identical |
| `ansible-playbook --syntax-check` × 4 playbooks (raw example inventory) | pass |
| `ansible-inventory --graph --vars` | `afrourban` group with admin user, key, trusted CIDRs |
| `packer init` / `validate -syntax-only` / `fmt -check` | pass |
| `grep -rni 'veyndra\|lostapp' infra/` | only the hardening role's `author` line |
| `git check-ignore` on `inventory/production.ini`, `reports/`, `packer/manifest.json` | ignored |

Nothing was built or run against DigitalOcean: `packer build` and the playbooks
against a live droplet are Phase 8 steps for the maintainer.

## Documentation updated

- Created `infra/docs/digitalocean.md` (tools, prerequisites, building the image,
  re-applying hardening, preparing Swarm, checks). Phase 5 adds the Terraform part.
- Updated `infra/docs/AGENTS.MD` (structure and docs list).

## Notes for later phases

- **Phase 5:** the Terraform output `ansible_inventory` must produce the group
  `[afrourban]`, `ansible_user=afrourban`, `ansible_ssh_private_key_file=~/.ssh/afrourban_admin`
  and `afrourban_trusted_ssh_cidrs` (space-separated) to match `group_vars/all.yml`.
  The snapshot lookup filters on the name prefix `afrourban-hardened-`.
- **Phase 8:** `packer build` needs `DIGITALOCEAN_TOKEN` set to AfroUrban's token
  (from the keychain item `AFROURBAN_DIGITALOCEAN_TOKEN`).
