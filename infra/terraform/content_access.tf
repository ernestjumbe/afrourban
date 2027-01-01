# Cloudflare Access for the quiz tool (the afrourban-content repository).
#
# The tool runs on a staff member's computer and sends approved quiz drafts to the staff quiz
# API. It may reach two paths on the admin hostname and nothing else. Access picks the
# application with the most specific path, and that one inherits nothing, so:
#   - the tool's service token does not open /admin/ or /cms/ (admin_access.tf)
#   - a staff member's passkey does not open these two paths
# The gateway allows the same two paths (infra/swarm/nginx), and the backend verifies the
# Access JWT against this application's aud (config/admin_access.py; github.tf passes it on
# as CF_ACCESS_CONTENT_AUD). After Access the tool still signs in as its own staff account.
#
# Other tools can use the same two paths with a service token made by hand in Cloudflare:
# list its ID in content_extra_service_tokens. A token added to the policy only in the
# dashboard loses its access at the next apply.
#
# The tool's own token expires after a year. Renewing, replacing and revoking it:
# infra/docs/deployment.md, "Quiz tool access".

resource "cloudflare_zero_trust_access_service_token" "content" {
  account_id = var.cloudflare_account_id
  name       = "${local.name}-content"
  # Unlike the deploy token this one lives on a laptop, and an expired token stops only the
  # quiz tool.
  duration = "8760h"

  # A policy uses the token, so a replacement must exist before the old one goes.
  lifecycle {
    create_before_destroy = true
  }
}

resource "cloudflare_zero_trust_access_policy" "content" {
  account_id = var.cloudflare_account_id
  name       = "${local.name} quiz tool"
  # Service Auth: a token alone is enough; no login page.
  decision = "non_identity"
  include = [
    for id in concat([cloudflare_zero_trust_access_service_token.content.id], values(var.content_extra_service_tokens)) :
    { service_token = { token_id = id } }
  ]
}

resource "cloudflare_zero_trust_access_application" "content" {
  account_id = var.cloudflare_account_id
  name       = "${local.name} quiz tool"
  type       = "self_hosted"
  # A path also covers everything below it. The gateway narrows the second to exactly
  # /api/v1/auth/token/.
  destinations = [for path in ["api/v1/admin/quizzes", "api/v1/auth/token"] : {
    type = "public"
    uri  = "${var.admin_hostname}/${path}"
  }]
  session_duration     = "1h"
  app_launcher_visible = false

  policies = [{
    id         = cloudflare_zero_trust_access_policy.content.id
    precedence = 1
  }]
}
