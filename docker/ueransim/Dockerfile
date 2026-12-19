# UERANSIM v3.2.7 (free5GC build) plus iperf3, which generates the UE traffic.
# The base is pinned by digest because free5GC publishes it only as "latest".
FROM free5gc/ueransim@sha256:4f17f890d0ccc66309e735faaafa9a4df590024471b1efe82a2aaa03714c3a8f

# Debian 13 ships iperf3 3.18, the version used in the original environment.
RUN apt-get update \
    && apt-get install -y --no-install-recommends iperf3 \
    && rm -rf /var/lib/apt/lists/*
