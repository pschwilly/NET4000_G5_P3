#!/usr/bin/env python3
"""Register both UEs through the free5GC web console API.

Identities and keys are read from the UE templates, so the two cannot drift
apart. UEs that are already registered are left as they are.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "config" / "templates"

# Per-UE subscription values used in the original environment, with one change:
# both UEs use offline charging. With online charging, free5GC blocks traffic
# while it re-grants quota, which would distort throughput (docs/changes.md).
UES = [
    {"file": "uecfg_ue1.yaml", "default_slice": True, "5qi": 9, "precedence": 128,
     "qos": {"5qi": 8, "mbr": "208 Mbps", "gbr": "108 Mbps"}},
    {"file": "uecfg_ue2.yaml", "default_slice": False, "5qi": 8, "precedence": 127,
     "qos": {"5qi": 7, "mbr": "407 Mbps", "gbr": "207 Mbps"}},
]


def subscription(ue):
    text = (TEMPLATES / ue["file"]).read_text()

    def field(pattern):
        return re.search(pattern, text, re.MULTILINE).group(1)

    supi = field(r'^supi: "([^"]+)"')
    plmn = field(r'^mcc: "(\d+)"') + field(r'^mnc: "(\d+)"')
    sst, sd = int(field(r"sst: (0x\w+)"), 16), field(r"sd: 0x(\w+)")
    dnn = field(r'apn: "([^"]+)"')
    slice_id, nssai = f"{sst:02x}{sd}", {"sst": sst, "sd": sd}
    qos = ue["qos"]
    flow = {"snssai": slice_id, "dnn": dnn, "qosRef": 1}
    charging = {"snssai": slice_id, "chargingMethod": "Offline", "quota": "0", "unitCost": "1", "ueId": supi}
    unencrypted = {"encryptionKey": 0, "encryptionAlgorithm": 0}

    return supi, plmn, {
        "plmnID": plmn,
        "ueId": supi,
        "AuthenticationSubscription": {
            "authenticationMethod": "5G_AKA",
            "permanentKey": {"permanentKeyValue": field(r'^key: "(\w+)"'), **unencrypted},
            "sequenceNumber": "000000000023",
            "milenage": {"op": {"opValue": "", **unencrypted}},
            "opc": {"opcValue": field(r'^op: "(\w+)"'), **unencrypted},
            "authenticationManagementField": field(r'^amf: "(\w+)"'),
        },
        "AccessAndMobilitySubscriptionData": {
            "gpsis": ["msisdn-"],
            "subscribedUeAmbr": {"uplink": "1 Gbps", "downlink": "2 Gbps"},
            "nssai": {"defaultSingleNssais": [nssai]} if ue["default_slice"]
                     else {"defaultSingleNssais": [], "singleNssais": [nssai]},
        },
        "SessionManagementSubscriptionData": [{
            "singleNssai": nssai,
            "dnnConfigurations": {dnn: {
                "pduSessionTypes": {"defaultSessionType": "IPV4", "allowedSessionTypes": ["IPV4"]},
                "sscModes": {"defaultSscMode": "SSC_MODE_1", "allowedSscModes": ["SSC_MODE_2", "SSC_MODE_3"]},
                "5gQosProfile": {
                    "5qi": ue["5qi"],
                    "arp": {"priorityLevel": 8, "preemptCap": "", "preemptVuln": ""},
                    "priorityLevel": 8,
                },
                "sessionAmbr": {"uplink": "1000 Mbps", "downlink": "1000 Mbps"},
            }},
        }],
        "SmfSelectionSubscriptionData": {"subscribedSnssaiInfos": {slice_id: {"dnnInfos": [{"dnn": dnn}]}}},
        "AmPolicyData": {"subscCats": ["free5gc"]},
        "SmPolicyData": {"smPolicySnssaiData": {
            slice_id: {"snssai": nssai, "smPolicyDnnData": {dnn: {"dnn": dnn}}},
        }},
        "FlowRules": [{"filter": "0.0.0.0/0", "precedence": ue["precedence"], **flow}],
        "QosFlows": [{**flow, "5qi": qos["5qi"], "mbrUL": qos["mbr"], "mbrDL": qos["mbr"],
                      "gbrUL": qos["gbr"], "gbrDL": qos["gbr"]}],
        "ChargingDatas": [
            {**charging, "dnn": "", "filter": ""},
            {**charging, "dnn": dnn, "qosRef": 1, "filter": "0.0.0.0/0"},
        ],
    }


def main():
    host = os.environ.get("WEBUI_BIND", "127.0.0.1").replace("0.0.0.0", "127.0.0.1")
    base = f"http://{host}:{os.environ.get('WEBUI_PORT', '5000')}/api/"
    token = None

    def call(method, path, body=None):
        headers = {"Content-Type": "application/json", **({"Token": token} if token else {})}
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(base + path, data, headers, method=method)
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read() or "null")

    login = {"username": os.environ.get("WEBUI_USER", "admin"), "password": os.environ.get("WEBUI_PASSWORD", "free5gc")}
    deadline = time.monotonic() + 60
    while True:
        try:
            token = call("POST", "login", login)["access_token"]
            break
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                sys.exit("Web console login refused. Check WEBUI_USER and WEBUI_PASSWORD in .env.")
            reason = error
        except (OSError, ValueError) as error:
            reason = error
        if time.monotonic() > deadline:
            sys.exit(f"Web console at {base} did not respond: {reason}")
        time.sleep(1)

    registered = {s["ueId"] for s in call("GET", "subscriber") or []}
    for ue in UES:
        supi, plmn, body = subscription(ue)
        if supi in registered:
            print(f"{supi} already registered")
        else:
            call("POST", f"subscriber/{supi}/{plmn}", body)
            print(f"{supi} registered")


if __name__ == "__main__":
    main()
