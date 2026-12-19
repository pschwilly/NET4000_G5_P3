#!/usr/bin/env bash
# Start the whole environment: core network, UE registration, then the UEs.
set -euo pipefail
"$(dirname "$0")/configure.sh"
. "$(dirname "$0")/lib.sh"

[ -e /proc/modules ] && grep -q '^gtp5g ' /proc/modules || die "The gtp5g kernel module is not loaded. Run scripts/install.sh."

mapfile -t core < <(docker compose config --services | grep -vx ueransim)
docker compose up -d "${core[@]}"

echo "Registering UEs..."
python3 scripts/provision.py

docker compose up -d ueransim
echo "Waiting for both UEs to connect..."
for _ in $(seq 60); do
    if ue_ready "$TC_IFACE_UE1" "$UE1_IP" && ue_ready "$TC_IFACE_UE2" "$UE2_IP"; then
        echo "Ready: UE1 $UE1_IP on $TC_IFACE_UE1, UE2 $UE2_IP on $TC_IFACE_UE2"
        exit 0
    fi
    sleep 1
done
echo "--- last UE1 log lines"; docker exec "$UERANSIM" tail -5 /tmp/ue1.log || true
echo "--- last UE2 log lines"; docker exec "$UERANSIM" tail -5 /tmp/ue2.log || true
die "The UEs did not connect within 60 s. See docs/troubleshooting.md."
