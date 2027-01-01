# Passkeys: how people sign in to Cloudflare Access (admin_access.tf, site_access.tf).
#
# Services don't use this. The deploy check and the quiz tool keep their service tokens
# (access.tf, content_access.tf), which never see a login page.
#
# It is the only login method of both applications. Someone without a passkey chooses "Set
# one up" on the login page, and Cloudflare emails a code once to confirm the address. The
# email lists still decide who gets in: a passkey alone grants nothing.
#
# An account has one passkey login method. If the dashboard already lists it, import it
# before the first apply (infra/docs/deployment.md, "Passkeys for people").

resource "cloudflare_zero_trust_access_identity_provider" "passkeys" {
  account_id = var.cloudflare_account_id
  name       = "Passkeys"
  type       = "passkeys"
  config = {
    # Returning people get the browser's passkey prompt without choosing anything.
    login_page_auto_prompt = true
  }
}
