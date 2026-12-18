#!/usr/bin/env bash
# One-time database set-up, as the cluster's admin user (doadmin):
#
#   GRANT USAGE, CREATE ON SCHEMA public TO <app user>
#     PostgreSQL 15+ no longer lets every user create tables in public, and the database
#     belongs to doadmin, so without this the first `migrate` fails with "permission denied
#     for schema public" (django_migrations cannot be created).
#
#   cd infra/terraform && scripts/init-database.sh
#
# Runs psql in a throwaway container ON THE DROPLET, over the VPC: the database firewall
# already admits the droplet, so nothing has to be opened to your own IP. The admin
# password travels over SSH on stdin and never appears on a command line.
#
# Needs: terraform state (run from infra/terraform), SSH access to the droplet as the admin
# user (AFROURBAN_SSH_USER, default afrourban; AFROURBAN_SSH_KEY, default
# ~/.ssh/afrourban_admin). Safe to run again: every statement is idempotent.
set -euo pipefail

ssh_user="${AFROURBAN_SSH_USER:-afrourban}"
ssh_key="${AFROURBAN_SSH_KEY:-$HOME/.ssh/afrourban_admin}"
psql_image="${PSQL_IMAGE:-postgres:17-alpine}"

out() { terraform output -raw "$1"; }

host=$(out droplet_ip)
database=$(out postgres_database)
app_user=$(out postgres_user)
admin_uri="${POSTGRES_ADMIN_URI:-$(out postgres_admin_private_uri)}"

# The admin URI points at the default database; the grant has to run in the app's own.
[[ "$admin_uri" == */defaultdb\?* ]] || {
  echo "unexpected admin URI format (expected .../defaultdb?...)" >&2
  exit 1
}
app_db_uri="${admin_uri/\/defaultdb\?//$database?}"

[[ "$app_user" =~ ^[a-z_][a-z0-9_]*$ ]] || {
  echo "unexpected database user name: $app_user" >&2
  exit 1
}

echo "setting up database $database for $app_user via $ssh_user@$host"

# Line 1 of stdin is the env file for the container; the rest is the SQL.
{
  printf 'ADMIN_URI=%s\n' "$app_db_uri"
  cat <<SQL
\set ON_ERROR_STOP on
GRANT USAGE, CREATE ON SCHEMA public TO "$app_user";
SELECT has_schema_privilege('$app_user', 'public', 'CREATE') AS app_user_can_create;
SQL
} | ssh -i "$ssh_key" -o BatchMode=yes "$ssh_user@$host" "
  set -eu
  umask 077
  env_file=\$(mktemp)
  trap 'rm -f \"\$env_file\"' EXIT
  IFS= read -r line
  printf '%s\n' \"\$line\" >\"\$env_file\"
  docker run --rm -i --env-file \"\$env_file\" '$psql_image' sh -c 'exec psql \"\$ADMIN_URI\" -X -q'
"
