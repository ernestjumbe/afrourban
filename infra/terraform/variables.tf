# ------------------------------------------------------------------ general
variable "project" {
  type        = string
  description = "Short project name, used as the prefix of every resource name. The DigitalOcean team is shared, so the prefix is what keeps AfroUrban's resources apart."
  default     = "afrourban"
}

variable "environment" {
  type        = string
  description = "Deployment environment. AfroUrban has production only."
  default     = "production"

  validation {
    condition     = var.environment == "production"
    error_message = "environment must be \"production\" (AfroUrban has no staging environment)."
  }
}

variable "region" {
  type        = string
  description = "DigitalOcean region for every resource (droplet, database, Spaces)."
  default     = "ams3"
}

variable "vpc_ip_range" {
  type        = string
  description = "Private CIDR of the VPC, e.g. \"10.120.32.0/20\". Must not overlap any other VPC in the shared DigitalOcean team (doctl vpcs list)."

  validation {
    condition     = can(cidrhost(var.vpc_ip_range, 0))
    error_message = "vpc_ip_range must be a CIDR such as 10.120.32.0/20."
  }
}

# ------------------------------------------------------------------ access
variable "trusted_ssh_cidrs" {
  type        = list(string)
  description = "CIDRs allowed to reach SSH (22/tcp) on the droplet, e.g. your home or office address as /32. fail2ban never bans them (Ansible inventory)."

  validation {
    condition     = length(var.trusted_ssh_cidrs) > 0
    error_message = "Give at least one CIDR, or nobody can reach the droplet over SSH."
  }
}

variable "trusted_database_cidrs" {
  type        = list(string)
  description = "Extra CIDRs allowed through the managed database firewall (operator access). The app droplet is always allowed."
  default     = []
}

variable "ssh_key_names" {
  type        = list(string)
  description = "Names of SSH keys already in the DigitalOcean team to inject into root. The hardened image disables root login, so these only matter for a stock image."
  default     = []
}

# ------------------------------------------------------------------ droplet
variable "droplet_size" {
  type        = string
  description = "Droplet size slug. Both colours, Valkey and the edge stack share it."
  default     = "s-2vcpu-4gb"
}

variable "droplet_image" {
  type        = string
  description = "Image id or slug for the droplet. Leave null to use the newest Packer snapshot named \"<project>-hardened-*\"."
  default     = null
}

variable "droplet_backups" {
  type        = bool
  description = "DigitalOcean's weekly droplet backups (+20% of the droplet price). Media lives in Spaces and the database is managed, so nothing on the droplet needs them."
  default     = false
}

# ---------------------------------------------------------------- database
variable "postgres_version" {
  type        = string
  description = "Managed PostgreSQL major version."
  default     = "17"
}

variable "postgres_size" {
  type        = string
  description = "Managed PostgreSQL node size slug."
  default     = "db-s-1vcpu-1gb"
}

variable "postgres_node_count" {
  type        = number
  description = "Managed PostgreSQL node count (1 = no standby)."
  default     = 1
}

# ------------------------------------------------------------------- Spaces
variable "spaces_bucket_name" {
  type        = string
  description = "Globally unique name of the media bucket. Leave null for \"<project>-<environment>-media\"."
  default     = null
}

variable "spaces_cors_origins" {
  type        = list(string)
  description = "Browser origins that may read media with CORS and upload images to the bucket. Null: the canonical site URL."
  default     = null
}

variable "spaces_tmp_expiration_days" {
  type        = number
  description = "Days after which objects under the bucket's tmp/ prefix expire."
  default     = 2

  validation {
    condition     = var.spaces_tmp_expiration_days >= 1
    error_message = "spaces_tmp_expiration_days must be at least 1."
  }
}

# --------------------------------------------------------------- Cloudflare
variable "cloudflare_api_token" {
  type        = string
  sensitive   = true
  description = "AfroUrban's Cloudflare API token (scopes in providers.tf). Set it with export TF_VAR_cloudflare_api_token=\"$AFROURBAN_CLOUDFLARE_API_TOKEN\". Takes precedence over any CLOUDFLARE_API_TOKEN in the environment."

  validation {
    condition     = length(trimspace(var.cloudflare_api_token)) > 0
    error_message = "Set AFROURBAN_CLOUDFLARE_API_TOKEN and export TF_VAR_cloudflare_api_token=\"$AFROURBAN_CLOUDFLARE_API_TOKEN\"."
  }
}

