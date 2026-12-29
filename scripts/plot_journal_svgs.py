"""Dependency-free dark-theme SVG plotter for IEEE-style Hybrid 5G Lab figures."""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Sequence


BG = "#0d1117"
PANEL = "#161b22"
GRID = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"


def _header(w: int, h: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'font-family="Inter, Segoe UI, Arial, sans-serif">',
        f'<rect width="{w}" height="{h}" fill="{BG}" rx="12"/>',
        f'<text x="36" y="34" fill="{TEXT}" font-size="18" font-weight="700">{escape(title)}</text>',
        f'<text x="36" y="54" fill="{MUTED}" font-size="12">{escape(subtitle)}</text>',
    ]


def write_cdf_svg(path: Path, series: Sequence[dict], *, title: str, subtitle: str, x_label: str) -> None:
    w, h = 840, 440
    ml, mr, mt, mb = 74, 34, 82, 62
    pw, ph = w - ml - mr, h - mt - mb

    all_x = [v for s in series for v in s["samples"]]
    x_min = max(0.0, min(all_x) * 0.9)
    x_max = max(all_x) * 1.05
    span = max(x_max - x_min, 1e-6)

    def sx(x: float) -> float:
        return ml + ((x - x_min) / span) * pw

    def sy(p: float) -> float:
        return mt + ph - p * ph

    lines = _header(w, h, title, subtitle)
    lines.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{PANEL}" stroke="{GRID}"/>')
    for p in (0.0, 0.25, 0.5, 0.75, 0.9, 0.99, 1.0):
        yy = sy(p)
        lines.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{ml + pw}" y2="{yy:.1f}" stroke="{GRID}" stroke-dasharray="4 4"/>')
        lines.append(f'<text x="{ml - 10}" y="{yy + 4:.1f}" fill="{MUTED}" font-size="10.5" text-anchor="end">{p:.2f}</text>')

    step = span / 6.0
    for i in range(7):
        xv = x_min + i * step
        xx = sx(xv)
        lines.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt + ph}" stroke="{GRID}" stroke-dasharray="3 6"/>')
        lines.append(f'<text x="{xx:.1f}" y="{mt + ph + 20}" fill="{MUTED}" font-size="10.5" text-anchor="middle">{xv:.1f}</text>')

    for s in series:
        xs = sorted(s["samples"])
        n = len(xs)
        pts = " ".join(f"{sx(x):.2f},{sy((i + 1) / n):.2f}" for i, x in enumerate(xs))
        lines.append(f'<polyline fill="none" stroke="{s["color"]}" stroke-width="2.5" points="{pts}"/>')

    lx, ly = ml + pw - 265, mt + ph - (len(series) * 20 + 18)
    lines.append(f'<rect x="{lx}" y="{ly}" width="252" height="{len(series) * 20 + 14}" fill="{BG}" fill-opacity="0.9" stroke="{GRID}" rx="6"/>')
    for idx, s in enumerate(series):
        yy = ly + 18 + idx * 20
        lines.append(f'<line x1="{lx + 10}" y1="{yy - 4}" x2="{lx + 30}" y2="{yy - 4}" stroke="{s["color"]}" stroke-width="2.6"/>')
        lines.append(f'<text x="{lx + 38}" y="{yy}" fill="{TEXT}" font-size="10.5">{escape(s["label"])}</text>')

    lines.append(f'<text x="{ml + pw / 2:.1f}" y="{h - 18}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="middle">{escape(x_label)}</text>')
    lines.append(f'<text x="22" y="{mt + ph / 2:.1f}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="middle" transform="rotate(-90 22 {mt + ph / 2:.1f})">Empirical CDF F(x)</text>')
    lines.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_xy_svg(
    path: Path,
    *,
    title: str,
    subtitle: str,
    x_label: str,
    y_label: str,
    x_vals: Sequence[float],
    series: Sequence[dict],
) -> None:
    w, h = 840, 440
    ml, mr, mt, mb = 74, 34, 82, 62
    pw, ph = w - ml - mr, h - mt - mb

    x_min, x_max = min(x_vals), max(x_vals)
    all_y = [y for s in series for y in s["y"]]
    y_min = max(0.0, min(all_y) * 0.85)
    y_max = max(all_y) * 1.15
    xs_span = max(x_max - x_min, 1e-6)
    ys_span = max(y_max - y_min, 1e-6)

    def sx(x: float) -> float:
        return ml + ((x - x_min) / xs_span) * pw

    def sy(y: float) -> float:
        return mt + ph - ((y - y_min) / ys_span) * ph

    lines = _header(w, h, title, subtitle)
    lines.append(f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="{PANEL}" stroke="{GRID}"/>')
    for i in range(6):
        yv = y_min + i * (ys_span / 5.0)
        yy = sy(yv)
        lines.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{ml + pw}" y2="{yy:.1f}" stroke="{GRID}" stroke-dasharray="4 4"/>')
        lines.append(f'<text x="{ml - 10}" y="{yy + 4:.1f}" fill="{MUTED}" font-size="10.5" text-anchor="end">{yv:.1f}</text>')

    for xv in x_vals:
        xx = sx(xv)
        lines.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt + ph}" stroke="{GRID}" stroke-dasharray="3 6"/>')
        lines.append(f'<text x="{xx:.1f}" y="{mt + ph + 20}" fill="{MUTED}" font-size="10.5" text-anchor="middle">{xv:g}</text>')

    for s in series:
        pts = [(sx(x), sy(y)) for x, y in zip(s.get("x", x_vals), s["y"])]
        pstr = " ".join(f"{px:.2f},{py:.2f}" for px, py in pts)
        lines.append(f'<polyline fill="none" stroke="{s["color"]}" stroke-width="2.5" points="{pstr}"/>')
        for px, py in pts:
            lines.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3.8" fill="{s["color"]}" stroke="{BG}" stroke-width="1.2"/>')

    lx, ly = ml + 14, mt + 12
    leg_w = max(len(s["label"]) for s in series) * 7.0 + 48
    lines.append(f'<rect x="{lx}" y="{ly}" width="{leg_w:.1f}" height="{len(series) * 20 + 14}" fill="{BG}" fill-opacity="0.9" stroke="{GRID}" rx="6"/>')
    for idx, s in enumerate(series):
        yy = ly + 18 + idx * 20
        lines.append(f'<line x1="{lx + 10}" y1="{yy - 4}" x2="{lx + 30}" y2="{yy - 4}" stroke="{s["color"]}" stroke-width="2.6"/>')
        lines.append(f'<text x="{lx + 38}" y="{yy}" fill="{TEXT}" font-size="10.5">{escape(s["label"])}</text>')

    lines.append(f'<text x="{ml + pw / 2:.1f}" y="{h - 18}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="middle">{escape(x_label)}</text>')
    lines.append(f'<text x="22" y="{mt + ph / 2:.1f}" fill="{TEXT}" font-size="12" font-weight="600" text-anchor="middle" transform="rotate(-90 22 {mt + ph / 2:.1f})">{escape(y_label)}</text>')
    lines.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
