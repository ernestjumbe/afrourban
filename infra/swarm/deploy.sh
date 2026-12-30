#!/usr/bin/env bash
# Blue/green deployment of AfroUrban on a single-node Docker Swarm.
#
#   deploy.sh render-env KEYS_FILE OUT_FILE   write an env file from SECRETS_JSON/VARS_JSON
#   deploy.sh deploy                          release the images to the idle colour and switch
#   deploy.sh switch [blue|green]             move traffic to the other (or given) colour
#   deploy.sh swap                            same as `switch` with no colour (instant rollback)
#   deploy.sh status                          show both colours and which one is live
#
# Talks to the Swarm manager through DOCKER_HOST (ssh://deploy@<droplet> in CI). Nothing
# here needs a shell on the droplet: the deploy user's SSH key only runs
# `docker system dial-stdio` (see infra/ansible/roles/swarm_host).
#
# Deploy, in order (traffic moves only after every check has passed):
#   0. the data stack (Valkey in the swarm) is deployed or confirmed unchanged
#   1. idle colour = the one the gateway is not serving (blue on the very first deploy)
#   2. release job: `manage.py migrate`, `places_load` and `events_set_local_days` with the NEW
#      backend image, while the live colour keeps serving. Migrations must therefore be backward compatible (expand/contract),
#      see infra/docs/deployment.md.
#   3. deploy the idle colour's stack, wait until every task is running and healthy
#   4. smoke job inside the colour's network: backend readiness /api/v1/health/ready/
#      (PostgreSQL and Valkey), frontend /api/health (frontend -> backend) and the home page
#   5. switch: rolling start-first update of the gateway's ACTIVE_COLOR; then a job checks
#      the gateway routes to the new colour and, when PUBLIC_URL is set, the public URL is
#      checked through Cloudflare. A failure here switches straight back.
#   6. hand Celery over: stop the old colour's worker and beat, start the new colour's
#   7. the old colour keeps running as a warm standby, so `switch` is an instant rollback
#      until the next deploy replaces it (STANDBY=stopped scales it to zero instead)
#
# Required environment for deploy:
#   BACKEND_IMAGE, FRONTEND_IMAGE         image references (tag or digest)
#   BACKEND_ENV_FILE, FRONTEND_ENV_FILE   rendered by render-env
#   TUNNEL_TOKEN                          Cloudflare Tunnel connector token
#   VALKEY_PASSWORD                       password of the in-swarm Valkey (data.stack.yml)
#   APP_HOSTNAMES                         space-separated hostnames served by the app
#   PRIMARY_HOSTNAME                      canonical hostname (REDIRECT_HOSTNAMES 301 to it)
# Optional: RELEASE_ID, PUBLIC_URL, REDIRECT_HOSTNAMES, ADMIN_HOSTNAME, BACKEND_REPLICAS (2),
#   FRONTEND_REPLICAS (2), WORKER_REPLICAS (1), STANDBY (running|stopped),
#   READY_TIMEOUT (300 s), JOB_TIMEOUT (900 s),
#   CF_ACCESS_CLIENT_ID + CF_ACCESS_CLIENT_SECRET (Cloudflare Access service token for the
#   PUBLIC_URL check while the site is behind Access; infra/terraform/access.tf)
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT="afrourban"
LABEL_PREFIX="co.afrourban"
EDGE_STACK="${PROJECT}-edge"
DATA_STACK="${PROJECT}-data"
GATEWAY_SERVICE="${EDGE_STACK}_gateway"
SMOKE_IMAGE="curlimages/curl:8.17.0"
COLOR_HEADER="x-afrourban-color"

BACKEND_REPLICAS="${BACKEND_REPLICAS:-2}"
FRONTEND_REPLICAS="${FRONTEND_REPLICAS:-2}"
WORKER_REPLICAS="${WORKER_REPLICAS:-1}"
STANDBY="${STANDBY:-running}"
READY_TIMEOUT="${READY_TIMEOUT:-300}"
JOB_TIMEOUT="${JOB_TIMEOUT:-900}"
RELEASE_ID="${RELEASE_ID:-manual-$(date -u +%Y%m%dT%H%M%SZ)}"

