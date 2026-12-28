# hybrid-5g-lab

**Real, WireGuard-ready Hybrid Cloud-5G Stack (`Open5GS 2.8.0` + `UERANSIM 3.3.0`) implementing the exact `Cloud 5GC (N2/N3)` split proven feasible in [oran-split-sim](https://github.com/Susilganth/oran-split-sim).**

Run the **5G Core (`AMF/SMF/UPF/NRF/SCP/UDR/UDM/AUSF/PCF/BSF/NSSF` + MongoDB)** purely as software on an **online cloud VPS**, while keeping only the **gNB / SDR / phone UE** at your edge/lab over an encrypted **WireGuard tunnel** — *no raw I/Q over the internet, no public IP needed at the edge, and zero cloud changes when swapping UERANSIM for a real `srsRAN` + USRP B210 / PlutoSDR!*

---

## Architecture

```mermaid
flowchart LR
    subgraph CLOUD["Mode B: Online Cloud VPS (docker-compose.cloud.yml)"]
        MONGO["MongoDB 6.0<br/>(Subscribers)"]
        CORE["Open5GS 2.8.0 5GC<br/>NRF · SCP · UDR · UDM · AUSF<br/>PCF · BSF · NSSF · SMF"]
        AMF["AMF<br/>10.45.0.10:38412/SCTP"]
        UPF["UPF (ogstun NAT)<br/>10.45.0.11:2152/UDP"]
        MONGO --- CORE --- AMF
        CORE --- UPF
    end

    subgraph WG["Encrypted WireGuard Tunnel (UDP 51820)"]
        TUN["N2 (NGAP/SCTP) & N3 (GTP-U/UDP)<br/>Latency-tolerant: ≤ 40 ms"]
    end

    subgraph EDGE["Edge / Lab Hardware (docker-compose.edge.yml)"]
        GNB["UERANSIM gNB (or srsRAN + SDR)<br/>10.45.0.20"]
        UE["UERANSIM NR-UE (or 5G Phone)<br/>uesimtun0 · 10.46.0.0/16"]
        GNB --- UE
    end

    AMF <-->|"N2 / NGAP"| TUN
    UPF <-->|"N3 / GTP-U"| TUN
    TUN <--> GNB
```

> **Mode A (`docker-compose.yml`)** runs the exact same 3GPP stack on one local Docker bridge (`10.45.0.0/24`) for instant laptop testing before deploying to a cloud VPS.

---

## Quick Start — Mode A (Local End-to-End 5G SA Test)

### Prerequisites
- Docker Desktop running (Linux/WSL2 backend)
- WSL2 / Linux kernel SCTP module enabled (Windows WSL2: `wsl -d Ubuntu -u root -e modprobe sctp`)

### Run & Verify
```powershell
git clone https://github.com/Susilganth/hybrid-5g-lab.git
cd hybrid-5g-lab
Copy-Item .env.example .env

# Start full 5G Core + gNB + UE stack
docker compose up -d

# Wait ~15 seconds for registration & PDU session, then inspect logs
docker logs h5g-gnb --tail 15
docker logs h5g-ue --tail 20

# Verify live 5G data-plane tunnel (UE -> gNB -> UPF -> Internet)
docker exec h5g-ue ip -4 addr show uesimtun0
docker exec h5g-ue ping -I uesimtun0 -c 4 8.8.8.8
```

*(On Linux/WSL2, run `./scripts/verify_5g.sh`.)*

---

## Verified Live Output (Mode A — Docker Desktop / WSL2)

Both a **protocol-plane UE (`UERANSIM 3.3.0`)** and a **full Layer-1 Virtual-SDR UE (`OpenAirInterface 2026.w52 RFsimulator`, Band n78 3.6192 GHz / 106 PRB / 40 MHz)** ran **simultaneously** against the exact same live **`Open5GS 2.8.0` 5G Core** (16 containers active).

### 1. UERANSIM 3.3.0 (`uesimtun0` — `10.46.0.2`)

```text
[upf]  INFO: PFCP associated [10.45.0.16]:8805
[sctp] info: SCTP connection established (10.45.0.10:38412)
[ngap] info: NG Setup procedure is successful
[nas]  info: Initial Registration is successful
[nas]  info: PDU Session establishment is successful PSI[1]
[app]  info: Connection setup for PDU session[1] is successful, TUN interface[uesimtun0, 10.46.0.2] is up.

PING 8.8.8.8 (8.8.8.8) from 10.46.0.2 uesimtun0: 56(84) bytes of data.
4 packets transmitted, 4 received, 0% packet loss
```

### 2. Full Layer-1 Virtual-SDR — OpenAirInterface `2026.w52` RFsimulator (`oaitun_ue1` — `10.46.0.3`)

Runs full 3GPP 5G NR **OFDM, LDPC, PRACH, CSI-RS, SRS, HARQ, and 5G-AKA** over complex I/Q TCP samples (identical `nr-softmodem` binary used with Ettus USRP B210 hardware). Full captured log: [docs/virtual_sdr_results.txt](docs/virtual_sdr_results.txt).

| Live Layer-1 Metric (`Frame.Slot 768.0`, `RNTI d0de`) | Measured Value |
| --- | :---: |
| **Band / Bandwidth** | `n78` (`3619.2 MHz`), `106 PRB` (`~40 MHz`, `30 kHz SCS`) |
| **Average RSRP** | **`-43 dBm`** (`128` measurements) |
| **CSI / RI / PMI** | **`CQI 15`, `RI 1`, `PMI (0,0)`** |
| **DL HARQ / BLER / MCS** | **`150/0/0/0`**, `0` errors, **`BLER 0.000`**, **`MCS 28` (64-QAM)**, `PUCCH0 SNR 21.3 dB` |
| **UL HARQ / BLER / MCS** | **`723/0/0/0`**, `0` errors, **`BLER 0.000`**, **`MCS 28` (64-QAM)**, `PUSCH SNR 17.0 dB` |
| **Data-plane `ping 8.8.8.8`** | **`4/4 received (0% loss)`**, `min/avg/max = 68.4 / 122.3 / 264.5 ms` |

To launch the Virtual-SDR profile locally (after `docker compose up -d`):

```powershell
docker cp scripts/provision_rfsim_subscriber.js h5g-mongo:/tmp/prov2.js
docker exec h5g-mongo mongosh mongodb://10.45.0.5/open5gs /tmp/prov2.js
docker compose -f docker-compose.rfsim.yml up -d
docker exec h5g-oai-ue ping -I oaitun_ue1 -c 4 8.8.8.8
```

> Key fixes verified on `Open5GS 2.8.0` + `UERANSIM 3.3.0` + `OAI 2026.w52`: `user: "0:0"` on `upf`/`ue` for TUN/iptables creation, direct `nr-gnb`/`nr-ue` entrypoints, `NumberInt(1)` for `ambr.downlink.value` / `ambr.uplink.value` in `scripts/provision_subscriber.js`, and array `uicc0.pdu_sessions` syntax in `configs/oai/ue-rfsim.conf`.

---

## Mode B — Real Online Cloud Server + Local Edge Hardware (WireGuard)

1. **On any online cloud VPS** (e.g., Oracle Cloud Always-Free ARM/AMD, AWS EC2, GCP, Hetzner — Ubuntu 22.04/24.04):
   - Open **only** `UDP 51820` (WireGuard) in the cloud firewall.
   - Generate keys: `wg genkey | tee cloud.key | wg pubkey > cloud.pub`
   - Copy `configs/wireguard/wg-cloud.conf.template` → `/etc/wireguard/wg0.conf`, fill in keys, run `sudo wg-quick up wg0`.
   - Load SCTP & start the 5G Core:
     ```bash
     sudo modprobe sctp
     docker compose -f docker-compose.cloud.yml up -d
     ```
2. **On your local edge PC / Raspberry Pi / SDR host** (works behind home NAT/CGNAT — zero port forwarding!):
   - Generate keys: `wg genkey | tee edge.key | wg pubkey > edge.pub`
   - Copy `configs/wireguard/wg-edge.conf.template` → `/etc/wireguard/wg0.conf`, fill in your VPS public IP & keys, run `sudo wg-quick up wg0`.
   - Verify tunnel reachability to the online 5GC: `ping -c 3 10.45.0.10`
   - Update `configs/ueransim/gnb.yaml` (`linkIp`, `ngapIp`, `gtpIp` → `10.99.0.2`) and `configs/ueransim/ue.yaml` (`gnbSearchList` → `10.99.0.2`), then run:
     ```bash
     docker compose -f docker-compose.edge.yml up -d
     ```
3. **Swap in real RF hardware anytime:**
   - Replace `gnb` with **srsRAN Project** + **USRP B210 / BladeRF / PlutoSDR** (or connect a commercial small cell) pointing `amf.addr = 10.45.0.10` and `upf = 10.45.0.11` over `wg0`. **Zero changes required on the cloud 5GC.**

---

## Security Notes
- `.env`, `*.key`, `wg-cloud.conf`, and `wg-edge.conf` are `.gitignore`d — **never commit real WireGuard private keys or physical SIM `K`/`OPc` credentials**.
- Default `UE_IMSI=999700000000001` uses the standard public 3GPP test PLMN (`999/70`) lab vector only.

## Related Project
- [oran-split-sim](https://github.com/Susilganth/oran-split-sim) — Bandwidth, HARQ latency-cliff, and deployment feasibility simulator explaining why `Cloud 5GC (N2/N3)` works over the internet while `Option 7.2x / 8` require local fiber + PTP.

## License

MIT License — see [LICENSE](LICENSE).
