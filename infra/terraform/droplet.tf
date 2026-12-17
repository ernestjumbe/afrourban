data "digitalocean_ssh_key" "root" {
  for_each = toset(var.ssh_key_names)
  name     = each.value
}

# Newest hardened snapshot built by infra/packer, unless an explicit image is given.
data "digitalocean_droplet_snapshot" "hardened" {
  count       = var.droplet_image == null ? 1 : 0
  name_regex  = "^${var.project}-hardened-"
  region      = var.region
  most_recent = true
}

resource "digitalocean_tag" "app" {
  name = local.app_tag
}

resource "digitalocean_droplet" "app" {
  name       = "${local.name}-app"
  region     = var.region
  size       = var.droplet_size
  image      = local.droplet_image
  vpc_uuid   = digitalocean_vpc.this.id
  ssh_keys   = [for key in data.digitalocean_ssh_key.root : key.id]
  monitoring = true
  backups    = var.droplet_backups
  ipv6       = true
  tags       = concat(local.tags, [digitalocean_tag.app.id])

  # Account SSH keys and passwords never go in user data (it is readable from the metadata
  # service); the hardened image already carries the admin user's key.
  user_data = <<-EOT
    #cloud-config
    ssh_pwauth: false
    disable_root: true
  EOT

  lifecycle {
    # A new snapshot must not silently replace the running droplet (its Valkey volume holds
    # queued jobs). Roll an image deliberately: terraform apply -replace=digitalocean_droplet.app
    ignore_changes = [image, ssh_keys, user_data]
  }
}

# Stable public address: it survives a droplet rebuild, so nothing that points at it changes.
# The SSH host key does not survive: re-pin ssh_known_hosts after a rebuild.
resource "digitalocean_reserved_ip" "app" {
  region     = var.region
  droplet_id = digitalocean_droplet.app.id
}
