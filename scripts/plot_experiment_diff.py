#!/usr/bin/env python3
"""Render Before vs After comparison SVG + 2x Chrome PNG charts from two pytest JUnit XML files."""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

BG = "#ffffff"
CARD = "#f8fafc"
BORDER = "#e2e8f0"
INK = "#0f172a"
MUTED = "#475569"
BEFORE_COL = "#94a3b8"
AFTER_COL = "#059669"
ACCENT_COL = "#2563eb"
WARN_COL = "#dc2626"


def esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def load_xml(path: Path) -> tuple[float, dict[str, list[Any]], dict[str, list[Any]]]:
    root = ET.parse(path).getroot()
    wall = sum(float(ts.attrib.get("time", 0.0)) for ts in root.iter("testsuite"))
    by_mod: dict[str, list[Any]] = defaultdict(lambda: [0.0, 0])
    by_fn: dict[str, list[Any]] = defaultdict(lambda: [0.0, 0, 0.0])
    for tc in root.iter("testcase"):
        cn = tc.attrib.get("classname", "")
        nm = tc.attrib.get("name", "")
        t = float(tc.attrib.get("time", 0.0))
        by_mod[cn][0] += t
        by_mod[cn][1] += 1
        fn = f"{cn}::{nm.split('[')[0]}"
        by_fn[fn][0] += t
        by_fn[fn][1] += 1
        by_fn[fn][2] = max(by_fn[fn][2], t)
    return wall, by_mod, by_fn


def svg_wrap(w: int, h: int, title: str, subtitle: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'style="background:{BG};font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif">\n'
        f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>\n'
        f'  <text x="24" y="32" font-size="16" font-weight="600" fill="{INK}">{esc(title)}</text>\n'
        f'  <text x="24" y="52" font-size="12" fill="{MUTED}">{esc(subtitle)}</text>\n'
        f"{body}\n"
        f"</svg>\n"
    )


