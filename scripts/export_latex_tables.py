#!/usr/bin/env python3
"""Generate drop-in IEEEtran LaTeX tables directly from live measured JSON files."""

from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    docs = Path(__file__).resolve().parent.parent / "docs"
    jm = json.loads((docs / "journal_metrics.json").read_text(encoding="utf-8"))
    tp = json.loads((docs / "throughput_results.json").read_text(encoding="utf-8"))
    wan = json.loads((docs / "wan_delay_validation.json").read_text(encoding="utf-8"))
    cm = json.loads((docs / "chanmod_fading_results.json").read_text(encoding="utf-8"))

    u = jm["latency_cdf"]["ueransim_nea2"]
    o = jm["latency_cdf"]["oai_rfsim_nea2"]
    tu = tp["ueransim_nea2"]
    to = tp["oai_rfsim_nea2"]

    wan_rows = "\n".join(
        f"    {r['label']} & {r['injected_owd_ms']:.1f} & {r['ueransim']['mean_ms']:.1f} ({r['ueransim']['loss_pct']:.1f}\\%) & "
        f"{r['oai_rfsim']['mean_ms']:.1f} ({r['oai_rfsim']['loss_pct']:.1f}\\%) \\\\"
        for r in wan["points"]
    )
    cm_lines = []
    for r in cm["profiles"]:
        prof = r["profile"].replace("%", "\\%")
        att = "Yes" if r["attached"] else "No"
        cqi = r.get("cqi") if r.get("cqi") is not None else "---"
        dlm = r.get("dl_mcs") if r.get("dl_mcs") is not None else "---"
        ulm = r.get("ul_mcs") if r.get("ul_mcs") is not None else "---"
        bler = f"{r['ul_bler']:.3f}" if r.get("ul_bler") is not None else "---"
        rtt = f"{r['rtt_mean_ms']:.2f}" if r.get("rtt_mean_ms") is not None else "---"
        cm_lines.append(f"    {prof} & {att} & {cqi} & {dlm} & {ulm} & {bler} & {rtt} \\\\")
    cm_rows = "\n".join(cm_lines)

    tex = f"""% Auto-generated from live Hybrid 5G Lab JSON artifacts (zero manual transcription)
% Requires: \\usepackage{{booktabs}}

\\begin{{table}}[t]
  \\centering
  \\caption{{Live 5G SA Latency CDF ($N=200$, NEA2 AES-128-CTR) and \\texttt{{iperf3}} Goodput}}
  \\label{{tab:h5g_perf}}
  \\begin{{tabular}}{{lcccccc}}
    \\toprule
    Stack & Mean $\\pm$ 95\\% CI & p50 & p99 & TCP DL & TCP UL & UDP Jitter \\\\
    \\midrule
    UERANSIM 3.3.0 & ${u['mean_ms']:.2f} \\pm {u['ci95_ms']:.2f}$ ms & {u['p50_ms']:.2f} ms & {u['p99_ms']:.2f} ms & {tu['tcp_dl']['goodput_mbps']:.1f} Mbps & {tu['tcp_ul']['goodput_mbps']:.1f} Mbps & {tu['udp_dl']['jitter_ms']:.3f} ms \\\\
    OAI RFsim L1 (n78) & ${o['mean_ms']:.2f} \\pm {o['ci95_ms']:.2f}$ ms & {o['p50_ms']:.2f} ms & {o['p99_ms']:.2f} ms & {to['tcp_dl']['goodput_mbps']:.1f} Mbps & {to['tcp_ul']['goodput_mbps']:.1f} Mbps & {to['udp_dl']['jitter_ms']:.3f} ms \\\\
    \\bottomrule
  \\end{{tabular}}
\\end{{table}}

\\begin{{table}}[t]
  \\centering
  \\caption{{Cloud-5GC WAN-Delay Validation (\\texttt{{tc netem}} on N3 GTP-U, $N=40$/pt)}}
  \\label{{tab:wan_validation}}
  \\begin{{tabular}}{{lccc}}
    \\toprule
    Transport Preset & OWD (ms) & UERANSIM RTT (loss) & OAI L1 RTT (loss) \\\\
    \\midrule
{wan_rows}
    \\bottomrule
  \\end{{tabular}}
\\end{{table}}

\\begin{{table}}[t]
  \\centering
  \\caption{{OAI RFsimulator Link Adaptation Under AWGN and Rayleigh1 Fading (n78, 106 PRB)}}
  \\label{{tab:chanmod}}
  \\begin{{tabular}}{{lcccccc}}
    \\toprule
    Channel Profile & Attach & CQI & DL MCS & UL MCS & UL BLER & RTT (ms) \\\\
    \\midrule
{cm_rows}
    \\bottomrule
  \\end{{tabular}}
\\end{{table}}
"""
    out_path = docs / "paper_tables.tex"
    out_path.write_text(tex, encoding="utf-8")
    print(f"WROTE: {out_path} ({len(tex)} bytes)")


if __name__ == "__main__":
    main()