variable "cloudflare_account_id" {
  type        = string
  description = "AfroUrban's Cloudflare account, which owns the zone and the tunnel (dashboard → account home → Account ID)."
}

variable "cloudflare_zone_name" {
  type        = string
  description = "Zone whose DNS Cloudflare hosts."
  default     = "afrourban.co"
}

variable "app_hostnames" {
  type        = list(string)
  description = "Hostnames that serve the site. The first is canonical (SITE_URL, AUTH_URL, email links)."
  default     = ["afrourban.co"]

  validation {
    condition     = length(var.app_hostnames) > 0
    error_message = "Give at least one hostname."
  }
}

variable "redirect_hostnames" {
  type        = list(string)
  description = "Extra hostnames routed through the tunnel that answer 301 to the canonical hostname. Stay within one subdomain level: Cloudflare's free certificate covers only *.<zone>."
  default     = ["www.afrourban.co"]
}

variable "admin_hostname" {
  type        = string
  description = "Staff hostname for Django admin (/admin/), behind Cloudflare Access. The backend refuses to start without it."
  default     = "admin.afrourban.co"
}

variable "admin_access_emails" {
  type        = list(string)
  description = "Emails Cloudflare Access lets onto admin_hostname (they sign in with a passkey). Staff still sign in to Django after that. Keep real addresses in the git-ignored production.tfvars."

  validation {
    condition     = length(var.admin_access_emails) > 0
    error_message = "List at least one email in admin_access_emails."
  }
}

variable "site_access_enabled" {
  type        = bool
  description = "Put the whole public site behind Cloudflare Access until launch (site_access.tf). Launch = set false and apply."
  default     = true
}

variable "site_access_emails" {
  type        = list(string)
  description = "Emails allowed onto the public site while site_access_enabled is true (they sign in with a passkey)."
  default     = []

  validation {
    condition     = !var.site_access_enabled || length(var.site_access_emails) > 0
    error_message = "site_access_enabled is true: list at least one email in site_access_emails."
  }
}

variable "cloudflare_access_team_domain" {
  type        = string
  description = "AfroUrban's Zero Trust team domain, e.g. \"<team>.cloudflareaccess.com\" (Zero Trust → Settings → Custom pages). The backend checks Access tokens against its keys and issuer."
}

variable "content_extra_service_tokens" {
  type        = map(string)
  description = "Service tokens made by hand in Cloudflare that may also use the quiz tool's two paths (content_access.tf): name => token ID, not the client ID or secret."
  default     = {}

  validation {
    condition     = alltrue([for id in values(var.content_extra_service_tokens) : can(regex("^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$", id))])
    error_message = "content_extra_service_tokens takes token IDs (UUIDs), never a client ID or secret."
  }
}

variable "cloudflare_manage_zone_settings" {
  type        = bool
  description = "Manage zone-wide settings (SSL Full, Always Use HTTPS, minimum TLS 1.2)."
  default     = true
}

variable "dns_records" {
  type = map(object({
    name     = string
    type     = string
    content  = string
    priority = optional(number)
    ttl      = optional(number, 1)
    proxied  = optional(bool, false)
    id       = optional(string)
  }))
  description = "Other records in the zone Terraform should own (apex MX, SPF, DMARC, verification records), keyed by a stable label. Set id to the Cloudflare record ID of a record that already exists to adopt it instead of creating a duplicate (scripts/list-dns-records.sh prints these entries)."
  default     = {}

  validation {
    condition     = alltrue([for r in values(var.dns_records) : r.id == null || can(regex("^[0-9a-f]{32}$", r.id))])
    error_message = "dns_records[*].id must be a 32-character Cloudflare record ID."
  }
}

# -------------------------------------------------------------------- email
variable "resend" {
  type = object({
    domain          = string                                        # sending domain verified in Resend: mail.afrourban.co
    dkim_public_key = string                                        # the p= value of Resend's resend._domainkey record
    send_target     = optional(string, "send.forge.rmta.net")       # what Resend lists for the send.<domain> CNAME
    rsend_target    = optional(string, "rsend-euw1.forge.rmta.net") # what Resend lists for the rsend.<domain> CNAME
  })
  description = "Resend sending domain. Sets DEFAULT_FROM_EMAIL to noreply@<domain> and owns the domain's DKIM record and its send and rsend CNAMEs (email_dns.tf). Resend has no Terraform provider: the values come from the domain's page in AfroUrban's Resend account. null leaves those records alone."
  default     = null
}

