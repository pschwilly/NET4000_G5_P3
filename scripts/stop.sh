#!/usr/bin/env bash
# Stop and remove the containers. Subscribers are kept in the database volume;
# add --purge to delete that too.
# The UEs sign off first, so that the UPFs hold no sessions when they are removed.
# Removing UPFs with live sessions can crash the host (docs/troubleshooting.md).
set -euo pipefail
. "$(dirname "$0")/lib.sh"

case "${1:-}" in ""|--purge) ;; *) echo "Usage: $0 [--purge]" >&2; exit 2 ;; esac

if docker exec "$UERANSIM" true 2>/dev/null; then
    kill_iperf
    for ue in $(docker exec "$UERANSIM" ./nr-cli --dump | grep '^imsi-'); do
        docker exec "$UERANSIM" ./nr-cli "$ue" -e "deregister switch-off" >/dev/null || true
    done
    sleep 3
fi

case "${1:-}" in
    "")      docker compose rm -sfv >/dev/null   # -v clears the anonymous volumes only
             docker compose down ;;
    --purge) docker compose down -v ;;
esac
