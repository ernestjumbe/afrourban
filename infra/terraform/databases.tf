# Managed PostgreSQL in the VPC; the app uses its private host. The firewall admits the
# tagged app droplet plus any operator CIDRs and nothing else. Valkey is not managed: it
# runs in the swarm on the droplet (infra/swarm/data.stack.yml).

resource "digitalocean_database_cluster" "postgres" {
  name                 = "${local.name}-postgres"
  engine               = "pg"
  version              = var.postgres_version
  size                 = var.postgres_size
  node_count           = var.postgres_node_count
  region               = var.region
  private_network_uuid = digitalocean_vpc.this.id
  tags                 = local.tags

  maintenance_window {
    day  = "sunday"
    hour = "03:00:00"
  }

  # Holds every account and event. Neither `terraform destroy` nor a change that forces a
  # new cluster may delete it (infra/docs/rebuild-production.md, "Tearing down").
  lifecycle {
    prevent_destroy = true
  }
}

resource "digitalocean_database_db" "app" {
  cluster_id = digitalocean_database_cluster.postgres.id
  name       = var.project
}

resource "digitalocean_database_user" "app" {
  cluster_id = digitalocean_database_cluster.postgres.id
  name       = var.project

  # Create stores the API's default settings in state; with none configured, Terraform then
  # plans an update and the provider sends an empty PUT that DigitalOcean rejects (400).
  lifecycle {
    ignore_changes = [settings]
  }
}

resource "digitalocean_database_firewall" "postgres" {
  cluster_id = digitalocean_database_cluster.postgres.id

  rule {
    type  = "tag"
    value = digitalocean_tag.app.name
  }

  dynamic "rule" {
    for_each = var.trusted_database_cidrs
    content {
      type  = "ip_addr"
      value = rule.value
    }
  }
}
