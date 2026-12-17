#!/usr/bin/env python3
"""Generate a file- and function-level triage backlog for Issue #3344.

Classifies tests into four actionable tracks by combining static AST/regex inspection
of a local oceanbase/powercontext checkout with real CI JUnit timings from snapshot.json:

1. Ultra-defensive tests (static YAML/docs/workflow grep, heavy mock/private-attr coupling)
2. Abnormal duration outliers (subprocess Cartesian matrices, real sleep() waits, long-tail cases)
3. White-box / mock-heavy tests living inside tests/e2e/
4. Future Nightly / Periodic Regression candidates (high-value but inherently heavy suites)
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

MOCK_RE = re.compile(r"\b(monkeypatch|unittest\.mock|MagicMock|AsyncMock|patch\(|Mock\()")
PRIV_RE = re.compile(r"\._[a-zA-Z0-9_]+")
CALL_ASSERT_RE = re.compile(r"\b(assert_called\w*|call_count|call_args)\b")
YAML_DOC_RE = re.compile(r"(\.github/workflows|docs/(?:en|zh)|README(?:_CN)?\.md|yaml\.safe_load|tomllib\.loads|Makefile)")
SUBPROC_RE = re.compile(r"subprocess\.(?:run|Popen|check_output|check_call)")
SLEEP_RE = re.compile(r"(?:time|asyncio)\.sleep\(\s*([0-9.]+)\s*\)")
TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+(test_[a-zA-Z0-9_]+)", re.M)
NIGHTLY_HINT_RE = re.compile(
    r"(historical_server_migrations|release140|full_server_migrations|upgrade_release|upgrade_publication|upgrade_schema|portable_archive|oceanbase|seekdb|real_experience_skill|native_code|install_sources|desktop_macos_bundle|bundle_dependencies)"
)


def inspect_tests(repo: Path, snapshot: dict[str, Any]) -> dict[str, Any]:
    ju = snapshot.get("junit", {})
    cpu_by_mod: dict[str, dict[str, Any]] = {}
    for suite in ("unit", "e2e"):
        for m in ju.get(suite, {}).get("top_modules", []):
            cpu_by_mod[m["mod"]] = {"suite": suite, **m}

    root = repo / "tests"
    records: list[dict[str, Any]] = []

    for path in sorted(root.rglob("test_*.py")):
        rel = str(path.relative_to(root))
        mod = rel[:-3].replace("/", ".")
        txt = path.read_text(errors="ignore")
        loc = len(txt.splitlines())
        tests = TEST_DEF_RE.findall(txt)
        mocks = len(MOCK_RE.findall(txt))
        privs = len(PRIV_RE.findall(txt))
        call_asserts = len(CALL_ASSERT_RE.findall(txt))
        yaml_docs = len(YAML_DOC_RE.findall(txt))
        subprocs = len(SUBPROC_RE.findall(txt))
        sleep_vals = [float(v) for v in SLEEP_RE.findall(txt)]
        max_sleep = max(sleep_vals) if sleep_vals else 0.0
        long_sleeps = [v for v in sleep_vals if v >= 1.0]

        cpu = cpu_by_mod.get(mod)
        records.append(
            {
                "file": rel,
                "mod": mod,
                "loc": loc,
                "test_funcs": len(tests),
                "mocks": mocks,
                "privs": privs,
                "call_asserts": call_asserts,
                "yaml_docs": yaml_docs,
                "subprocs": subprocs,
                "sleep_count": len(sleep_vals),
                "long_sleep_count": len(long_sleeps),
                "max_sleep_sec": max_sleep,
                "suite": cpu["suite"] if cpu else ("e2e" if rel.startswith("e2e/") else "unit"),
                "cpu_sec": cpu["sec"] if cpu else 0.0,
                "junit_cases": cpu["cases"] if cpu else 0,
                "avg_sec": cpu["avg_sec"] if cpu else 0.0,
                "nightly_candidate": bool(NIGHTLY_HINT_RE.search(rel)),
            }
        )

    ci_static = sorted(
        [
            r
            for r in records
            if not r["file"].startswith("e2e/")
            and (
                r["yaml_docs"] >= 4
                or re.search(
                    r"(^test_ci_|_ci_|workflow_contract|migration_shards|nightly_report|buildx|action_resolution|node_mirror|python_mirror)",
                    r["file"],
                )
            )
        ],
        key=lambda x: -(x["cpu_sec"] * 10 + x["yaml_docs"] * 20 + x["loc"]),
    )

    heavy_mock = sorted(
        [r for r in records if not r["file"].startswith("e2e/") and (r["mocks"] >= 40 or r["privs"] >= 20 or r["call_asserts"] >= 5)],
        key=lambda x: -(x["mocks"] + x["privs"] * 2 + x["call_asserts"] * 4),
    )

    e2e_whitebox = sorted(
        [r for r in records if r["file"].startswith("e2e/") and (r["mocks"] >= 10 or r["privs"] >= 10)],
        key=lambda x: -(x["mocks"] + x["privs"] * 2),
    )

    slow_unit = sorted(
        [r for r in records if r["suite"] == "unit" and (r["cpu_sec"] >= 35.0 or r["max_sleep_sec"] >= 2.0)],
        key=lambda x: -(x["cpu_sec"] + x["max_sleep_sec"] * 5),
    )

    slow_e2e = sorted(
        [r for r in records if r["suite"] == "e2e" and r["cpu_sec"] >= 120.0],
        key=lambda x: -x["cpu_sec"],
    )

    nightly_candidates = sorted(
        [r for r in records if r["nightly_candidate"]],
        key=lambda x: -(x["cpu_sec"] * 10 + x["loc"]),
    )

    return {
        "snapshot_label": snapshot.get("label", ""),
        "junit_run_id": ju.get("source_run_id", 0),
        "totals": {
            "scanned_files": len(records),
            "ci_static_files": len(ci_static),
            "heavy_mock_files": len(heavy_mock),
            "e2e_whitebox_files": len(e2e_whitebox),
            "slow_unit_files": len(slow_unit),
            "slow_e2e_files": len(slow_e2e),
            "nightly_candidate_files": len(nightly_candidates),
        },
        "tracks": {
            "A1_ci_yaml_docs_static": ci_static[:30],
            "A2_e2e_whitebox": e2e_whitebox[:25],
            "A3_heavy_mock_coupling": heavy_mock[:25],
            "B1_slow_unit_outliers": slow_unit[:25],
            "B2_slow_e2e_outliers": slow_e2e[:25],
            "C_future_nightly_candidates": nightly_candidates[:30],
        },
        "slowest_unit_cases": ju.get("unit", {}).get("slowest_cases", [])[:20],
        "slowest_e2e_cases": ju.get("e2e", {}).get("slowest_cases", [])[:20],
        "serial_e2e_cases": ju.get("serial_cases", []),
    }


def render_markdown(data: dict[str, Any]) -> str:
    t = data["totals"]
    tr = data["tracks"]
    lines = [
        f"# Issue #3344 Automated Test Triage Backlog (`{data['snapshot_label']}`)",
        "",
        f"> Generated from static scan of `tests/` + clean passing CI JUnit timings (Run `{data['junit_run_id']}`, 0 fail).",
        "> This is a working triage list in the private tracker repo to guide Phase 1–3 cleanup and PR/Nightly tiering.",
        "",
        "## Triage Summary",
        "",
        "| Track | Candidate Files | Primary Action | Target Phase |",
        "| --- | ---: | --- | --- |",
        f"| **A1 · CI / YAML / Docs static grep & script wrappers** | {t['ci_static_files']} | Prune redundant YAML/text locks & hard-sleep script tests | Phase 1 |",
        f"| **A2 · White-box / mock-heavy tests inside `tests/e2e/`** | {t['e2e_whitebox_files']} | Demote out of `e2e/` or deduplicate against real chains | Phase 1–2 |",
        f"| **A3 · Heavy mock / `._*` / `assert_called` coupling (non-E2E)** | {t['heavy_mock_files']} | Deduplicate against E2E / de-mock to observable outcomes | Phase 2 |",
        f"| **B1 · Abnormal duration outliers in `unit`** | {t['slow_unit_files']} | Collapse Cartesian subprocesses, kill real `sleep()`, share read-only fixtures | Phase 1 |",
        f"| **B2 · Long-tail & serial bottleneck in `e2e`** | {t['slow_e2e_files']} | Shrink hardcoded timeouts, trim format matrices, rebalance `shard 0` | Phase 1–2 |",
        f"| **C · High-value heavy suites (Future Nightly candidates)** | {t['nightly_candidate_files']} | Keep coverage intact; candidate for Phase 3 Nightly / periodic tier | Phase 3 |",
        "",
    ]

    def add_file_table(heading: str, desc: str, items: list[dict[str, Any]], extra: str) -> None:
        lines.extend([f"## {heading}", "", desc, ""])
        if extra == "static":
            lines.append("| File | LOC | YAML/Doc refs | Subproc | Max Sleep | JUnit CPU-s |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
            for r in items:
                lines.append(
                    f"| `tests/{r['file']}` | {r['loc']} | {r['yaml_docs']} | {r['subprocs']} | {r['max_sleep_sec']:.1f}s | {r['cpu_sec']:.1f}s |"
                )
        elif extra == "mock":
            lines.append("| File | LOC | Mocks | Private `._*` | `assert_called` | JUnit CPU-s |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
            for r in items:
                lines.append(
                    f"| `tests/{r['file']}` | {r['loc']} | {r['mocks']} | {r['privs']} | {r['call_asserts']} | {r['cpu_sec']:.1f}s |"
                )
        else:
            lines.append("| File | JUnit CPU-s | Cases | Avg (s) | LOC | Subproc | Sleep (max) | Mocks / `._*` |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
            for r in items:
                sl = f"{r['sleep_count']} ({r['max_sleep_sec']:.1f}s)" if r["sleep_count"] else "0"
                lines.append(
                    f"| `tests/{r['file']}` | **{r['cpu_sec']:.1f}s** | {r['junit_cases']} | {r['avg_sec']:.1f} | {r['loc']} | {r['subprocs']} | {sl} | {r['mocks']} / {r['privs']} |"
                )
        lines.append("")

    add_file_table(
        "Track B1: Abnormal Duration Outliers in `unit` (Highest Immediate CI ROI)",
        "Targets burning excessive CPU-seconds or blocking on real wall-clock `sleep()` inside the `unit` suite.",
        tr["B1_slow_unit_outliers"],
        "slow",
    )

    lines.extend(["### Slowest Single `unit` Test Cases (Passing Run)", "", "| Seconds | Test Case |", "| ---: | --- |"])
    for c in data["slowest_unit_cases"][:15]:
        lines.append(f"| **{c['sec']:.1f}s** | `{c['mod']}::{c['name']}` |")
    lines.append("")

    add_file_table(
        "Track A1: Ultra-Defensive CI / Workflow / Docs Static-Grep & Script Tests",
        "Tests asserting workflow YAML text, docs prose, or straightforward CI/shard/mirror wrapper scripts.",
        tr["A1_ci_yaml_docs_static"],
        "static",
    )

    add_file_table(
        "Track B2: Long-Tail & Serial Outliers in `e2e`",
        "Slowest E2E modules driving `e2e shard 0` (+3.9m systemic lag) and tail wall-clock latency.",
        tr["B2_slow_e2e_outliers"],
        "slow",
    )

    lines.extend(["### Slowest Single `e2e` Test Cases & `serial.xml` Bottleneck", "", "| Seconds | Type | Test Case |", "| ---: | --- | --- |"])
    for c in data["serial_e2e_cases"]:
        lines.append(f"| **{c['sec']:.1f}s** | `serial` | `{c['mod']}::{c['name']}` |")
    for c in data["slowest_e2e_cases"][:10]:
        lines.append(f"| **{c['sec']:.1f}s** | `parallel` | `{c['mod']}::{c['name']}` |")
    lines.append("")

    add_file_table(
        "Track A2: White-Box / Mock-Heavy Files Inside `tests/e2e/`",
        "`tests/e2e/` should remain cross-component black-box acceptance. These files show heavy mocking or private attribute access.",
        tr["A2_e2e_whitebox"],
        "mock",
    )

    add_file_table(
        "Track A3: Heavy Mock / Private-Symbol Coupling (Non-E2E)",
        "Primary Phase 2 candidates for deduplication against real service-chain tests and de-mocking.",
        tr["A3_heavy_mock_coupling"],
        "mock",
    )

    add_file_table(
        "Track C: High-Value Heavy Suites (Phase 3 Nightly / Periodic Candidates)",
        "Do NOT blindly prune: these protect migrations, upgrades, packaging, or cross-backend guarantees, making them ideal candidates for Nightly/periodic execution after Phase 1–2 cleanup.",
        tr["C_future_nightly_candidates"],
        "slow",
    )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Path to local oceanbase/powercontext checkout")
    parser.add_argument("--snapshot", type=Path, required=True, help="Path to snapshot.json")
    parser.add_argument("--output-md", type=Path, help="Output Markdown path (default: <snapshot_dir>/triage.md)")
    parser.add_argument("--output-json", type=Path, help="Output JSON path (default: <snapshot_dir>/triage.json)")
    args = parser.parse_args()

    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    data = inspect_tests(args.repo.resolve(), snapshot)

    out_dir = args.snapshot.parent
    md_path = args.output_md or (out_dir / "triage.md")
    json_path = args.output_json or (out_dir / "triage.json")

    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(data), encoding="utf-8")
    print(f"Wrote {md_path} and {json_path}")
    print("Totals:", json.dumps(data["totals"]))


if __name__ == "__main__":
    main()
