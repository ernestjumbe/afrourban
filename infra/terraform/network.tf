resource "digitalocean_project" "this" {
  name        = local.name
  description = "AfroUrban ${var.environment} infrastructure"
  purpose     = "Web Application"
  environment = "Production"
}

resource "digitalocean_project_resources" "this" {
  project = digitalocean_project.this.id
  resources = [
    digitalocean_droplet.app.urn,
    digitalocean_reserved_ip.app.urn,
    digitalocean_database_cluster.postgres.urn,
    digitalocean_spaces_bucket.media.urn,
  ]
}

resource "digitalocean_vpc" "this" {
  name     = "${local.name}-vpc"
  region   = var.region
  ip_range = var.vpc_ip_range
}

# The droplet's first line of defence; UFW (Ansible hardening role) is the second.
# Docker writes its own iptables rules and bypasses UFW for published ports, so this cloud
# firewall is what actually keeps container ports off the internet. Web traffic arrives only
# through the Cloudflare Tunnel, which dials out: no inbound 80/443 at all.
resource "digitalocean_firewall" "app" {
  name = "${local.name}-app"
  tags = [digitalocean_tag.app.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = var.trusted_ssh_cidrs
  }

  # HTTP(S): package mirrors, GHCR, Resend, Sentry, Spaces, Cloudflare's Access keys.
  dynamic "outbound_rule" {
    for_each = ["80", "443"]
    content {
      protocol              = "tcp"
      port_range            = outbound_rule.value
      destination_addresses = ["0.0.0.0/0", "::/0"]
    }
  }

  # Resend's other STARTTLS port: DigitalOcean blocks 25, 465 and 587 on droplets.
  outbound_rule {
    protocol              = "tcp"
    port_range            = "2587"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  # Cloudflare Tunnel (cloudflared) prefers QUIC on 7844/udp and falls back to TCP.
  dynamic "outbound_rule" {
    for_each = ["udp", "tcp"]
    content {
      protocol              = outbound_rule.value
      port_range            = "7844"
      destination_addresses = ["0.0.0.0/0", "::/0"]
    }
  }

  dynamic "outbound_rule" {
    for_each = ["tcp", "udp"]
    content {
      protocol              = outbound_rule.value
      port_range            = "53"
      destination_addresses = ["0.0.0.0/0", "::/0"]
    }
  }

  # NTP: auditd, TLS and JWT expiry all depend on a correct clock.
  outbound_rule {
    protocol              = "udp"
    port_range            = "123"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  # Managed PostgreSQL (25060), reached over the VPC only.
  outbound_rule {
    protocol              = "tcp"
    port_range            = "25060"
    destination_addresses = [digitalocean_vpc.this.ip_range]
  }

  outbound_rule {
    protocol              = "icmp"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}
