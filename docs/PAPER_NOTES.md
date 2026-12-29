# IEEE-Style Research & Journal Gap Assessment — Hybrid 5G Lab

This note benchmarks `hybrid-5g-lab` (`Open5GS 2.8.0` + `UERANSIM 3.3.0` + `OpenAirInterface 2026.w52 RFsimulator`) directly against **published IEEE Transactions / IEEE Access / JSAC 5G testbed paper standards**, documenting what is already **verified live**, what makes a testbed **publication-grade**, and the exact roadmap to push it **100× stronger**.

---

## 1. Current Verified Measurements (All Live, Zero Mock Data)

### A. Empirical Latency CDF (`N = 200` Probes Each, Both `NEA2` AES-128-CTR Encrypted)

| Stack (`→ UPF 10.46.0.1`, 64 B) | `n` | Loss | Mean ± 95% CI | `p50` | `p90` | `p95` | `p99` | Max |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **UERANSIM 3.3.0 (no L1 PHY)** | `200` | `0.0%` | **`1.611 ± 0.053 ms`** | `1.54 ms` | `2.17 ms` | `2.27 ms` | **`2.66 ms`** | `3.48 ms` |
| **OAI `2026.w52` RFsim L1 (n78, 106 PRB)** | `200` | `0.0%` | **`10.938 ± 0.299 ms`** | `10.80 ms` | `13.40 ms` | `14.70 ms` | **`17.10 ms`** | `19.60 ms` |

> **Isolated L1 PHY + TDD + HARQ Overhead:** **`+9.33 ms` mean** (`+14.44 ms` at `p99`) over the exact same encrypted `Open5GS 2.8.0` core.

![5G SA User-Plane RTT Empirical CDF](latency_cdf.svg)

### B. Packet-Size Sweep (`64 → 1360 B`, `N = 60` Probes Each)

| IP Packet Size (Bytes) | `64` | `256` | `512` | `1024` | `1360` |
| --- | :---: | :---: | :---: | :---: | :---: |
| **UERANSIM Mean RTT (ms)** | `1.499` | `1.594` | `1.820` | `1.559` | `1.516` |
| **OAI RFsim L1 Mean RTT (ms)** | `14.676` | `19.295` | `16.052` | `16.040` | `15.672` |

![5G SA RTT vs Payload Packet Size](packet_size_latency.svg)

### C. Multi-UE Control-Plane Scaling & OAI L1 Time-Series (`171` Snapshots)

| Requested `N` UEs | Wall-Clock Attach Time (`s`) | AMF ΔRAM (`MiB`) | SMF ΔRAM (`MiB`) | UPF ΔRAM (`MiB`) |
| :---: | :---: | :---: | :---: | :---: |
| `1` | `1.11 s` | `+0.53` | `-0.05` | `+0.01` |
| `5` | `1.06 s` | `-0.17` | `+0.67` | `+0.05` |
| `10` | `1.15 s` | `+0.24` | `+0.41` | `+0.10` |
| `20` | **`2.08 s`** | `+0.95` | `+1.33` | `+0.56` |

*(Methodological note: in the first raw capture `docs/journal_metrics.json`, `ip -4 -o addr show` listed each `uesimtunX` name twice per line so the raw `registered` field double-counted; fixed to `set(...)` in `scripts/run_journal_bench.py`. Wall-clock attach times and RAM deltas are unaffected.)*

![Open5GS 2.8.0 Control-Plane Registration Scaling](multi_ue_scaling.svg)

![OAI Virtual-SDR Layer-1 SNR Time-Series](oai_l1_telemetry.svg)

### D. Additional Baseline Measurements

| Experiment | Metric | Measured Result | Source Artifact |
| --- | --- | :---: | --- |
| **OAI `2026.w52` RFsim L1 (`NEA2` + `NIA2`)** | `oaitun_ue1 → 8.8.8.8` (4 pkts) | `63.8 / 77.7 / 89.8 ms` (`0%` loss) | [production_hardening_audit.txt](production_hardening_audit.txt) |
| **OAI RFsim L1 Durability (~4 min)** | HARQ / BLER / MCS / RSRP | DL `1412/0/0/0`, UL `7558/0/0/0`, **`BLER 0.000`**, `MCS 28`, `-43 dBm` | [multi_ue_load_test.txt](multi_ue_load_test.txt) |
| **Compute Footprint** | CPU / RAM per container | `AMF`: `0.00% / 56 MiB`, `OAI gNB`: **`190% / 584 MiB`**, `OAI UE`: **`172% / 291 MiB`** | [multi_ue_load_test.txt](multi_ue_load_test.txt) |
| **20-UE Concurrent Burst (300 pkts)** | Loss / Avg RTT / Max RTT | **`0.00%` loss**, **`1.58 ms`** avg, **`3.90 ms`** max | [multi_ue_load_test.txt](multi_ue_load_test.txt) |

### E. Live `tc netem` Cloud-5GC WAN-Delay Validation (Matches `oran-split-sim`!)

