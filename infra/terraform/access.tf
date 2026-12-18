# Cloudflare Access: a service token for the deploy workflow's public check.
#
# While the site sits behind Access (site_access.tf), deploy.sh's public check (from the
# GitHub runner, through Cloudflare) would get the Access login page instead of /api/health.
# The token lets it through: github.tf writes its two halves to the environment's secrets
# and deploy.yml passes them to deploy.sh, which sends them as CF-Access-Client-Id/-Secret.
# Without an Access application in front (after launch) the token is simply ignored.
#
# Rotate the secret with: terraform apply -replace=cloudflare_zero_trust_access_service_token.deploy
# (then redeploy so the new secret reaches GitHub before the next deploy).

resource "cloudflare_zero_trust_access_service_token" "deploy" {
  account_id = var.cloudflare_account_id
  name       = "${local.name}-deploy"
  # An expired token would make every deploy fail its last check and switch back.
  duration = "forever"
}

resource "cloudflare_zero_trust_access_policy" "deploy" {
  account_id = var.cloudflare_account_id
  name       = "${local.name} deploy check"
  # Service Auth: the token alone is enough; no login page.
  decision = "non_identity"
  include = [{
    service_token = {
      token_id = cloudflare_zero_trust_access_service_token.deploy.id
    }
  }]
}
