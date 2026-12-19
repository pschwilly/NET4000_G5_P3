#!/usr/bin/env bash
# Measure what each slice can carry with no controller running. Each iperf3 run
# is saved as JSON in results/baseline/. Takes about 5 minutes by default.
#   scripts/baseline_test.sh [seconds per test, default 30]
set -euo pipefail
. "$(dirname "$0")/lib.sh"
seconds=${1:-30}
require_ues
out="results/baseline/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$out"

# run <output name> <ue> <Mbps> [extra iperf3 options]
run() {
    local name=$1 ue=$2 mbps=$3 ip port; shift 3
    if [ "$ue" = 1 ]; then ip=$UE1_IP port=$IPERF_PORT_UE1; else ip=$UE2_IP port=$IPERF_PORT_UE2; fi
    echo "$name"
    docker exec "$UERANSIM" iperf3 -c "$IPERF_SERVER" -p "$port" -B "$ip" -b "${mbps}M" -t "$seconds" "$@" --json > "$out/$name.json"
}

for ue in 1 2; do
    run "ue${ue}_low_10m" $ue 10
    run "ue${ue}_medium_25m" $ue 25
    run "ue${ue}_high_50m" $ue 50
    run "ue${ue}_udp_25m" $ue 25 -u -l 1400
done
# pair <UE1 output> <Mbps> <UE2 output> <Mbps>: both UEs at once
pair() {
    run "$1" 1 "$2" & local first=$!
    run "$3" 2 "$4" & local second=$!
    wait $first; wait $second
}
pair both_ue1_25m 25 both_ue2_25m 25
pair asym_ue1_50m 50 asym_ue2_10m 10
echo "Saved to $out"