# ------------------------------------------------------------------- output
in_ci() { [[ "${GITHUB_ACTIONS:-}" == "true" ]]; }
log() { printf '%s %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
group() { if in_ci; then echo "::group::$*" >&2; else log "== $*"; fi; }
endgroup() { if in_ci; then echo "::endgroup::" >&2; fi; }
die() {
  if in_ci; then echo "::error::$*" >&2; else log "ERROR: $*"; fi
  exit 1
}
summary() { if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then echo "$*" >>"$GITHUB_STEP_SUMMARY"; fi; }
output() { if [[ -n "${GITHUB_OUTPUT:-}" ]]; then echo "$1=$2" >>"$GITHUB_OUTPUT"; fi; }

require() {
  local name
  for name in "$@"; do
    [[ -n "${!name:-}" ]] || die "$name is required"
  done
}

other_color() { if [[ "$1" == "blue" ]]; then echo green; else echo blue; fi; }
stack_of() { echo "${PROJECT}-$1"; }

# ------------------------------------------------------------- inspection
service_exists() { docker service inspect "$1" >/dev/null 2>&1; }

# The colour the gateway serves, or nothing before the first deploy.
active_color() {
  service_exists "$GATEWAY_SERVICE" || return 0
  docker service inspect "$GATEWAY_SERVICE" \
    --format '{{range .Spec.TaskTemplate.ContainerSpec.Env}}{{println .}}{{end}}' |
    sed -n 's/^ACTIVE_COLOR=//p'
}

service_label() {
  docker service inspect "$1" --format "{{index .Spec.Labels \"$2\"}}" 2>/dev/null || true
}

service_image() {
  docker service inspect "$1" --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' 2>/dev/null || true
}

desired_replicas() {
  docker service inspect "$1" --format '{{if .Spec.Mode.Replicated}}{{.Spec.Mode.Replicated.Replicas}}{{else}}0{{end}}'
}

# `docker stack deploy --detach=false` waits for the stack's services to converge, with no
# time limit: one service that never gets healthy (a crash loop) would hold the deploy until
# the job's own timeout without saying why. This gives it READY_TIMEOUT, then shows each
# service's recent tasks and logs. Usage: stack_deploy [deploy options...] STACK
stack_deploy() {
  local stack="${*: -1}" service limit=()
  # macOS has no `timeout` unless coreutils is installed; run unlimited there.
  if command -v timeout >/dev/null; then limit=(timeout "$READY_TIMEOUT"); fi
  if "${limit[@]}" docker stack deploy --detach=false "$@" >&2; then
    return 0
  fi
  for service in $(docker stack services "$stack" --format '{{.Name}}' 2>/dev/null); do
    echo "--- $service" >&2
    docker service ps "$service" --no-trunc --format '{{.Name}} {{.CurrentState}} {{.Error}}' | head -6 >&2
    docker service logs --tail 30 --timestamps "$service" >&2 2>&1 || true
  done
  die "stack $stack did not converge within ${READY_TIMEOUT}s (see the tasks and logs above)"
}

# Waits until a service has finished updating and every desired task runs a healthy
# container. Healthchecks are read with `docker ps`, which works because the only node is
# the manager DOCKER_HOST points at.
wait_ready() {
  local service="$1" timeout="${2:-$READY_TIMEOUT}" start=$SECONDS
  local desired state running healthy
  log "waiting for $service"
  while true; do
    desired=$(desired_replicas "$service")
    state=$(docker service inspect "$service" --format '{{if .UpdateStatus}}{{.UpdateStatus.State}}{{end}}')
    case "$state" in
      rollback_started | rollback_completed | rollback_paused | paused)
        docker service ps "$service" --no-trunc --format '{{.Name}} {{.CurrentState}} {{.Error}}' | head -10 >&2
        die "$service update failed (state: $state)"
        ;;
    esac
    running=$(docker service ps "$service" --filter desired-state=running --format '{{.CurrentState}}' | grep -c '^Running' || true)
    healthy=$(docker ps --filter "label=com.docker.swarm.service.name=$service" --filter health=healthy -q | wc -l | tr -d ' ')
    # Services without a healthcheck (none, or `disable: true` = NONE) count running tasks.
    case "$(docker service inspect "$service" --format '{{with .Spec.TaskTemplate.ContainerSpec.Healthcheck}}{{index .Test 0}}{{end}}')" in
      '' | NONE) healthy=$running ;;
    esac
    if [[ "$state" != "updating" && "$running" -ge "$desired" && "$healthy" -ge "$desired" ]]; then
      log "$service ready ($healthy/$desired healthy)"
      return 0
    fi
    if ((SECONDS - start > timeout)); then
      docker service ps "$service" --no-trunc --format '{{.Name}} {{.Image}} {{.CurrentState}} {{.Error}}' | head -10 >&2
      docker service logs --tail 50 --timestamps "$service" >&2 2>&1 || true
      die "$service not ready after ${timeout}s ($healthy/$desired healthy, update: ${state:-none})"
    fi
    sleep 5
  done
}

