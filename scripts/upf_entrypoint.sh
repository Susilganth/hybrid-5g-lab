#!/bin/sh
set -e

# Create ogstun TUN interface for UE PDU session data plane
if ! ip link show ogstun >/dev/null 2>&1; then
  ip tuntap add name ogstun mode tun
fi
ip addr replace 10.46.0.1/16 dev ogstun
ip link set ogstun up

# Enable NAT masquerading for UE subnet traffic exiting the UPF container
if command -v iptables >/dev/null 2>&1; then
  iptables -t nat -C POSTROUTING -s 10.46.0.0/16 ! -o ogstun -j MASQUERADE 2>/dev/null || \
    iptables -t nat -A POSTROUTING -s 10.46.0.0/16 ! -o ogstun -j MASQUERADE
fi

exec open5gs-upfd -c /etc/open5gs/upf.yaml