variable "email_dns_record_ids" {
  type        = map(string)
  description = "Cloudflare record IDs of Resend records that already exist, keyed as in email_dns.tf (resend_dkim, resend_send, resend_rsend). Terraform adopts them instead of creating duplicates."
  default     = {}

  validation {
    condition     = alltrue([for id in values(var.email_dns_record_ids) : can(regex("^[0-9a-f]{32}$", id))])
    error_message = "email_dns_record_ids values must be 32-character Cloudflare record IDs."
  }
}

# ------------------------------------------------------------------- GitHub
variable "github_owner" {
  type        = string
  description = "GitHub user or organization that owns github_repository."
  default     = "ernestjumbe"
}

variable "github_repository" {
  type        = string
  description = "Repository (name only) whose production Actions environment Terraform manages."
  default     = "afrourban"
}

variable "github_deployment_tags" {
  type        = list(string)
  description = "Tag patterns allowed to deploy to production."
  default     = ["v*"]
}

variable "github_deployment_branches" {
  type        = list(string)
  description = "Branch patterns allowed into the production environment. Empty: production is tags-only (design decision 2), so the Rollback workflow is run from a v* tag as well."
  default     = []
}

variable "ssh_known_hosts" {
  type        = string
  description = "The droplet's SSH host key as a known_hosts line (`ssh-keyscan -t ed25519 <droplet_ip>`, run from a trusted network). Null until the droplet exists; deploys fail without it."
  default     = null
}

variable "deploy_firewall_token" {
  type        = string
  description = "AfroUrban DigitalOcean API token with only the firewall:read and firewall:update scopes. The deploy workflow uses it to open SSH to its own runner for the length of a deploy."
  sensitive   = true
}

variable "app_secrets" {
  type        = map(string)
  description = "Third-party credentials Terraform cannot create, written to the GitHub environment as secrets: RESEND_API_KEY (sending-only, restricted to var.resend's domain), and optionally SENTRY_DSN, SENTRY_FRONTEND_DSN and GEOAPIFY_API_KEY (address search; without it people enter addresses by hand). Keep them in the git-ignored production.secrets.tfvars. Empty values are skipped."
  sensitive   = true

  validation {
    condition     = alltrue([for k in nonsensitive(keys(var.app_secrets)) : contains(["RESEND_API_KEY", "SENTRY_DSN", "SENTRY_FRONTEND_DSN", "GEOAPIFY_API_KEY"], k)])
    error_message = "app_secrets accepts RESEND_API_KEY, SENTRY_DSN, SENTRY_FRONTEND_DSN and GEOAPIFY_API_KEY."
  }

  validation {
    condition     = contains(nonsensitive(keys(var.app_secrets)), "RESEND_API_KEY")
    error_message = "app_secrets must contain RESEND_API_KEY: production sends all email through Resend."
  }
}

variable "app_settings" {
  type        = map(string)
  description = "Non-secret application settings written as GitHub environment variables, on top of the defaults in github.tf (e.g. GUNICORN_WORKERS, SENTRY_TRACES_SAMPLE_RATE). Names must be listed in infra/swarm/env/*.keys to reach the app."
  default     = {}
}

variable "gtm_container_id" {
  type        = string
  description = "Google Tag Manager container in AfroUrban's own Tag Manager account. Empty: the site loads no tags. Used when the frontend image is built, so a change needs a new release."
  default     = ""

  validation {
    condition     = var.gtm_container_id == "" || can(regex("^GTM-[A-Z0-9]+$", var.gtm_container_id))
    error_message = "gtm_container_id must look like GTM-XXXXXXX."
  }
}

variable "deploy_settings" {
  type = object({
    backend_replicas  = optional(number, 2)
    frontend_replicas = optional(number, 2)
    worker_replicas   = optional(number, 1)
    standby           = optional(string, "running")
  })
  description = "Swarm sizing per colour. standby = running keeps the previous colour up for an instant rollback; stopped frees its memory (rollback then waits for it to start)."
  default     = {}

  validation {
    condition     = contains(["running", "stopped"], var.deploy_settings.standby)
    error_message = "standby must be running or stopped."
  }
}
