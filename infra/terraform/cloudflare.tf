# Cloudflare: a remotely managed tunnel, its routes, and the DNS records that point the
# site's hostnames at it. The droplet publishes no ports: cloudflared (in the afrourban-edge
# Swarm stack) dials out to Cloudflare, so the cloud firewall keeps 80/443 closed.

data "cloudflare_zone" "this" {
  filter = {
    name = var.cloudflare_zone_name
  }
}

resource "random_bytes" "tunnel_secret" {
  length = 32
}

resource "cloudflare_zero_trust_tunnel_cloudflared" "app" {
  account_id    = var.cloudflare_account_id
  name          = local.name
  config_src    = "cloudflare"
  tunnel_secret = random_bytes.tunnel_secret.base64
}

# Every hostname goes to the gateway service; it picks the live colour, answers the redirect
# hostnames with a 301 and serves only /admin/ and /static/ on the admin hostname. Anything
# else gets a 404 at Cloudflare's edge.
resource "cloudflare_zero_trust_tunnel_cloudflared_config" "app" {
  account_id = var.cloudflare_account_id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.app.id

  config = {
    ingress = concat(
      [for hostname in local.tunnel_hostnames : {
        hostname = hostname
        service  = "http://gateway:80"
        origin_request = {
          connect_timeout    = 10
          keep_alive_timeout = 90
        }
      }],
      [{ service = "http_status:404" }],
    )
  }
}

# The connector token cloudflared runs with; github.tf writes it to the GitHub environment.
data "cloudflare_zero_trust_tunnel_cloudflared_token" "app" {
  account_id = var.cloudflare_account_id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.app.id
}

resource "cloudflare_dns_record" "app" {
  for_each = toset(local.tunnel_hostnames)

  zone_id = data.cloudflare_zone.this.zone_id
  name    = each.value
  type    = "CNAME"
  content = "${cloudflare_zero_trust_tunnel_cloudflared.app.id}.cfargotunnel.com"
  proxied = true
  ttl     = 1 # automatic; required for proxied records
  comment = "AfroUrban ${var.environment} (Terraform: infra/terraform)"
}

# Records that already exist in the zone (those with an id) are adopted, not created.
# Importing is a one-time step; once a record is in the state this block does nothing,
# so the id can stay in the tfvars.
import {
  for_each = { for key, record in var.dns_records : key => record if record.id != null }
  to       = cloudflare_dns_record.extra[each.key]
  id       = "${data.cloudflare_zone.this.zone_id}/${each.value.id}"
}

resource "cloudflare_dns_record" "extra" {
  for_each = var.dns_records

  zone_id  = data.cloudflare_zone.this.zone_id
  name     = each.value.name
  type     = each.value.type
  content  = each.value.content
  priority = each.value.priority
  ttl      = each.value.ttl
  proxied  = each.value.proxied
  comment  = "AfroUrban ${each.key} (Terraform: infra/terraform)"
}

# Zone-wide settings. "full" makes Cloudflare use HTTPS to any proxied origin that is not
# the tunnel; the tunnel itself is always encrypted.
locals {
  zone_settings = var.cloudflare_manage_zone_settings ? {
    ssl              = "full"
    always_use_https = "on"
    min_tls_version  = "1.2"
  } : {}
}

resource "cloudflare_zone_setting" "this" {
  for_each = local.zone_settings

  zone_id    = data.cloudflare_zone.this.zone_id
  setting_id = each.key
  value      = each.value
}