Injected symmetric one-way delay + normal jitter directly on `h5g-upf` `eth0` (**N3 GTP-U only**, leaving local OAI RFsim I/Q untouched), `N = 40` probes per point, both **`NEA2` AES-128-CTR** encrypted:

| Transport Preset | Injected OWD | Ideal `2×OWD` | UERANSIM RTT (`loss`) | OAI RFsim L1 RTT (`loss`) |
| --- | :---: | :---: | :---: | :---: |
| **Local LAN** | `0.0 ms` | `0.0 ms` | **`1.7 ms`** (`0.0%`) | **`12.3 ms`** (`0.0%`) |
| **Campus Edge** | `0.5 ms` | `1.0 ms` | `2.7 ms` (`0.0%`) | `12.3 ms` (`0.0%`) |
| **Metro Edge** | `2.0 ms` | `4.0 ms` | `5.9 ms` (`0.0%`) | `15.8 ms` (`0.0%`) |
| **Home Fiber** | `8.0 ms` | `16.0 ms` | `17.8 ms` (`0.0%`) | `26.4 ms` (`0.0%`) |
| **Regional Cloud** | `12.0 ms` | `24.0 ms` | `26.7 ms` (`0.0%`) | `34.8 ms` (`0.0%`) |
| **Public Cloud VPS** | `22.0 ms` | `44.0 ms` | **`46.4 ms`** (`0.0%`) | **`53.5 ms`** (`0.0%`) |
| **LEO Satellite** | `38.0 ms` | `76.0 ms` | **`77.6 ms`** (`0.0%`) | **`86.5 ms`** (`0.0%`) |

![Live Cloud-5GC WAN-Delay Validation](wan_delay_validation.svg)

### E2. Live `iperf3` TCP & UDP Goodput (`NEA2` AES-128-CTR Encrypted)

Direct `ogstun (10.46.0.1)` ↔ `uesimtun0` / `oaitun_ue1` (`8 s` TCP, `6 s` UDP):

| Stack | TCP DL (Mbps) | TCP UL (Mbps) | UDP DL Goodput / Jitter / Loss | UDP UL Goodput / Jitter / Loss |
| --- | :---: | :---: | :---: | :---: |
| **UERANSIM 3.3.0 (no L1 PHY)** | **`248.34`** | **`222.10`** | `50.00 Mbps` / `0.179 ms` / `0.39%` | `49.99 Mbps` / `0.135 ms` / `0.00%` |
| **OAI `2026.w52` RFsim L1 (n78, 106 PRB)** | **`120.18`** | **`48.72`** | `20.00 Mbps` / `0.316 ms` / **`0.00%`** | `19.99 Mbps` / `0.626 ms` / **`0.00%`** |

> Notice OAI's measured **`DL/UL ≈ 2.47×` ratio (`120.18` vs `48.72 Mbps`)** reflects the live 3GPP TDD slot pattern (`7 DL / 2 UL` slots). Ready-to-compile IEEEtran LaTeX tables exported directly from JSON: [docs/paper_tables.tex](paper_tables.tex).

![5G SA Live iperf3 Goodput](throughput_goodput.svg)

### F. Live OAI `chanmod` AWGN & `Rayleigh1` Multipath Fading (Real Link Adaptation!)

| Channel Profile (Band n78, 106 PRB) | Attached | `CQI` | `DL MCS` | `UL MCS` | `UL BLER` | `UL HARQ` Rounds | Mean RTT (`loss`) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ideal (no chanmod)** | Yes | `15` | `28` | `28` | `0.000` | `7558/0/0/0` | `10.94 ms` (`0%`) |
| **AWGN (`-20 dB` noise)** | Yes | `15` | `28` | `28` | `0.000` | `66/0/0/0` | `50.01 ms` (`0%`) |
| **AWGN (`-6 dB` noise)** | Yes | — | — | — | — | — | `54.75 ms` (`0%`) |
| **`Rayleigh1` (`-8 dB` fading)** | Yes | **`11`** | **`20`** | **`21`** | **`0.036`** | **`106/4/0/0`** | **`61.05 ms`** (`0%`) |
| **AWGN (`0 dB` noise)** | **No** | — | — | — | — | — | Link drop (`100%`) |

> **Key result:** Under live `Rayleigh1 (-8 dB)` multipath fading, OAI's closed-loop link adaptation dropped **`CQI 15 → 11`**, stepped down **`DL MCS 28 → 20` / `UL MCS 28 → 21`**, triggered **4 real Layer-1 HARQ retransmissions** (`UL BLER = 3.6%`), and maintained **`0.0%` IP packet loss** — whereas pushing noise to `0 dB` broke initial attach (true RF cliff).

### G. Live O-RAN `E2` Interface + `FlexRIC` Near-RT RIC (`E2SM-KPM` xApp)

Deployed `oaisoftwarealliance/oai-flexric:develop` (`10.45.0.60`, `E2AP/SCTP 36421`, `E42 36422`) connected directly to `h5g-oai-gnb` (`nb_id = 3585`). All **9 O-RAN E2 Service Models** loaded (`ID 2 KPM`, `ID 3 RC`, `ID 4 CCC`, `ID 142 MAC`, `ID 143 RLC`, `ID 144 PDCP`, `ID 145 SLICE`, `ID 146 TC`, `ID 148 GTP`). Full log: [flexric_e2_kpm_results.txt](flexric_e2_kpm_results.txt).

