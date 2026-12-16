#!/usr/bin/env bash
# Prints the zone's existing DNS records as `dns_records` entries for a tfvars file, each
# with its Cloudflare record ID so Terraform adopts (imports) it instead of creating a copy.
#
#   infra/terraform/scripts/list-dns-records.sh [zone]        # default: afrourban.co
#
# Needs AFROURBAN_CLOUDFLARE_API_TOKEN (Zone Read and DNS Read on the zone), curl and jq.
# Records Terraform already owns (comment "... (Terraform: infra/terraform)") are skipped.
# Paste the records Terraform should own into production.tfvars. Leave out the records
# Terraform creates itself (the tunnel CNAMEs for afrourban.co, www and admin, which you
# should delete by hand before the first apply if they exist) and the Resend records under
# mail.afrourban.co: their IDs go in email_dns_record_ids instead (email_dns.tf).
set -euo pipefail

zone_name="${1:-afrourban.co}"
token="${AFROURBAN_CLOUDFLARE_API_TOKEN:?set AFROURBAN_CLOUDFLARE_API_TOKEN}"
api="https://api.cloudflare.com/client/v4"

cf() {
  local response
  response=$(curl -fsS -H "Authorization: Bearer $token" "$api/$1") || {
    echo "request to $1 failed (check the token's permissions)" >&2
    exit 1
  }
  if [[ $(jq -r '.success' <<<"$response") != true ]]; then
    jq -r '.errors[] | "cloudflare: \(.code) \(.message)"' <<<"$response" >&2
    exit 1
  fi
  printf '%s\n' "$response"
}

zone_id=$(cf "zones?name=$zone_name" | jq -r '.result[0].id // empty')
[[ -n "$zone_id" ]] || {
  echo "zone $zone_name not found (does the token have Zone Read on it?)" >&2
  exit 1
}

records='[]'
page=1
while :; do
  response=$(cf "zones/$zone_id/dns_records?per_page=500&page=$page")
  records=$(jq -s '.[0] + .[1].result' <(printf '%s' "$records") <(printf '%s' "$response"))
  total_pages=$(jq -r '.result_info.total_pages // 1' <<<"$response")
  ((page >= total_pages)) && break
  page=$((page + 1))
done

# HCL strings are JSON strings, except that ${ and %{ start templates and must be doubled.
hcl=$(jq -r --arg zone "$zone_name" '
  def hcl: tojson | gsub("\\$\\{"; "$${") | gsub("%\\{"; "%%{");
  def record_label:
    (if .name == $zone then "apex" else (.name | rtrimstr("." + $zone)) end)
    | ascii_downcase | gsub("[^a-z0-9]+"; "_") | ltrimstr("_") | rtrimstr("_")
    | (if test("^[0-9]") then "r_" + . else . end);
  [ .[]
    | select((.comment // "") | test("\\(Terraform: infra/terraform\\)$") | not)
    | . + {label: ((.type | ascii_downcase) + "_" + record_label)} ]
  | sort_by(.name, .type, .content)
  | group_by(.label)
  | map(if length == 1 then . else to_entries | map(.value + {label: "\(.value.label)_\(.key + 1)"}) end)
  | flatten
  | "dns_records = {",
    (.[] | "  \(.label) = {\n"
      + "    id       = \(.id | hcl)\n"
      + "    name     = \(.name | hcl)\n"
      + "    type     = \(.type | hcl)\n"
      + "    content  = \(.content | hcl)\n"
      + (if .priority != null then "    priority = \(.priority)\n" else "" end)
      + "    ttl      = \(.ttl)\n"
      + "    proxied  = \(.proxied // false)\n"
      + "  }"),
    "}"
' <<<"$records")

if command -v terraform >/dev/null; then
  terraform fmt - <<<"$hcl"
else
  printf '%s\n' "$hcl"
fi
