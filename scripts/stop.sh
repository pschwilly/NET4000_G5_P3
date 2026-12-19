#!/usr/bin/env bash
# Stop and remove the containers. Subscribers are kept in the database volume;
# add --purge to delete that too.
set -euo pipefail
. "$(dirname "$0")/lib.sh"

case "${1:-}" in
    "")      docker compose rm -sfv >/dev/null   # -v clears the anonymous volumes only
             docker compose down ;;
    --purge) docker compose down -v ;;
    *)       echo "Usage: $0 [--purge]" >&2; exit 2 ;;
esac
