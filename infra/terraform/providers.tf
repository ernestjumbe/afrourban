# Every credential here belongs to AfroUrban. The DigitalOcean team is shared with another
# project, so never export that project's tokens in the same shell.

# Authenticates with DIGITALOCEAN_TOKEN. Managing the Spaces bucket also needs
# SPACES_ACCESS_KEY_ID and SPACES_SECRET_ACCESS_KEY in the environment.
provider "digitalocean" {}

# Authenticates with GITHUB_TOKEN: a fine-grained token for this repository only, with
# Administration, Environments, Secrets and Variables set to read and write.
provider "github" {
  owner = var.github_owner
}

# Authenticates with AFROURBAN_CLOUDFLARE_API_TOKEN, passed in as var.cloudflare_api_token
# (export TF_VAR_cloudflare_api_token="$AFROURBAN_CLOUDFLARE_API_TOKEN"). Scopes: Account:
# Cloudflare Tunnel edit, Access: Apps and Policies edit, Access: Service Tokens edit,
# Access: Organizations, Identity Providers, and Groups edit (the passkey login); Zone:
# DNS edit and Zone Settings edit on var.cloudflare_zone_name.
# Set explicitly so a CLOUDFLARE_API_TOKEN left over from another project is never used.
provider "cloudflare" {
  api_token = var.cloudflare_api_token
}
