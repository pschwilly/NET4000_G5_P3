#!/usr/bin/env bash
# Create .env on first use, render config/templates into config/generated, and
# create self-signed certificates. Safe to repeat; certificates are kept.
set -euo pipefail
[ -f "$(dirname "$0")/../.env" ] || cp "$(dirname "$0")/../.env.example" "$(dirname "$0")/../.env"
. "$(dirname "$0")/lib.sh"

mkdir -p config/generated cert
for template in config/templates/*; do
    # Written in place, so files already mounted in containers keep their inode.
    # shellcheck disable=SC2016
    envsubst '$CORE_PREFIX $DN_PREFIX $UE1_POOL_PREFIX $UE2_POOL_PREFIX' \
        < "$template" > "config/generated/$(basename "$template")"
done
chmod +x config/generated/*.sh

for nf in amf ausf chf nef nrf nssf pcf smf udm udr; do
    [ -s "cert/$nf.key" ] && [ -s "cert/$nf.pem" ] && continue
    openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/O=5g-slicing/CN=${nf^^}" \
        -keyout "cert/$nf.key" -out "cert/$nf.pem" 2>/dev/null
done
echo "Configuration written to config/generated/ (settings: .env)"
