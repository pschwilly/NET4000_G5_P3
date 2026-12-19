#!/usr/bin/env bash
# Random traffic: each cycle picks a protocol (70% TCP), rate and length.
#   traffic/random.sh [--duration SEC] [--seed N]
# Runs until Ctrl+C unless --duration is given. The same seed repeats the same
# sequence of demands.
set -euo pipefail
duration='' seed=''
while [ $# -gt 0 ]; do
    case "$1" in
        --duration) duration=$2; shift 2 ;;
        --seed) seed=$2; shift 2 ;;
        *) echo "Usage: $0 [--duration SEC] [--seed N]" >&2; exit 2 ;;
    esac
done
. "$(dirname "$0")/lib.sh"
require_ues
trap stop_traffic INT TERM
[ -n "$seed" ] && RANDOM=$seed

# Sets REPLY instead of printing: RANDOM ignores the seed inside $(...).
rand() { REPLY=$(( RANDOM % ($2 - $1 + 1) + $1 )); }

random_send() {
    local ue=$1 seconds=$2 proto mbps size
    rand 1 10; proto=$REPLY
    rand 5 50; mbps=$REPLY
    rand 500 1400; size=$REPLY
    if [ "$proto" -le 7 ]; then send "$ue" TCP "$mbps" "$seconds"; else send "$ue" UDP "$mbps" "$seconds" -l "$size"; fi
}

kill_iperf
pause 2
SECONDS=0
while [ -z "$duration" ] || [ "$SECONDS" -lt "$duration" ]; do
    rand 45 180; length=$REPLY
    if [ -n "$duration" ] && [ "$length" -gt $((duration - SECONDS)) ]; then length=$((duration - SECONDS)); fi
    echo "[$(date +%H:%M:%S)] New cycle, ${length}s"
    random_send 1 "$length"
    random_send 2 "$length"
    pause "$length"
    pause 2
done
kill_iperf
echo "Random traffic complete."
