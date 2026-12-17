#!/usr/bin/env python3
"""Collect a structured CI, PR-cohort distribution, & JUnit timing snapshot for oceanbase/powercontext#3344.

Collects:
1. Master push critical-path job timings (latest successful master push or pinned --master-run-id).
2. Repo-wide PR cohort statistics across recent completed PR runs (excluding cancelled/skipped),
   grouped by CI tier (Docs/Light, Scoped 4-job Python, Full 12-job Python) with P50/P75/P90/Max
   wall-clock and per-job queue vs execution breakdowns.
3. Per-module & per-case Python JUnit timing breakdown from a clean passing CI run.
4. Optional local static repository test audit via analyze_repo_tests.py.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from analyze_repo_tests import analyze_repo


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = int(idx)
    hi = min(len(ordered) - 1, lo + 1)
    frac = idx - lo
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * frac, 1)


def gh_json(args: list[str]) -> Any:
    res = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return json.loads(res.stdout)


def parse_json_stream(text: str) -> list[dict[str, Any]]:
    stripped = text.strip()
    if not stripped:
        return []
    first_brace = min((i for i in (stripped.find("{"), stripped.find("[")) if i != -1), default=-1)
    if first_brace == -1:
        return []
    stripped = stripped[first_brace:]
    dec = json.JSONDecoder()
    objs: list[Any] = []
    pos = 0
    while pos < len(stripped):
        while pos < len(stripped) and stripped[pos] not in "{[":
            pos += 1
        if pos >= len(stripped):
            break
        obj, end = dec.raw_decode(stripped, pos)
        if isinstance(obj, list):
            objs.extend(obj)
        elif isinstance(obj, dict) and "jobs" in obj and isinstance(obj["jobs"], list):
            objs.extend(obj["jobs"])
        else:
            objs.append(obj)
        pos = end
    return [o for o in objs if isinstance(o, dict) and "name" in o]


def fetch_run_jobs(repo: str, run_id: int) -> list[dict[str, Any]]:
    last_err = ""
    for attempt in range(3):
        res = subprocess.run(
            [
                "gh",
                "api",
                "--paginate",
                f"repos/{repo}/actions/runs/{run_id}/jobs?filter=latest&per_page=100",
                "--jq",
                ".jobs[] | {name, status, conclusion, runner_name, created_at, started_at, completed_at}",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return parse_json_stream(res.stdout)
        last_err = (res.stderr or "").strip()
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"gh api jobs failed for run {run_id}: {last_err}")


def summarize_run(run_id: int, label: str, jobs: list[dict[str, Any]]) -> dict[str, Any]:
    executed = [j for j in jobs if j.get("conclusion") != "skipped" and j.get("started_at") and j.get("completed_at")]
    skipped = [j for j in jobs if j.get("conclusion") == "skipped"]

    created_times = [parse_ts(j.get("created_at")) for j in executed if parse_ts(j.get("created_at"))]
    started_times = [parse_ts(j.get("started_at")) for j in executed if parse_ts(j.get("started_at"))]
    completed_times = [parse_ts(j.get("completed_at")) for j in executed if parse_ts(j.get("completed_at"))]

    # Use earliest valid started/created timestamp within latest attempt
    t0 = min(created_times + started_times) if (created_times or started_times) else None
    t_end = max(completed_times) if completed_times else None
    wall_min = round((t_end - t0).total_seconds() / 60, 1) if (t0 and t_end) else 0.0

    rows = []
    total_run_min = 0.0
    total_queue_min = 0.0
    for j in executed:
        c = parse_ts(j.get("created_at"))
        s = parse_ts(j.get("started_at"))
        e = parse_ts(j.get("completed_at"))
        assert s is not None and e is not None
        q = max(0.0, (s - c).total_seconds() / 60) if c else 0.0
        d = max(0.0, (e - s).total_seconds() / 60)
        total_run_min += d
        total_queue_min += q
        rows.append(
            {
                "name": j["name"],
                "conclusion": j.get("conclusion") or "",
                "runner_name": j.get("runner_name") or "",
                "queue_min": round(q, 2),
                "run_min": round(d, 2),
                "q_start_min": round(max(0.0, ((c or s) - t0).total_seconds() / 60), 2) if t0 else 0.0,
                "run_start_min": round(max(0.0, (s - t0).total_seconds() / 60), 2) if t0 else 0.0,
                "end_min": round(max(0.0, (e - t0).total_seconds() / 60), 2) if t0 else 0.0,
            }
        )

    rows.sort(key=lambda r: -(r["queue_min"] + r["run_min"]))
    return {
        "run_id": run_id,
        "label": label,
        "total_jobs": len(jobs),
        "executed_jobs": len(executed),
        "skipped_jobs": len(skipped),
        "wall_min": wall_min,
        "total_exec_min": round(total_run_min, 1),
        "total_queue_min": round(total_queue_min, 1),
        "jobs": rows,
    }


def job_family(name: str) -> str:
    if name == "CI preflight":
        return "CI preflight"
    if re.match(r"^tests \([^,]+, unit\)$", name):
        return "tests (unit)"
    if re.match(r"^tests \([^,]+, e2e, shard 0\)$", name):
        return "tests (e2e, shard 0)"
    if re.match(r"^tests \([^,]+, e2e, shard 1\)$", name):
        return "tests (e2e, shard 1)"
    if name == "check-website":
        return "check-website"
    if name.startswith("desktop-validation"):
        return "desktop-validation"
    if name.startswith("gateway-validation"):
        return "gateway-validation"
    if name.startswith("managed-resource-candidates"):
        return "managed-resource-candidates"
    if name.startswith("upgrade-acceptance"):
        return "upgrade-acceptance"
    if name.startswith("harness-validation"):
        return "harness-validation"
    if name.startswith("script-installation"):
        return "script-installation"
    if name.startswith("native-service"):
        return "native-service"
    if name == "windows-unit-portability":
        return "windows-unit-portability"
    if any(k in name for k in ("-host", "-package", "-acceptance", "dify-tools", "hermes-skills")):
        return "host / package suites"
    if name == "knowledge-base":
        return "knowledge-base"
    return "other"


def classify_pr_tier(executed_jobs: list[dict[str, Any]]) -> str:
    py_test_jobs = [j for j in executed_jobs if j["name"].startswith("tests (")]
    if len(py_test_jobs) >= 8:
        return "Full-matrix PR (12 Py jobs)"
    if len(py_test_jobs) >= 1:
        return "Scoped Python PR (4 Py jobs)"
    return "Docs / Non-Python PR (0 Py jobs)"


def collect_pr_cohort(
    repo: str,
    *,
    max_runs: int = 100,
    detail_limit: int = 40,
    exclude_run_ids: set[int] | None = None,
) -> dict[str, Any]:
    exclude_run_ids = exclude_run_ids or set()
    raw = gh_json(
        [
            "api",
            f"repos/{repo}/actions/workflows/master.yml/runs?event=pull_request&status=completed&per_page={min(100, max_runs)}",
            "--jq",
            '[.workflow_runs[] | select(.conclusion == "success" or .conclusion == "failure") | {id, display_title, conclusion, created_at, updated_at, run_started_at, head_branch, run_attempt}]',
        ]
    )
    runs = [r for r in raw if int(r["id"]) not in exclude_run_ids]

    all_wall = []
    succ_runs = []
    fail_wall = []
    for r in runs:
        rs = parse_ts(r.get("run_started_at") or r.get("created_at"))
        ue = parse_ts(r.get("updated_at"))
        if not rs or not ue:
            continue
        dur = max(0.0, (ue - rs).total_seconds() / 60)
        item = {**r, "attempt_min": round(dur, 1)}
        all_wall.append(dur)
        if r["conclusion"] == "success":
            succ_runs.append(item)
        else:
            fail_wall.append(dur)

    # Fetch detailed job timings for up to `detail_limit` successful PR runs (clean completed pipeline!)
    sample_targets = succ_runs[:detail_limit]
    per_run_details: list[dict[str, Any]] = []

    def fetch_one(run_meta: dict[str, Any]) -> dict[str, Any]:
        rid = int(run_meta["id"])
        jobs = fetch_run_jobs(repo, rid)
        executed = [j for j in jobs if j.get("conclusion") != "skipped" and j.get("started_at") and j.get("completed_at")]
        tier = classify_pr_tier(executed)
        py_jobs = [j for j in executed if j["name"].startswith("tests (")]
        tot_q = 0.0
        tot_r = 0.0
        job_records = []
        for j in executed:
            c = parse_ts(j.get("created_at"))
            s = parse_ts(j.get("started_at"))
            e = parse_ts(j.get("completed_at"))
            assert s is not None and e is not None
            q = max(0.0, (s - c).total_seconds() / 60) if c else 0.0
            d = max(0.0, (e - s).total_seconds() / 60)
            # Filter out abnormal rerun timestamps where created_at > started_at or q > 180m
            if q > 180.0:
                q = 0.0
            tot_q += q
            tot_r += d
            job_records.append({"name": j["name"], "family": job_family(j["name"]), "q": q, "r": d})
        return {
            "id": rid,
            "branch": run_meta["head_branch"],
            "title": run_meta["display_title"],
            "created_at": run_meta["created_at"],
            "wall_min": run_meta["attempt_min"],
            "tier": tier,
            "executed_jobs": len(executed),
            "py_test_jobs": len(py_jobs),
            "total_queue_min": round(tot_q, 1),
            "total_exec_min": round(tot_r, 1),
            "jobs": job_records,
        }

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {pool.submit(fetch_one, rm): rm["id"] for rm in sample_targets}
        for fut in as_completed(futs):
            try:
                per_run_details.append(fut.result())
            except Exception as exc:
                print(f"Warning: skipping run {futs[fut]} due to error: {exc}", file=sys.stderr)

    per_run_details.sort(key=lambda x: x["created_at"], reverse=True)

    # Aggregate by PR tier
    by_tier_raw: dict[str, list[dict[str, Any]]] = defaultdict(list)
    fam_q: dict[str, list[float]] = defaultdict(list)
    fam_r: dict[str, list[float]] = defaultdict(list)
    fam_tot: dict[str, list[float]] = defaultdict(list)

    for rec in per_run_details:
        by_tier_raw[rec["tier"]].append(rec)
        for j in rec["jobs"]:
            f = j["family"]
            fam_q[f].append(j["q"])
            fam_r[f].append(j["r"])
            fam_tot[f].append(j["q"] + j["r"])

    tier_order = [
        "Docs / Non-Python PR (0 Py jobs)",
        "Scoped Python PR (4 Py jobs)",
        "Full-matrix PR (12 Py jobs)",
    ]
    tiers = []
    for tname in tier_order:
        items = by_tier_raw.get(tname, [])
        if not items:
            continue
        walls = [x["wall_min"] for x in items]
        qs = [x["total_queue_min"] for x in items]
        rs = [x["total_exec_min"] for x in items]
        jobs_cnt = [x["executed_jobs"] for x in items]
        tiers.append(
            {
                "tier": tname,
                "count": len(items),
                "share_pct": round(len(items) / len(per_run_details) * 100, 1) if per_run_details else 0.0,
                "wall_p50_min": percentile(walls, 50),
                "wall_p75_min": percentile(walls, 75),
                "wall_p90_min": percentile(walls, 90),
                "wall_max_min": round(max(walls), 1),
                "median_executed_jobs": int(percentile([float(x) for x in jobs_cnt], 50)),
                "total_queue_p50_min": percentile(qs, 50),
                "total_exec_p50_min": percentile(rs, 50),
            }
        )

    job_families = []
    for f in fam_tot:
        if f == "other" or len(fam_tot[f]) < 3:
            continue
        job_families.append(
            {
                "family": f,
                "samples": len(fam_tot[f]),
                "queue_p50_min": percentile(fam_q[f], 50),
                "queue_p90_min": percentile(fam_q[f], 90),
                "run_p50_min": percentile(fam_r[f], 50),
                "run_p90_min": percentile(fam_r[f], 90),
                "total_p50_min": percentile(fam_tot[f], 50),
                "total_p90_min": percentile(fam_tot[f], 90),
            }
        )
    job_families.sort(key=lambda x: -x["total_p50_min"])

    succ_walls = [r["wall_min"] for r in per_run_details]
    date_min = min((r["created_at"] for r in runs), default="")[:16]
    date_max = max((r["created_at"] for r in runs), default="")[:16]

    return {
        "window_start": date_min,
        "window_end": date_max,
        "total_completed_runs": len(runs),
        "success_runs": len(succ_runs),
        "failure_runs": len(fail_wall),
        "detailed_success_sample": len(per_run_details),
        "all_completed_wall": {
            "p25_min": percentile(all_wall, 25),
            "p50_min": percentile(all_wall, 50),
            "p75_min": percentile(all_wall, 75),
            "p90_min": percentile(all_wall, 90),
            "max_min": round(max(all_wall), 1) if all_wall else 0.0,
        },
        "success_wall": {
            "p25_min": percentile(succ_walls, 25),
            "p50_min": percentile(succ_walls, 50),
            "p75_min": percentile(succ_walls, 75),
            "p90_min": percentile(succ_walls, 90),
            "max_min": round(max(succ_walls), 1) if succ_walls else 0.0,
        },
        "failure_wall": {
            "p50_min": percentile(fail_wall, 50),
            "p90_min": percentile(fail_wall, 90),
        },
        "by_tier": tiers,
        "by_job_family": job_families,
        "sampled_runs": [
            {
                "id": r["id"],
                "created_at": r["created_at"][:16],
                "tier": r["tier"],
                "wall_min": r["wall_min"],
                "executed_jobs": r["executed_jobs"],
                "total_queue_min": r["total_queue_min"],
                "total_exec_min": r["total_exec_min"],
                "title": r["title"][:72],
            }
            for r in per_run_details
        ],
    }


def mod_of(classname: str) -> str:
    parts = classname.split(".")
    out = []
    for p in parts:
        out.append(p)
        if p.startswith("test_"):
            break
    return ".".join(out)


def unit_category(mod: str) -> str:
    if "test_dashboard" in mod:
        return "Dashboard (in unit)"
    if "test_automatic_prompt_privacy" in mod:
        return "Prompt Privacy Matrix"
    if mod.startswith("tests.builtin.persistence") or "migration" in mod:
        return "Persistence & Migrations"
    if mod.startswith("tests.builtin.runtime"):
        return "Builtin Runtime"
    if mod.startswith("tests.builtin.artifacts"):
        return "Builtin Artifacts"
    if mod.startswith("tests.builtin.inference"):
        return "Builtin Inference"
    if mod.startswith("tests.builtin."):
        return "Builtin Other"
    if any(
        mod.startswith(p)
        for p in (
            "tests.codex_plugin",
            "tests.claude_code_plugin",
            "tests.workbuddy_plugin",
            "tests.antigravity_plugin",
            "tests.integrations",
            "tests.integration_conformance",
            "tests.pydantic_ai",
            "tests.langchain",
            "tests.deepagents",
            "tests.langgraph",
        )
    ):
        return "Host Plugins & Adapters"
    if re.search(
        r"(test_ci_|_ci_|workflow|shard|probe|mirror|cache_coverage|runner|nightly|buildx|preflight|public_content|license|contributors|ops_resources|managed_resource|release|upgrade_publication|packaging|manifest|guidance|wheel|desktop_candidate|desktop_macos|install_sources|installation_contract|bundle_dependencies)",
        mod,
    ):
        return "CI / Release / Tooling"
    if re.search(
        r"(cli|setup|install|config|wizard|doctor|service|host|lifecycle|dsh|zcode|kimi|openclaw|opencode|hermes|minimax|workbuddy|codex|claude|pi_|cindy|dify|antigravity|managed_startup|managed_maintenance|ops_|native\.)",
        mod,
    ):
        return "CLI / Installer / Ops"
    if re.search(r"(server|background|worker|metric|health|observab|logging|telemetry|trace|audit|http|access_)", mod):
        return "Server / HTTP / Obs"
    if mod.startswith("tests.knowledge_base"):
        return "Knowledge Base"
    if mod.startswith("tests.evaluation") or "locomo" in mod or "bub_" in mod:
        return "Offline Eval / Bub"
    return "Other Unit"


def e2e_category(mod: str, is_serial: bool = False) -> str:
    if is_serial:
        return "Serial E2E (shard 0)"
    if any(k in mod for k in ("logging", "observability")):
        return "Logging & Observability"
    if any(k in mod for k in ("authorization", "access_control", "access_ownership", "privacy")):
        return "Access Control & Authz"
    if any(k in mod for k in ("topic_", "artifact_dreaming", "applicability")):
        return "Topic & Memory Lifecycle"
    if any(k in mod for k in ("plugin",)):
        return "Plugins & Reload"
    if any(k in mod for k in ("gateway", "server_uds")):
        return "Gateway & UDS"
    if any(k in mod for k in ("portable_archive", "managed_database", "managed_worker")):
        return "Archive & Managed Ops"
    if any(k in mod for k in ("dashboard",)):
        return "Dashboard E2E"
    if any(k in mod for k in ("service_chain", "host_")):
        return "Host Service Chains"
    return "Other E2E"


def load_junit_file(xml_path: Path) -> tuple[float, list[dict[str, Any]]]:
    root = ET.parse(xml_path).getroot()
    wall = sum(float(ts.attrib.get("time", 0.0)) for ts in root.iter("testsuite"))
    cases = []
    for tc in root.iter("testcase"):
        cn = tc.attrib.get("classname", "")
        nm = tc.attrib.get("name", "")
        sec = float(tc.attrib.get("time", 0.0))
        skipped = tc.find("skipped") is not None
        failed = tc.find("failure") is not None or tc.find("error") is not None
        cases.append({"classname": cn, "mod": mod_of(cn), "name": nm, "sec": sec, "skipped": skipped, "failed": failed})
    return wall, cases


def summarize_suite(cases: list[dict[str, Any]], *, is_unit: bool, serial_mods: set[str] | None = None) -> dict[str, Any]:
    serial_mods = serial_mods or set()
    by_mod: dict[str, dict[str, Any]] = defaultdict(lambda: {"sec": 0.0, "cases": 0, "skipped": 0, "failed": 0})
    by_cat: dict[str, dict[str, Any]] = defaultdict(lambda: {"sec": 0.0, "cases": 0, "mods": set()})

    for c in cases:
        m = c["mod"]
        by_mod[m]["sec"] += c["sec"]
        by_mod[m]["cases"] += 1
        by_mod[m]["skipped"] += int(c["skipped"])
        by_mod[m]["failed"] += int(c["failed"])

    ranked = sorted(by_mod.items(), key=lambda x: -x[1]["sec"])
    total_sec = sum(x[1]["sec"] for x in ranked) or 1.0

    modules = []
    for m, st in ranked:
        cat = unit_category(m) if is_unit else e2e_category(m, is_serial=(m in serial_mods))
        by_cat[cat]["sec"] += st["sec"]
        by_cat[cat]["cases"] += st["cases"]
        by_cat[cat]["mods"].add(m)
        modules.append(
            {
                "mod": m.removeprefix("tests."),
                "sec": round(st["sec"], 2),
                "pct": round(st["sec"] / total_sec * 100, 2),
                "cases": st["cases"],
                "skipped": st["skipped"],
                "failed": st["failed"],
                "avg_sec": round(st["sec"] / st["cases"], 2) if st["cases"] else 0.0,
                "cat": cat,
            }
        )

    pareto_marks = {1, 5, 10, 20, 30, 50, 75, 100, 150, 200, len(ranked)}
    pareto = []
    cum = 0.0
    for idx, (_, st) in enumerate(ranked, 1):
        cum += st["sec"]
        if idx in pareto_marks:
            pareto.append({"n": idx, "cum_sec": round(cum, 1), "pct": round(cum / total_sec * 100, 1)})

    categories = [
        {
            "cat": cat,
            "sec": round(st["sec"], 1),
            "pct": round(st["sec"] / total_sec * 100, 1),
            "mods": len(st["mods"]),
            "cases": st["cases"],
        }
        for cat, st in sorted(by_cat.items(), key=lambda x: -x[1]["sec"])
    ]

    slowest_cases = [
        {
            "mod": c["mod"].removeprefix("tests."),
            "name": c["name"],
            "sec": round(c["sec"], 2),
        }
        for c in sorted(cases, key=lambda x: -x["sec"])[:30]
    ]

    fast_lt_5s = sum(1 for _, st in ranked if st["sec"] < 5.0)
    return {
        "total_cases": len(cases),
        "skipped_cases": sum(1 for c in cases if c["skipped"]),
        "failed_cases": sum(1 for c in cases if c["failed"]),
        "total_modules": len(ranked),
        "modules_under_5s": fast_lt_5s,
        "modules_under_5s_pct": round(fast_lt_5s / len(ranked) * 100, 1) if ranked else 0.0,
        "total_cpu_sec": round(total_sec, 1),
        "pareto": pareto,
        "categories": categories,
        "top_modules": modules[:50],
        "slowest_cases": slowest_cases,
    }


def parse_junit_dir(
    junit_dir: Path,
    run_id: int,
    *,
    unit_py: str = "3.12",
    e2e_py: str = "3.12",
    source_desc: str = "",
) -> dict[str, Any]:
    xml_files = sorted(junit_dir.rglob("*.xml"))
    xml_summaries: dict[str, Any] = {}
    unit_cases: list[dict[str, Any]] = []
    e2e_cases: list[dict[str, Any]] = []
    serial_cases: list[dict[str, Any]] = []
    serial_mods: set[str] = set()

    for xml in xml_files:
        wall, cases = load_junit_file(xml)
        cpu_sum = sum(c["sec"] for c in cases)
        key = str(xml.relative_to(junit_dir))
        xml_summaries[key] = {
            "cases": len(cases),
            "skipped": sum(1 for c in cases if c["skipped"]),
            "failed": sum(1 for c in cases if c["failed"]),
            "wall_sec": round(wall, 1),
            "wall_min": round(wall / 60, 2),
            "cpu_sec": round(cpu_sum, 1),
            "eff_parallelism": round(cpu_sum / wall, 2) if wall else 0.0,
        }
        if xml.name == "unit.xml":
            unit_cases.extend(cases)
        elif xml.name == "serial.xml":
            serial_cases.extend(cases)
            serial_mods.update(c["mod"] for c in cases)
            e2e_cases.extend(cases)
        else:
            e2e_cases.extend(cases)

    runner_hw: dict[str, Any] = {}
    sample_files = list(junit_dir.rglob("host-samples.jsonl"))
    if sample_files:
        first = json.loads(sample_files[0].read_text(encoding="utf-8").splitlines()[0])
        runner_hw = {
            "cpu_count": first.get("cpu_count"),
            "mem_total_gb": round((first.get("memory_bytes", {}).get("MemTotal") or 0) / (1024**3), 1),
        }

    return {
        "source_run_id": run_id,
        "source_desc": source_desc,
        "python_version": unit_py if unit_py == e2e_py else f"unit {unit_py} / e2e {e2e_py}",
        "runner_hw": runner_hw,
        "xml_files": xml_summaries,
        "serial_cases": [
            {"mod": c["mod"].removeprefix("tests."), "name": c["name"], "sec": round(c["sec"], 2)}
            for c in serial_cases
        ],
        "unit": summarize_suite(unit_cases, is_unit=True),
        "e2e": summarize_suite(e2e_cases, is_unit=False, serial_mods=serial_mods),
    }


def find_clean_junit_run(repo: str, candidate_run_ids: list[int], unit_py: str, e2e_py: str) -> tuple[int, list[str]]:
    """Find the newest passing run that still retains unit + e2e-0 + e2e-1 JUnit XML artifacts."""
    for rid in candidate_run_ids:
        arts = gh_json(
            [
                "api",
                f"repos/{repo}/actions/runs/{rid}/artifacts",
                "--jq",
                '[.artifacts[] | select(.expired == false and (.name | startswith("python-tests-"))) | .name]',
            ]
        )
        if not arts:
            continue
        # Prefer exact unit_py + e2e_py; fallback to 3.11 unit + 3.12 e2e (scoped PRs!)
        for u_ver in (unit_py, "3.11", "3.14"):
            unit_art = next((a for a in arts if a.startswith(f"python-tests-{u_ver}-unit-")), None)
            e2e0_art = next((a for a in arts if a.startswith(f"python-tests-{e2e_py}-e2e-0-")), None)
            e2e1_art = next((a for a in arts if a.startswith(f"python-tests-{e2e_py}-e2e-1-")), None)
            if unit_art and e2e0_art and e2e1_art:
                return rid, [unit_art, e2e0_art, e2e1_art]
    raise RuntimeError("No unexpired passing run with unit + e2e-0 + e2e-1 JUnit artifacts found")


def download_artifacts(repo: str, run_id: int, names: list[str], dest: Path) -> None:
    cmd = ["gh", "run", "download", str(run_id), "-R", repo, "-D", str(dest)]
    for name in names:
        cmd.extend(["-n", name])
    subprocess.run(cmd, check=True)


def auto_detect_master_run(repo: str) -> int:
    master_runs = gh_json(
        [
            "run",
            "list",
            "-R",
            repo,
            "--workflow",
            "master.yml",
            "--branch",
            "master",
            "--event",
            "push",
            "--status",
            "success",
            "--limit",
            "10",
            "--json",
            "databaseId",
        ]
    )
    if not master_runs:
        raise RuntimeError("No successful master push runs found")
    return int(master_runs[0]["databaseId"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="oceanbase/powercontext")
    parser.add_argument("--label", required=True, help="Snapshot directory name, e.g. 2026-12-17-baseline")
    parser.add_argument("--output-root", type=Path, default=Path("snapshots"))
    parser.add_argument("--python-version", default="3.12")
    parser.add_argument("--master-run-id", type=int, help="Master push run ID for critical-path timing")
    parser.add_argument("--master-jobs-file", type=Path, help="Offline JSON file containing master run jobs")
    parser.add_argument("--pr-cohort-limit", type=int, default=40, help="Number of recent green PR runs to analyze")
    parser.add_argument("--exclude-run-id", type=int, action="append", default=[], help="Run IDs to exclude from cohort")
    parser.add_argument("--junit-run-id", type=int, help="Pin run ID for Python JUnit XML artifacts")
    parser.add_argument("--junit-dir", type=Path, help="Offline directory containing downloaded JUnit XML artifacts")
    parser.add_argument("--local-repo", type=Path, help="Optional local powercontext repo path for static metrics")
    parser.add_argument("--notes", default="", help="Optional snapshot notes")
    args = parser.parse_args()

    master_run_id = args.master_run_id
    if not args.master_jobs_file and master_run_id is None:
        master_run_id = auto_detect_master_run(args.repo)

    snapshot: dict[str, Any] = {
        "schema_version": 2,
        "label": args.label,
        "repository": args.repo,
        "issue": 3344,
        "captured_at": datetime.now(UTC).isoformat(),
        "notes": args.notes,
    }

    # 1. Master push CI run summary
    if args.master_jobs_file:
        master_jobs = parse_json_stream(args.master_jobs_file.read_text(encoding="utf-8"))
        snapshot["master_run"] = summarize_run(master_run_id or 0, "master push (success)", master_jobs)
    elif master_run_id:
        master_jobs = fetch_run_jobs(args.repo, master_run_id)
        snapshot["master_run"] = summarize_run(master_run_id, "master push (success)", master_jobs)

    # 2. Repo-wide PR cohort distribution (replaces single-PR anecdotes!)
    cohort = collect_pr_cohort(
        args.repo,
        max_runs=100,
        detail_limit=args.pr_cohort_limit,
        exclude_run_ids=set(args.exclude_run_id),
    )
    snapshot["pr_cohort"] = cohort

    # 3. Clean passing Python JUnit timing breakdown
    if args.junit_dir:
        snapshot["junit"] = parse_junit_dir(
            args.junit_dir,
            args.junit_run_id or 0,
            unit_py=args.python_version,
            e2e_py=args.python_version,
            source_desc="offline JUnit directory",
        )
    else:
        candidates: list[int] = []
        if args.junit_run_id:
            candidates.append(args.junit_run_id)
        if master_run_id:
            candidates.append(master_run_id)
        # Prefer full-matrix green PRs first, then scoped green PRs
        full_greens = [r["id"] for r in cohort["sampled_runs"] if "Full-matrix" in r["tier"]]
        scoped_greens = [r["id"] for r in cohort["sampled_runs"] if "Scoped" in r["tier"]]
        candidates.extend(full_greens + scoped_greens)
        chosen_id, art_names = find_clean_junit_run(args.repo, candidates, args.python_version, args.python_version)
        u_ver = re.search(r"python-tests-([0-9.]+)-unit-", art_names[0]).group(1)  # type: ignore[union-attr]
        e_ver = re.search(r"python-tests-([0-9.]+)-e2e-", art_names[1]).group(1)  # type: ignore[union-attr]
        with tempfile.TemporaryDirectory(prefix="pc-junit-") as tmp:
            tmp_path = Path(tmp)
            download_artifacts(args.repo, chosen_id, art_names, tmp_path)
            snapshot["junit"] = parse_junit_dir(
                tmp_path,
                chosen_id,
                unit_py=u_ver,
                e2e_py=e_ver,
                source_desc=f"passing run {chosen_id} ({', '.join(art_names)})",
            )

    # 4. Local static test repo metrics
    if args.local_repo:
        snapshot["repo_static"] = analyze_repo(args.local_repo.resolve())

    out_dir = args.output_root / args.label
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "snapshot.json"
    out_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
    print(
        f"PR cohort: {cohort['total_completed_runs']} completed runs "
        f"({cohort['success_runs']} pass / {cohort['failure_runs']} fail), "
        f"detailed green sample={cohort['detailed_success_sample']}"
    )
    for t in cohort["by_tier"]:
        print(
            f"  {t['tier']:34s}: n={t['count']:2d} ({t['share_pct']:4.1f}%) | "
            f"wall P50={t['wall_p50_min']:5.1f}m P90={t['wall_p90_min']:5.1f}m Max={t['wall_max_min']:5.1f}m | "
            f"med jobs={t['median_executed_jobs']:2d} | med queue={t['total_queue_p50_min']:5.1f}m exec={t['total_exec_p50_min']:5.1f}m"
        )
    print(f"JUnit source: run {snapshot['junit']['source_run_id']} ({snapshot['junit']['python_version']})")


if __name__ == "__main__":
    main()
