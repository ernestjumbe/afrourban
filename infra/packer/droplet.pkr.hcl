packer {
  required_plugins {
    digitalocean = {
      version = ">= 1.4.1"
      source  = "github.com/digitalocean/digitalocean"
    }
    ansible = {
      version = ">= 1.1.4"
      source  = "github.com/hashicorp/ansible"
    }
  }
}

variable "project" {
  type        = string
  default     = "afrourban"
  description = "Snapshot prefix. infra/terraform picks the newest \"<project>-hardened-*\" snapshot."
}

variable "region" {
  type        = string
  default     = "ams3"
  description = "Build region; the snapshot is created here (Terraform looks it up in the same region)."
}

variable "snapshot_regions" {
  type        = list(string)
  default     = []
  description = "Extra regions to copy the snapshot to."
}

variable "size" {
  type    = string
  default = "s-2vcpu-4gb"
}

variable "base_image" {
  type    = string
  default = "ubuntu-24-04-x64"
}

variable "playbook" {
  type        = string
  default     = "../ansible/site.yml"
  description = "Use ../ansible/hardening.yml for a hardening-only image (no Docker, no do-agent)."
}

locals {
  snapshot_name = "${var.project}-hardened-${formatdate("YYYYMMDD-hhmm", timestamp())}"
}

# Authenticates with DIGITALOCEAN_TOKEN (or DIGITALOCEAN_ACCESS_TOKEN) from the environment.
# Packer generates its own temporary SSH key; the hardening role removes it before the snapshot.
source "digitalocean" "hardened" {
  image            = var.base_image
  region           = var.region
  size             = var.size
  ssh_username     = "root"
  droplet_name     = "${var.project}-image-build"
  snapshot_name    = local.snapshot_name
  snapshot_regions = var.snapshot_regions
  tags             = [var.project, "packer"]
}

build {
  name    = "hardened-image"
  sources = ["source.digitalocean.hardened"]

  # A fresh droplet runs cloud-init and unattended upgrades, which hold the apt lock.
  provisioner "shell" {
    inline = ["cloud-init status --wait"]
  }

  provisioner "ansible" {
    playbook_file = var.playbook
    user          = "root"
    use_proxy     = false
    groups        = ["afrourban"]
    ansible_env_vars = [
      "ANSIBLE_CONFIG=${path.root}/../ansible/ansible.cfg",
      "ANSIBLE_HOST_KEY_CHECKING=False",
    ]
    extra_arguments = ["--extra-vars", "hardening_image_build=true"]
  }

  post-processor "manifest" {
    output     = "manifest.json"
    strip_path = true
  }
}
