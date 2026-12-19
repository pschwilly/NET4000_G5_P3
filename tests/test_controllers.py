"""Controller tests. They need neither Docker nor the 5G stack.

    python3 -m unittest discover tests

reference_decisions.json holds decisions made by the project's original
controllers on synthetic input (it is not experimental data). A failure there
means the published algorithm's behaviour has changed. If you changed it on
purpose, update or remove the affected reference test.
"""

import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "controllers"))

import common  # noqa: E402
from heuristic import HeuristicController  # noqa: E402
from monitor import MonitorController  # noqa: E402
from rl import RLController  # noqa: E402

REFERENCE = json.loads((HERE / "reference_decisions.json").read_text())


def default_settings():
    lines = (HERE.parent / ".env.example").read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


class ReferenceBehaviour(unittest.TestCase):
    def test_heuristic(self):
        c = HeuristicController(default_settings())
        for rate1, rate2, ue1, ue2, action, new1, new2 in REFERENCE["heuristic"]:
            with self.subTest(rates=(rate1, rate2), throughput=(ue1, ue2)):
                c.rate_ue1, c.rate_ue2 = rate1, rate2
                self.assertEqual((c.decide(ue1, ue2), c.rate_ue1, c.rate_ue2), (action, new1, new2))

    def test_rl(self):
        c = RLController(default_settings())
        random.seed(REFERENCE["rl_seed"])
        for before, after, action, reward, rate1, rate2 in REFERENCE["rl_steps"]:
            state = c.get_state(*before)
            chosen = c.choose_action(state)
            c.apply_action(chosen, *before)
            got = c.compute_reward(*after, chosen)
            c.update_q(state, chosen, got, c.get_state(*after))
            c.decay_epsilon()
            self.assertEqual((chosen, got, c.rate_ue1, c.rate_ue2), (action, reward, rate1, rate2))
        self.assertEqual(c.Q, REFERENCE["rl_final_q"])
        self.assertEqual(c.epsilon, REFERENCE["rl_final_epsilon"])


class FakeStack:
    """Replaces docker exec with a pair of UEs that send a fixed demand."""

    def __init__(self, demand1, demand2):
        self.demand, self.rx, self.commands = {"upf1": demand1, "upf2": demand2}, {"upf1": 0, "upf2": 0}, []

    def attach(self, controller):
        def docker_exec(container, *args):
            class Result:
                returncode, stdout, stderr = 0, "", ""
            if args[0] == "cat":
                Result.stdout = f"upfgtp: {self.rx[container]} 0 0 0"
                self.rx[container] += int(self.demand[container] * 1e6 / 8 * controller.measure_seconds)
            self.commands.append(args)
            return Result
        controller.docker_exec = docker_exec


class RunLifecycle(unittest.TestCase):
    def run_controller(self, cls, demand, **kwargs):
        settings = dict(default_settings(), MEASURE_SECONDS="0.05")
        controller, stack = cls(settings, **kwargs), FakeStack(*demand)
        stack.attach(controller)
        with tempfile.TemporaryDirectory() as folder:
            controller.run(duration=0.4, out_dir=folder)
            return controller, stack, json.loads((Path(folder) / "results.json").read_text())

    def test_heuristic_measures_shapes_and_cleans_up(self):
        _, stack, results = self.run_controller(HeuristicController, (25, 15))
        self.assertAlmostEqual(results[0]["ue1_throughput_mbps"], 25, places=1)
        self.assertEqual(results[0]["action"], "hold")
        self.assertEqual(stack.commands[-1], ("tc", "qdisc", "del", "dev", "uesimtun1", "root"))

    def test_rl_saves_and_reloads_q_table(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "q.json"
            first, _, results = self.run_controller(RLController, (25, 15), q_table_path=path)
            self.assertEqual(results[0]["state"], 3)
            second = RLController(default_settings(), q_table_path=path)
            second.load_q_table()
            self.assertEqual(first.Q, second.Q)

    def test_monitor_never_touches_tc(self):
        _, stack, results = self.run_controller(MonitorController, (25, 5))
        self.assertEqual(len(results[0]["violations"]), 1)
        self.assertFalse([c for c in stack.commands if c[0] == "tc"])


class Settings(unittest.TestCase):
    def test_prefix_and_policy_come_from_settings(self):
        c = common.SliceController(dict(default_settings(), CONTAINER_PREFIX="lab-", SLA_UE1="15.5"))
        self.assertEqual((c.upf1, c.tc_container, c.sla_ue1), ("lab-upf1", "lab-ueransim", 15.5))


if __name__ == "__main__":
    unittest.main()
