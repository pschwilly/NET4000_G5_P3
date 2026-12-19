#!/usr/bin/env bash
# Run one controller against one traffic scenario and save everything together.
#   scripts/run_experiment.sh <heuristic|rl|monitor> <steady|random> [options] [-- controller options]
# Options:
#   --cycles N       steady: repetitions of the schedule (default 3)
#   --phases FILE    steady: alternative schedule (default traffic/phases.conf)
#   --duration SEC   random: length of the run (default 1800)
#   --seed N         random: repeat the same sequence of demands
# Example: scripts/run_experiment.sh rl random --duration 600 --seed 1 -- --fresh --seed 1
set -euo pipefail
usage() { sed -n '2,10s/^# \{0,1\}//p' "$0" >&2; exit 2; }

[ $# -ge 2 ] || usage
controller=$1 scenario=$2; shift 2
case "$controller" in heuristic|rl|monitor) ;; *) usage ;; esac
case "$scenario" in steady|random) ;; *) usage ;; esac

traffic_args=()
while [ $# -gt 0 ]; do
    case "$scenario $1" in
        *" --") shift; break ;;
        "steady --phases") traffic_args+=(--phases "$(realpath "$2")"); shift 2 ;;
        "steady --cycles"|"random --duration"|"random --seed") traffic_args+=("$1" "$2"); shift 2 ;;
        *) usage ;;
    esac
done
if [ "$scenario" = random ] && [[ " ${traffic_args[*]-} " != *" --duration "* ]]; then traffic_args+=(--duration 1800); fi

. "$(dirname "$0")/lib.sh"
require_ues
out="results/$controller/${controller}_${scenario}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$out"
{
    echo "controller=$controller"
    echo "controller_args=$*"
    echo "scenario=$scenario"
    echo "traffic_args=${traffic_args[*]-}"
    echo "commit=$(git describe --always --dirty 2>/dev/null || echo unknown)"
    echo "started=$(date -Is)"
    grep -hE '^(SLA|RATE|MIN|MAX|MEASURE)_' .env.example | cut -d= -f1 | while read -r key; do echo "$key=${!key}"; done
} > "$out/run_info.txt"

python3 -u "controllers/$controller.py" --out-dir "$out" "$@" > "$out/controller.log" 2>&1 &
controller_pid=$!
"traffic/$scenario.sh" ${traffic_args[@]+"${traffic_args[@]}"} > >(tee "$out/traffic.log") &
traffic_pid=$!
trap 'kill -TERM $traffic_pid $controller_pid 2>/dev/null || true' INT TERM

echo "Saving to $out (follow the controller with: tail -f $out/controller.log)"
status=0
# Whichever ends first ends the run: traffic finishing is normal, a controller exit may be an error.
while kill -0 $traffic_pid 2>/dev/null && kill -0 $controller_pid 2>/dev/null; do sleep 1 & wait $! || true; done
kill -TERM $traffic_pid $controller_pid 2>/dev/null || true
wait $traffic_pid || true
wait $controller_pid || status=$?
if [ $status -ne 0 ]; then tail -5 "$out/controller.log" >&2; die "The controller failed (exit code $status)."; fi
echo "Finished. Results are in $out"
