# Offline checks of the configuration's logic: no account, token or network needed.
#   terraform -chdir=infra/terraform init -backend=false && terraform -chdir=infra/terraform test
# Cloud providers are mocked; random and tls run for real (they are local).

mock_provider "digitalocean" {
  mock_data "digitalocean_droplet_snapshot" {
    defaults = { id = "123456" }
  }
  mock_resource "digitalocean_database_cluster" {
    defaults = { port = 25060, private_host = "private-db.example.test" }
  }
  mock_resource "digitalocean_spaces_bucket" {
    defaults = {
      endpoint           = "ams3.digitaloceanspaces.com"
      bucket_domain_name = "afrourban-production-media.ams3.digitaloceanspaces.com"
    }
  }
  # Mocked ids are random strings; the reserved IP needs a numeric droplet id.
  mock_resource "digitalocean_droplet" {
    defaults = { id = "424242" }
  }
  mock_resource "digitalocean_reserved_ip" {
    defaults = { ip_address = "203.0.113.20" }
  }
}

mock_provider "cloudflare" {
  mock_data "cloudflare_zone" {
    defaults = { zone_id = "0123456789abcdef0123456789abcdef" }
  }
}

mock_provider "github" {}

variables {
  cloudflare_api_token          = "test-token"
  cloudflare_account_id         = "test-account"
  cloudflare_access_team_domain = "test.cloudflareaccess.com"
  vpc_ip_range                  = "10.120.32.0/20"
  trusted_ssh_cidrs             = ["203.0.113.10/32"]
  admin_access_emails           = ["staff@example.test"]
  site_access_emails            = ["tester@example.test"]
  deploy_firewall_token         = "test-firewall-token"
  app_secrets                   = { RESEND_API_KEY = "re_test", SENTRY_DSN = "", SENTRY_FRONTEND_DSN = "" }
  resend                        = { domain = "mail.afrourban.co", dkim_public_key = "MIGfTEST" }
}

