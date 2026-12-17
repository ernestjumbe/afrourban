terraform {
  # import blocks with for_each (cloudflare.tf, email_dns.tf) need 1.7; CI pins the same
  # minor version as the maintainer's machine so both write the same lock file.
  required_version = ">= 1.17.0"

  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.60"
    }
    github = {
      source  = "integrations/github"
      version = "~> 6.6"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.13"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "~> 4.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # State holds database passwords, Spaces keys and the deploy key. Keep it out of git and
  # in the private, versioned Spaces bucket afrourban-terraform-state: copy
  # backend.hcl.example to backend.hcl and run `terraform init -backend-config=backend.hcl`
  # (infra/docs/digitalocean.md, Remote state). Checks that need no state (CI,
  # `task infra:validate`) run `terraform init -backend=false`.
  backend "s3" {}
}
