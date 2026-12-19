# Changing the controllers and running your own experiments

## Try a change without the 5G stack

```bash
python3 -m unittest discover tests
```

The tests feed made-up throughputs to the controllers. `tests/reference_decisions.json` pins the original behaviour. When you change an algorithm on purpose, its reference test fails: update or remove it, and keep the rest.

## Common changes

| To change | Edit |
|---|---|
| SLAs, initial limits, allowed range, window length | `.env` |
| Learning rate, discount, exploration, step size, cost of acting | Constants at the top of `controllers/rl.py` |
| Reward | `RLController.compute_reward` |
| State | `RLController.get_state` and `STATE_LABELS` |
| Actions | `RLController.apply_action` and `ACTION_LABELS` |
| Heuristic rules | `HeuristicController.decide` |

A Q-table only fits the states and actions it was trained with. After changing either, or the reward, start with `--fresh`, or keep tables apart with `--q-table results/rl/my_variant.json`.

## Add a controller

Create `controllers/static.py`:

```python
#!/usr/bin/env python3
"""Keeps the initial limits: a simple reference point."""
from datetime import datetime

from common import SliceController, base_parser


class StaticController(SliceController):
    name = "static"

    def control_loop(self):
        while self.running():
            ue1, ue2 = self.measure_both()
            # Change self.rate_ue1 / self.rate_ue2 here, then:
            self.clamp_rates()
            self.apply_rates()
            self.results.append({
                "timestamp": datetime.now().isoformat(),
                "ue1_throughput_mbps": ue1,
                "ue2_throughput_mbps": ue2,
                "rate_ue1_mbit": self.rate_ue1,
                "rate_ue2_mbit": self.rate_ue2,
            })


if __name__ == "__main__":
    args = base_parser(__doc__).parse_args()
    StaticController().run(args.duration, args.out_dir)
```

Run it with `python3 controllers/static.py`. To use it in `scripts/run_experiment.sh`, add its name to the first `case` line there.

## Design traffic

Each line of a schedule is one phase:

```
# seconds  UE1-protocol  UE1-Mbps  UE2-protocol  UE2-Mbps  label
60  TCP  40  UDP  10  My phase
```

```bash
scripts/run_experiment.sh rl steady --phases my_phases.conf --cycles 2
```

`traffic/random.sh` draws a protocol (70% TCP), 5 to 50 Mbps and 45 to 180 s per cycle. The ranges are in the script.

## Compare controllers fairly

- Give every controller the same schedule, or the same `--seed` with random traffic. A seed fixes the demands, not the network's timing.
- Decide whether RL starts untrained (`--fresh`) or trained. A trained agent needs several earlier runs.
- Remember that ε restarts at 0.6, so the first 25 or so RL steps explore more.
- Repeat runs. Single runs vary.
- Include `monitor` runs as a no-control reference.

## Read the data

```python
import json
steps = json.load(open("results/rl/<run>/results.json"))
met = sum(s["ue1_sla_ok"] and s["ue2_sla_ok"] for s in steps)
print(f"Both SLAs met in {met} of {len(steps)} steps")
```

An SLA counts as missed whenever throughput is below it, including when the UE simply sends less. Take demand into account before blaming a controller.

## Add a slice

This needs changes in several places: another UPF in `docker-compose.yaml`, its configuration and the SMF's, the slice in the AMF, NSSF and gNB templates, a UE file, an entry in `scripts/provision.py`, and controllers that handle more than two slices. The controllers are written for exactly two.