- **Live `xapp_kpm_moni`:** `Connected E2 nodes = 1`, subscribed to `RAN_FUNC_ID 2` (`ORAN-E2SM-KPM`) with **`8.00–8.96 ms` indication latency** (`CARR.PDSCHMCSDist`, `CARR.PUSCHMCSDist`, `L1M.SS-RSRP`, `MR.NRScSSSINR`).

---

## 2. Tough IEEE Reviewer Gap Audit (Current Lab vs. Top-Tier Journal Papers)

| Criterion | Current Status | IEEE Journal Requirement | Concrete Upgrade |
| --- | --- | --- | --- |
| **Statistical Rigor** | Small ping counts (`n=3–5`) | **`N ≥ 200` samples**, empirical **CDF (`p50/p95/p99/p99.9`)**, mean ± **95% CI** | Run `scripts/run_journal_bench.py` (already built!) |
| **Throughput / Goodput** | ICMP only (64 B) | **DL/UL TCP & UDP goodput (Mbps)** + **packet-size sweep (`64–1360 B`)** | Add `iperf3` server/client container on `h5g_net` + packet-size curve in `run_journal_bench.py` |
| **Channel Realism** | Ideal RFsim (`SINR 45 dB`, `BLER 0.000`) | **3GPP TR 38.901 TDL-A / TDL-C multipath fading + AWGN + Doppler** | Enable OAI `--rfsimulator.options chanmod` to measure real **`BLER vs. SNR` & `MCS` adaptation** |
| **Controlled Ablations** | Single combined configs | **Clean A/B ablations**: (a) `NEA0` vs `NEA2`, (b) `UERANSIM` vs `OAI L1`, (c) Local vs **WAN/WireGuard RTT injection (`tc netem`)** | Use `tc qdisc netem delay 15ms 3ms` on Docker bridge to validate `oran-split-sim` predictions **experimentally**! |
| **Multi-UE Scaling Curve** | Single point (`N=20`) | Curve over **`N = 1, 5, 10, 20, 50` UEs** with linear/nonlinear regression fit | Implemented in `run_journal_bench.py` (`--n-cdf`, scaling sweep) |
| **Privacy & HA** | `protectionScheme: 0` (SUPI null), single-node core | **SUCI ECIES Profile A/B** + K8s HA (`2+` AMF/SMF/UPF, Mongo replica set) | Add ECIES keypair generator & Helm/K8s overlay |
| **Over-the-Air Validation** | Virtual-SDR (TCP I/Q) | Physical **USRP B210/N310** + GPSDO + calibrated RSRP/EVM | Same `oai-gnb` binary runs unmodified with `--sa -E` + USRP |

---

## 3. Killer Novel Research Angle (Publishable!)

Combining **all 5 repos in this portfolio** unlocks a genuinely **publishable IEEE Communications Magazine / IEEE Access / GLOBECOM paper**:

> ***"Validating Cloud-5GC Functional Splits End-to-End: Experimental Analysis of Latency, Encryption Overhead, and L1/L2 Coupling on Open5GS + OAI RFsimulator"***

Specifically: inject real WAN delay/jitter (`tc netem` matching `oran-split-sim` profiles: `0.15 ms`, `2 ms`, `12 ms`, `22 ms`, `38 ms`) into **both** the **N2/N3 Cloud-5GC link** and the **F1/RFsim link** — turning the analytical `oran-split-sim` latency-collapse curve into **measured live 5G NR experimental plots**!

---

## 4. Reproduce the Full Journal Benchmark (One Command)

Once Docker Desktop is running with both compose stacks up:

```powershell
# 1) Start core + UERANSIM + OAI Virtual-SDR
docker compose up -d
docker compose -f docker-compose.rfsim.yml up -d

# 2) Run automated IEEE-style benchmark (CDF, packet-size, scaling, L1 time-series)
python scripts/run_journal_bench.py --n-cdf 200 --n-pkt 60 --docs-dir docs
```

Outputs: `docs/journal_metrics.json`, `docs/latency_cdf.svg`, `docs/packet_size_latency.svg`, `docs/multi_ue_scaling.svg`, `docs/oai_l1_telemetry.svg`.

---

## 5. Threats to Validity (Honest Self-Critique)
- **Software-emulated RF channel:** Without `chanmod` fading or USRP hardware, `OAI RFsimulator` produces artificially high SNR (`~45 dB` DL / `~17 dB` UL) and `BLER 0.000`.
- **Single-host CPU contention:** Running `OAI gNB` (`~1.9` cores) + `OAI UE` (`~1.7` cores) + `Open5GS` on one laptop introduces scheduling jitter not present on dedicated real-time Linux (`PREEMPT_RT`) hosts with CPU pinning.
- **No external WAN loss/asymmetry:** Loopback Docker bridge RTT does not capture ISP routing asymmetry, NAT timeouts, or real WireGuard MTU fragmentation until `tc netem` or a real VPS is used.