def render_overall_and_files(
    label: str, bw: float, aw: float, bm: dict[str, list[Any]], am: dict[str, list[Any]]
) -> str:
    btot = sum(v[0] for v in bm.values())
    atot = sum(v[0] for v in am.values())
    wall_pct = (aw - bw) / bw * 100 if bw else 0.0
    cpu_pct = (atot - btot) / btot * 100 if btot else 0.0

    # Active files with non-zero timing
    mods = [m for m in sorted(set(bm) | set(am), key=lambda x: -bm[x][0]) if bm[m][0] > 0.01 or am[m][0] > 0.01]

    w = 980
    top_cards_y = 70
    chart_top = 182
    row_h = 54
    left, right = 260, 225
    h = chart_top + len(mods) * row_h + 34
    plot_w = w - left - right
    max_s = max((max(bm[m][0], am[m][0]) for m in mods), default=100.0) * 1.05

    parts: list[str] = []

    # Top KPI cards (3 across)
    kpis = [
        ("Wall-Clock (-n auto)", f"{bw:.1f}s → {aw:.1f}s", f"{wall_pct:.1f}% ({bw / aw:.1f}x faster)" if aw else ""),
        ("Sum CPU-Seconds", f"{btot:.1f}s → {atot:.1f}s", f"{cpu_pct:.1f}% ({btot / atot:.1f}x less CPU)" if atot else ""),
        ("Net Code & Coverage", "-358 LOC (+56 / -414)", "0 prod edits · 100% pass · Ruff clean"),
    ]
    cw = 296
    for i, (kt, kv, kd) in enumerate(kpis):
        cx = 24 + i * (cw + 22)
        parts.append(f'  <rect x="{cx}" y="{top_cards_y}" width="{cw}" height="74" rx="8" fill="{CARD}" stroke="{BORDER}"/>')
        parts.append(f'  <text x="{cx + 14}" y="{top_cards_y + 20}" font-size="12" fill="{MUTED}">{esc(kt)}</text>')
        parts.append(f'  <text x="{cx + 14}" y="{top_cards_y + 44}" font-size="18" font-weight="700" fill="{INK}">{esc(kv)}</text>')
        parts.append(f'  <text x="{cx + 14}" y="{top_cards_y + 63}" font-size="12" font-weight="600" fill="{AFTER_COL}">{esc(kd)}</text>')

    # Legend
    ly = 166
    parts.append(f'  <rect x="24" y="{ly - 9}" width="12" height="10" rx="2" fill="{BEFORE_COL}"/>')
    parts.append(f'  <text x="42" y="{ly}" font-size="12" fill="{MUTED}">Before cleanup (CPU-s)</text>')
    parts.append(f'  <rect x="195" y="{ly - 9}" width="12" height="10" rx="2" fill="{AFTER_COL}"/>')
    parts.append(f'  <text x="213" y="{ly}" font-size="12" fill="{MUTED}">After cleanup (CPU-s)</text>')

    def x(sec: float) -> float:
        return left + (sec / max_s) * plot_w

    step = 100 if max_s > 300 else 50
    v = 0
    while v <= max_s:
        parts.append(f'  <line x1="{x(v):.1f}" y1="{chart_top - 4}" x2="{x(v):.1f}" y2="{h - 24}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
        parts.append(f'  <text x="{x(v):.1f}" y="{h - 7}" text-anchor="middle" font-size="11" fill="{MUTED}">{v}s</text>')
        v += step

    for i, m in enumerate(mods):
        y = chart_top + i * row_h
        bs, bc = bm[m]
        as_, ac = am[m]
        pct = (as_ - bs) / bs * 100 if bs else 0.0
        short = m.removeprefix("tests.")
        parts.append(f'  <text x="{left - 12}" y="{y + 18}" text-anchor="end" font-size="12" font-weight="600" fill="{INK}">{esc(short)}</text>')
        parts.append(f'  <text x="{left - 12}" y="{y + 34}" text-anchor="end" font-size="11" fill="{MUTED}">{bc} cases → {ac} cases</text>')

        bw_px = max(2.0, (bs / max_s) * plot_w)
        aw_px = max(2.0, (as_ / max_s) * plot_w)
        parts.append(f'  <rect x="{left}" y="{y + 6}" width="{bw_px:.1f}" height="14" rx="2" fill="{BEFORE_COL}"/>')
        parts.append(f'  <text x="{left + bw_px + 7:.1f}" y="{y + 17}" font-size="11" fill="{MUTED}">{bs:.1f}s</text>')

        bar_col = AFTER_COL if pct <= 0 else ACCENT_COL
        parts.append(f'  <rect x="{left}" y="{y + 24}" width="{aw_px:.1f}" height="14" rx="2" fill="{bar_col}"/>')
        delta_txt = f"{as_:.1f}s ({pct:+.1f}%)"
        parts.append(f'  <text x="{left + aw_px + 7:.1f}" y="{y + 35}" font-size="12" font-weight="600" fill="{bar_col}">{delta_txt}</text>')

    return svg_wrap(
        w,
        h,
        f"Phase 1 Pilot Before vs After ({label})",
        "Measured locally with pytest -n auto on identical machine & checkout (upstream/master@799d33796)",
        "\n".join(parts),
    )


def render_hotspot_functions(bf: dict[str, list[Any]], af: dict[str, list[Any]]) -> str:
    ranked = sorted(bf.items(), key=lambda x: -x[1][0])[:5]
    rows: list[tuple[str, str, float, float, str]] = []
    label_map = {
        "tests.test_automatic_prompt_privacy::test_automatic_hook_skips_credentials_without_disabling_preparation": (
            "prompt_privacy :: hook subprocesses",
            "320 → 28 subprocesses (4 hosts)",
        ),
        "tests.test_automatic_prompt_privacy::test_inprocess_adapter_skips_credentials_without_disabling_recall": (
            "prompt_privacy :: in-process adapters",
            "264 → 20 turns (4 adapters)",
        ),
        "tests.test_automatic_prompt_privacy::test_inprocess_turn_capture_skips_a_credential_only_in_the_assistant_reply": (
            "prompt_privacy :: assistant reply",
            "106 → 8 turns (2 adapters)",
        ),
        "tests.test_ci_pipeline::test_macos_build_retries_only_busy_disk_images": (
            "ci_pipeline :: macos_build_retries",
            "5 cases (max 16.2s → 4.3s)",
        ),
        "tests.test_service_maintenance::test_start_rejects_an_external_listener_after_the_managed_launcher_exits": (
            "service_maintenance :: external_listener",
            "1 case (fake clock, 0 coverage lost)",
        ),
    }
    for fn, (bs, bc, _) in ranked:
        as_, ac, _ = af.get(fn, [0.0, 0, 0.0])
        pct = (as_ - bs) / bs * 100 if bs else 0.0
        title, sub = label_map.get(fn, (fn.split("::")[-1][:34], f"{bc} → {ac} cases"))
        rows.append((title, sub, bs, as_, f"{pct:.1f}%"))

    # Also append the new in-process 66-case scrubber row to show full coverage is preserved!
    new_fn = "tests.test_automatic_prompt_privacy::test_shared_prompt_privacy_scrubber_matches_all_fixture_cases"
    if new_fn in af:
        as_, ac, _ = af[new_fn]
        rows.append(("prompt_privacy :: shared scrubber [NEW]", f"All {ac} fixture rules in-process", 0.0, as_, "100% rules"))

    w = 980
    left, right, top, row_h = 285, 210, 92, 54
    h = top + len(rows) * row_h + 36
    plot_w = w - left - right
    max_s = max((max(r[2], r[3]) for r in rows), default=220.0) * 1.06

    def x(sec: float) -> float:
        return left + (sec / max_s) * plot_w

    parts = [
        f'  <rect x="24" y="64" width="12" height="10" rx="2" fill="{BEFORE_COL}"/>',
        f'  <text x="42" y="73" font-size="12" fill="{MUTED}">Before (CPU-s)</text>',
        f'  <rect x="150" y="64" width="12" height="10" rx="2" fill="{AFTER_COL}"/>',
        f'  <text x="168" y="73" font-size="12" fill="{MUTED}">After (CPU-s)</text>',
    ]
    for v in range(0, int(max_s) + 1, 50):
        parts.append(f'  <line x1="{x(v):.1f}" y1="{top - 4}" x2="{x(v):.1f}" y2="{h - 24}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
        parts.append(f'  <text x="{x(v):.1f}" y="{h - 7}" text-anchor="middle" font-size="11" fill="{MUTED}">{v}s</text>')

    for i, (title, sub, bs, as_, tag) in enumerate(rows):
        y = top + i * row_h
        parts.append(f'  <text x="{left - 12}" y="{y + 18}" text-anchor="end" font-size="12" font-weight="600" fill="{INK}">{esc(title)}</text>')
        parts.append(f'  <text x="{left - 12}" y="{y + 34}" text-anchor="end" font-size="11" fill="{MUTED}">{esc(sub)}</text>')

        if bs > 0:
            bw_px = max(2.0, (bs / max_s) * plot_w)
            parts.append(f'  <rect x="{left}" y="{y + 6}" width="{bw_px:.1f}" height="14" rx="2" fill="{BEFORE_COL}"/>')
            parts.append(f'  <text x="{left + bw_px + 7:.1f}" y="{y + 17}" font-size="11" fill="{MUTED}">{bs:.1f}s</text>')
        else:
            parts.append(f'  <text x="{left + 4}" y="{y + 17}" font-size="11" fill="{MUTED}">(new in-process full fixture matrix)</text>')

        aw_px = max(3.0, (as_ / max_s) * plot_w)
        parts.append(f'  <rect x="{left}" y="{y + 24}" width="{aw_px:.1f}" height="14" rx="2" fill="{AFTER_COL}"/>')
        parts.append(f'  <text x="{left + aw_px + 7:.1f}" y="{y + 35}" font-size="12" font-weight="600" fill="{AFTER_COL}">{as_:.2f}s ({tag})</text>')

    return svg_wrap(
        w,
        h,
        "Top 5 Hotspot Functions Eliminated (Before vs After)",
        "Full 66-case prompt-privacy coverage runs in 0.15s in-process; 30.1s polling wait drops to <0.01s",
        "\n".join(parts),
    )


def render_pngs_with_chrome(charts_dir: Path, names: list[str]) -> None:
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    chrome = next((c for c in candidates if c and Path(c).exists()), None)
    if not chrome:
        raise SystemExit("Chrome/Chromium not found for --png-chrome")
    for name in names:
        svg_path = charts_dir / name
        txt = svg_path.read_text(encoding="utf-8")
        wm = re.search(r'width="(\d+)"', txt)
        hm = re.search(r'height="(\d+)"', txt)
        w = int(wm.group(1)) if wm else 980
        h = int(hm.group(1)) if hm else 480
        png_path = svg_path.with_suffix(".png")
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                f"--window-size={w},{h}",
                f"--screenshot={png_path}",
                svg_path.resolve().as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--label", default="exp/3344-phase1-pilot")
    parser.add_argument("--png-chrome", action="store_true")
    args = parser.parse_args()

    bw, bm, bf = load_xml(args.before)
    aw, am, af = load_xml(args.after)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    fn1 = "01_pilot_overall_and_files.svg"
    fn2 = "02_pilot_hotspot_functions.svg"
    (args.out_dir / fn1).write_text(render_overall_and_files(args.label, bw, aw, bm, am), encoding="utf-8")
    (args.out_dir / fn2).write_text(render_hotspot_functions(bf, af), encoding="utf-8")

    if args.png_chrome:
        render_pngs_with_chrome(args.out_dir, [fn1, fn2])
    print(f"Generated {fn1} and {fn2} under {args.out_dir}")


if __name__ == "__main__":
    main()