# apply is safe here: every cloud provider is mocked, so nothing is created.
run "defaults" {
  command = apply

  assert {
    condition     = digitalocean_droplet.app.name == "afrourban-production-app" && digitalocean_tag.app.name == "afrourban-production-app"
    error_message = "Droplet and tag must use the afrourban-production prefix."
  }

  assert {
    condition     = digitalocean_spaces_bucket.media.name == "afrourban-production-media" && digitalocean_spaces_bucket.media.acl == "private"
    error_message = "Media bucket must be afrourban-production-media and not listable."
  }

  assert {
    condition = alltrue([
      for r in digitalocean_spaces_bucket.media.lifecycle_rule : length(r.expiration) == 0 if r.prefix != "tmp/"
    ])
    error_message = "Current files outside tmp/ must never expire: they are images in use."
  }

  assert {
    condition = {
      for r in digitalocean_spaces_bucket.media.lifecycle_rule :
      r.prefix => one([for n in r.noncurrent_version_expiration : n.days]) if r.enabled
    } == { "tmp/" = 1, "media/" = 30 }
    error_message = "Old versions must go after 1 day under tmp/ and 30 days under media/."
  }

  assert {
    condition = (
      toset(one(digitalocean_spaces_bucket_cors_configuration.media.cors_rule).allowed_methods) == toset(["GET", "HEAD", "POST"]) &&
      toset(one(digitalocean_spaces_bucket_cors_configuration.media.cors_rule).allowed_origins) == toset(["https://afrourban.co"])
    )
    error_message = "Only the site itself may upload to the bucket from a browser."
  }

  assert {
    condition     = length([for r in digitalocean_firewall.app.inbound_rule : r if contains(["80", "443"], r.port_range)]) == 0
    error_message = "The cloud firewall must not open 80/443 (traffic arrives through the tunnel)."
  }

  assert {
    condition = (
      contains([for r in digitalocean_firewall.app.outbound_rule : r.port_range if r.protocol == "tcp"], "2587") &&
      length([for r in digitalocean_firewall.app.outbound_rule : r if contains(["25", "465", "587"], r.port_range)]) == 0
    )
    error_message = "Email must leave on 2587: DigitalOcean blocks 25, 465 and 587 on droplets."
  }

  assert {
    condition     = toset(keys(cloudflare_dns_record.app)) == toset(["afrourban.co", "www.afrourban.co", "admin.afrourban.co"])
    error_message = "Tunnel records must cover the apex, www and admin."
  }

  assert {
    condition     = length(cloudflare_zero_trust_access_application.site) == 1
    error_message = "The site must be behind Access before launch."
  }

  assert {
    condition = (
      cloudflare_zero_trust_access_identity_provider.passkeys.type == "passkeys" &&
      alltrue([
        for app in [cloudflare_zero_trust_access_application.admin, cloudflare_zero_trust_access_application.site[0]] :
        tolist(app.allowed_idps) == tolist([cloudflare_zero_trust_access_identity_provider.passkeys.id]) && !app.auto_redirect_to_identity
      ])
    )
    error_message = "People must sign in with passkeys only, on a login page where they can set one up."
  }

  assert {
    condition = (
      [for p in cloudflare_zero_trust_access_application.site[0].policies : p.id] == [cloudflare_zero_trust_access_policy.deploy.id, cloudflare_zero_trust_access_policy.site_testers[0].id] &&
      cloudflare_zero_trust_access_policy.deploy.decision == "non_identity" &&
      [for i in cloudflare_zero_trust_access_policy.deploy.include : i.service_token.token_id] == [cloudflare_zero_trust_access_service_token.deploy.id]
    )
    error_message = "The deploy check must still get through with its service token alone."
  }

  assert {
    condition = toset([for d in cloudflare_zero_trust_access_application.content.destinations : d.uri]) == toset([
      "admin.afrourban.co/api/v1/admin/quizzes", "admin.afrourban.co/api/v1/auth/token",
    ])
    error_message = "The quiz tool may reach only the staff quiz API and its sign-in."
  }

  assert {
    condition = (
      [for p in cloudflare_zero_trust_access_application.content.policies : p.id] == [cloudflare_zero_trust_access_policy.content.id] &&
      cloudflare_zero_trust_access_policy.content.decision == "non_identity" &&
      [for i in cloudflare_zero_trust_access_policy.content.include : i.service_token.token_id] == [cloudflare_zero_trust_access_service_token.content.id]
    )
    error_message = "Only the quiz tool's own service token may open its paths unless others are listed."
  }

  assert {
    condition     = [for p in cloudflare_zero_trust_access_application.admin.policies : p.id] == [cloudflare_zero_trust_access_policy.admin_staff.id]
    error_message = "The admin must stay open to staff emails only, never to a service token."
  }

  assert {
    condition = (
      cloudflare_zero_trust_access_service_token.content.id != cloudflare_zero_trust_access_service_token.deploy.id &&
      cloudflare_zero_trust_access_service_token.content.duration == "8760h"
    )
    error_message = "The quiz tool needs its own token, and it must expire."
  }

  assert {
    condition     = local.generated_secrets.CF_ACCESS_CONTENT_AUD == cloudflare_zero_trust_access_application.content.aud
    error_message = "The backend must check the quiz tool's own audience."
  }

  assert {
    condition = local.secret_names == toset([
      "SECRET_KEY", "AUTH_SECRET", "SQL_PASSWORD", "VALKEY_PASSWORD", "REDIS_URL",
      "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
      "CF_ACCESS_ADMIN_AUD", "CF_ACCESS_CONTENT_AUD", "DEPLOY_SSH_KEY", "DEPLOY_FIREWALL_TOKEN", "CLOUDFLARE_TUNNEL_TOKEN",
      "CF_ACCESS_CLIENT_ID", "CF_ACCESS_CLIENT_SECRET", "RESEND_API_KEY",
    ])
    error_message = "Secret names must match Shared contracts (blank Sentry DSNs are skipped)."
  }

  assert {
    condition     = endswith(local.generated_secrets.REDIS_URL, "@valkey:6379/0") && endswith(local.generated_secrets.CELERY_BROKER_URL, "@valkey:6379/5")
    error_message = "Cache must use Valkey db 0 and Celery db 5."
  }

  assert {
    condition     = length(base64decode(local.generated_secrets.SECRET_KEY)) == 64
    error_message = "SECRET_KEY must be the base64 of a 64-character key."
  }

  assert {
    condition     = local.settings.DJANGO_CSRF_TRUSTED_ORIGINS == "https://admin.afrourban.co" && local.settings.DEFAULT_FROM_EMAIL == "AfroUrban <noreply@mail.afrourban.co>"
    error_message = "Admin CSRF origin and sender address are wrong."
  }

  assert {
    condition     = local.settings.SITE_URL == "https://afrourban.co" && local.settings.USERS_EMAIL_VERIFICATION_BASE_URL == "https://afrourban.co"
    error_message = "Site and email-link URLs must be the canonical apex."
  }

  assert {
    condition     = toset(keys(cloudflare_dns_record.email)) == toset(["resend_dkim", "resend_send", "resend_rsend"])
    error_message = "Resend records: DKIM and the send and rsend CNAMEs."
  }

  assert {
    condition = {
      for key, record in cloudflare_dns_record.email : key => "${record.name} ${record.type} ${record.content}" if key != "resend_dkim"
      } == {
      resend_send  = "send.mail.afrourban.co CNAME send.forge.rmta.net"
      resend_rsend = "rsend.mail.afrourban.co CNAME rsend-euw1.forge.rmta.net"
    }
    error_message = "The send and rsend CNAMEs must match what Resend lists for the domain."
  }

  assert {
    condition     = strcontains(output.ansible_inventory, "ansible_user=afrourban") && strcontains(output.ansible_inventory, "afrourban_trusted_ssh_cidrs=203.0.113.10/32")
    error_message = "Inventory must match infra/ansible/group_vars/all.yml."
  }

  assert {
    condition     = toset(keys(github_repository_environment_deployment_policy.tag)) == toset(["v*"]) && length(github_repository_environment_deployment_policy.branch) == 0
    error_message = "Production must accept v* tags and no branches."
  }
}

