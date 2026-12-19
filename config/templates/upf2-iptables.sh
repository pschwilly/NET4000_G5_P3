#!/bin/sh
iptables -I FORWARD 1 -j ACCEPT
iptables -t nat -A POSTROUTING -s ${UE2_POOL_PREFIX}.0.0/16 -o eth1 -j MASQUERADE
