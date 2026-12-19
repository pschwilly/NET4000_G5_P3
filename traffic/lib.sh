# Shared by steady.sh and random.sh: source it, do not run it.
# shellcheck shell=bash
. "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"

kill_iperf() { docker exec "$UERANSIM" pkill -9 iperf3 >/dev/null 2>&1 || true; }

stop_traffic() {
    trap - INT TERM
    echo "Stopping all traffic..."
    kill_iperf
    exit 0
}

# Sleep that a signal can interrupt.
pause() { sleep "$1" & wait $!; }

# send <ue number> <TCP|UDP> <Mbps> <seconds> [extra iperf3 options]
send() {
    local ue=$1 proto=$2 mbps=$3 seconds=$4 ip port; shift 4
    if [ "$ue" = 1 ]; then ip=$UE1_IP port=$IPERF_PORT_UE1; else ip=$UE2_IP port=$IPERF_PORT_UE2; fi
    [ "$proto" = UDP ] && set -- -u "$@"
    echo "  UE$ue: $proto ${mbps} Mbps${*:+ ($*)}"
    docker exec "$UERANSIM" iperf3 -c "$IPERF_SERVER" -p "$port" -B "$ip" -b "${mbps}M" -t "$seconds" "$@" >/dev/null 2>&1 &
}
