# DNS for the Resend sending domain (var.resend, e.g. mail.afrourban.co) in the Cloudflare
# zone. The domain is on Forge, Resend's newest sending infrastructure: DKIM on <domain>,
# and CNAMEs on send.<domain> and rsend.<domain> that lead to Resend's own SPF and MX. A CNAME
# cannot share its name with other records, so send.<domain> must have no TXT or MX.
# Resend has no Terraform provider: the values come from the domain's page in AfroUrban's
# Resend account, and the domain itself is added there by hand. Check the names below match
# that page before the first apply.
#
# Terraform creates these records. If they already exist in the zone, put their IDs in
# email_dns_record_ids and Terraform adopts them; the first plan then shows imports and at
# most a comment change.
# Apex mail records (MX, SPF, DMARC) are not generated here: adopt them through dns_records.

locals {
  resend_dns = var.resend == null ? {} : {
    resend_dkim  = { name = "resend._domainkey.${var.resend.domain}", type = "TXT", content = "p=${var.resend.dkim_public_key}" }
    resend_send  = { name = "send.${var.resend.domain}", type = "CNAME", content = var.resend.send_target }
    resend_rsend = { name = "rsend.${var.resend.domain}", type = "CNAME", content = var.resend.rsend_target }
  }
}

# Records that already exist in the zone are adopted by id, not created (same as
# dns_records in cloudflare.tf). Once a record is in the state the import does nothing.
import {
  for_each = { for key, id in var.email_dns_record_ids : key => id if contains(keys(local.resend_dns), key) }
  to       = cloudflare_dns_record.email[each.key]
  id       = "${data.cloudflare_zone.this.zone_id}/${each.value}"
}

resource "cloudflare_dns_record" "email" {
  for_each = local.resend_dns

  zone_id = data.cloudflare_zone.this.zone_id
  name    = each.value.name
  type    = each.value.type
  # Cloudflare stores TXT content quoted, in strings of at most 255 characters (a 2048-bit
  # DKIM key needs two).
  content = each.value.type == "TXT" ? format("\"%s\"", join("\" \"", regexall(".{1,255}", each.value.content))) : each.value.content
  ttl     = 1 # automatic
  proxied = false
  comment = "AfroUrban ${each.key} (Terraform: infra/terraform)"
}