run "extra_quiz_service_tokens" {
  command = apply

  variables {
    content_extra_service_tokens = { reader = "00000000-0000-4000-8000-000000000001" }
  }

  assert {
    condition = toset([for i in cloudflare_zero_trust_access_policy.content.include : i.service_token.token_id]) == toset([
      cloudflare_zero_trust_access_service_token.content.id, "00000000-0000-4000-8000-000000000001",
    ])
    error_message = "A listed token must get in next to the quiz tool's own."
  }

  assert {
    condition     = [for p in cloudflare_zero_trust_access_application.admin.policies : p.id] == [cloudflare_zero_trust_access_policy.admin_staff.id]
    error_message = "A listed token must not open the admin."
  }
}

run "rejects_extra_token_that_is_not_an_id" {
  command = plan

  variables {
    content_extra_service_tokens = { reader = "not-a-token-id.access" }
  }

  expect_failures = [var.content_extra_service_tokens]
}

run "launched" {
  command = plan

  variables {
    site_access_enabled = false
    site_access_emails  = []
  }

  assert {
    condition     = length(cloudflare_zero_trust_access_application.site) == 0 && length(cloudflare_zero_trust_access_policy.site_testers) == 0
    error_message = "Launch must remove the site Access application."
  }
}

run "sentry_dsn_written_when_set" {
  command = plan

  variables {
    app_secrets = { RESEND_API_KEY = "re_test", SENTRY_DSN = "https://key@example.test/1", GEOAPIFY_API_KEY = "geoapify_test" }
  }

  assert {
    condition     = contains(local.secret_names, "SENTRY_DSN") && !contains(local.secret_names, "SENTRY_FRONTEND_DSN")
    error_message = "Only non-blank Sentry DSNs become secrets."
  }

  assert {
    condition     = contains(local.secret_names, "GEOAPIFY_API_KEY")
    error_message = "The Geoapify key must reach the GitHub environment."
  }
}

run "tag_manager_off_by_default" {
  command = plan

  assert {
    condition     = length(github_actions_variable.gtm_container_id) == 0
    error_message = "Without a container ID the image must be built without Tag Manager."
  }
}

run "tag_manager_id_reaches_the_image_build" {
  command = plan

  variables {
    gtm_container_id = "GTM-TEST123"
  }

  assert {
    condition     = one(github_actions_variable.gtm_container_id).variable_name == "NEXT_PUBLIC_GTM_ID" && one(github_actions_variable.gtm_container_id).value == "GTM-TEST123"
    error_message = "cd.yml reads the container ID from the NEXT_PUBLIC_GTM_ID repository variable."
  }
}

run "rejects_other_google_ids" {
  command = plan

  variables {
    gtm_container_id = "G-ABC123"
  }

  expect_failures = [var.gtm_container_id]
}

run "rejects_other_environments" {
  command = plan

  variables {
    environment = "staging"
  }

  expect_failures = [var.environment]
}

run "requires_resend_key" {
  command = plan

  variables {
    app_secrets = { SENTRY_DSN = "" }
  }

  expect_failures = [var.app_secrets]
}

run "requires_testers_before_launch" {
  command = plan

  variables {
    site_access_emails = []
  }

  expect_failures = [var.site_access_emails]
}
