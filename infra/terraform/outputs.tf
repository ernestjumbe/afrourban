output "droplet_ip" {
  description = "Reserved (stable) public IPv4 of the app droplet."
  value       = digitalocean_reserved_ip.app.ip_address
}

output "reserved_ip" {
  description = "Same as droplet_ip (kept for scripts that name it this way)."
  value       = digitalocean_reserved_ip.app.ip_address
}

output "droplet_private_ip" {
  description = "Private VPC address of the app droplet."
  value       = digitalocean_droplet.app.ipv4_address_private
}

output "droplet_image" {
  description = "Image the droplet was created from."
  value       = digitalocean_droplet.app.image
}

output "deploy_firewall_id" {
  description = "Firewall the deploy workflow opens to its runner for the length of a deploy."
  value       = digitalocean_firewall.deploy.id
}

output "deploy_ssh_public_key" {
  description = "Public half of the GitHub Actions deploy key, for infra/ansible/swarm.yml (AFROURBAN_DEPLOY_SSH_PUBLIC_KEY)."
  value       = tls_private_key.deploy.public_key_openssh
}

output "ansible_inventory" {
  description = "INI inventory for infra/ansible (save as infra/ansible/inventory/production.ini)."
  value       = <<-EOT
    [afrourban]
    ${local.name}-app ansible_host=${digitalocean_reserved_ip.app.ip_address}

    [${var.environment}:children]
    afrourban

    [afrourban:vars]
    # After hardening only the admin user can log in; root login is disabled.
    ansible_user=afrourban
    ansible_ssh_private_key_file=~/.ssh/afrourban_admin
    # Never banned by fail2ban (group_vars/all.yml); the same list the cloud firewall admits.
    afrourban_trusted_ssh_cidrs=${join(" ", var.trusted_ssh_cidrs)}
  EOT
}

output "database_private_host" {
  description = "Private (VPC) host of the managed PostgreSQL cluster (SQL_HOST)."
  value       = digitalocean_database_cluster.postgres.private_host
}

output "postgres_port" {
  value = digitalocean_database_cluster.postgres.port
}

output "postgres_database" {
  value = digitalocean_database_db.app.name
}

output "postgres_user" {
  value = digitalocean_database_user.app.name
}

output "postgres_password" {
  value     = digitalocean_database_user.app.password
  sensitive = true
}

output "postgres_admin_private_uri" {
  description = "doadmin connection URI on the VPC host, for scripts/init-database.sh (run from the droplet)."
  value       = digitalocean_database_cluster.postgres.private_uri
  sensitive   = true
}

output "spaces_bucket" {
  value = digitalocean_spaces_bucket.media.name
}

output "spaces_endpoint" {
  value = "https://${digitalocean_spaces_bucket.media.endpoint}"
}

output "media_base_url" {
  description = "Where uploaded media is served from."
  value       = "https://${digitalocean_spaces_bucket.media.bucket_domain_name}/media/"
}

output "app_url" {
  description = "Canonical public URL of the site (through the Cloudflare Tunnel)."
  value       = local.app_url
}

output "tunnel_id" {
  value = cloudflare_zero_trust_tunnel_cloudflared.app.id
}

output "admin_access_aud" {
  description = "Audience (AUD) tag of the admin Access application; the backend checks Access tokens against it (CF_ACCESS_ADMIN_AUD)."
  value       = cloudflare_zero_trust_access_application.admin.aud
}

output "site_access_enabled" {
  description = "Whether the public site is still behind Cloudflare Access (pre-launch)."
  value       = var.site_access_enabled
}

# The deploy service token, for checking the site by hand while it is behind Access
# (infra/docs/deployment.md, "Check production"). The secret prints only with -raw.
output "deploy_access_client_id" {
  description = "Client ID of the deploy service token (CF-Access-Client-Id header)."
  value       = cloudflare_zero_trust_access_service_token.deploy.client_id
}

output "deploy_access_client_secret" {
  description = "Client secret of the deploy service token (CF-Access-Client-Secret header)."
  value       = cloudflare_zero_trust_access_service_token.deploy.client_secret
  sensitive   = true
}

# The quiz tool's service token, for its .env file (infra/docs/deployment.md, "Quiz tool
# access"). The secret prints only with -raw.
output "content_access_client_id" {
  description = "Client ID of the quiz tool's service token (CF-Access-Client-Id header)."
  value       = cloudflare_zero_trust_access_service_token.content.client_id
}

output "content_access_client_secret" {
  description = "Client secret of the quiz tool's service token (CF-Access-Client-Secret header)."
  value       = cloudflare_zero_trust_access_service_token.content.client_secret
  sensitive   = true
}

output "content_access_expires_at" {
  description = "When the quiz tool's service token stops working."
  value       = cloudflare_zero_trust_access_service_token.content.expires_at
}
