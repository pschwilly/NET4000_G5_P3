# Architecture

## Containers

| Container | Role | Address (default) |
|---|---|---|
| `nrf`, `amf`, `smf`, `ausf`, `nssf`, `pcf`, `udm`, `udr`, `chf`, `nef` | free5GC control plane | 10.100.200.x |
| `mongodb` | Subscriber database | 10.100.200.20 |
| `webui` | free5GC web console and API, used to register UEs | 10.100.200.3, host port 5000 |
| `upf1`, `upf2` | User plane, one per slice | 10.100.200.2 and .4; 10.200.200.3 and .5 |
| `ueransim` | gNB, UE1 and UE2 | 10.100.200.6 |
| `iperf3-server` | Traffic sink | 10.200.200.2, ports 5201 and 5202 |

Two bridge networks connect them: `privnet` (core) and `dnnet` (data network). Each UPF joins both, as `eth0` and `eth1`.

## Path of a packet

1. `iperf3` in the `ueransim` container binds to a UE address. The packet leaves through that UE's tunnel, `uesimtun0` or `uesimtun1`, where `tc` HTB limits the rate.
2. The gNB wraps it in GTP-U and sends it to the slice's UPF. The SMF chose that UPF from the slice identifier.
3. In the UPF, the gtp5g kernel module unwraps it on the `upfgtp` interface. The controllers read this interface's byte counter.
4. The UPF applies NAT and forwards it through `eth1` to the iperf3 server.

Because each slice has its own UPF, throughput per slice needs no per-flow classification. Because limits apply at the UE, excess traffic never enters the core.

Measured throughput includes IP and TCP/UDP headers, so it can read about 1% above the rate limit.

## Start-up order

`scripts/start.sh` renders the configuration, starts everything except UERANSIM, registers the UEs through the web console API, and then starts UERANSIM. The gNB starts first, UE1 5 s later and UE2 3 s after that. The order matters: the first UE to connect gets `uesimtun0`.

## Control loop

`controllers/common.py` handles measuring, rate limits, logging and shutdown. The policies are in `heuristic.py` and `rl.py`. Controllers run on the host and reach the containers through `docker exec`. When a controller stops, it removes its rate limits.
