# Versions and testing

## Versions

These are the versions from the working environment. They were kept on purpose: newer ones are untested here.

| Component | Version | Pinned in |
|---|---|---|
| Ubuntu | 20.04.6 LTS, x86_64 | - |
| Linux kernel | 5.4.0-216-generic | - |
| gtp5g | 0.9.16, commit `8d723c2` | `scripts/install.sh` |
| Docker Engine | 28.1.1 (containerd 1.7.27, runc 1.2.5) | `scripts/install.sh` |
| Docker Compose | 2.36.1, SHA-256 checked | `scripts/install.sh` |
| free5GC network functions and web console | v4.2.0 | `docker-compose.yaml` |
| UERANSIM | 3.2.7, free5GC image pinned by digest | `docker/ueransim/Dockerfile` |
| iperf3 in the UERANSIM container | 3.18, from Debian 13 | Debian release |
| iperf3 server | 3.12, image pinned by digest | `docker-compose.yaml` |
| MongoDB | 4.4, image pinned by digest | `docker-compose.yaml` |
| Python on the host | 3.8.10, standard library only | - |
| iproute2 in the UERANSIM container | 6.15.0 | base image |

Compose 2.36.0 is the first release that accepts `interface_name`, which fixes the UPF interface names. Version 2.35.1, the newest in Docker's apt repository for Ubuntu 20.04, rejects the file.

Ubuntu 20.04 reached the end of standard support in 2025. Keep the machine off untrusted networks.

## What has been tested

In December 2026, on the project's own VM with the versions above, from a clean clone with an empty database, a separate home folder, and different names, addresses and ports than the defaults:

- Image build, start, UE registration and `scripts/status.sh`
- 40 Mbit/s of traffic on each slice at once, each through its own UPF
- Rate limits: a 10 Mbit limit held a 40 Mbit/s flow to 9.6 Mbit/s
- `scripts/run_experiment.sh` with the heuristic, RL and monitor controllers, steady and random traffic, and saving and reloading the Q-table. These were runs of under a minute
- `scripts/baseline_test.sh`, with 2 s per test
- `scripts/stop.sh`, a restart, and `scripts/stop.sh --purge`
- Compiling gtp5g 0.9.16 from a fresh download

An earlier test run crashed the VM before two safeguards were added. See [troubleshooting](troubleshooting.md#the-host-freezes-or-reboots). No crash has occurred since, but only a few start and stop cycles have been run.

Not tested:

- **A fresh Ubuntu installation**, or any other machine, Ubuntu version or kernel
- The parts of `scripts/install.sh` that install software. Only `--check` was run, on a machine that already had everything
- A live run of this repository with the default settings. They were only validated, and match the configuration of the original deployment
- Long runs, including the full 30-minute schedule and RL training
