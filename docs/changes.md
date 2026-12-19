# Changes from the original project code

The decision logic of both controllers is unchanged. Before publication, the refactored versions were compared with the originals on identical synthetic input: 20,043 heuristic decisions and 75,000 Q-learning steps gave identical actions, limits, rewards and Q-values.

## Changes that affect behaviour

| Change | Before | Now | Reason |
|---|---|---|---|
| Controlled traffic, phase 1 | Commented out in the last version of the script | Restored: TCP 22 Mbps and 14 Mbps for 120 s | The report describes five phases. One cycle is now 10 minutes, not 8 |
| UE2 charging | Online, with a small quota | Offline, as for UE1 | On a fresh database, free5GC blocked UE2's traffic while re-granting quota. In the original environment the quota had already run out, after which it no longer limited traffic |
| Random traffic | Not repeatable | Same distributions, with an optional `--seed` | Fair comparisons |
| Shutdown | `docker compose down` | UEs sign off first | Avoids removing UPFs with live sessions, which can crash the host |
| Failed `tc` setup | Ignored | The controller stops with an error | Otherwise it would run without any effect |
| Stack not running | Throughput logged as 0, which RL would learn from | The controller refuses to start | Keeps bad data out of results and the Q-table |

## Changes that do not affect the algorithms

- N3IWF, N3IWUE and TNGF were removed. They serve non-3GPP access, which the project never used; TNGF failed at every start.
- The iperf3 server and web console have fixed addresses. The scripts already relied on the former.
- The web console listens on localhost only, and its billing ports are no longer published.
- The UERANSIM image with iperf3 is built from a Dockerfile. It used to be a manual snapshot.
- UEs are registered by a script instead of by hand.
- Certificates are created locally. The original used free5GC's published sample keys.
- Results go to `results/`, whichever folder you start from. Per-step fields keep their names.
- The Q-table moved to `results/rl/q_table_saved.json`. No trained table is included, so a first run starts from zeros.
- The start prompt was replaced by command-line options.

Earlier commits in this repository contain an older version of the controllers and some early baseline measurements. They do not describe the current code.
