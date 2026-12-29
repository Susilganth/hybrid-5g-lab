#!/usr/bin/env python3
"""Experiment A: Live tc netem Cloud-5GC WAN-delay validation sweep.

Injects symmetric one-way delay + jitter on h5g-upf eth0 (N3 GTP-U only —
leaving the local OAI RFsimulator I/Q socket untouched!) and measures real
empirical RTT (mean, p95, p99, loss%) for both UERANSIM and OAI RFsim L1.
Validates the analytical oran-split-sim Cloud-5GC feasibility curve!
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_journal_svgs import write_xy_svg  # noqa: E402

PING_RE = re.compile(r"time=([\d.]+)\s*ms")


def _run(cmd: list[str], timeout: int = 120) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return (p.stdout or "") + "\n" + (p.stderr or "")


def _stats(samples: list[float]) -> dict:
    if not samples:
        return {"n": 0, "mean_ms": 0.0, "ci95_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0}
    xs = sorted(samples)
    n = len(xs)
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / max(n - 1, 1)
    ci95 = 1.96 * math.sqrt(var) / math.sqrt(n)
    return {
        "n": n,
        "mean_ms": round(mean, 2),
        "ci95_ms": round(ci95, 2),
        "p50_ms": round(xs[int(0.50 * (n - 1))], 2),
        "p95_ms": round(xs[int(0.95 * (n - 1))], 2),
        "p99_ms": round(xs[int(0.99 * (n - 1))], 2),
    }


def _ping(container: str, iface: str, count: int = 40) -> tuple[list[float], float]:
    out = _run(["docker", "exec", container, "ping", "-I", iface, "-c", str(count), "-i", "0.08", "-W", "2", "10.46.0.1"])
    s = [float(m.group(1)) for m in PING_RE.finditer(out)]
    loss = round(100.0 * (count - len(s)) / count, 2)
    return s, loss


def main() -> None:
    # (one_way_delay_ms, jitter_ms, label) — mirrors oran-split-sim transport presets!
    # NOTE: netem on h5g-upf eth0 delays outgoing N3 replies ONLY (1x = one-way),
    # so setting delay = 2 * owd simulates symmetric RTT (cloud->edge + edge->cloud).
    points = [
        (0.0, 0.0, "Local LAN (0 ms)"),
        (0.5, 0.05, "Campus Edge (0.5 ms)"),
        (2.0, 0.3, "Metro Edge (2 ms)"),
        (8.0, 1.2, "Home Fiber (8 ms)"),
        (12.0, 1.8, "Regional Cloud (12 ms)"),
        (22.0, 3.0, "Public VPS (22 ms)"),
        (38.0, 5.0, "LEO Satellite (38 ms)"),
    ]

    rows = []
    try:
        for owd, jit, label in points:
            if owd == 0.0:
                _run(["docker", "exec", "h5g-upf", "tc", "qdisc", "del", "dev", "eth0", "root"])
            else:
                rtt_add = round(2.0 * owd, 2)
                jit_add = round(2.0 * jit, 2)
                out = _run([
                    "docker", "exec", "h5g-upf",
                    "tc", "qdisc", "replace", "dev", "eth0", "root",
                    "netem", "delay", f"{rtt_add}ms", f"{jit_add}ms", "distribution", "normal",
                ])
                if "Error" in out or "RTNETLINK" in out:
                    raise RuntimeError(f"tc netem failed: {out.strip()}")

            ue_s, ue_loss = _ping("h5g-ue", "uesimtun0", 40)
            oai_s, oai_loss = _ping("h5g-oai-ue", "oaitun_ue1", 40)
            ue_st, oai_st = _stats(ue_s), _stats(oai_s)
            rows.append({
                "label": label,
                "injected_owd_ms": owd,
                "injected_rtt_ms": round(2.0 * owd, 2),
                "jitter_ms": jit,
                "ueransim": {**ue_st, "loss_pct": ue_loss},
                "oai_rfsim": {**oai_st, "loss_pct": oai_loss},
            })
            print(
                f"{label:24s} | OWD={owd:4.1f} ms | "
                f"UERANSIM={ue_st['mean_ms']:5.1f} ms (loss {ue_loss:4.1f}%) | "
                f"OAI L1={oai_st['mean_ms']:5.1f} ms (loss {oai_loss:4.1f}%)"
            )
    finally:
        # Always restore clean network qdisc!
        _run(["docker", "exec", "h5g-upf", "tc", "qdisc", "del", "dev", "eth0", "root"])
        print("CLEANUP: removed tc netem qdisc from h5g-upf eth0.")

    docs = Path(__file__).resolve().parent.parent / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "wan_delay_validation.json").write_text(json.dumps({"points": rows}, indent=2), encoding="utf-8")

    owds = [r["injected_owd_ms"] for r in rows]
    write_xy_svg(
        docs / "wan_delay_validation.svg",
        title="Live Cloud-5GC Validation: Measured RTT vs. Injected WAN Delay",
        subtitle="tc netem on Open5GS UPF (N3 GTP-U only) | Local RFsim I/Q untouched | N=40 probes/point, NEA2 AES-128",
        x_label="Injected One-Way Cloud-5GC Delay (ms, symmetric RTT = 2×)",
        y_label="Measured End-to-End RTT (ms)",
        x_vals=owds,
        series=[
            {"label": "Ideal 2× OWD Theory", "color": "#8b949e", "y": [2.0 * x for x in owds]},
            {"label": "UERANSIM (NEA2, measured)", "color": "#58a6ff", "y": [r["ueransim"]["mean_ms"] for r in rows]},
            {"label": "OAI RFsim L1 (NEA2, measured)", "color": "#3fb950", "y": [r["oai_rfsim"]["mean_ms"] for r in rows]},
        ],
    )
    print("WROTE: docs/wan_delay_validation.json and docs/wan_delay_validation.svg")


if __name__ == "__main__":
    main()
