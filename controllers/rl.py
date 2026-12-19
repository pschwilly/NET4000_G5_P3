#!/usr/bin/env python3
"""Tabular Q-learning controller for two slices.

State   which SLAs are met: 0 = neither, 1 = UE2 only, 2 = UE1 only, 3 = both
Action  0 = hold, 1 = move up to 4 Mbit to UE1, 2 = move up to 4 Mbit to UE2
Reward  +1 per SLA met, minus the proportional shortfall if missed,
        minus 0.05 for any action other than hold
"""

import json
import logging
import random
from datetime import datetime
from pathlib import Path

from common import REPO_ROOT, SliceController, base_parser

ALPHA = 0.1           # learning rate
GAMMA = 0.9           # discount factor
EPSILON_START = 0.6   # exploration rate at the start of every run
EPSILON_MIN = 0.05
EPSILON_DECAY = 0.90  # multiplied in after every step
STEP_MBIT = 4         # most bandwidth moved by one action
ACTION_COST = 0.05    # discourages needless changes

ACTION_LABELS = ["hold", "borrow_to_ue1", "borrow_to_ue2"]
STATE_LABELS = ["neither SLA met", "UE2 only", "UE1 only", "both SLAs met"]

DEFAULT_Q_TABLE = REPO_ROOT / "results" / "rl" / "q_table_saved.json"


class RLController(SliceController):
    name = "rl"

    def __init__(self, settings=None, q_table_path=DEFAULT_Q_TABLE):
        super().__init__(settings)
        self.epsilon = EPSILON_START
        self.n_actions = len(ACTION_LABELS)
        self.Q = [[0.0] * self.n_actions for _ in STATE_LABELS]
        self.q_table_path = Path(q_table_path)

    # --- Q-learning --------------------------------------------------------------

    def get_state(self, ue1_tput, ue2_tput):
        return (2 if ue1_tput >= self.sla_ue1 else 0) + (1 if ue2_tput >= self.sla_ue2 else 0)

    def choose_action(self, state):
        """Epsilon-greedy."""
        if random.random() < self.epsilon:
            return random.randint(0, self.n_actions - 1)
        return self.Q[state].index(max(self.Q[state]))

    def apply_action(self, action, ue1_tput, ue2_tput):
        """Move bandwidth, never taking what the lender uses or its SLA needs."""
        if action == 1:
            give = min(STEP_MBIT, self.rate_ue2 - max(self.sla_ue2, ue2_tput))
            if give > 0:
                self.rate_ue1 += give
                self.rate_ue2 -= give
        elif action == 2:
            give = min(STEP_MBIT, self.rate_ue1 - max(self.sla_ue1, ue1_tput))
            if give > 0:
                self.rate_ue1 -= give
                self.rate_ue2 += give
        self.clamp_rates()

    def compute_reward(self, ue1_tput, ue2_tput, action):
        reward = 0.0
        for tput, sla in ((ue1_tput, self.sla_ue1), (ue2_tput, self.sla_ue2)):
            if tput >= sla:
                reward += 1.0
            else:
                reward -= (sla - tput) / sla
        if action != 0:
            reward -= ACTION_COST
        return round(reward, 3)

    def update_q(self, s, a, reward, s_next):
        self.Q[s][a] += ALPHA * (reward + GAMMA * max(self.Q[s_next]) - self.Q[s][a])

    def decay_epsilon(self):
        self.epsilon = max(EPSILON_MIN, self.epsilon * EPSILON_DECAY)

    # --- Q-table on disk -------------------------------------------------------------

    def load_q_table(self):
        if not self.q_table_path.exists():
            logging.info("No saved Q-table at %s, starting from zeros.", self.q_table_path)
            return
        table = json.loads(self.q_table_path.read_text())
        if [len(row) for row in table] != [self.n_actions] * len(STATE_LABELS):
            raise SystemExit(f"{self.q_table_path} does not match the current states and actions. Use --fresh.")
        self.Q = table
        logging.info("Loaded Q-table from %s", self.q_table_path)

    def save(self):
        super().save()
        self.write_json("q_table.json", self.Q)
        self.q_table_path.parent.mkdir(parents=True, exist_ok=True)
        self.q_table_path.write_text(json.dumps(self.Q, indent=2) + "\n")
        print("\nQ-table" + " " * 13 + "".join(f"{a:>15}" for a in ACTION_LABELS))
        for label, row in zip(STATE_LABELS, self.Q):
            print(f"{label:20}" + "".join(f"{v:15.3f}" for v in row))

    # --- control loop --------------------------------------------------------------------

    def control_loop(self):
        episode = 0
        while self.running():
            episode += 1

            # Observe, act, then measure again to see what the action did.
            ue1_tput, ue2_tput = self.measure_both()
            s = self.get_state(ue1_tput, ue2_tput)
            action = self.choose_action(s)
            self.apply_action(action, ue1_tput, ue2_tput)
            (ok1, _), (ok2, _) = self.apply_rates()

            ue1_next, ue2_next = self.measure_both()
            s_next = self.get_state(ue1_next, ue2_next)
            reward = self.compute_reward(ue1_next, ue2_next, action)
            self.update_q(s, action, reward, s_next)
            self.decay_epsilon()

            self.results.append({
                "episode": episode,
                "timestamp": datetime.now().isoformat(),
                "ue1_throughput_mbps": ue1_tput,
                "ue2_throughput_mbps": ue2_tput,
                "sla_ue1_mbps": self.sla_ue1,
                "sla_ue2_mbps": self.sla_ue2,
                "state": s,
                "action": action,
                "action_label": ACTION_LABELS[action],
                "reward": reward,
                "rate_ue1_mbit": self.rate_ue1,
                "rate_ue2_mbit": self.rate_ue2,
                "epsilon": round(self.epsilon, 4),
                "tc_apply_ue1_ok": ok1,
                "tc_apply_ue2_ok": ok2,
                "ue1_sla_ok": ue1_tput >= self.sla_ue1,
                "ue2_sla_ok": ue2_tput >= self.sla_ue2,
            })
            print(f"\n[step {episode}  epsilon {self.epsilon:.3f}]  action: {ACTION_LABELS[action]}"
                  f"  reward {reward:+.3f}  state {s} -> {s_next}")
            print(f"  UE1: {ue1_tput:5.1f} Mbps | SLA {self.sla_ue1:.1f} | limit {self.rate_ue1:.2f} Mbit")
            print(f"  UE2: {ue2_tput:5.1f} Mbps | SLA {self.sla_ue2:.1f} | limit {self.rate_ue2:.2f} Mbit", flush=True)


def main():
    parser = base_parser("Tabular Q-learning controller for two slices.")
    parser.add_argument("--q-table", default=str(DEFAULT_Q_TABLE), help="Q-table to load and update (default: %(default)s)")
    parser.add_argument("--fresh", action="store_true", help="start from zeros; the saved Q-table is overwritten at the end")
    parser.add_argument("--seed", type=int, help="random seed, for repeatable exploration")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
    controller = RLController(q_table_path=args.q_table)
    if not args.fresh:
        controller.load_q_table()
    controller.run(args.duration, args.out_dir)


if __name__ == "__main__":
    main()
