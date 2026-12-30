# The GitHub "production" environment: which refs may deploy to it, and every variable and
# secret the deploy workflow (.github/workflows/deploy.yml) reads. Nothing here is set by
# hand in GitHub. Names follow "Shared contracts" in docs/features/infrastructure/tasks.md
# and infra/swarm/env/*.keys.

# Django's SECRET_KEY. The backend base64-decodes the value it reads (config/settings/
# secrets.py), so the GitHub secret holds base64encode() of this.
resource "random_password" "secret_key" {
  length  = 64
  special = false
}

# Auth.js session encryption key.
resource "random_password" "auth_secret" {
  length  = 48
  special = false
}

# Valkey runs in the swarm (infra/swarm/data.stack.yml). Alphanumeric, so it needs no
# escaping in the URLs below or in Valkey's config file.
resource "random_password" "valkey" {
  length  = 48
  special = false
}

# No required reviewers (private repository on GitHub Free, design decision 2).
resource "github_repository_environment" "this" {
  repository          = var.github_repository
  environment         = var.environment
  prevent_self_review = false
  can_admins_bypass   = true

  # Only v* tags may deploy (design decision 2). Rollback is run from a v* tag too.
  deployment_branch_policy {
    protected_branches     = false
    custom_branch_policies = true
  }
}

resource "github_repository_environment_deployment_policy" "tag" {
  for_each    = toset(var.github_deployment_tags)
  repository  = var.github_repository
  environment = github_repository_environment.this.environment
  tag_pattern = each.value
}

resource "github_repository_environment_deployment_policy" "branch" {
  for_each       = toset(var.github_deployment_branches)
  repository     = var.github_repository
  environment    = github_repository_environment.this.environment
  branch_pattern = each.value
}

# cd.yml deploys only while this exists, so a fork or a fresh clone without production
# infrastructure never tries.
resource "github_actions_variable" "production_enabled" {
  repository    = var.github_repository
  variable_name = "PRODUCTION_ENABLED"
  value         = "true"
}

# Next.js needs the container ID when cd.yml builds the image. That job is outside the
# production environment, so this is a repository variable. It is public, not a secret.
resource "github_actions_variable" "gtm_container_id" {
  count = var.gtm_container_id == "" ? 0 : 1

  repository    = var.github_repository
  variable_name = "NEXT_PUBLIC_GTM_ID"
  value         = var.gtm_container_id
}

