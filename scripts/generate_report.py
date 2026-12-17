#!/usr/bin/env python3
"""Generate SVG charts, 2x Chrome PNG screenshots, Markdown report (with GitHub Mermaid),
standalone HTML dashboard, optional matplotlib PNGs, and weekly diff reports from snapshot.json."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

PALETTE = ["#2563eb", "#0891b2", "#7c3aed", "#059669", "#d97706", "#dc2626", "#4f46e5", "#0d9488"]
BG = "#ffffff"
CARD = "#f8fafc"
BORDER = "#e2e8f0"
INK = "#0f172a"
MUTED = "#475569"
QUEUE_COLOR = "#f59e0b"
RUN_COLOR = "#2563eb"
P90_COLOR = "#93c5fd"
FAIL_COLOR = "#dc2626"
OK_COLOR = "#059669"


def esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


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


def render_master_gantt_svg(master_run: dict[str, Any]) -> str:
    jobs = master_run.get("jobs", [])
    wanted = [
        "CI preflight",
        "check-website",
        "tests (3.11, e2e, shard 0)",
        "tests (3.12, e2e, shard 0)",
        "tests (3.12, e2e, shard 1)",
        "tests (3.14, unit)",
        "tests (3.13, e2e, shard 0)",
        "gateway-validation / check",
        "windows-unit-portability",
        "managed-resource-candidates-linux / Candidate linux-x86_64",
        "desktop-validation / windows",
        "script-installation / installation (macos-latest)",
        "managed-resource-candidates / Candidate macos-x86_64",
        "CI result",
    ]
    by_name = {j["name"]: j for j in jobs}
    selected = [by_name[n] for n in wanted if n in by_name]
    if len(selected) < 6:
        selected = sorted(jobs[:14], key=lambda j: j["q_start_min"])
    else:
        selected.sort(key=lambda j: (j["q_start_min"], j["end_min"]))

    w = 960
    left, right, top, row_h = 310, 95, 86, 28
    h = top + len(selected) * row_h + 44
    plot_w = w - left - right
    max_m = max(68.0, master_run.get("wall_min", 60.0) + 6.0)

    def x(m: float) -> float:
        return left + (m / max_m) * plot_w

    parts = [
        f'  <rect x="24" y="64" width="12" height="10" rx="2" fill="{QUEUE_COLOR}"/>',
        f'  <text x="42" y="73" font-size="12" fill="{MUTED}">Queue wait</text>',
        f'  <rect x="130" y="64" width="12" height="10" rx="2" fill="{RUN_COLOR}"/>',
        f'  <text x="148" y="73" font-size="12" fill="{MUTED}">Execution</text>',
    ]

    step = 10 if max_m <= 80 else 20
    m = 0
    while m <= max_m:
        parts.append(f'  <line x1="{x(m):.1f}" y1="{top - 4}" x2="{x(m):.1f}" y2="{h - 28}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
        parts.append(f'  <text x="{x(m):.1f}" y="{h - 10}" text-anchor="middle" font-size="12" fill="{MUTED}">{m}m</text>')
        m += step

    test_ends = [j["end_min"] for j in jobs if j["name"].startswith("tests (")]
    if test_ends:
        gate = max(test_ends)
        parts.append(f'  <line x1="{x(gate):.1f}" y1="{top - 6}" x2="{x(gate):.1f}" y2="{h - 28}" stroke="{FAIL_COLOR}" stroke-width="1.5" stroke-dasharray="4,3"/>')
        parts.append(f'  <text x="{x(gate) + 5:.1f}" y="{top - 8}" font-size="11" fill="{FAIL_COLOR}">tests gate ({gate:.1f}m)</text>')

    for i, j in enumerate(selected):
        y = top + i * row_h
        label = j["name"]
        if len(label) > 42:
            label = label[:39] + "..."
        parts.append(f'  <text x="{left - 10}" y="{y + 16}" text-anchor="end" font-size="12" fill="{INK}">{esc(label)}</text>')
        qs, rs, end = j["q_start_min"], j["run_start_min"], j["end_min"]
        qw = max(0.0, x(rs) - x(qs))
        rw = max(2.0, x(end) - x(rs))
        if qw > 1.0:
            parts.append(f'  <rect x="{x(qs):.1f}" y="{y + 4}" width="{qw:.1f}" height="16" rx="2" fill="{QUEUE_COLOR}" opacity="0.9"/>')
        bar_col = FAIL_COLOR if j["conclusion"] == "failure" else RUN_COLOR
        parts.append(f'  <rect x="{x(rs):.1f}" y="{y + 4}" width="{rw:.1f}" height="16" rx="2" fill="{bar_col}"/>')
        parts.append(f'  <text x="{x(end) + 6:.1f}" y="{y + 16}" font-size="12" fill="{MUTED}">{end - qs:.1f}m</text>')

    return svg_wrap(
        w,
        h,
        f"Master CI Critical Path (Run {master_run['run_id']}, Wall {master_run['wall_min']} min)",
        f"Executed {master_run['executed_jobs']}/{master_run['total_jobs']} jobs | Total exec {master_run['total_exec_min']}m + queue {master_run['total_queue_min']}m",
        "\n".join(parts),
    )


def render_pr_tier_distribution_svg(cohort: dict[str, Any]) -> str:
    tiers = cohort.get("by_tier", [])
    sw = cohort.get("success_wall", {})
    aw = cohort.get("all_completed_wall", {})
    rows = [
        {
            "label": "All Completed PRs (pass + fail)",
            "meta": f"n={cohort['total_completed_runs']}",
            "p50": aw.get("p50_min", 0.0),
            "p90": aw.get("p90_min", 0.0),
            "max": aw.get("max_min", 0.0),
            "col": "#475569",
        },
        {
            "label": "All Green PRs (full pipeline)",
            "meta": f"n={cohort['detailed_success_sample']}",
            "p50": sw.get("p50_min", 0.0),
            "p90": sw.get("p90_min", 0.0),
            "max": sw.get("max_min", 0.0),
            "col": "#0891b2",
        },
    ]
    tier_cols = ["#059669", "#2563eb", "#dc2626"]
    for idx, t in enumerate(tiers):
        rows.append(
            {
                "label": t["tier"],
                "meta": f"n={t['count']} ({t['share_pct']}%) · med {t['median_executed_jobs']} jobs",
                "p50": t["wall_p50_min"],
                "p90": t["wall_p90_min"],
                "max": t["wall_max_min"],
                "col": tier_cols[idx % len(tier_cols)],
            }
        )

    w = 980
    left, right, top, row_h = 275, 240, 92, 48
    h = top + len(rows) * row_h + 38
    plot_w = w - left - right
    max_m = max(140.0, max((r["max"] for r in rows), default=120.0) + 10.0)

    def x(m: float) -> float:
        return left + (m / max_m) * plot_w

    parts = [
        f'  <rect x="24" y="64" width="14" height="10" rx="2" fill="{RUN_COLOR}"/>',
        f'  <text x="44" y="73" font-size="12" fill="{MUTED}">P50 (median)</text>',
        f'  <rect x="148" y="64" width="14" height="10" rx="2" fill="{P90_COLOR}"/>',
        f'  <text x="168" y="73" font-size="12" fill="{MUTED}">P50 → P90</text>',
        f'  <line x1="252" y1="69" x2="274" y2="69" stroke="{MUTED}" stroke-width="2" stroke-dasharray="3,2"/>',
        f'  <circle cx="274" cy="69" r="3.5" fill="{FAIL_COLOR}"/>',
        f'  <text x="284" y="73" font-size="12" fill="{MUTED}">Max</text>',
    ]

    for m in range(0, int(max_m) + 1, 20):
        parts.append(f'  <line x1="{x(m):.1f}" y1="{top - 6}" x2="{x(m):.1f}" y2="{h - 26}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
        parts.append(f'  <text x="{x(m):.1f}" y="{h - 8}" text-anchor="middle" font-size="12" fill="{MUTED}">{m}m</text>')

    # Divider between overall and tier breakdown
    div_y = top + 2 * row_h - 8
    parts.append(f'  <line x1="24" y1="{div_y}" x2="{w - 24}" y2="{div_y}" stroke="{BORDER}"/>')

    for i, r in enumerate(rows):
        y = top + i * row_h
        parts.append(f'  <text x="{left - 12}" y="{y + 14}" text-anchor="end" font-size="12" font-weight="600" fill="{INK}">{esc(r["label"])}</text>')
        parts.append(f'  <text x="{left - 12}" y="{y + 30}" text-anchor="end" font-size="11" fill="{MUTED}">{esc(r["meta"])}</text>')

        # Max whisker
        parts.append(f'  <line x1="{x(r["p90"]):.1f}" y1="{y + 18}" x2="{x(r["max"]):.1f}" y2="{y + 18}" stroke="{MUTED}" stroke-width="1.8" stroke-dasharray="3,2"/>')
        parts.append(f'  <circle cx="{x(r["max"]):.1f}" cy="{y + 18}" r="4" fill="{FAIL_COLOR}"/>')

        # P50 -> P90 band
        p50_w = max(2.0, x(r["p50"]) - left)
        p90_w = max(0.0, x(r["p90"]) - x(r["p50"]))
        parts.append(f'  <rect x="{left}" y="{y + 8}" width="{p50_w:.1f}" height="20" rx="3" fill="{r["col"]}"/>')
        if p90_w > 1.0:
            parts.append(f'  <rect x="{left + p50_w:.1f}" y="{y + 8}" width="{p90_w:.1f}" height="20" rx="3" fill="{r["col"]}" opacity="0.32"/>')

        parts.append(
            f'  <text x="{x(r["max"]) + 9:.1f}" y="{y + 22}" font-size="12" fill="{INK}">P50 {r["p50"]:.1f}m · P90 {r["p90"]:.1f}m · Max {r["max"]:.0f}m</text>'
        )

    return svg_wrap(
        w,
        h,
        f"Repo-Wide PR CI Wall-Clock Distribution ({cohort['window_start']} .. {cohort['window_end']} UTC)",
        f"Sample: {cohort['total_completed_runs']} completed PR runs ({cohort['success_runs']} pass / {cohort['failure_runs']} fail) | 35% of green PRs hit Full-matrix (12 Py jobs)",
        "\n".join(parts),
    )


def render_job_family_p50_p90_svg(cohort: dict[str, Any]) -> str:
    fams = cohort.get("by_job_family", [])[:14]
    w = 960
    left, right, top, row_h = 250, 200, 90, 32
    h = top + len(fams) * row_h + 38
    plot_w = w - left - right
    max_m = max(50.0, max((f["total_p90_min"] for f in fams), default=45.0) + 4.0)

    def x(m: float) -> float:
        return left + (m / max_m) * plot_w

    parts = [
        f'  <rect x="24" y="64" width="12" height="10" rx="2" fill="{RUN_COLOR}"/>',
        f'  <text x="42" y="73" font-size="12" fill="{MUTED}">Run P50</text>',
        f'  <rect x="115" y="64" width="12" height="10" rx="2" fill="{QUEUE_COLOR}"/>',
        f'  <text x="133" y="73" font-size="12" fill="{MUTED}">Queue P50</text>',
        f'  <line x1="220" y1="69" x2="242" y2="69" stroke="{FAIL_COLOR}" stroke-width="2"/>',
        f'  <circle cx="242" cy="69" r="3.5" fill="{FAIL_COLOR}"/>',
        f'  <text x="252" y="73" font-size="12" fill="{MUTED}">Total P90 (queue + run tail)</text>',
    ]

    for m in range(0, int(max_m) + 1, 10):
        parts.append(f'  <line x1="{x(m):.1f}" y1="{top - 4}" x2="{x(m):.1f}" y2="{h - 26}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
        parts.append(f'  <text x="{x(m):.1f}" y="{h - 8}" text-anchor="middle" font-size="12" fill="{MUTED}">{m}m</text>')

    for i, f in enumerate(fams):
        y = top + i * row_h
        is_py = f["family"].startswith("tests (")
        lbl_col = FAIL_COLOR if is_py else INK
        parts.append(f'  <text x="{left - 10}" y="{y + 18}" text-anchor="end" font-size="12" font-weight="{"600" if is_py else "400"}" fill="{lbl_col}">{esc(f["family"])} (n={f["samples"]})</text>')

        rw = (f["run_p50_min"] / max_m) * plot_w
        qw = (f["queue_p50_min"] / max_m) * plot_w
        p90_x = x(f["total_p90_min"])

        # P90 whisker line from end of P50 stack to Total P90
        stack_end = left + rw + qw
        if p90_x > stack_end:
            parts.append(f'  <line x1="{stack_end:.1f}" y1="{y + 13}" x2="{p90_x:.1f}" y2="{y + 13}" stroke="{FAIL_COLOR}" stroke-width="1.8" opacity="0.65"/>')
        parts.append(f'  <circle cx="{p90_x:.1f}" cy="{y + 13}" r="3.8" fill="{FAIL_COLOR}"/>')

        parts.append(f'  <rect x="{left}" y="{y + 5}" width="{max(2.0, rw):.1f}" height="16" rx="2" fill="{RUN_COLOR}"/>')
        if qw > 1.0:
            parts.append(f'  <rect x="{left + rw:.1f}" y="{y + 5}" width="{qw:.1f}" height="16" rx="2" fill="{QUEUE_COLOR}"/>')

        note = f'rP50 {f["run_p50_min"]:.1f}m · qP90 {f["queue_p90_min"]:.1f}m · P90 {f["total_p90_min"]:.1f}m'
        parts.append(f'  <text x="{max(stack_end, p90_x) + 8:.1f}" y="{y + 17}" font-size="11" fill="{MUTED}">{note}</text>')

    return svg_wrap(
        w,
        h,
        f"Job Family Latency Across {cohort['detailed_success_sample']} Green PRs (P50 vs P90)",
        "Python test jobs hit 34-39m queue P90 during bursts; e2e shard 0 runs 3.9m slower than shard 1 at P50 (n=65)",
        "\n".join(parts),
    )


def render_hbar_svg(
    title: str,
    subtitle: str,
    rows: list[tuple[str, float, str]],
    unit_suffix: str = "s",
    left: int = 260,
) -> str:
    w = 960
    right, top, row_h = 210, 72, 28
    h = top + len(rows) * row_h + 26
    plot_w = w - left - right
    max_v = max((r[1] for r in rows), default=1.0) or 1.0

    parts = []
    for i, (label, val, note) in enumerate(rows):
        y = top + i * row_h
        bw = (val / max_v) * plot_w
        col = PALETTE[i % len(PALETTE)]
        parts.append(f'  <text x="{left - 10}" y="{y + 16}" text-anchor="end" font-size="12" fill="{INK}">{esc(label)}</text>')
        parts.append(f'  <rect x="{left}" y="{y + 4}" width="{plot_w}" height="16" rx="3" fill="{CARD}"/>')
        parts.append(f'  <rect x="{left}" y="{y + 4}" width="{max(2.0, bw):.1f}" height="16" rx="3" fill="{col}"/>')
        parts.append(f'  <text x="{left + bw + 8:.1f}" y="{y + 16}" font-size="12" fill="{MUTED}">{val:,.0f}{unit_suffix} {esc(note)}</text>')

    return svg_wrap(w, h, title, subtitle, "\n".join(parts))


def render_pareto_svg(unit: dict[str, Any], e2e: dict[str, Any]) -> str:
    w, h = 960, 350
    parts = []
    panels = [
        ("Unit Suite Pareto", unit, 24, 440),
        ("E2E Suite Pareto", e2e, 490, 440),
    ]
    for ptitle, data, ox, pw in panels:
        pt, pb, pl, pr = 92, 46, 46, 20
        plot_w = pw - pl - pr
        plot_h = h - pt - pb
        tot_mods = data["total_modules"] or 1
        pareto = [{"n": 0, "pct": 0.0}, *data["pareto"]]

        def px(n: float) -> float:
            return ox + pl + (n / tot_mods) * plot_w

        def py(pct: float) -> float:
            return pt + plot_h - (pct / 100.0) * plot_h

        parts.append(
            f'  <text x="{ox + pl}" y="76" font-size="13" font-weight="600" fill="{INK}">{ptitle} ({tot_mods} mods · {data["total_cpu_sec"]:,.0f}s)</text>'
        )
        for pct in (0, 25, 50, 75, 100):
            parts.append(f'  <line x1="{ox + pl}" y1="{py(pct):.1f}" x2="{ox + pw - pr}" y2="{py(pct):.1f}" stroke="{BORDER}" stroke-dasharray="3,3"/>')
            parts.append(f'  <text x="{ox + pl - 6}" y="{py(pct) + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{pct}%</text>')

        poly = " ".join(f"{px(p['n']):.1f},{py(p['pct']):.1f}" for p in pareto)
        area = f"{ox + pl},{py(0):.1f} {poly} {px(tot_mods):.1f},{py(0):.1f}"
        col = RUN_COLOR if "Unit" in ptitle else "#7c3aed"
        parts.append(f'  <polygon points="{area}" fill="{col}" opacity="0.12"/>')
        parts.append(f'  <polyline points="{poly}" fill="none" stroke="{col}" stroke-width="2.5"/>')

        for p in data["pareto"]:
            if p["n"] in (10, 20, 50):
                parts.append(f'  <circle cx="{px(p["n"]):.1f}" cy="{py(p["pct"]):.1f}" r="4" fill="{col}"/>')
                if p["n"] in (20, 50):
                    parts.append(
                        f'  <text x="{px(p["n"]) + 7:.1f}" y="{py(p["pct"]) + 4:.1f}" font-size="11" fill="{INK}">Top {p["n"]}: {p["pct"]}%</text>'
                    )

        ticks = [0, 50, 150, tot_mods] if tot_mods > 300 else [0, 50, 100, tot_mods]
        for tk in ticks:
            parts.append(f'  <text x="{px(tk):.1f}" y="{h - 20}" text-anchor="middle" font-size="11" fill="{MUTED}">{tk}</text>')
        parts.append(
            f'  <text x="{ox + pl + plot_w / 2:.1f}" y="{h - 5}" text-anchor="middle" font-size="11" fill="{MUTED}">Top N Modules (&lt;5s: {data["modules_under_5s_pct"]}%)</text>'
        )

    return svg_wrap(
        w,
        h,
        "Test Suite CPU Concentration (Pareto Curves — Clean Passing Run)",
        "Heavy Pareto skew: Top 20 modules dominate both Unit and E2E CPU time",
        "\n".join(parts),
    )


def render_standalone_dashboard_html(snapshot: dict[str, Any]) -> str:
    data_json = json.dumps(snapshot, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PowerContext CI & Test Dashboard — {esc(snapshot['label'])}</title>
  <style>
    :root {{
      --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0; --fg: #0f172a; --muted: #475569;
      --primary: #2563eb; --warn: #d97706; --err: #dc2626; --ok: #059669;
      --c1: #2563eb; --c2: #0891b2; --c3: #7c3aed; --c4: #059669; --c5: #d97706; --c6: #dc2626;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #0b1120; --card: #111827; --border: #1f2937; --fg: #f1f5f9; --muted: #94a3b8;
        --primary: #60a5fa; --warn: #fbbf24; --err: #f87171; --ok: #34d399;
        --c1: #60a5fa; --c2: #22d3ee; --c3: #a78bfa; --c4: #34d399; --c5: #fbbf24; --c6: #f87171;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: var(--bg); color: var(--fg); font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
    .wrap {{ max-width: 1120px; margin: 0 auto; padding: 20px 16px 40px; }}
    .head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border); }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 6px; font: 12px ui-monospace, SFMono-Regular, Menlo, monospace; background: var(--card); border: 1px solid var(--border); color: var(--muted); }}
    h1 {{ margin: 6px 0 0; font-size: 22px; }}
    h2 {{ margin: 0 0 8px; font-size: 16px; }}
    .muted {{ color: var(--muted); font-size: 12px; }}
    .grid4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin: 16px 0; }}
    .grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 14px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .kpi {{ font: 600 22px ui-monospace, SFMono-Regular, Menlo, monospace; margin: 4px 0; }}
    .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 16px 0; border-bottom: 1px solid var(--border); padding-bottom: 10px; }}
    button {{ cursor: pointer; font: 500 12px inherit; padding: 6px 12px; border-radius: 6px; border: 1px solid var(--border); background: var(--card); color: var(--fg); }}
    button.active {{ background: var(--primary); color: #fff; border-color: var(--primary); }}
    input[type="text"] {{ padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--bg); color: var(--fg); font-size: 12px; width: 220px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th, td {{ padding: 7px 8px; border-bottom: 1px solid var(--border); text-align: left; }}
    th {{ color: var(--muted); font-weight: 500; }}
    .num {{ text-align: right; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .bar-bg {{ background: var(--bg); height: 8px; border-radius: 99px; overflow: hidden; min-width: 70px; }}
    .bar-fill {{ height: 100%; border-radius: 99px; background: var(--c1); }}
    .hidden {{ display: none; }}
    .scroll {{ overflow-x: auto; }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div>
      <div>
        <span class="badge">{esc(snapshot['repository'])}</span>
        <span class="badge">Issue #{snapshot['issue']}</span>
        <span class="badge">{esc(snapshot['label'])}</span>
      </div>
      <h1>PowerContext Repo-Wide PR CI & Test Suite Analytics</h1>
    </div>
    <div class="muted">Captured: {esc(snapshot['captured_at'][:19])} UTC</div>
  </div>

  <div class="grid4" id="kpis"></div>

  <div class="tabs">
    <button class="tab active" data-t="cohort">Repo-Wide PR Cohort</button>
    <button class="tab" data-t="hotspots">Unit & E2E Hotspots</button>
    <button class="tab" data-t="static">Repo Static Audit</button>
  </div>

  <section id="sec-cohort">
    <div class="grid2" style="margin-bottom:14px;">
      <div class="card"><h2>PR CI Wall-Clock by Tier (Green PRs)</h2><div class="scroll" id="tier-tbl"></div></div>
      <div class="card"><h2>Job Family Latency (P50 & P90)</h2><div class="scroll" id="fam-tbl"></div></div>
    </div>
    <div class="card">
      <h2>Sampled Green PR Runs</h2>
      <div class="scroll" id="runs-tbl"></div>
    </div>
  </section>

  <section id="sec-hotspots" class="hidden">
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;">
      <div style="display:flex;gap:6px;">
        <button class="sbtn active" data-s="unit">Unit Suite</button>
        <button class="sbtn" data-s="e2e">E2E Suite</button>
      </div>
      <input id="q" type="text" placeholder="Filter module or category..." />
    </div>
    <div class="grid2" style="margin-bottom:14px;">
      <div class="card"><h2>Category Breakdown</h2><div id="cats"></div></div>
      <div class="card"><h2>Top 15 Slowest Single Cases</h2><div class="scroll" id="cases"></div></div>
    </div>
    <div class="card">
      <h2>Top 50 Slowest Modules</h2>
      <div class="scroll"><table id="mods"></table></div>
    </div>
  </section>

  <section id="sec-static" class="hidden">
    <div class="card"><h2>Issue #3344 Test Buckets (LOC & File Count)</h2><div class="scroll" id="buckets"></div></div>
  </section>
</div>
<script>
const S = {data_json};
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");

const kpis = [];
if (S.pr_cohort) {{
  const c = S.pr_cohort;
  kpis.push(["Green PR Wall (P50 / P90)", `${{c.success_wall.p50_min}}m / ${{c.success_wall.p90_min}}m`, `${{c.total_completed_runs}} completed PR runs (${{c.success_runs}} pass / ${{c.failure_runs}} fail)`]);
  const full = c.by_tier.find(t => t.tier.includes("Full-matrix"));
  if (full) kpis.push(["Full-Matrix PR Share", `${{full.share_pct}}% (${{full.count}}/${{c.detailed_success_sample}})`, `P50 ${{full.wall_p50_min}}m · P90 ${{full.wall_p90_min}}m · med queue ${{full.total_queue_p50_min}}m`]);
}}
if (S.master_run) kpis.push(["Master CI Wall-Clock", S.master_run.wall_min + " min", `${{S.master_run.executed_jobs}} jobs · ${{S.master_run.total_exec_min}}m exec + ${{S.master_run.total_queue_min}}m queue`]);
if (S.repo_static) kpis.push(["Test / Src LOC Ratio", S.repo_static.python_tests.test_to_src_loc_ratio + "x", `${{(S.repo_static.python_tests.loc/1000).toFixed(1)}}k tests vs ${{(S.repo_static.python_src.loc/1000).toFixed(1)}}k src`]);
document.getElementById("kpis").innerHTML = kpis.map(([t,v,d]) => `<div class="card"><div class="muted">${{esc(t)}}</div><div class="kpi">${{esc(v)}}</div><div class="muted">${{esc(d)}}</div></div>`).join("");

if (S.pr_cohort) {{
  const c = S.pr_cohort;
  document.getElementById("tier-tbl").innerHTML = `<table><thead><tr><th>Tier</th><th class="num">Share</th><th class="num">P50</th><th class="num">P90</th><th class="num">Max</th><th class="num">Med Queue</th></tr></thead><tbody>` +
    c.by_tier.map(t => `<tr><td>${{esc(t.tier)}}</td><td class="num">${{t.count}} (${{t.share_pct}}%)</td><td class="num">${{t.wall_p50_min}}m</td><td class="num">${{t.wall_p90_min}}m</td><td class="num">${{t.wall_max_min}}m</td><td class="num">${{t.total_queue_p50_min}}m</td></tr>`).join("") + `</tbody></table>`;
  document.getElementById("fam-tbl").innerHTML = `<table><thead><tr><th>Job Family</th><th class="num">n</th><th class="num">Run P50</th><th class="num">Q P90</th><th class="num">Total P90</th></tr></thead><tbody>` +
    c.by_job_family.slice(0, 12).map(f => `<tr><td>${{esc(f.family)}}</td><td class="num">${{f.samples}}</td><td class="num">${{f.run_p50_min}}m</td><td class="num">${{f.queue_p90_min}}m</td><td class="num">${{f.total_p90_min}}m</td></tr>`).join("") + `</tbody></table>`;
  document.getElementById("runs-tbl").innerHTML = `<table><thead><tr><th>Run</th><th>Tier</th><th class="num">Wall</th><th class="num">Jobs</th><th class="num">Queue</th><th class="num">Exec</th><th>Title</th></tr></thead><tbody>` +
    c.sampled_runs.slice(0, 20).map(r => `<tr><td style="font-family:monospace">${{r.id}}</td><td class="muted">${{esc(r.tier.split(" (")[0])}}</td><td class="num">${{r.wall_min}}m</td><td class="num">${{r.executed_jobs}}</td><td class="num">${{r.total_queue_min}}m</td><td class="num">${{r.total_exec_min}}m</td><td>${{esc(r.title)}}</td></tr>`).join("") + `</tbody></table>`;
}}

let suite = "unit", query = "";
function renderHotspots() {{
  if (!S.junit) return;
  const d = S.junit[suite];
  const maxCat = Math.max(...d.categories.map(c => c.sec), 1);
  document.getElementById("cats").innerHTML = d.categories.map((c,i) => `
    <div style="margin:8px 0">
      <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:3px">
        <span>${{esc(c.cat)}} <span class="muted">(${{c.mods}}m · ${{c.cases}}c)</span></span>
        <span class="num">${{c.sec.toFixed(0)}}s (${{c.pct}}%)</span>
      </div>
      <div class="bar-bg"><div class="bar-fill" style="width:${{(c.sec/maxCat*100).toFixed(1)}}%;background:var(--c${{(i%6)+1}})"></div></div>
    </div>`).join("");
  document.getElementById("cases").innerHTML = `<table><thead><tr><th>Case</th><th class="num">Sec</th></tr></thead><tbody>` +
    d.slowest_cases.slice(0, 15).map(c => `<tr><td style="font-family:monospace;word-break:break-all">${{esc(c.mod)}}::${{esc(c.name.slice(0,80))}}</td><td class="num">${{c.sec.toFixed(1)}}s</td></tr>`).join("") + `</tbody></table>`;
  const rows = d.top_modules.filter(m => !query || m.mod.toLowerCase().includes(query) || m.cat.toLowerCase().includes(query));
  document.getElementById("mods").innerHTML = `<thead><tr><th>#</th><th>Module</th><th>Category</th><th class="num">Cases</th><th class="num">Avg</th><th class="num">CPU-s</th></tr></thead><tbody>` +
    rows.map((m,i) => `<tr><td>${{i+1}}</td><td style="font-family:monospace">${{esc(m.mod)}}</td><td class="muted">${{esc(m.cat)}}</td><td class="num">${{m.cases}}</td><td class="num">${{m.avg_sec}}s</td><td class="num">${{m.sec.toFixed(1)}}s (${{m.pct}}%)</td></tr>`).join("") + `</tbody>`;
}}
if (S.repo_static) {{
  const b = Object.entries(S.repo_static.by_issue_3344_bucket);
  document.getElementById("buckets").innerHTML = `<table><thead><tr><th>Bucket</th><th class="num">Files</th><th class="num">LOC</th><th class="num">Tests</th></tr></thead><tbody>` +
    b.map(([k,v]) => `<tr><td style="font-family:monospace">${{esc(k)}}</td><td class="num">${{v.files}}</td><td class="num">${{v.loc.toLocaleString()}}</td><td class="num">${{v.tests.toLocaleString()}}</td></tr>`).join("") + `</tbody></table>`;
}}
document.querySelectorAll(".tab").forEach(b => b.onclick = () => {{
  document.querySelectorAll(".tab").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  ["cohort","hotspots","static"].forEach(t => document.getElementById("sec-" + t).classList.toggle("hidden", t !== b.dataset.t));
}});
document.querySelectorAll(".sbtn").forEach(b => b.onclick = () => {{
  document.querySelectorAll(".sbtn").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  suite = b.dataset.s;
  renderHotspots();
}});
document.getElementById("q").oninput = e => {{ query = e.target.value.trim().toLowerCase(); renderHotspots(); }};
renderHotspots();
</script>
</body>
</html>
"""


