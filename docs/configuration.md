# Configuration

All machine-specific settings are in `.env`, which `scripts/configure.sh` (called by `scripts/start.sh`) creates from `.env.example`. Use plain `KEY=VALUE` lines: no quotes, inline comments or variable references.

| Setting | Meaning |
|---|---|
| `COMPOSE_PROJECT_NAME`, `CONTAINER_PREFIX` | Names in Docker. Change them if containers called `upf1`, `amf` and so on already exist |
| `CORE_BRIDGE`, `DN_BRIDGE` | Linux bridge names, 15 characters at most |
| `CORE_PREFIX`, `DN_PREFIX` | First three octets of the two /24 networks |
| `UE1_POOL_PREFIX`, `UE2_POOL_PREFIX` | First two octets of the UE address pools |
| `WEBUI_BIND`, `WEBUI_PORT` | Where the web console listens on the host |
| `WEBUI_USER`, `WEBUI_PASSWORD` | Login used to register the UEs. Update these if you change the password in the console |
| `TC_IFACE_UE1`, `TC_IFACE_UE2` | UE tunnels that get rate limits |
| `IPERF_PORT_UE1`, `IPERF_PORT_UE2` | iperf3 ports. The server listens on 5201 and 5202, set in `docker-compose.yaml` |
| `SLA_*`, `RATE_*`, `MIN_*`, `MAX_*` | SLA, initial limit and allowed range per slice, in Mbps |
| `MEASURE_SECONDS` | Length of one measurement window |

**When changes apply.** Controllers and traffic scripts read `.env` at every start. Names, addresses and ports need `scripts/stop.sh` *before* the edit and `scripts/start.sh` after it.

For a single run, set a variable in front of the command: `SLA_UE1=25 python3 controllers/heuristic.py`. This works for the controllers only.

Other settings:

- **free5GC, gNB and UEs:** edit `config/templates/`. `config/generated/` is overwritten at every start.
- **UE identity or keys:** edit `config/templates/uecfg_ue*.yaml`. Registration reads the same files, but leaves registered UEs alone, so use `scripts/stop.sh --purge` first.
- **Traffic schedule:** edit `traffic/phases.conf`, or pass another file with `--phases`.
- **RL hyperparameters:** constants at the top of `controllers/rl.py`.
- **Certificates:** created in `cert/` on first start. They are local to your machine; delete the folder to renew them.
