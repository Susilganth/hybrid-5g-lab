#!/usr/bin/env python3
"""Live iperf3 TCP/UDP Downlink & Uplink Goodput Benchmark (UERANSIM vs OAI RFsim L1).

Runs an iperf3 server inside h5g-upf (bound to ogstun 10.46.0.1) and measures:
  - TCP Uplink (UE -> UPF) & Downlink (-R, UPF -> UE) goodput (Mbps) + retransmits
  - UDP Uplink & Downlink jitter (ms) & packet loss (%)
  - Live OAI gNB [NR_MAC] DL/UL goodput & HARQ rounds before/after load
Writes docs/throughput_results.json and docs/throughput_goodput.svg.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_journal_svgs import _header, BG, PANEL, GRID, TEXT, MUTED  # noqa: E402


def _run(cmd: list[str], timeout: int = 90) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return (p.stdout or "") + ("\n" + p.stderr if p.stderr else "")


def _get_tun_ip(container: str, iface: str) -> str:
    out = _run(["docker", "exec", container, "ip", "-4", "-o", "addr", "show", iface])
    m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", out)
    if not m:
        raise RuntimeError(f"Could not find IPv4 on {container}:{iface}: {out.strip()}")
    return m.group(1)


def _iperf_tcp(container: str, bind_ip: str, reverse: bool, duration_s: int = 8) -> dict:
    cmd = [
        "docker", "exec", container,
        "iperf3", "-c", "10.46.0.1", "-B", bind_ip, "-t", str(duration_s), "-J",
    ]
    if reverse:
        cmd.append("-R")
    out = _run(cmd, timeout=duration_s + 30)
    data = json.loads(out[out.index("{"):])
    end = data["end"]
    sent_mbps = end["sum_sent"]["bits_per_second"] / 1e6
    recv_mbps = end["sum_received"]["bits_per_second"] / 1e6
    retrans = end["sum_sent"].get("retransmits", 0)
    intervals = [round(iv["sum"]["bits_per_second"] / 1e6, 2) for iv in data.get("intervals", [])]
    return {
        "goodput_mbps": round(recv_mbps, 2),
        "sent_mbps": round(sent_mbps, 2),
        "retransmits": int(retrans),
        "per_sec_mbps": intervals,
    }


def _iperf_udp(container: str, bind_ip: str, target_rate: str, reverse: bool, duration_s: int = 6) -> dict:
    cmd = [
        "docker", "exec", container,
        "iperf3", "-c", "10.46.0.1", "-B", bind_ip, "-u", "-b", target_rate, "-t", str(duration_s), "-J",
    ]
    if reverse:
        cmd.append("-R")
    out = _run(cmd, timeout=duration_s + 30)
    data = json.loads(out[out.index("{"):])
    s = data["end"]["sum"]
    return {
        "target_rate": target_rate,
        "goodput_mbps": round(s["bits_per_second"] / 1e6, 2),
        "jitter_ms": round(s.get("jitter_ms", 0.0), 3),
        "lost_pct": round(s.get("lost_percent", 0.0), 2),
    }


def _write_bar_svg(path: Path, categories: list[str], dl_vals: list[float], ul_vals: list[float], title: str, subtitle: str) -> None:
    w, h = 840, 440
    ml, mr, mt, mb = 78, 34, 88, 64
    pw, ph = w - ml - mr, h - mt - mb
    y_max = max(max(dl_vals + ul_vals), 1.0) * 1.18

    def sy(v: float) -> float:
        return mt + ph - (max(0.0, min(y_max, v)) / y_max) * ph

    lines = _header(w, h, title, subtitle)
    lines.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{PANEL}" stroke="{GRID}"/>')
    for i in range(6):
        yv = i * (y_max / 5.0)
        yy = sy(yv)
        lines.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{ml + pw}" y2="{yy:.1f}" stroke="{GRID}" stroke-dasharray="4 4"/>')
        lines.append(f'<text x="{ml - 10}" y="{yy + 4:.1f}" fill="{MUTED}" font-size="10.5" text-anchor="end">{yv:.1f}</text>')

    cw = pw / len(categories)
    bw = cw * 0.28
    for ci, (cat, dv, uv) in enumerate(zip(categories, dl_vals, ul_vals)):
        cx = ml + (ci + 0.5) * cw
        for off, val, col in ((-bw - 3, dv, "#58a6ff"), (3, uv, "#3fb950")):
            yt = sy(val)
            bh = max(sy(0) - yt, 1.5)
            lines.append(f'<rect x="{cx + off:.1f}" y="{yt:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{col}" rx="3"/>')
            lines.append(f'<text x="{cx + off + bw / 2:.1f}" y="{yt - 6:.1f}" fill="{TEXT}" font-size="10.5" font-weight="600" text-anchor="middle">{val:.2f}</text>')
        lines.append(f'<text x="{cx:.1f}" y="{mt + ph + 22}" fill="{TEXT}" font-size="11.5" font-weight="600" text-anchor="middle">{cat}</text>')

    lx, ly = ml + 14, mt - 20
    for txt, col in (("Downlink (UPF → UE)", "#58a6ff"), ("Uplink (UE → UPF)", "#3fb950")):
        lines.append(f'<rect x="{lx}" y="{ly - 9}" width="12" height="10" fill="{col}" rx="2"/>')
        lines.append(f'<text x="{lx + 18}" y="{ly}" fill="{TEXT}" font-size="11">{txt}</text>')
        lx += 180

    lines.append(f'<text x="22" y="{mt + ph / 2:.1f}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="middle" transform="rotate(-90 22 {mt + ph / 2:.1f})">Goodput (Mbps)</text>')
    lines.append("</svg>")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)

    ue_ip = _get_tun_ip("h5g-ue", "uesimtun0")
    oai_ip = _get_tun_ip("h5g-oai-ue", "oaitun_ue1")
    print(f"TUNs ready: UERANSIM={ue_ip}, OAI_RFsim={oai_ip}")

    # Start temporary iperf3 server inside UPF bound to 10.46.0.1
    _run(["docker", "exec", "h5g-upf", "sh", "-c", "pkill -f 'iperf3 -s' 2>/dev/null || true"])
    subprocess.Popen(
        ["docker", "exec", "h5g-upf", "iperf3", "-s", "-B", "10.46.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(1.5)

    try:
        print("[1/4] UERANSIM TCP DL/UL (8s each)...")
        ue_tcp_dl = _iperf_tcp("h5g-ue", ue_ip, reverse=True, duration_s=8)
        ue_tcp_ul = _iperf_tcp("h5g-ue", ue_ip, reverse=False, duration_s=8)

        print("[2/4] UERANSIM UDP DL/UL @ 50 Mbps (6s each)...")
        ue_udp_dl = _iperf_udp("h5g-ue", ue_ip, "50M", reverse=True, duration_s=6)
        ue_udp_ul = _iperf_udp("h5g-ue", ue_ip, "50M", reverse=False, duration_s=6)

        print("[3/4] OAI RFsim L1 TCP DL/UL (8s each)...")
        oai_tcp_dl = _iperf_tcp("h5g-oai-ue", oai_ip, reverse=True, duration_s=8)
        oai_tcp_ul = _iperf_tcp("h5g-oai-ue", oai_ip, reverse=False, duration_s=8)

        print("[4/4] OAI RFsim L1 UDP DL/UL @ 20 Mbps (6s each)...")
        oai_udp_dl = _iperf_udp("h5g-oai-ue", oai_ip, "20M", reverse=True, duration_s=6)
        oai_udp_ul = _iperf_udp("h5g-oai-ue", oai_ip, "20M", reverse=False, duration_s=6)
    finally:
        _run(["docker", "exec", "h5g-upf", "sh", "-c", "pkill -f 'iperf3 -s' 2>/dev/null || true"])

    mac_tail = _run(["docker", "logs", "--tail", "30", "h5g-oai-gnb"])
    res = {
        "ueransim_nea2": {
            "tcp_dl": ue_tcp_dl,
            "tcp_ul": ue_tcp_ul,
            "udp_dl": ue_udp_dl,
            "udp_ul": ue_udp_ul,
        },
        "oai_rfsim_nea2": {
            "tcp_dl": oai_tcp_dl,
            "tcp_ul": oai_tcp_ul,
            "udp_dl": oai_udp_dl,
            "udp_ul": oai_udp_ul,
        },
        "oai_gnb_mac_after_load": mac_tail.strip().splitlines()[-12:],
    }
    (docs / "throughput_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    _write_bar_svg(
        docs / "throughput_goodput.svg",
        ["UERANSIM TCP", "UERANSIM UDP (50M)", "OAI L1 SDR TCP", "OAI L1 SDR UDP (20M)"],
        [ue_tcp_dl["goodput_mbps"], ue_udp_dl["goodput_mbps"], oai_tcp_dl["goodput_mbps"], oai_udp_dl["goodput_mbps"]],
        [ue_tcp_ul["goodput_mbps"], ue_udp_ul["goodput_mbps"], oai_tcp_ul["goodput_mbps"], oai_udp_ul["goodput_mbps"]],
        title="5G SA Live iperf3 Goodput: Protocol-Plane vs. Full L1 Virtual-SDR",
        subtitle="Open5GS 2.8.0 (NEA2 AES-128-CTR) | Direct ogstun (10.46.0.1) <-> uesimtun0 / oaitun_ue1",
    )

    print(json.dumps({
        "ueransim_tcp_dl_mbps": ue_tcp_dl["goodput_mbps"],
        "ueransim_tcp_ul_mbps": ue_tcp_ul["goodput_mbps"],
        "ueransim_udp_dl": ue_udp_dl,
        "ueransim_udp_ul": ue_udp_ul,
        "oai_tcp_dl_mbps": oai_tcp_dl["goodput_mbps"],
        "oai_tcp_ul_mbps": oai_tcp_ul["goodput_mbps"],
        "oai_udp_dl": oai_udp_dl,
        "oai_udp_ul": oai_udp_ul,
    }, indent=2))


if __name__ == "__main__":
    main()