# --------------------------------------------------- shared swarm objects
# The two colour networks and Valkey's volume. Media lives in Spaces, so there is no
# media or upload volume.
ensure_shared() {
  local color
  for color in blue green; do
    if ! docker network inspect "${PROJECT}-$color" >/dev/null 2>&1; then
      log "creating network ${PROJECT}-$color"
      # Attachable so one-off release and smoke jobs can join it.
      docker network create --driver overlay --attachable "${PROJECT}-$color" >/dev/null
    fi
  done
  docker volume inspect "${PROJECT}_valkey" >/dev/null 2>&1 ||
    docker volume create "${PROJECT}_valkey" >/dev/null
}

# Swarm secrets and configs are immutable, so they are named after their content: a new
# value is a new object, and a colour keeps exactly what it was deployed with.
content_name() { printf '%s_%s' "$1" "$(sha256sum "$2" | cut -c1-12)"; }

ensure_secret() {
  local name
  name=$(content_name "$1" "$2")
  docker secret inspect "$name" >/dev/null 2>&1 ||
    docker secret create --label "${LABEL_PREFIX}.managed=true" "$name" "$2" >/dev/null
  echo "$name"
}

ensure_config() {
  local name
  name=$(content_name "$1" "$2")
  docker config inspect "$name" >/dev/null 2>&1 ||
    docker config create --label "${LABEL_PREFIX}.managed=true" "$name" "$2" >/dev/null
  echo "$name"
}

# --------------------------------------------------------------- one-off jobs
# Runs a replicated-job service to completion, prints its logs and removes it.
run_job() {
  local name="$1"
  shift
  local start=$SECONDS state
  docker service create --detach --quiet --name "$name" --mode replicated-job \
    --restart-condition none --with-registry-auth --label "${LABEL_PREFIX}.managed=true" "$@" >/dev/null
  while true; do
    state=$(docker service ps "$name" --format '{{.CurrentState}}' | head -1)
    case "$state" in
      Complete*) break ;;
      Failed* | Rejected* | Shutdown* | Orphaned*)
        docker service logs --raw "$name" >&2 2>&1 || true
        docker service ps "$name" --no-trunc --format '{{.Error}}' >&2 || true
        docker service rm "$name" >/dev/null || true
        die "job $name failed ($state)"
        ;;
    esac
    if ((SECONDS - start > JOB_TIMEOUT)); then
      docker service logs --raw "$name" >&2 2>&1 || true
      docker service rm "$name" >/dev/null || true
      die "job $name timed out after ${JOB_TIMEOUT}s"
    fi
    sleep 3
  done
  docker service logs --raw "$name" >&2 2>&1 || true
  docker service rm "$name" >/dev/null || true
}

