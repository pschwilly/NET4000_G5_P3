# Shared by the other scripts: source it, do not run it.
# Loads settings and defines container names and UE addresses.
# shellcheck shell=bash disable=SC2034
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

# .env.example supplies defaults for anything missing from .env.
set -a
. ./.env.example
# shellcheck disable=SC1091
[ -f .env ] && . ./.env
set +a

UPF1="${CONTAINER_PREFIX}upf1"
UPF2="${CONTAINER_PREFIX}upf2"
UERANSIM="${CONTAINER_PREFIX}ueransim"
UE1_IP="${UE1_POOL_PREFIX}.0.1"
UE2_IP="${UE2_POOL_PREFIX}.0.1"
IPERF_SERVER="${DN_PREFIX}.2"

die() { echo "ERROR: $*" >&2; exit 1; }

# True when interface $1 in the UERANSIM container holds address $2.
ue_ready() { docker exec "$UERANSIM" ip -4 -o addr show "$1" 2>/dev/null | grep -qF " $2/"; }

kill_iperf() { docker exec "$UERANSIM" pkill -9 iperf3 >/dev/null 2>&1 || true; }

require_ues() {
    if ! ue_ready "$TC_IFACE_UE1" "$UE1_IP" || ! ue_ready "$TC_IFACE_UE2" "$UE2_IP"; then
        die "The UEs are not connected. Run scripts/start.sh, then scripts/status.sh."
    fi
}