locals {
  # Valkey on the colour's overlay network (plain TCP: it never leaves the droplet).
  # Database 0 is the cache, database 5 is Celery.
  valkey_base = "redis://:${random_password.valkey.result}@valkey:6379"

  generated_secrets = {
    SECRET_KEY            = base64encode(random_password.secret_key.result)
    AUTH_SECRET           = random_password.auth_secret.result
    SQL_PASSWORD          = digitalocean_database_user.app.password
    VALKEY_PASSWORD       = random_password.valkey.result
    REDIS_URL             = "${local.valkey_base}/0"
    CELERY_BROKER_URL     = "${local.valkey_base}/5"
    CELERY_RESULT_BACKEND = "${local.valkey_base}/5"
    AWS_ACCESS_KEY_ID     = digitalocean_spaces_key.app.access_key
    AWS_SECRET_ACCESS_KEY = digitalocean_spaces_key.app.secret_key
    CF_ACCESS_ADMIN_AUD   = cloudflare_zero_trust_access_application.admin.aud
    CF_ACCESS_CONTENT_AUD = cloudflare_zero_trust_access_application.content.aud
    # Deploy plumbing
    DEPLOY_SSH_KEY          = tls_private_key.deploy.private_key_openssh
    DEPLOY_FIREWALL_TOKEN   = var.deploy_firewall_token
    CLOUDFLARE_TUNNEL_TOKEN = data.cloudflare_zero_trust_tunnel_cloudflared_token.app.token
    # Lets deploy.sh's public check through Cloudflare Access (access.tf)
    CF_ACCESS_CLIENT_ID     = cloudflare_zero_trust_access_service_token.deploy.client_id
    CF_ACCESS_CLIENT_SECRET = cloudflare_zero_trust_access_service_token.deploy.client_secret
  }

  # Optional app secrets (Sentry DSNs) left blank are not written. Which names are set is
  # not secret, so the filtered key list is declassified for for_each.
  app_secret_names = nonsensitive(toset([for k, v in var.app_secrets : k if v != ""]))

  # for_each keys must not depend on sensitive values: generated names are listed
  # statically.
  secret_names = setunion(
    [
      "SECRET_KEY", "AUTH_SECRET", "SQL_PASSWORD", "VALKEY_PASSWORD", "REDIS_URL",
      "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
      "CF_ACCESS_ADMIN_AUD", "CF_ACCESS_CONTENT_AUD", "DEPLOY_SSH_KEY", "DEPLOY_FIREWALL_TOKEN", "CLOUDFLARE_TUNNEL_TOKEN",
      "CF_ACCESS_CLIENT_ID", "CF_ACCESS_CLIENT_SECRET",
    ],
    local.app_secret_names,
  )

  sending_domain = try(var.resend.domain, "mail.${var.cloudflare_zone_name}")

  default_settings = {
    # Deploy plumbing
    DROPLET_IP         = digitalocean_reserved_ip.app.ip_address
    DEPLOY_FIREWALL_ID = digitalocean_firewall.deploy.id
    SSH_KNOWN_HOSTS    = coalesce(var.ssh_known_hosts, "# run ssh-keyscan and set var.ssh_known_hosts")
    PUBLIC_URL         = local.app_url
    PRIMARY_HOSTNAME   = local.primary_hostname
    APP_HOSTNAMES      = join(" ", var.app_hostnames)
    REDIRECT_HOSTNAMES = join(" ", var.redirect_hostnames)
    ADMIN_HOSTNAME     = var.admin_hostname
    BACKEND_REPLICAS   = tostring(var.deploy_settings.backend_replicas)
    FRONTEND_REPLICAS  = tostring(var.deploy_settings.frontend_replicas)
    WORKER_REPLICAS    = tostring(var.deploy_settings.worker_replicas)
    STANDBY            = var.deploy_settings.standby

    # Django. Only the admin hostname reaches Django from outside (the gateway sends the
    # public hostnames to the frontend); inside the swarm the frontend calls backend:8000.
    DJANGO_ENV                        = "production"
    DJANGO_ALLOWED_HOSTS              = join(",", [var.admin_hostname, "backend", "backend-blue", "backend-green", "localhost", "127.0.0.1"])
    DJANGO_CSRF_TRUSTED_ORIGINS       = "https://${var.admin_hostname}"
    CF_ACCESS_TEAM_DOMAIN             = var.cloudflare_access_team_domain
    USERS_EMAIL_VERIFICATION_BASE_URL = local.app_url
    DEFAULT_FROM_EMAIL                = "AfroUrban <noreply@${local.sending_domain}>"
    SENTRY_ENVIRONMENT                = var.environment

    # Managed PostgreSQL over the VPC (the password is a secret)
    SQL_HOST     = digitalocean_database_cluster.postgres.private_host
    SQL_PORT     = tostring(digitalocean_database_cluster.postgres.port)
    SQL_DATABASE = digitalocean_database_db.app.name
    SQL_USER     = digitalocean_database_user.app.name

    # Media in Spaces. Files are served from the bucket's own hostname.
    MEDIA_S3_BUCKET        = digitalocean_spaces_bucket.media.name
    MEDIA_S3_REGION        = var.region
    MEDIA_S3_ENDPOINT_URL  = "https://${digitalocean_spaces_bucket.media.endpoint}"
    MEDIA_S3_CUSTOM_DOMAIN = digitalocean_spaces_bucket.media.bucket_domain_name

    # Frontend and Auth.js
    SITE_URL        = local.app_url
    AUTH_URL        = local.app_url
    AUTH_TRUST_HOST = "true"
  }

  settings = merge(local.default_settings, var.app_settings)

  # Only var-derived settings can be empty. Filtering on resource-derived values would make
  # the key set unknown at plan time, so those are never inspected.
  maybe_empty_settings = distinct(concat(["REDIRECT_HOSTNAMES"], keys(var.app_settings)))
}

resource "github_actions_environment_secret" "this" {
  for_each = local.secret_names

  repository  = var.github_repository
  environment = github_repository_environment.this.environment
  secret_name = each.key
  value       = merge(local.generated_secrets, var.app_secrets)[each.key]
}

resource "github_actions_environment_variable" "this" {
  for_each = {
    for k, v in local.settings : k => v
    if !contains(local.maybe_empty_settings, k) || v != ""
  }

  repository    = var.github_repository
  environment   = github_repository_environment.this.environment
  variable_name = each.key
  value         = each.value
}
