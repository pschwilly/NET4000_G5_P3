"""Shared plumbing for the slice controllers.

Everything that touches the 5G stack lives here: reading throughput from the
UPFs, setting tc HTB limits on the UE tunnels, logging, and shutdown. A
controller subclasses SliceController and only implements its policy.

Standard library only, so no pip packages are needed.
"""

import argparse
import concurrent.futures
import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(message)s")


def load_settings():
    """Read .env.example, then .env, then the process environment (last wins)."""
    settings = {}
    for name in (".env.example", ".env"):
        path = REPO_ROOT / name
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                settings[key.strip()] = value.strip()
    settings.update({k: os.environ[k] for k in settings if k in os.environ})
    return settings


def number(text):
    """Keep whole numbers as int, so logs read 30 rather than 30.0."""
    value = float(text)
    return int(value) if value.is_integer() else value


class SliceController:
    """Base class: measurement, rate limiting, logging and the run lifecycle."""

    name = "controller"
    shapes_traffic = True  # False for controllers that only observe

    def __init__(self, settings=None):
        s = settings or load_settings()
        prefix = s["CONTAINER_PREFIX"]
        self.upf1 = prefix + "upf1"
        self.upf2 = prefix + "upf2"
        self.tc_container = prefix + "ueransim"
        self.tc_iface_ue1 = s["TC_IFACE_UE1"]
        self.tc_iface_ue2 = s["TC_IFACE_UE2"]

        self.sla_ue1 = float(s["SLA_UE1"])
        self.sla_ue2 = float(s["SLA_UE2"])
        self.rate_ue1 = number(s["RATE_UE1"])
        self.rate_ue2 = number(s["RATE_UE2"])
        self.min_ue1 = number(s["MIN_UE1"])
        self.min_ue2 = number(s["MIN_UE2"])
        self.max_ue1 = number(s["MAX_UE1"])
        self.max_ue2 = number(s["MAX_UE2"])
        self.measure_seconds = number(s["MEASURE_SECONDS"])

        self.results = []
        self._stop_event = threading.Event()
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2)
        self._deadline = None

    # --- talking to the containers -----------------------------------------

    def docker_exec(self, container, *args):
        return subprocess.run(
            ["docker", "exec", container, *args],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
        )

    def read_rx_bytes(self, upf):
        """Bytes received on the UPF's GTP interface, i.e. UE uplink traffic."""
        for line in self.docker_exec(upf, "cat", "/proc/net/dev").stdout.splitlines():
            if "upfgtp" in line:
                return int(line.split()[1])
        return None

    def measure_throughput(self, upf):
        """Average Mbps over one measurement window, or 0.0 if unreadable."""
        before = self.read_rx_bytes(upf)
        if before is None:
            logging.warning("[%s] Could not read upfgtp rx bytes (before)", upf)
            return 0.0
        self._stop_event.wait(timeout=self.measure_seconds)
        after = self.read_rx_bytes(upf)
        if after is None:
            logging.warning("[%s] Could not read upfgtp rx bytes (after)", upf)
            return 0.0
        return round((after - before) * 8 / self.measure_seconds / 1e6, 2)

    def measure_both(self):
        """Measure both slices over the same window."""
        ue1 = self._executor.submit(self.measure_throughput, self.upf1)
        ue2 = self._executor.submit(self.measure_throughput, self.upf2)
        return ue1.result(), ue2.result()

    # --- tc HTB rate limits --------------------------------------------------

    def _tc(self, *args):
        return self.docker_exec(self.tc_container, "tc", *args)

    @staticmethod
    def _htb(rate):
        return ["htb", "rate", f"{rate}mbit", "ceil", f"{rate}mbit"]

    def init_tc(self, iface, rate):
        self.cleanup_tc(iface)
        for result in (
            self._tc("qdisc", "add", "dev", iface, "root", "handle", "1:", "htb", "default", "1"),
            self._tc("class", "add", "dev", iface, "parent", "1:", "classid", "1:1", *self._htb(rate)),
        ):
            if result.returncode != 0:
                raise RuntimeError(f"tc setup failed on {iface}: {result.stderr.strip()}")

    def apply_rate(self, iface, rate):
        result = self._tc("class", "change", "dev", iface, "parent", "1:", "classid", "1:1", *self._htb(rate))
        return result.returncode == 0, result.stderr.strip()

    def apply_rates(self):
        return (self.apply_rate(self.tc_iface_ue1, self.rate_ue1),
                self.apply_rate(self.tc_iface_ue2, self.rate_ue2))

    def cleanup_tc(self, iface):
        self._tc("qdisc", "del", "dev", iface, "root")

    def clamp_rates(self):
        self.rate_ue1 = max(self.min_ue1, min(self.rate_ue1, self.max_ue1))
        self.rate_ue2 = max(self.min_ue2, min(self.rate_ue2, self.max_ue2))

    # --- lifecycle -------------------------------------------------------------

    def check_stack(self):
        """Exit early with a clear message if the 5G stack is not usable."""
        for upf in (self.upf1, self.upf2):
            if self.read_rx_bytes(upf) is None:
                sys.exit(f"Cannot read upfgtp in container '{upf}'. Run scripts/status.sh.")
        for iface in (self.tc_iface_ue1, self.tc_iface_ue2):
            if self.docker_exec(self.tc_container, "ip", "link", "show", iface).returncode != 0:
                sys.exit(f"No interface '{iface}' in '{self.tc_container}'. Run scripts/status.sh.")

    def running(self):
        return self._deadline is None or time.monotonic() < self._deadline

    def control_loop(self):
        """Implement the policy here: loop while self.running(), append to self.results."""
        raise NotImplementedError

    def run(self, duration=None, out_dir=None):
        """Run until `duration` seconds pass, Ctrl+C or SIGTERM, then save."""
        self.check_stack()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.out_dir = Path(out_dir) if out_dir else REPO_ROOT / "results" / self.name / f"{self.name}_{stamp}"
        self.out_dir.mkdir(parents=True, exist_ok=True)
        signal.signal(signal.SIGTERM, signal.default_int_handler)

        logging.info("Starting %s controller. Press Ctrl+C to stop.", self.name)
        try:
            if self.shapes_traffic:
                self.init_tc(self.tc_iface_ue1, self.rate_ue1)
                self.init_tc(self.tc_iface_ue2, self.rate_ue2)
            if duration:
                self._deadline = time.monotonic() + duration
            self.control_loop()
        except KeyboardInterrupt:
            print(f"\nStopping {self.name} controller...")
        finally:
            self._stop_event.set()
            self._executor.shutdown(wait=True)
            if self.shapes_traffic:
                self.cleanup_tc(self.tc_iface_ue1)
                self.cleanup_tc(self.tc_iface_ue2)
            self.save()

    def save(self):
        self.write_json("results.json", self.results)
        logging.info("Saved %d samples to %s", len(self.results), self.out_dir)

    def write_json(self, filename, data):
        (self.out_dir / filename).write_text(json.dumps(data, indent=2) + "\n")


def base_parser(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--duration", type=float, metavar="SEC", help="stop after SEC seconds (default: until Ctrl+C)")
    parser.add_argument("--out-dir", help="folder for results (default: results/<controller>/<timestamp>)")
    return parser
