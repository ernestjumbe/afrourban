# What the GitHub Actions deploy job needs to reach the droplet.

# Deploy key for the `deploy` user (infra/ansible/roles/swarm_host). Its public half is
# installed with a forced `docker system dial-stdio` command, so it can only talk to the
# Docker API. The private half goes to the GitHub environment and nowhere else.
resource "tls_private_key" "deploy" {
  algorithm = "ED25519"
}

# SSH stays closed to GitHub's runners (they use thousands of addresses). For the length of
# a deploy, the workflow adds its own runner's /32 to THIS firewall and removes it again,
# using a token that can only read and update firewalls. Keeping the temporary rule out of
# the main firewall means Terraform never fights the workflow over it.
resource "digitalocean_firewall" "deploy" {
  name = "${local.name}-deploy"
  tags = [digitalocean_tag.app.id]

  # Placeholder so the firewall is never empty: ICMP from inside the VPC only.
  inbound_rule {
    protocol         = "icmp"
    source_addresses = [digitalocean_vpc.this.ip_range]
  }

  lifecycle {
    # Rules left by a deploy that was killed before its clean-up step are removed by the
    # next deploy, not by Terraform.
    ignore_changes = [inbound_rule]
  }
}
