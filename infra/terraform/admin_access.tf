# Cloudflare Access in front of the staff admin hostname (Django /admin/).
#
# Staff open https://<admin_hostname>, confirm their email with a one-time code, then sign in
# to Django. The hostname's DNS record and tunnel route come from local.tunnel_hostnames
# (cloudflare.tf); the gateway serves only /admin/ and /static/ on it (infra/swarm/nginx),
# and the backend verifies the Access JWT against this application's aud
# (config/admin_access.py; github.tf passes it on as CF_ACCESS_ADMIN_AUD).
#
# Grant or remove access by editing admin_access_emails and running terraform apply.

resource "cloudflare_zero_trust_access_policy" "admin_staff" {
  account_id = var.cloudflare_account_id
  name       = "${local.name} admin staff"
  decision   = "allow"
  include    = [for email in var.admin_access_emails : { email = { email = email } }]
}

resource "cloudflare_zero_trust_access_application" "admin" {
  account_id       = var.cloudflare_account_id
  name             = "${local.name} admin"
  type             = "self_hosted"
  domain           = var.admin_hostname
  session_duration = "24h"
  # Only the One-time PIN login when its ID is given; with a single login method Cloudflare
  # can skip its chooser and go straight to the email form.
  allowed_idps              = var.cloudflare_access_otp_idp_id == null ? null : [var.cloudflare_access_otp_idp_id]
  auto_redirect_to_identity = var.cloudflare_access_otp_idp_id != null
  app_launcher_visible      = false

  # The deploy service token is deliberately absent: deploy.sh only checks the public site.
  policies = [{
    id         = cloudflare_zero_trust_access_policy.admin_staff.id
    precedence = 1
  }]
}
