#!/usr/bin/env bash
# Check containers, UE sessions and the path to the iperf3 server.
set -uo pipefail
. "$(dirname "$0")/lib.sh"
failed=0

report() { if [ "$1" -eq 0 ]; then echo "  ok    $2"; else echo "  FAIL  $2"; failed=1; fi; }

grep -q '^gtp5g ' /proc/modules; report $? "gtp5g module loaded"
for service in $(docker compose config --services); do
    [ -n "$(docker compose ps -q --status running "$service" 2>/dev/null)" ]; report $? "$service running"
done
ue_ready "$TC_IFACE_UE1" "$UE1_IP"; report $? "UE1 has $UE1_IP on $TC_IFACE_UE1"
ue_ready "$TC_IFACE_UE2" "$UE2_IP"; report $? "UE2 has $UE2_IP on $TC_IFACE_UE2"
docker exec "$UERANSIM" ping -c1 -W2 -I "$TC_IFACE_UE1" "$IPERF_SERVER" >/dev/null 2>&1; report $? "UE1 reaches the iperf3 server"
docker exec "$UERANSIM" ping -c1 -W2 -I "$TC_IFACE_UE2" "$IPERF_SERVER" >/dev/null 2>&1; report $? "UE2 reaches the iperf3 server"
exit $failed
