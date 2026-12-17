#!/usr/bin/env bash
# Create the local gateway's TLS certificate in infra/nginx/local/certs/ (git-ignored).
# Uses mkcert when installed (trusted by browsers after `mkcert -install`), otherwise a
# self-signed openssl certificate that browsers will warn about. Pass --force to renew.
set -euo pipefail

dir="$(cd "$(dirname "$0")" && pwd)/certs"
cert="$dir/localhost.pem"
key="$dir/localhost-key.pem"

if [[ -f "$cert" && -f "$key" && "${1:-}" != "--force" ]]; then
    echo "Using existing certificate $cert"
    exit 0
fi

mkdir -p "$dir"

if command -v mkcert >/dev/null 2>&1; then
    mkcert -install
    mkcert -cert-file "$cert" -key-file "$key" localhost "*.localhost" 127.0.0.1 ::1
else
    echo "mkcert not found: creating a self-signed certificate (browsers will warn)." >&2
    openssl req -x509 -newkey rsa:2048 -nodes -days 825 \
        -keyout "$key" -out "$cert" -subj "/CN=localhost" \
        -addext "subjectAltName=DNS:localhost,DNS:*.localhost,IP:127.0.0.1,IP:::1"
fi

chmod 644 "$cert" "$key"
echo "Wrote $cert"
