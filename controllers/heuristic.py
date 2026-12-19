#!/usr/bin/env python3
"""Heuristic baseline: fixed rules that move spare bandwidth between two slices."""

from datetime import datetime

from common import SliceController, base_parser


class HeuristicController(SliceController):
    name = "heuristic"

    def is_constrained(self, tput, rate):
        """True when the rate limit, not demand, is holding the UE back."""
        return tput >= rate * 0.9999

    def decide(self, ue1_tput, ue2_tput):
        """Update rate_ue1 / rate_ue2 and return the name of the action taken."""
        ue1_ok = ue1_tput >= self.sla_ue1
        ue2_ok = ue2_tput >= self.sla_ue2
        ue1_constrained = self.is_constrained(ue1_tput, self.rate_ue1)
        ue2_constrained = self.is_constrained(ue2_tput, self.rate_ue2)

        action = "hold"

        if ue1_ok and ue2_ok:
            # Both SLAs met: lend unused bandwidth to whichever slice is at its limit.
            if ue1_constrained and not ue2_constrained:
                spare = self.rate_ue2 - max(self.sla_ue2, ue2_tput)
                if spare > 0:
                    self.rate_ue1 += spare
                    self.rate_ue2 -= spare
                    action = "borrow_from_ue2_to_ue1"
            elif ue2_constrained and not ue1_constrained:
                spare = self.rate_ue1 - max(self.sla_ue1, ue1_tput)
                if spare > 0:
                    self.rate_ue1 -= spare
                    self.rate_ue2 += spare
                    action = "borrow_from_ue1_to_ue2"
            else:
                return "hold"

        elif ue2_ok:
            # Only UE1 is below its SLA. Help only if its limit is the cause.
            if not ue1_constrained:
                return "hold"
            give = min(self.sla_ue1 - ue1_tput, self.rate_ue2 - self.sla_ue2)
            if give > 0:
                self.rate_ue1 += give
                self.rate_ue2 -= give
                action = "shift_to_ue1"

        elif ue1_ok:
            # Only UE2 is below its SLA. Help only if its limit is the cause.
            if not ue2_constrained:
                return "hold"
            give = min(self.sla_ue2 - ue2_tput, self.rate_ue1 - self.sla_ue1)
            if give > 0:
                self.rate_ue1 -= give
                self.rate_ue2 += give
                action = "shift_to_ue2"

        else:
            # Both below SLA: favour the larger proportional deficit.
            if not (ue1_constrained or ue2_constrained):
                return "hold"
            deficit1 = max(0.0, self.sla_ue1 - ue1_tput) / self.sla_ue1
            deficit2 = max(0.0, self.sla_ue2 - ue2_tput) / self.sla_ue2
            if deficit1 > deficit2 and ue1_constrained:
                give = min(self.sla_ue1 - ue1_tput, self.rate_ue2 - self.sla_ue2)
                if give > 0:
                    self.rate_ue1 += give
                    self.rate_ue2 -= give
                    action = "both_bad_prioritize_ue1"
            elif deficit2 > deficit1 and ue2_constrained:
                give = min(self.sla_ue2 - ue2_tput, self.rate_ue1 - self.sla_ue1)
                if give > 0:
                    self.rate_ue1 -= give
                    self.rate_ue2 += give
                    action = "both_bad_prioritize_ue2"
            else:
                action = "both_bad_equal_hold"

        self.clamp_rates()
        return action

    def control_loop(self):
        ue1_tput, ue2_tput = self.measure_both()
        while self.running():
            action = self.decide(ue1_tput, ue2_tput)
            (ok1, err1), (ok2, err2) = self.apply_rates()

            self.results.append({
                "timestamp": datetime.now().isoformat(),
                "ue1_throughput_mbps": ue1_tput,
                "ue2_throughput_mbps": ue2_tput,
                "sla_ue1_mbps": self.sla_ue1,
                "sla_ue2_mbps": self.sla_ue2,
                "rate_ue1_mbit": self.rate_ue1,
                "rate_ue2_mbit": self.rate_ue2,
                "action": action,
                "tc_apply_ue1_ok": ok1,
                "tc_apply_ue2_ok": ok2,
                "tc_apply_ue1_err": err1,
                "tc_apply_ue2_err": err2,
            })
            print(f"\n[{datetime.now():%H:%M:%S}]  action: {action}")
            print(f"  UE1: {ue1_tput:5.1f} Mbps | SLA {self.sla_ue1:.1f} | limit {self.rate_ue1:.2f} Mbit")
            print(f"  UE2: {ue2_tput:5.1f} Mbps | SLA {self.sla_ue2:.1f} | limit {self.rate_ue2:.2f} Mbit", flush=True)

            ue1_tput, ue2_tput = self.measure_both()


def main():
    args = base_parser(__doc__).parse_args()
    HeuristicController().run(args.duration, args.out_dir)


if __name__ == "__main__":
    main()
