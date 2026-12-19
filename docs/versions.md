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

<!-- TESTED -->
