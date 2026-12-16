locals {
  name = "${var.project}-${var.environment}"

  # Tags are how the database firewall and the cloud firewalls find the app droplet, so a
  # replaced droplet keeps its access without editing any rule.
  app_tag = "${local.name}-app"
  tags    = [var.project, var.environment]

  droplet_image = coalesce(var.droplet_image, try(data.digitalocean_droplet_snapshot.hardened[0].id, null))

  spaces_bucket_name = coalesce(var.spaces_bucket_name, "${local.name}-media")

  primary_hostname = var.app_hostnames[0]
  app_url          = "https://${local.primary_hostname}"
  # Public hostnames (the site) and every hostname the tunnel routes to the gateway.
  site_hostnames   = concat(var.app_hostnames, var.redirect_hostnames)
  tunnel_hostnames = concat(local.site_hostnames, [var.admin_hostname])
}