job_name() { echo "${PROJECT}-$1-$(date -u +%H%M%S)-$RANDOM"; }

# Migrations and the standard place names, with the new image and the new settings,
# before any of its tasks start. The place names come from a file in the image. They bring
# time zones, which `events_set_local_days` copies to the events.
release_job() {
  local color="$1" backend_secret="$2" load_env="$3"
  group "Release job (migrate, places) on $BACKEND_IMAGE"
  run_job "$(job_name release)" \
    --network "${PROJECT}-$color" \
    --secret "source=$backend_secret,target=backend_env" \
    --config "source=$load_env,target=/etc/afrourban/load-env.sh,mode=0555" \
    --env APP_ENV_FILE=/run/secrets/backend_env \
    --env DJANGO_ENV=production \
    --env DJANGO_SETTINGS_MODULE=config.settings.production \
    --entrypoint "/bin/sh /etc/afrourban/load-env.sh entrypoint" \
    "$BACKEND_IMAGE" \
    sh -c "python manage.py migrate --noinput && python manage.py places_load && python manage.py events_set_local_days"
  endgroup
}

# Deep readiness from inside the colour's own network, before any traffic reaches it.
smoke_color() {
  local color="$1"
  group "Smoke test $color"
  run_job "$(job_name smoke)" --network "${PROJECT}-$color" --entrypoint sh "$SMOKE_IMAGE" -c "
    set -e
    curl -fsS --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 http://backend-$color:8000/api/v1/health/ready/
    echo
    curl -fsS --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 http://frontend-$color:3000/api/health
    echo
    code=\$(curl -sS -o /dev/null -w '%{http_code}' --max-time 20 http://frontend-$color:3000/)
    echo \"home page: \$code\"
    [ \"\$code\" -lt 400 ]
  "
  endgroup
}

# Checks the gateway itself now routes to the colour (through its own healthz and the
# frontend liveness route), still from inside the overlay network.
verify_gateway() {
  local color="$1"
  run_job "$(job_name verify)" --network "${PROJECT}-$color" --entrypoint sh "$SMOKE_IMAGE" -c "
    set -e
    curl -fsS --retry 6 --retry-delay 3 --retry-all-errors http://gateway:8080/healthz | grep -qx 'ok $color'
    curl -fsS --retry 6 --retry-delay 3 --retry-all-errors -H 'Host: $PRIMARY_HOSTNAME' -D - -o /dev/null http://gateway/api/live |
      grep -qi '^$COLOR_HEADER: $color'
    echo 'gateway routes to $color'
  "
}

# Headers for the Cloudflare Access service token, if one is set. curl reads them from a
# file descriptor (-H @file), so the secret never appears in the process list.
access_headers() {
  [[ -n "${CF_ACCESS_CLIENT_ID:-}" && -n "${CF_ACCESS_CLIENT_SECRET:-}" ]] || return 0
  printf 'CF-Access-Client-Id: %s\nCF-Access-Client-Secret: %s\n' \
    "$CF_ACCESS_CLIENT_ID" "$CF_ACCESS_CLIENT_SECRET"
}

# From the runner, through Cloudflare: proves DNS, the tunnel and the gateway all agree.
# While the site is behind Cloudflare Access (infra/terraform/site_access.tf) only the
# deploy service token gets through, so CF_ACCESS_CLIENT_ID/SECRET must be set then.
verify_public() {
  local color="$1" attempt headers
  [[ -n "${PUBLIC_URL:-}" ]] || return 0
  log "checking ${PUBLIC_URL}/api/live serves $color"
  for attempt in $(seq 1 12); do
    if headers=$(curl -fsS --max-time 15 -D - -o /dev/null -H 'Cache-Control: no-cache' \
      -H @<(access_headers) \
      "${PUBLIC_URL}/api/live?deploy=${RELEASE_ID}-${attempt}" 2>/dev/null) &&
      grep -qi "^$COLOR_HEADER: $color" <<<"$headers"; then
      log "public URL serves $color"
      return 0
    fi
    sleep 5
  done
  return 1
}

# ------------------------------------------------------------------ actions
# Valkey, shared by both colours. Redeploying an unchanged stack leaves it running.
deploy_data() {
  local password_file password_secret
  require VALKEY_PASSWORD
  password_file=$(mktemp)
  printf '%s' "$VALKEY_PASSWORD" >"$password_file"
  password_secret=$(ensure_secret "${PROJECT}_valkey_password" "$password_file")
  rm -f "$password_file"

  group "Data stack (Valkey)"
  VALKEY_PASSWORD_SECRET="$password_secret" \
    stack_deploy --quiet -c "$SCRIPT_DIR/data.stack.yml" "$DATA_STACK" >&2
  wait_ready "${DATA_STACK}_valkey"
  endgroup
}

deploy_edge() {
  local color="$1" gateway_config tunnel_secret token_file
  require APP_HOSTNAMES PRIMARY_HOSTNAME TUNNEL_TOKEN
  token_file=$(mktemp)
  printf '%s' "$TUNNEL_TOKEN" >"$token_file"
  tunnel_secret=$(ensure_secret "${PROJECT}_tunnel_token" "$token_file")
  rm -f "$token_file"
  gateway_config=$(ensure_config "${PROJECT}_gateway" "$SCRIPT_DIR/nginx/gateway.conf.template")

  group "Gateway -> $color"
  ACTIVE_COLOR="$color" GATEWAY_CONFIG="$gateway_config" TUNNEL_TOKEN_SECRET="$tunnel_secret" \
    REDIRECT_HOSTNAMES="${REDIRECT_HOSTNAMES:-}" ADMIN_HOSTNAME="${ADMIN_HOSTNAME:-}" \
    stack_deploy --quiet -c "$SCRIPT_DIR/edge.stack.yml" "$EDGE_STACK" >&2
  wait_ready "$GATEWAY_SERVICE"
  wait_ready "${EDGE_STACK}_cloudflared"
  verify_gateway "$color"
  endgroup
}

# Moves traffic to $1 and back to $2 if the public check fails.
switch_traffic() {
  local target="$1" previous="$2"
  deploy_edge "$target"
  if ! verify_public "$target"; then
    if [[ -n "$previous" ]]; then
      log "public check failed: switching back to $previous"
      deploy_edge "$previous"
      die "the public URL did not serve $target; traffic is back on $previous"
    fi
    die "the public URL did not serve $target (first deploy: nothing to switch back to)"
  fi
}

# Celery: stop the old colour completely, then start the new one (never two beats).
handover_workers() {
  local from="$1" to="$2"
  group "Celery ${from:-none} -> $to"
  if [[ -n "$from" ]] && service_exists "$(stack_of "$from")_celery-worker"; then
    docker service scale --detach=false \
      "$(stack_of "$from")_celery-beat=0" "$(stack_of "$from")_celery-worker=0" >&2
  fi
  docker service scale --detach=false \
    "$(stack_of "$to")_celery-worker=$WORKER_REPLICAS" "$(stack_of "$to")_celery-beat=1" >&2
  wait_ready "$(stack_of "$to")_celery-worker"
  wait_ready "$(stack_of "$to")_celery-beat"
  endgroup
}

park_standby() {
  local color="$1"
  [[ -n "$color" && "$STANDBY" == "stopped" ]] || return 0
  service_exists "$(stack_of "$color")_backend" || return 0
  log "STANDBY=stopped: scaling $color to zero"
  docker service scale --detach=false "$(stack_of "$color")_backend=0" "$(stack_of "$color")_frontend=0" >&2
}

# Removes AfroUrban secrets/configs no service uses any more. Swarm refuses to remove one
# that is in use, so the standby colour's configuration is always kept.
prune_objects() {
  local name
  for name in $(docker secret ls --filter "label=${LABEL_PREFIX}.managed=true" --format '{{.Name}}'); do
    docker secret rm "$name" >/dev/null 2>&1 && log "removed unused secret $name" || true
  done
  for name in $(docker config ls --filter "label=${LABEL_PREFIX}.managed=true" --format '{{.Name}}'); do
    docker config rm "$name" >/dev/null 2>&1 && log "removed unused config $name" || true
  done
}

cmd_deploy() {
  require BACKEND_IMAGE FRONTEND_IMAGE BACKEND_ENV_FILE FRONTEND_ENV_FILE TUNNEL_TOKEN \
    APP_HOSTNAMES PRIMARY_HOSTNAME VALKEY_PASSWORD
  [[ -s "$BACKEND_ENV_FILE" && -s "$FRONTEND_ENV_FILE" ]] || die "rendered env files are missing or empty"
  [[ "$STANDBY" == "running" || "$STANDBY" == "stopped" ]] || die "STANDBY must be running or stopped"

  local active target backend_secret frontend_secret load_env
  ensure_shared
  deploy_data
  active=$(active_color)
  target=$(other_color "${active:-green}")
  log "live colour: ${active:-none}; deploying $RELEASE_ID to $target"
  output target_color "$target"
  output previous_color "${active:-}"

  backend_secret=$(ensure_secret "${PROJECT}_backend_env" "$BACKEND_ENV_FILE")
  frontend_secret=$(ensure_secret "${PROJECT}_frontend_env" "$FRONTEND_ENV_FILE")
  load_env=$(ensure_config "${PROJECT}_load_env" "$SCRIPT_DIR/load-env.sh")

  release_job "$target" "$backend_secret" "$load_env"

  group "Deploy stack $(stack_of "$target")"
  COLOR="$target" RELEASE_ID="$RELEASE_ID" \
    BACKEND_IMAGE="$BACKEND_IMAGE" FRONTEND_IMAGE="$FRONTEND_IMAGE" \
    BACKEND_ENV_SECRET="$backend_secret" FRONTEND_ENV_SECRET="$frontend_secret" \
    LOAD_ENV_CONFIG="$load_env" \
    BACKEND_REPLICAS="$BACKEND_REPLICAS" FRONTEND_REPLICAS="$FRONTEND_REPLICAS" \
    WORKER_REPLICAS=0 BEAT_REPLICAS=0 \
    stack_deploy --quiet --prune --resolve-image always --with-registry-auth \
    -c "$SCRIPT_DIR/app.stack.yml" "$(stack_of "$target")" >&2
  wait_ready "$(stack_of "$target")_backend"
  wait_ready "$(stack_of "$target")_frontend"
  endgroup

  smoke_color "$target"
  switch_traffic "$target" "${active:-}"
  handover_workers "${active:-}" "$target"
  park_standby "${active:-}"
  prune_objects

  summary "### Deployed \`$RELEASE_ID\` to **$target**"
  summary ""
  summary "| | |"
  summary "|---|---|"
  summary "| Backend | \`$BACKEND_IMAGE\` |"
  summary "| Frontend | \`$FRONTEND_IMAGE\` |"
  summary "| Previous colour | ${active:-none} (standby: $STANDBY) |"
  summary ""
  summary "Instant rollback: run the **Rollback** workflow from a \`v*\` tag with \`mode: swap\`."
  log "done: $target is live"
}

cmd_switch() {
  local active target release
  active=$(active_color)
  [[ -n "$active" ]] || die "nothing is deployed yet"
  target="${1:-$(other_color "$active")}"
  [[ "$target" == "blue" || "$target" == "green" ]] || die "colour must be blue or green"
  [[ "$target" != "$active" ]] || die "$target is already live"
  service_exists "$(stack_of "$target")_backend" || die "$target has never been deployed"
  release=$(service_label "$(stack_of "$target")_backend" "${LABEL_PREFIX}.release")

  log "switching $active -> $target ($release)"
  if [[ "$(desired_replicas "$(stack_of "$target")_backend")" == "0" ]]; then
    log "$target is parked: starting it"
    docker service scale --detach=false "$(stack_of "$target")_backend=$BACKEND_REPLICAS" \
      "$(stack_of "$target")_frontend=$FRONTEND_REPLICAS" >&2
  fi
  wait_ready "$(stack_of "$target")_backend"
  wait_ready "$(stack_of "$target")_frontend"
  smoke_color "$target"
  switch_traffic "$target" "$active"
  handover_workers "$active" "$target"
  park_standby "$active"

  summary "### Switched traffic **$active → $target**"
  summary ""
  summary "Now serving release \`$release\`."
  output target_color "$target"
  output previous_color "$active"
}

cmd_status() {
  local active color stack
  active=$(active_color)
  printf 'live colour: %s\n\n' "${active:-none}"
  printf '%-6s %-8s %-22s %s\n' COLOUR STATE RELEASE "BACKEND IMAGE"
  for color in blue green; do
    stack=$(stack_of "$color")
    service_exists "${stack}_backend" || {
      printf '%-6s %-8s\n' "$color" absent
      continue
    }
    printf '%-6s %-8s %-22s %s\n' "$color" \
      "$([[ "$color" == "$active" ]] && echo live || echo standby)" \
      "$(service_label "${stack}_backend" "${LABEL_PREFIX}.release")" \
      "$(service_image "${stack}_backend" | sed 's/@sha256:.*//')"
  done
  echo
  docker service ls --filter "label=com.docker.stack.namespace" \
    --format 'table {{.Name}}\t{{.Replicas}}\t{{.Image}}' | sed 's/@sha256:[a-f0-9]*//'
}

# Writes KEY=VALUE lines for the names in KEYS_FILE, taking each value from SECRETS_JSON
# (toJSON(secrets)) or else VARS_JSON (toJSON(vars)). Values never touch the command line.
cmd_render_env() {
  local keys_file="$1" out="$2" raw name optional value missing=() vars_json
  require SECRETS_JSON
  command -v jq >/dev/null || die "jq is required"
  [[ -r "$keys_file" ]] || die "$keys_file is not readable"
  vars_json="${VARS_JSON:-}"
  [[ -n "$vars_json" ]] || vars_json='{}'
  umask 077
  : >"$out"
  while IFS= read -r raw || [[ -n "$raw" ]]; do
    raw="${raw%%#*}"
    raw="${raw//[[:space:]]/}"
    [[ -n "$raw" ]] || continue
    optional=false
    if [[ "$raw" == *"?" ]]; then
      optional=true
      raw="${raw%\?}"
    fi
    name="$raw"
    value=$(jq -r --arg k "$name" '.[$k] // empty' <<<"$SECRETS_JSON")
    if [[ -z "$value" ]]; then
      value=$(jq -r --arg k "$name" '.[$k] // empty' <<<"$vars_json")
    fi
    if [[ -z "$value" ]]; then
      [[ "$optional" == true ]] || missing+=("$name")
      continue
    fi
    [[ "$value" != *$'\n'* ]] || die "$name contains a line break, which an env file cannot hold"
    printf '%s=%s\n' "$name" "$value" >>"$out"
  done <"$keys_file"
  ((${#missing[@]} == 0)) || die "missing in the GitHub Environment: ${missing[*]}"
  log "rendered $(wc -l <"$out" | tr -d ' ') settings from $(basename "$keys_file")"
}

main() {
  local command="${1:-}"
  shift || true
  case "$command" in
    deploy) cmd_deploy ;;
    switch) cmd_switch "$@" ;;
    swap) cmd_switch ;;
    status) cmd_status ;;
    render-env)
      [[ $# -eq 2 ]] || die "usage: deploy.sh render-env KEYS_FILE OUT_FILE"
      cmd_render_env "$1" "$2"
      ;;
    *)
      sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 2
      ;;
  esac
}

main "$@"
