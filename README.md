# Reinforcement Learning-Based Network Slicing in an Emulated 5G Core

A 5G core with two network slices that runs on one Linux machine, plus two controllers that share bandwidth between the slices: a rule-based heuristic and a tabular Q-learning agent. Deploy it, run the controllers against repeatable or random traffic, and collect your own data.

Built by Jayden Côté, Patrick Schwilden, Karar Alfaris and Nicolas Gagnon at the School of Information Technology, Carleton University. The background, evaluation and findings are in the [project report](docs/report/NET4000_Group5_Report.pdf).

> **Testing status.** This was developed and tested on a single Ubuntu 20.04 virtual machine. **Deployment on a fresh Ubuntu installation has not been independently tested.** The exact scope is in [docs/versions.md](docs/versions.md#what-has-been-tested).
>
> **Use a virtual machine you can afford to reboot.** The gtp5g kernel module can crash the host, see [known risk](docs/troubleshooting.md#the-host-freezes-or-reboots).

## Objectives

- Run a software 5G core with two isolated slices, each with its own user plane.
- Adjust each slice's bandwidth while it runs, to keep its service level agreement (SLA).
- Compare a fixed-rule controller with one that learns, under the same conditions.

## Architecture

```mermaid
flowchart LR
  subgraph ueransim [UERANSIM container]
    UE1[UE1<br/>uesimtun0 + tc HTB] --> gNB
    UE2[UE2<br/>uesimtun1 + tc HTB] --> gNB
  end
  gNB -->|slice 1, GTP-U| UPF1[upf1]
  gNB -->|slice 2, GTP-U| UPF2[upf2]
  UPF1 --> S[iperf3 server<br/>data network]
  UPF2 --> S
  UPF1 -. byte counters .-> C[Controller<br/>on the host]
  UPF2 -. byte counters .-> C
  C -. rate limits .-> ueransim
```

| | Slice 1 (UE1) | Slice 2 (UE2) |
|---|---|---|
| S-NSSAI | SST 1, SD 010203 | SST 1, SD 112233 |
| User plane | `upf1` | `upf2` |
| UE address | 10.60.0.1 | 10.61.0.1 |
| iperf3 port | 5201 | 5202 |
| SLA, minimum throughput | 20 Mbps | 12 Mbps |
| Initial rate limit | 30 Mbit | 20 Mbit |

The control plane is free5GC v4.2.0 and the radio side is UERANSIM v3.2.7. All values above can be changed in `.env`. More in [docs/architecture.md](docs/architecture.md).

## How the controllers work

Both measure uplink throughput from the byte counters of each UPF's `upfgtp` interface over 5 s windows. Both act by changing Linux `tc` HTB rate limits on the UE tunnels. The total stays at 50 Mbit: bandwidth only moves between slices.

**Heuristic** ([controllers/heuristic.py](controllers/heuristic.py)). Acts about every 5 s. It moves bandwidth only when a slice is held back by its limit rather than by low demand. If both slices miss their SLA, the larger proportional shortfall goes first.

**Q-learning** ([controllers/rl.py](controllers/rl.py)). Acts about every 10 s: it measures, acts, and measures again to score the action.

| Element | Definition |
|---|---|
| State | Which SLAs are met: neither, UE2 only, UE1 only, both |
| Actions | Hold, move up to 4 Mbit to UE1, move up to 4 Mbit to UE2 |
| Reward | +1 per SLA met, minus the proportional shortfall if missed, minus 0.05 for any move |
| Learning | α = 0.1, γ = 0.9, ε from 0.6 to 0.05, multiplied by 0.9 per step |

The Q-table is saved between runs. ε restarts at 0.6 on every run, so a trained agent still explores at first.

**Monitor** ([controllers/monitor.py](controllers/monitor.py)) only records throughput and SLA violations.

## Requirements

- x86_64 machine or VM with Ubuntu 20.04 and kernel 5.4. The original VM had 14 vCPUs and 22 GB of RAM; smaller machines are untested.
- About 5 GB of disk for images, internet access during setup, and `sudo`.
- Docker Engine 28.1, Docker Compose 2.36 or newer, and gtp5g v0.9.16. The install script handles these. The controllers need only Python 3.8 or newer, with no pip packages.

A container-based host such as LXC or WSL will not do, because gtp5g must be loaded into the kernel.

## Installation

```bash
git clone https://github.com/pschwilly/NET4000_G5_P3.git
cd NET4000_G5_P3
scripts/install.sh --check   # shows what is missing, changes nothing
scripts/install.sh           # installs what is missing
```

If the script adds you to the `docker` group, log out and back in. Docker from Ubuntu's or Docker's own repository for 20.04 comes with a Compose that is too old, so the script fetches version 2.36.1.

## Usage

```bash
scripts/start.sh     # configure, start the core, register the UEs, connect them
scripts/status.sh    # check every container, both UE sessions and connectivity
scripts/stop.sh      # sign off the UEs and remove the containers
```

Always stop with `scripts/stop.sh`, not `docker compose down`: it ends the UE sessions first. `--purge` also deletes the subscriber database.

Run an experiment:

```bash
scripts/run_experiment.sh heuristic steady              # 5 phases x 3 cycles, about 30 min
scripts/run_experiment.sh rl steady -- --fresh          # RL from an empty Q-table
scripts/run_experiment.sh rl random --duration 600 --seed 1 -- --seed 1
scripts/run_experiment.sh monitor steady --cycles 1     # no control, for comparison
```

Everything after `--` goes to the controller. Ctrl+C ends a run early and still saves the data.

You can also use two terminals, which shows the controller live:

```bash
python3 controllers/rl.py       # terminal 1; --help lists the options
traffic/random.sh               # terminal 2; or traffic/steady.sh
```

`scripts/baseline_test.sh` measures what each slice carries with no controller running.

### Your data

Each run gets its own folder in `results/`, which Git ignores:

| File | Content |
|---|---|
| `results.json` | One record per step: time, throughput, SLA, rate limits, action; for RL also state, reward and ε |
| `q_table.json` | RL only: the Q-table at the end of the run |
| `run_info.txt` | Controller, traffic options, settings and Git commit |
| `controller.log`, `traffic.log` | Console output |

The folder is empty in this repository. No results from the original study are included.

## Configuration

`scripts/start.sh` creates `.env` from [.env.example](.env.example) on first use. It holds addresses, names, ports, SLAs and rate limits. Run `scripts/stop.sh` before changing addresses or names, then start again. See [docs/configuration.md](docs/configuration.md).

## Repository layout

```
controllers/        heuristic, rl, monitor, and the shared common.py
traffic/            controlled (steady.sh, phases.conf) and random traffic
scripts/            install, start, status, stop, experiments
config/templates/   free5GC and UERANSIM configuration
docker/ueransim/    UERANSIM image with iperf3
tests/              controller tests that need no 5G stack
docs/               architecture, configuration, extending, changes, versions, troubleshooting, report
results/            your own runs
```

## Make it your own

[docs/extending.md](docs/extending.md) covers changing SLAs, rewards, states and actions, adding a controller, and designing traffic. [docs/changes.md](docs/changes.md) lists every intentional difference from the code used in the original project. Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

Something not working? Run `scripts/status.sh`, then see [docs/troubleshooting.md](docs/troubleshooting.md).

## Security

This is a lab environment. The web console uses free5GC's default login and is reachable only from the host by default. The UE keys are free5GC's public sample values. Two containers run privileged. Do not expose it to an untrusted network.

## Licence

[Apache License 2.0](LICENSE). Third-party components and credits are listed in [NOTICE](NOTICE). To cite this work, see [CITATION.cff](CITATION.cff).
