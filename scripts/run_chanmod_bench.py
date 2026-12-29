#!/usr/bin/env python3
"""Experiment B: Live OAI RFsimulator channel-model sweep (Ideal vs AWGN vs Rayleigh1).

Injects realistic thermal noise & multipath fading into the live Band n78 (106 PRB)
5G NR Virtual-SDR link via OAI's built-in `channelmod` engine, measuring real link
adaptation (RSRP, PUCCH0/PUSCH SNR, CQI, MCS, BLER, HARQ retransmission rounds, RTT).
Automatically restores the clean default RFsim stack on exit.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_journal_svgs import write_xy_svg  # noqa: E402

RSRP_RE = re.compile(r"average RSRP (-?\d+)")
CSI_RE = re.compile(r"CSI \[CQI (\d+) RI (\d+)")
DL_RE = re.compile(r"dlsch_rounds (\d+)/(\d+)/(\d+)/(\d+), dlsch_errors (\d+).*?SNR ([\d.-]+).*?BLER ([\d.]+).*?MCS \(\d+\) (\d+)")
UL_RE = re.compile(r"ulsch_rounds (\d+)/(\d+)/(\d+)/(\d+), ulsch_errors (\d+).*?BLER ([\d.]+).*?MCS \(\d+\) (\d+).*?SNR ([\d.-]+)")
PING_RE = re.compile(r"time=([\d.]+)\s*ms")


def _run(cmd: list[str], timeout: int = 120) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return (p.stdout or "") + "\n" + (p.stderr or "")


def _write_chanmod(path: Path, ch_type: str, noise_db: float, ploss_db: float) -> None:
    txt = f"""channelmod = {{
  max_chan = 10;
  modellist = "modellist_rfsimu_1";
  modellist_rfsimu_1 = (
    {{
      model_name     = "rfsimu_channel_enB0";
      type           = "{ch_type}";
      ploss_dB       = {ploss_db};
      noise_power_dB = {noise_db};
      forgetfact     = 0.0;
      offset         = 0;
      ds_tdl         = 0;
    }},
    {{
      model_name     = "rfsimu_channel_ue0";
      type           = "{ch_type}";
      ploss_dB       = {ploss_db};
      noise_power_dB = {noise_db};
      forgetfact     = 0.0;
      offset         = 0;
      ds_tdl         = 0;
    }}
  );
}};
"""
    path.write_text(txt, encoding="utf-8")


def _measure_point(root: Path, ch_name: str, ch_type: str, noise_db: float, ploss_db: float) -> dict:
    _run(["docker", "rm", "-f", "h5g-cm-gnb", "h5g-cm-ue"])
    cm_path = root / "configs" / "oai" / "channelmod_active.conf"
    gnb_base = (root / "configs" / "oai" / "gnb-rfsim.conf").read_text(encoding="utf-8-sig")
    ue_base = (root / "configs" / "oai" / "ue-rfsim.conf").read_text(encoding="utf-8-sig")

    _write_chanmod(cm_path, ch_type, noise_db, ploss_db)
    gnb_cm = root / "configs" / "oai" / "gnb_cm_tmp.conf"
    ue_cm = root / "configs" / "oai" / "ue_cm_tmp.conf"
    # Enable chanmod option inside rfsimulator block & include channelmod
    gnb_txt = gnb_base.replace('options = (); #("saviq"); or/and "chanmod"', 'options = ("chanmod");')
    gnb_txt = gnb_txt.replace('options = ();', 'options = ("chanmod");')
    if 'modellist_rfsimu_1' not in gnb_txt:
        gnb_txt += "\n" + cm_path.read_text(encoding="utf-8-sig")
    gnb_cm.write_text(gnb_txt, encoding="utf-8", newline="\n")
    ue_txt = ue_base + "\n" + cm_path.read_text(encoding="utf-8-sig")
    ue_cm.write_text(ue_txt, encoding="utf-8", newline="\n")

    # Stop default OAI containers briefly so RFsim IP 10.45.0.40 is free
    _run(["docker", "stop", "h5g-oai-ue", "h5g-oai-gnb"])
    _run([
        "docker", "run", "-d", "--name", "h5g-cm-gnb", "--privileged",
        "--network", "hybrid-5g-lab_h5g_net", "--ip", "10.45.0.40",
        "-v", f"{gnb_cm.resolve()}:/opt/oai-gnb/etc/gnb.conf:ro",
        "--entrypoint", "/opt/oai-gnb/bin/nr-softmodem",
        "oaisoftwarealliance/oai-gnb:2026.w52",
        "-O", "/opt/oai-gnb/etc/gnb.conf", "--rfsim", "--gNBs.[0].min_rxtxtime", "6",
    ])
    time.sleep(3)
    _run([
        "docker", "run", "-d", "--name", "h5g-cm-ue", "--privileged",
        "--cap-add", "NET_ADMIN", "--device", "/dev/net/tun:/dev/net/tun",
        "--network", "hybrid-5g-lab_h5g_net", "--ip", "10.45.0.41",
        "-v", f"{ue_cm.resolve()}:/opt/oai-nr-ue/etc/ue.conf:ro",
        "--entrypoint", "/opt/oai-nr-ue/bin/nr-uesoftmodem",
        "oaisoftwarealliance/oai-nr-ue:2026.w52",
        "-O", "/opt/oai-nr-ue/etc/ue.conf",
        "-r", "106", "--numerology", "1", "--band", "78", "-C", "3619200000",
        "--rfsim", "--rfsimulator.serveraddr", "10.45.0.40", "--rfsimulator.options", "chanmod",
    ])

    # Wait up to 22s for oaitun_ue1 to actually get an IPv4 address!
    tun_up = False
    for _ in range(25):
        time.sleep(1.0)
        chk = _run(["docker", "exec", "h5g-cm-ue", "ip", "-4", "-o", "addr", "show", "oaitun_ue1"])
        if "inet 10.46." in chk:
            tun_up = True
            break

    ping_mean, ping_loss = 0.0, 100.0
    if tun_up:
        pout = _run(["docker", "exec", "h5g-cm-ue", "ping", "-I", "oaitun_ue1", "-c", "20", "-i", "0.1", "-W", "2", "10.46.0.1"])
        s = [float(m.group(1)) for m in PING_RE.finditer(pout)]
        if s:
            ping_mean = round(sum(s) / len(s), 2)
        ping_loss = round(100.0 * (20 - len(s)) / 20.0, 1)

    time.sleep(3)
    logs = _run(["docker", "logs", "--tail", "300", "h5g-cm-gnb"])
    blocks = logs.split("[NR_MAC] Frame.Slot ")
    rsrp = csi = dl = ul = None
    for cand in reversed(blocks[1:]):
        r0 = RSRP_RE.search(cand)
        if r0 and (DL_RE.search(cand) or UL_RE.search(cand)):
            rsrp = r0
            csi = CSI_RE.search(cand)
            dl = DL_RE.search(cand)
            ul = UL_RE.search(cand)
            break
    if rsrp is None:
        # Fallback: search entire tail directly so partial/unwrapped blocks are still captured
        rsrp = RSRP_RE.search(logs)
        csi = CSI_RE.search(logs)
        dl = DL_RE.search(logs)
        ul = UL_RE.search(logs)

    _run(["docker", "rm", "-f", "h5g-cm-ue", "h5g-cm-gnb"])
    for tmp in (cm_path, gnb_cm, ue_cm):
        tmp.unlink(missing_ok=True)

    return {
        "profile": ch_name,
        "type": ch_type,
        "noise_power_db": noise_db,
        "ploss_db": ploss_db,
        "attached": tun_up,
        "rsrp_dbm": int(rsrp.group(1)) if rsrp else None,
        "cqi": int(csi.group(1)) if csi else None,
        "dl_snr_db": float(dl.group(6)) if dl else None,
        "dl_bler": float(dl.group(7)) if dl else None,
        "dl_mcs": int(dl.group(8)) if dl else None,
        "dl_harq_rounds": f"{dl.group(1)}/{dl.group(2)}/{dl.group(3)}/{dl.group(4)}" if dl else None,
        "ul_snr_db": float(ul.group(8)) if ul else None,
        "ul_bler": float(ul.group(6)) if ul else None,
        "ul_mcs": int(ul.group(7)) if ul else None,
        "ul_harq_rounds": f"{ul.group(1)}/{ul.group(2)}/{ul.group(3)}/{ul.group(4)}" if ul else None,
        "rtt_mean_ms": ping_mean,
        "loss_pct": ping_loss,
    }


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    profiles = [
        ("AWGN (-20 dB noise)", "AWGN", -20.0, 0.0),
        ("AWGN (-6 dB noise)", "AWGN", -6.0, 0.0),
        ("AWGN (0 dB noise)", "AWGN", 0.0, 0.0),
        ("Rayleigh1 (-8 dB noise)", "Rayleigh1", -8.0, 0.0),
    ]
    results = []
    try:
        for name, ctype, ndb, pldb in profiles:
            print(f"Testing {name}...")
            r = _measure_point(root, name, ctype, ndb, pldb)
            results.append(r)
            print("  =>", json.dumps(r))
    finally:
        # Always restore clean default OAI RFsim containers!
        _run(["docker", "rm", "-f", "h5g-cm-ue", "h5g-cm-gnb"])
        _run(["docker", "start", "h5g-oai-gnb"])
        time.sleep(2)
        _run(["docker", "start", "h5g-oai-ue"])
        print("RESTORED: default h5g-oai-gnb and h5g-oai-ue restarted.")

    docs = root / "docs"
    (docs / "chanmod_fading_results.json").write_text(json.dumps({"profiles": results}, indent=2), encoding="utf-8")

    # Plot only profiles where UL SNR & BLER were captured
    valid = [r for r in results if r["ul_snr_db"] is not None and r["ul_bler"] is not None]
    if len(valid) >= 2:
        write_xy_svg(
            docs / "chanmod_snr_mcs.svg",
            title="OAI Virtual-SDR Link Adaptation Under AWGN & Rayleigh Fading",
            subtitle="Live Band n78 (106 PRB) chanmod sweep | Real HARQ, BLER & MCS adaptation",
            x_label="Profile Index (0=Low Noise -> 3=Rayleigh1 Fading)",
            y_label="Measured Value (SNR dB / MCS)",
            x_vals=list(range(len(valid))),
            series=[
                {"label": "UL PUSCH SNR (dB)", "color": "#3fb950", "y": [r["ul_snr_db"] for r in valid]},
                {"label": "UL MCS Index", "color": "#58a6ff", "y": [float(r["ul_mcs"] or 0) for r in valid]},
                {"label": "CQI (DL Report)", "color": "#d29922", "y": [float(r["cqi"] or 0) for r in valid]},
            ],
        )


if __name__ == "__main__":
    main()
