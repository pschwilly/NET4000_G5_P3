#!/usr/bin/env python3
"""Passive monitor: log throughput and SLA violations without changing anything."""

from datetime import datetime

from common import SliceController, base_parser


class MonitorController(SliceController):
    name = "monitor"
    shapes_traffic = False

    def check_sla_violations(self, ue1_tput, ue2_tput):
        violations = []
        if ue1_tput < self.sla_ue1:
            violations.append(f"UE1 throughput: {ue1_tput:.1f} < {self.sla_ue1}")
        if ue2_tput < self.sla_ue2:
            violations.append(f"UE2 throughput: {ue2_tput:.1f} < {self.sla_ue2}")
        return violations

    def control_loop(self):
        while self.running():
            ue1_tput, ue2_tput = self.measure_both()
            violations = self.check_sla_violations(ue1_tput, ue2_tput)
            self.results.append({
                "timestamp": datetime.now().isoformat(),
                "ue1_throughput_mbps": ue1_tput,
                "ue2_throughput_mbps": ue2_tput,
                "sla_ue1_mbps": self.sla_ue1,
                "sla_ue2_mbps": self.sla_ue2,
                "ue1_sla_ok": ue1_tput >= self.sla_ue1,
                "ue2_sla_ok": ue2_tput >= self.sla_ue2,
                "violations": violations,
            })
            print(f"[{datetime.now():%H:%M:%S}]  UE1 {ue1_tput:5.1f} Mbps  UE2 {ue2_tput:5.1f} Mbps"
                  f"  {'VIOLATION: ' + '; '.join(violations) if violations else 'SLAs met'}", flush=True)


def main():
    args = base_parser(__doc__).parse_args()
    MonitorController().run(args.duration, args.out_dir)


if __name__ == "__main__":
    main()
