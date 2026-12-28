#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Checking running containers ==="
docker compose ps

echo "=== 2. Checking NGAP/N2 setup (gNB -> AMF) ==="
docker logs h5g-gnb 2>&1 | tail -n 15

echo "=== 3. Checking UE 5G Registration & PDU Session ==="
docker logs h5g-ue 2>&1 | tail -n 20

echo "=== 4. Checking uesimtun0 interface ==="
docker exec h5g-ue ip -4 addr show uesimtun0

echo "=== 5. Testing live 5G data-plane ICMP ping (UE -> UPF -> 8.8.8.8) ==="
docker exec h5g-ue ping -I uesimtun0 -c 4 8.8.8.8
