# Troubleshooting

Start with `scripts/status.sh`. Logs: `docker logs smf` (or `amf`, `upf1`, ...), and `docker exec ueransim tail /tmp/gnb.log /tmp/ue1.log /tmp/ue2.log`. Add your `CONTAINER_PREFIX` to the names if you set one.

## The host freezes or reboots

The cause is most likely gtp5g, which runs inside the kernel. While this repository was being prepared, the test VM crashed once: kernel memory was corrupted shortly after UPFs with live sessions had been removed and new ones started. One UE was using quota-based charging at the time. The traces did not name the module, so the cause is not proven, but the circumstances match open reports against this version:

- [free5gc/gtp5g#188](https://github.com/free5gc/gtp5g/issues/188): memory freed twice in the quota path
- [free5gc/gtp5g#185](https://github.com/free5gc/gtp5g/pull/185): memory used after being freed when a UPF is removed

Two things here reduce the risk: both UEs use offline charging, which avoids quotas, and `scripts/stop.sh` signs the UEs off before removing the UPFs. They do not remove it. So:

- Use a dedicated VM, take a snapshot, and keep nothing irreplaceable on it.
- Stop with `scripts/stop.sh`, never with `docker compose down` or by killing containers.
- After a crash, look for `general protection fault` in `journalctl -k -b -1`, and reboot before continuing.

Versions other than 0.9.16 caused kernel crashes during the original project.

## Installation

| Symptom | Fix |
|---|---|
| `Additional property interface_name is not allowed` | Docker Compose is older than 2.36. Run `scripts/install.sh` |
| `permission denied` on the Docker socket | Log out and back in after being added to the `docker` group |
| `The gtp5g kernel module is not loaded` | `sudo modprobe gtp5g`. After a kernel update, run `scripts/install.sh` again to rebuild it |
| `Key was rejected by service` when loading gtp5g | Secure Boot blocks unsigned modules. Turn it off in the VM settings |
| gtp5g does not compile | Version 0.9.16 may not support your kernel. Use Ubuntu 20.04 with kernel 5.4 |

## Starting

| Symptom | Fix |
|---|---|
| `container name ... is already in use` | Another copy exists. Remove it, or set `CONTAINER_PREFIX` and `COMPOSE_PROJECT_NAME` |
| `Pool overlaps with other one on this address space` | Change `CORE_PREFIX` and `DN_PREFIX`, and the bridge names |
| `port is already allocated` | Change `WEBUI_PORT` |
| `Web console login refused` | Set `WEBUI_USER` and `WEBUI_PASSWORD` to the current login, or start over with `scripts/stop.sh --purge` |
| The UEs do not connect within 60 s | Run `scripts/stop.sh`, then `scripts/start.sh`. If it happens again, check the UE logs above and `docker logs amf` |
| UEs have addresses other than `.0.1` | Only part of the stack was restarted, so the SMF handed out the next address. Stop and start everything |

## Experiments

| Symptom | Fix |
|---|---|
| `Cannot read upfgtp` or `No interface 'uesimtun0'` | The stack is not up. Run `scripts/status.sh` |
| Throughput stays at 0 | No traffic is running, or iperf3 is stuck. Run `docker restart iperf3-server` |
| iperf3 reports `the server is busy` | An earlier test is still open. Stop the traffic script and run `docker restart iperf3-server` |
| Rate limits remain after a controller was killed | `docker exec ueransim tc qdisc del dev uesimtun0 root`, and the same for `uesimtun1` |
| Throughput is slightly above the limit | Expected: the counter includes packet headers |
