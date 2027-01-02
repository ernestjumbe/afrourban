# Pre-launch: Cloudflare Access in front of the whole public site (decision 7 in
# docs/features/infrastructure/design.md).
#
# Testers open https://afrourban.co, sign in with a passkey (passkeys.tf), and use the
# site normally. The deploy workflow's public check gets through with the service token
# (access.tf). The admin hostname has its own, more specific application (admin_access.tf).
#
# Launch: set site_access_enabled = false in production.tfvars and apply. Terraform deletes
# this application and its tester policy; the site is then public.

resource "cloudflare_zero_trust_access_policy" "site_testers" {
  count = var.site_access_enabled ? 1 : 0

  account_id = var.cloudflare_account_id
  name       = "${local.name} site testers"
  decision   = "allow"
  include    = [for email in var.site_access_emails : { email = { email = email } }]
}

resource "cloudflare_zero_trust_access_application" "site" {
  count = var.site_access_enabled ? 1 : 0

  account_id = var.cloudflare_account_id
  name       = "${local.name} site (pre-launch)"
  type       = "self_hosted"
  destinations = [for hostname in local.site_hostnames : {
    type = "public"
    uri  = hostname
  }]
  session_duration = "168h"
  allowed_idps     = [cloudflare_zero_trust_access_identity_provider.passkeys.id]
  # Keep Cloudflare's login page: people set up their first passkey there.
  auto_redirect_to_identity = false
  app_launcher_visible      = false

  policies = [
    {
      id         = cloudflare_zero_trust_access_policy.deploy.id
      precedence = 1
    },
    {
      id         = cloudflare_zero_trust_access_policy.site_testers[0].id
      precedence = 2
    },
  ]
}
