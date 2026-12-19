#!/usr/bin/env bash
# Controlled traffic: run the phases in phases.conf, three times by default.
#   traffic/steady.sh [--cycles N] [--phases FILE]
set -euo pipefail
cycles=3 phases=''
while [ $# -gt 0 ]; do
    case "$1" in
        --cycles) cycles=$2; shift 2 ;;
        --phases) phases=$(realpath "$2"); shift 2 ;;
        *) echo "Usage: $0 [--cycles N] [--phases FILE]" >&2; exit 2 ;;
    esac
done
. "$(dirname "$0")/lib.sh"
require_ues
trap stop_traffic INT TERM

for cycle in $(seq "$cycles"); do
    while read -r seconds proto1 mbps1 proto2 mbps2 label <&3; do
        case "$seconds" in ""|\#*) continue ;; esac
        echo "[$(date +%H:%M:%S)] Cycle $cycle/$cycles, ${seconds}s - $label"
        kill_iperf
        pause 1
        send 1 "$proto1" "$mbps1" "$seconds"
        send 2 "$proto2" "$mbps2" "$seconds"
        pause "$seconds"
    done 3< "${phases:-traffic/phases.conf}"
done
kill_iperf
echo "Controlled traffic schedule complete."