def generate_markdown_report(snapshot: dict[str, Any], chart_files: list[str]) -> str:
    lines = [
        f"# PowerContext CI & Test Baseline Report (`{snapshot['label']}`)",
        "",
        f"- **Repository**: `{snapshot['repository']}`",
        f"- **Tracking Issue**: [oceanbase/powercontext#{snapshot['issue']}](https://github.com/{snapshot['repository']}/issues/{snapshot['issue']})",
        f"- **Captured At**: `{snapshot['captured_at'][:19]}Z`",
    ]
    if snapshot.get("notes"):
        lines.append(f"- **Notes**: {snapshot['notes']}")
    lines.append("")

    # 1. Executive Summary
    lines.append("## 1. Executive Summary")
    lines.append("")
    lines.append("| Metric | Value | Detail |")
    lines.append("| --- | ---: | --- |")
    if c := snapshot.get("pr_cohort"):
        sw = c["success_wall"]
        aw = c["all_completed_wall"]
        lines.append(
            f"| Repo-Wide Green PR Wall-Clock (`n={c['detailed_success_sample']}`) | **P50 {sw['p50_min']}m / P90 {sw['p90_min']}m** | Max {sw['max_min']}m · Window `{c['window_start']} .. {c['window_end']}` UTC |"
        )
        lines.append(
            f"| All Completed PR Runs (`n={c['total_completed_runs']}`) | **P50 {aw['p50_min']}m / P90 {aw['p90_min']}m** | {c['success_runs']} pass / {c['failure_runs']} fail (latest attempt wall-clock) |"
        )
        full = next((t for t in c["by_tier"] if "Full-matrix" in t["tier"]), None)
        if full:
            lines.append(
                f"| Full-Matrix PR Frequency | **{full['share_pct']}% ({full['count']}/{c['detailed_success_sample']})** | P50 {full['wall_p50_min']}m · P90 {full['wall_p90_min']}m · Med queue {full['total_queue_p50_min']}m + exec {full['total_exec_p50_min']}m |"
            )
    if mr := snapshot.get("master_run"):
        lines.append(
            f"| Master CI Wall-Clock (Run `{mr['run_id']}`) | **{mr['wall_min']} min** | {mr['executed_jobs']}/{mr['total_jobs']} jobs ran · {mr['total_exec_min']}m exec + {mr['total_queue_min']}m queue |"
        )
    if ju := snapshot.get("junit"):
        u, e = ju["unit"], ju["e2e"]
        lines.append(
            f"| Clean Passing Unit JUnit (Run `{ju['source_run_id']}`) | **{u['total_cpu_sec']:,.0f} CPU-s** | {u['total_cases']:,} cases (0 fail) · {u['total_modules']} modules · Top 20 = {next((p['pct'] for p in u['pareto'] if p['n'] == 20), 0)}% |"
        )
        lines.append(
            f"| Clean Passing E2E JUnit (Run `{ju['source_run_id']}`) | **{e['total_cpu_sec']:,.0f} CPU-s** | {e['total_cases']:,} cases (0 fail) · {e['total_modules']} modules · Top 20 = {next((p['pct'] for p in e['pareto'] if p['n'] == 20), 0)}% |"
        )
    if rs := snapshot.get("repo_static"):
        pt, ps, cp, ci = rs["python_tests"], rs["python_src"], rs["coupling"], rs["ci_coupling"]
        lines.append(
            f"| Python Test / Src LOC | **{pt['test_to_src_loc_ratio']}x** | {pt['loc']:,} LOC ({pt['test_files']} files) vs {ps['loc']:,} LOC `src/` |"
        )
        lines.append(
            f"| Test Coupling Signals | **{cp['mock_files']} mock / {cp['private_attr_files']} `._*`** | {cp['mock_hits']:,} mock hits · {cp['private_attr_hits']:,} private attr hits |"
        )
        lines.append(
            f"| `master.yml` DAG Gate | **{ci['master_yml_jobs_gated_on_tests']}/{ci['master_yml_total_jobs']} jobs** | {ci['unique_test_paths_referenced']} unique test paths hardcoded in CI/`Makefile` |"
        )
    lines.append("")

    # 2. PR Cohort Tables
    if c := snapshot.get("pr_cohort"):
        lines.append("## 2. Repo-Wide PR CI Distribution")
        lines.append("")
        lines.append("### By CI Trigger Tier (Green PRs)")
        lines.append("")
        lines.append("| PR CI Tier | Count (Share) | Med Jobs | Wall P50 | Wall P90 | Wall Max | Med Queue Sum | Med Exec Sum |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for t in c["by_tier"]:
            lines.append(
                f"| {t['tier']} | {t['count']} ({t['share_pct']}%) | {t['median_executed_jobs']} | **{t['wall_p50_min']}m** | **{t['wall_p90_min']}m** | {t['wall_max_min']}m | {t['total_queue_p50_min']}m | {t['total_exec_p50_min']}m |"
            )
        lines.append("")

        lines.append("### By Job Family (Across 37 Green PRs)")
        lines.append("")
        lines.append("| Job Family | Samples | Run P50 | Run P90 | Queue P50 | Queue P90 | Total P50 | Total P90 |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for f in c["by_job_family"]:
            lines.append(
                f"| `{f['family']}` | {f['samples']} | {f['run_p50_min']}m | {f['run_p90_min']}m | {f['queue_p50_min']}m | **{f['queue_p90_min']}m** | {f['total_p50_min']}m | **{f['total_p90_min']}m** |"
            )
        lines.append("")

    # 3. Visual Charts
    lines.append("## 3. Visual Diagnostics")
    lines.append("")
    for cf in chart_files:
        title = Path(cf).stem.replace("_", " ").title()
        lines.append(f"### {title}")
        lines.append(f"![{title}](charts/{cf})")
        lines.append("")

    # 4. GitHub-Native Mermaid Charts
    lines.append("## 4. GitHub-Native Mermaid Charts (Copy into RFC / Issue)")
    lines.append("")
    if c := snapshot.get("pr_cohort"):
        t_labels = ", ".join(f'"{t["tier"].split(" (")[0]}"' for t in c["by_tier"])
        t_p50 = ", ".join(str(t["wall_p50_min"]) for t in c["by_tier"])
        t_p90 = ", ".join(str(t["wall_p90_min"]) for t in c["by_tier"])
        lines.extend(
            [
                "```mermaid",
                "xychart-beta",
                f'    title "Repo-Wide Green PR Wall-Clock by Tier (n={c["detailed_success_sample"]}, P50 bar vs P90 line)"',
                f"    x-axis [{t_labels}]",
                '    y-axis "Minutes" 0 --> 120',
                f"    bar [{t_p50}]",
                f"    line [{t_p90}]",
                "```",
                "",
            ]
        )
    if ju := snapshot.get("junit"):
        top_cats = ju["unit"]["categories"][:10]
        cat_labels = ", ".join(f'"{c["cat"][:20]}"' for c in top_cats)
        cat_vals = ", ".join(str(round(c["sec"])) for c in top_cats)
        top_e2e = ju["e2e"]["top_modules"][:10]
        e2e_labels = ", ".join(f'"{m["mod"].replace("e2e.test_", "")[:20]}"' for m in top_e2e)
        e2e_vals = ", ".join(str(round(m["sec"])) for m in top_e2e)
        lines.extend(
            [
                "```mermaid",
                "xychart-beta horizontal",
                f'    title "Unit Suite CPU-Seconds by Domain (Passing Run {ju["source_run_id"]}, {ju["python_version"]})"',
                f"    x-axis [{cat_labels}]",
                f'    y-axis "CPU Seconds" 0 --> {int(top_cats[0]["sec"] * 1.15)}',
                f"    bar [{cat_vals}]",
                "```",
                "",
                "```mermaid",
                "xychart-beta horizontal",
                f'    title "E2E Suite Top 10 Slowest Modules (Passing Run {ju["source_run_id"]})"',
                f"    x-axis [{e2e_labels}]",
                f'    y-axis "CPU Seconds" 0 --> {int(top_e2e[0]["sec"] * 1.15)}',
                f"    bar [{e2e_vals}]",
                "```",
                "",
            ]
        )

    # 5. JUnit Breakdown Tables
    if ju := snapshot.get("junit"):
        lines.append(f"## 5. Clean Passing JUnit XML Breakdown (Run `{ju['source_run_id']}`)")
        lines.append("")
        lines.append("| XML Artifact | Cases | Skipped | Failed | Wall (min) | CPU Sum (s) | Eff. Parallelism |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, st in ju["xml_files"].items():
            lines.append(
                f"| `{name}` | {st['cases']:,} | {st['skipped']} | {st['failed']} | {st['wall_min']:.2f} | {st['cpu_sec']:,.1f} | {st['eff_parallelism']:.2f}x |"
            )
        lines.append("")

        if ju.get("serial_cases"):
            lines.append("### Serial E2E Cases (Shard 0 Bottleneck)")
            lines.append("")
            lines.append("| Test Case | Seconds |")
            lines.append("| --- | ---: |")
            for sc in ju["serial_cases"]:
                lines.append(f"| `{sc['mod']}::{sc['name']}` | {sc['sec']:.1f}s |")
            lines.append("")

        for heading, suite_key in (("Top 20 Slowest Unit Modules", "unit"), ("Top 20 Slowest E2E Modules", "e2e")):
            lines.append(f"### {heading}")
            lines.append("")
            lines.append("| # | Module | Category | Cases | Avg (s) | CPU-s | Share |")
            lines.append("| ---: | --- | --- | ---: | ---: | ---: | ---: |")
            for i, m in enumerate(ju[suite_key]["top_modules"][:20], 1):
                lines.append(
                    f"| {i} | `{m['mod']}` | {m['cat']} | {m['cases']} | {m['avg_sec']:.1f} | {m['sec']:.1f} | {m['pct']:.1f}% |"
                )
            lines.append("")

    if rs := snapshot.get("repo_static"):
        lines.append("## 6. Repository Static Audit (Issue #3344 Buckets)")
        lines.append("")
        lines.append("| Bucket | Files | LOC | Test Functions |")
        lines.append("| --- | ---: | ---: | ---: |")
        for k, v in rs["by_issue_3344_bucket"].items():
            lines.append(f"| `{k}` | {v['files']} | {v['loc']:,} | {v['tests']:,} |")
        lines.append("")

    return "\n".join(lines) + "\n"


def generate_weekly_diff(base: dict[str, Any], cur: dict[str, Any]) -> str:
    def fmt_delta(a: float, b: float, unit: str = "") -> str:
        d = b - a
        pct = (d / a * 100) if a else 0.0
        sign = "+" if d > 0 else ""
        return f"{sign}{d:,.1f}{unit} ({sign}{pct:.1f}%)"

    lines = [
        f"# Weekly CI & Test Diff: `{base['label']}` → `{cur['label']}`",
        "",
        "| Metric | Baseline | Current | Delta |",
        "| --- | ---: | ---: | ---: |",
    ]
    if base.get("pr_cohort") and cur.get("pr_cohort"):
        bc, cc = base["pr_cohort"], cur["pr_cohort"]
        lines.append(
            f"| Green PR Wall P50 | {bc['success_wall']['p50_min']}m | {cc['success_wall']['p50_min']}m | {fmt_delta(bc['success_wall']['p50_min'], cc['success_wall']['p50_min'], 'm')} |"
        )
        lines.append(
            f"| Green PR Wall P90 | {bc['success_wall']['p90_min']}m | {cc['success_wall']['p90_min']}m | {fmt_delta(bc['success_wall']['p90_min'], cc['success_wall']['p90_min'], 'm')} |"
        )
    if base.get("master_run") and cur.get("master_run"):
        bm, cm = base["master_run"], cur["master_run"]
        lines.append(f"| Master Wall-Clock | {bm['wall_min']}m | {cm['wall_min']}m | {fmt_delta(bm['wall_min'], cm['wall_min'], 'm')} |")
    if base.get("junit") and cur.get("junit"):
        bu, cu = base["junit"]["unit"], cur["junit"]["unit"]
        be, ce = base["junit"]["e2e"], cur["junit"]["e2e"]
        lines.append(f"| Unit Total CPU-s | {bu['total_cpu_sec']:,.1f}s | {cu['total_cpu_sec']:,.1f}s | {fmt_delta(bu['total_cpu_sec'], cu['total_cpu_sec'], 's')} |")
        lines.append(f"| E2E Total CPU-s | {be['total_cpu_sec']:,.1f}s | {ce['total_cpu_sec']:,.1f}s | {fmt_delta(be['total_cpu_sec'], ce['total_cpu_sec'], 's')} |")
    if base.get("repo_static") and cur.get("repo_static"):
        br, cr = base["repo_static"], cur["repo_static"]
        lines.append(f"| Python Test LOC | {br['python_tests']['loc']:,} | {cr['python_tests']['loc']:,} | {fmt_delta(br['python_tests']['loc'], cr['python_tests']['loc'])} |")
        lines.append(f"| Mock Hits | {br['coupling']['mock_hits']:,} | {cr['coupling']['mock_hits']:,} | {fmt_delta(br['coupling']['mock_hits'], cr['coupling']['mock_hits'])} |")
        lines.append(f"| Private `._*` Hits | {br['coupling']['private_attr_hits']:,} | {cr['coupling']['private_attr_hits']:,} | {fmt_delta(br['coupling']['private_attr_hits'], cr['coupling']['private_attr_hits'])} |")
    lines.append("")
    return "\n".join(lines) + "\n"


def render_pngs_with_chrome(charts_dir: Path, dashboard_path: Path | None = None) -> list[str]:
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    chrome = next((c for c in candidates if c and Path(c).exists()), None)
    if not chrome:
        raise SystemExit("Google Chrome / Chromium not found for --png-chrome")

    rendered: list[str] = []
    for svg_path in sorted(charts_dir.glob("*.svg")):
        txt = svg_path.read_text(encoding="utf-8")
        wm = re.search(r'width="(\d+)"', txt)
        hm = re.search(r'height="(\d+)"', txt)
        w = int(wm.group(1)) if wm else 960
        h = int(hm.group(1)) if hm else 540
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
        rendered.append(png_path.name)

    if dashboard_path and dashboard_path.exists():
        preview_path = charts_dir / "00_dashboard_preview.png"
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=1200,980",
                f"--screenshot={preview_path}",
                dashboard_path.resolve().as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        rendered.insert(0, preview_path.name)
    return rendered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Path to snapshot.json")
    parser.add_argument("--baseline", type=Path, help="Optional baseline snapshot.json for weekly_diff.md")
    parser.add_argument("--png-chrome", action="store_true", help="Render crisp 2x PNG screenshots via headless Chrome")
    args = parser.parse_args()

    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    out_dir = args.snapshot.parent
    charts_dir = out_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    # Clear stale generated chart files in charts_dir so removed charts never linger
    for old in charts_dir.glob("*"):
        if old.suffix in (".svg", ".png"):
            old.unlink()

    chart_files: list[str] = []

    if c := snapshot.get("pr_cohort"):
        fn1 = "01_pr_tier_distribution.svg"
        (charts_dir / fn1).write_text(render_pr_tier_distribution_svg(c), encoding="utf-8")
        chart_files.append(fn1)

        fn2 = "02_pr_job_family_p50_p90.svg"
        (charts_dir / fn2).write_text(render_job_family_p50_p90_svg(c), encoding="utf-8")
        chart_files.append(fn2)

    if mr := snapshot.get("master_run"):
        fn3 = "03_master_critical_path.svg"
        (charts_dir / fn3).write_text(render_master_gantt_svg(mr), encoding="utf-8")
        chart_files.append(fn3)

    if ju := snapshot.get("junit"):
        fn4 = "04_unit_thematic_cpu.svg"
        u_rows = [(cat["cat"], cat["sec"], f"({cat['pct']}%, {cat['mods']}m)") for cat in ju["unit"]["categories"][:12]]
        (charts_dir / fn4).write_text(
            render_hbar_svg(
                f"Unit Suite CPU-Seconds by Domain (Passing Run {ju['source_run_id']}, {ju['python_version']})",
                f"Total {ju['unit']['total_cpu_sec']:,.0f} CPU-s across {ju['unit']['total_cases']:,} cases (0 fail, {ju['unit']['total_modules']} modules)",
                u_rows,
                left=220,
            ),
            encoding="utf-8",
        )
        chart_files.append(fn4)

        fn5 = "05_pareto_concentration.svg"
        (charts_dir / fn5).write_text(render_pareto_svg(ju["unit"], ju["e2e"]), encoding="utf-8")
        chart_files.append(fn5)

        fn6 = "06_e2e_top15_modules.svg"
        e_rows = [
            (m["mod"].replace("e2e.", ""), m["sec"], f"({m['cases']}c, {m['avg_sec']:.1f}s/c)")
            for m in ju["e2e"]["top_modules"][:15]
        ]
        (charts_dir / fn6).write_text(
            render_hbar_svg(
                f"E2E Suite Top 15 Slowest Modules (Passing Run {ju['source_run_id']}, {ju['python_version']})",
                f"Total {ju['e2e']['total_cpu_sec']:,.0f} CPU-s across {ju['e2e']['total_cases']:,} cases (0 fail)",
                e_rows,
                left=310,
            ),
            encoding="utf-8",
        )
        chart_files.append(fn6)

    if rs := snapshot.get("repo_static"):
        fn7 = "07_repo_test_buckets.svg"
        b_rows = [
            (k, float(v["loc"]), f"({v['files']}f, {v['tests']}t)")
            for k, v in sorted(rs["by_issue_3344_bucket"].items(), key=lambda x: -x[1]["loc"])
        ]
        (charts_dir / fn7).write_text(
            render_hbar_svg(
                "Repository Python Test LOC by Issue #3344 Area",
                f"Total {rs['python_tests']['loc']:,} LOC across {rs['python_tests']['test_files']} files (vs {rs['python_src']['loc']:,} LOC src/)",
                b_rows,
                unit_suffix="L",
                left=245,
            ),
            encoding="utf-8",
        )
        chart_files.append(fn7)

    (out_dir / "dashboard.html").write_text(render_standalone_dashboard_html(snapshot), encoding="utf-8")

    if args.png_chrome:
        chart_files = render_pngs_with_chrome(charts_dir, out_dir / "dashboard.html")

    (out_dir / "report.md").write_text(generate_markdown_report(snapshot, chart_files), encoding="utf-8")

    if args.baseline:
        base_snap = json.loads(args.baseline.read_text(encoding="utf-8"))
        (out_dir / "weekly_diff.md").write_text(generate_weekly_diff(base_snap, snapshot), encoding="utf-8")
        print(f"Wrote {out_dir / 'weekly_diff.md'}")

    print(f"Generated {len(chart_files)} charts, report.md, and dashboard.html under {out_dir}")


if __name__ == "__main__":
    main()
