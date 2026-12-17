#!/bin/sh
# Exports the KEY=VALUE lines of $APP_ENV_FILE (a Swarm secret) and then runs "$@".
#
# Lines are never evaluated by the shell: values may contain spaces, quotes, `$` or `<>`
# and are exported verbatim. Blank lines and lines starting with # are skipped. A variable
# that is already set (from the service's `environment:`) is left alone.
#
# Shipped to the containers as a Swarm config by infra/swarm/deploy.sh.
set -eu

file="${APP_ENV_FILE:-}"
if [ -n "$file" ]; then
  if [ ! -r "$file" ]; then
    echo "load-env: $file is not readable" >&2
    exit 1
  fi
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      '' | '#'*) continue ;;
    esac
    key=${line%%=*}
    case "$key" in
      '' | [0-9]* | *[!A-Za-z0-9_]*)
        echo "load-env: ignoring a line without a valid KEY=" >&2
        continue
        ;;
    esac
    # $key is validated above, so this eval only ever reads a variable.
    eval "already=\${$key+set}"
    if [ -z "$already" ]; then
      # Exports KEY with the rest of the line as its value, verbatim.
      # shellcheck disable=SC2163
      export "$line"
    fi
  done <"$file"
fi

exec "$@"
