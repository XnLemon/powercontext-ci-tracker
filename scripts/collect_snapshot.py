#!/usr/bin/env python3
"""Collect a structured CI & JUnit timing snapshot for oceanbase/powercontext Issue #3344.

Supports two modes:
1. Live GitHub Actions collection via `gh api` and `gh run download`.
2. Offline ingestion from already-downloaded job JSON files and JUnit XML directories
   (useful for reproducing or re-parsing an existing capture).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from analyze_repo_tests import analyze_repo


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def gh_json(args: list[str]) -> Any:
    res = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return json.loads(res.stdout)


def parse_json_stream(text: str) -> list[dict[str, Any]]:
    """Parse either a JSON array, a {"jobs": [...]} dict, or concatenated JSON objects."""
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
    res = subprocess.run(
        [
            "gh",
            "api",
            "--paginate",
            f"repos/{repo}/actions/runs/{run_id}/jobs",
            "--jq",
            ".jobs[] | {name, status, conclusion, runner_name, created_at, started_at, completed_at}",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_json_stream(res.stdout)


def summarize_run(run_id: int, label: str, jobs: list[dict[str, Any]]) -> dict[str, Any]:
    executed = [j for j in jobs if j.get("conclusion") != "skipped" and j.get("started_at") and j.get("completed_at")]
    skipped = [j for j in jobs if j.get("conclusion") == "skipped"]

    created_times = [parse_ts(j.get("created_at")) for j in executed if parse_ts(j.get("created_at"))]
    started_times = [parse_ts(j.get("started_at")) for j in executed if parse_ts(j.get("started_at"))]
    completed_times = [parse_ts(j.get("completed_at")) for j in executed if parse_ts(j.get("completed_at"))]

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


def parse_junit_dir(junit_dir: Path, run_id: int, python_version: str = "3.12") -> dict[str, Any]:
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

    # Read runner hardware info if host-samples.jsonl exists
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
        "python_version": python_version,
        "runner_hw": runner_hw,
        "xml_files": xml_summaries,
        "serial_cases": [
            {"mod": c["mod"].removeprefix("tests."), "name": c["name"], "sec": round(c["sec"], 2)}
            for c in serial_cases
        ],
        "unit": summarize_suite(unit_cases, is_unit=True),
        "e2e": summarize_suite(e2e_cases, is_unit=False, serial_mods=serial_mods),
    }


def download_junit_artifacts(repo: str, run_id: int, python_version: str, dest: Path) -> None:
    arts = gh_json(
        [
            "api",
            f"repos/{repo}/actions/runs/{run_id}/artifacts",
            "--jq",
            f'[.artifacts[] | select(.name | startswith("python-tests-{python_version}")) | .name]',
        ]
    )
    if not arts:
        raise RuntimeError(f"No python-tests-{python_version}* artifacts found in run {run_id}")
    cmd = ["gh", "run", "download", str(run_id), "-R", repo, "-D", str(dest)]
    for name in arts:
        cmd.extend(["-n", name])
    subprocess.run(cmd, check=True)


def auto_detect_runs(repo: str, python_version: str) -> tuple[int, int]:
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
            "databaseId,createdAt",
        ]
    )
    if not master_runs:
        raise RuntimeError("No successful master push runs found")
    master_id = int(master_runs[0]["databaseId"])

    # Pick the newest master run (or recent completed run) that still holds Python JUnit artifacts
    junit_id = master_id
    for run in master_runs:
        rid = int(run["databaseId"])
        arts = gh_json(
            [
                "api",
                f"repos/{repo}/actions/runs/{rid}/artifacts",
                "--jq",
                f'[.artifacts[] | select(.name | startswith("python-tests-{python_version}")) | .name]',
            ]
        )
        if arts:
            junit_id = rid
            break
    return master_id, junit_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="oceanbase/powercontext")
    parser.add_argument("--label", required=True, help="Snapshot directory name, e.g. 2026-12-17-baseline")
    parser.add_argument("--output-root", type=Path, default=Path("snapshots"))
    parser.add_argument("--python-version", default="3.12")
    parser.add_argument("--master-run-id", type=int, help="Master push run ID for critical-path timing")
    parser.add_argument("--master-jobs-file", type=Path, help="Offline JSON file containing master run jobs")
    parser.add_argument("--pr-run-id", type=int, help="Optional PR run ID (e.g. full-matrix queue timing)")
    parser.add_argument("--pr-label", default="PR full-matrix run")
    parser.add_argument("--pr-jobs-file", type=Path, help="Offline JSON file containing PR run jobs")
    parser.add_argument("--junit-run-id", type=int, help="Run ID whose Python JUnit XML artifacts to download")
    parser.add_argument("--junit-dir", type=Path, help="Offline directory containing downloaded JUnit XML artifacts")
    parser.add_argument("--local-repo", type=Path, help="Optional local powercontext repo path for static metrics")
    parser.add_argument("--notes", default="", help="Optional snapshot notes")
    args = parser.parse_args()

    master_run_id = args.master_run_id
    junit_run_id = args.junit_run_id

    if not args.master_jobs_file and master_run_id is None:
        auto_master, auto_junit = auto_detect_runs(args.repo, args.python_version)
        master_run_id = auto_master
        if junit_run_id is None and not args.junit_dir:
            junit_run_id = auto_junit

    snapshot: dict[str, Any] = {
        "schema_version": 1,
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

    # 2. Optional PR run summary (queue vs execution)
    if args.pr_jobs_file:
        pr_jobs = parse_json_stream(args.pr_jobs_file.read_text(encoding="utf-8"))
        snapshot["pr_run"] = summarize_run(args.pr_run_id or 0, args.pr_label, pr_jobs)
    elif args.pr_run_id:
        pr_jobs = fetch_run_jobs(args.repo, args.pr_run_id)
        snapshot["pr_run"] = summarize_run(args.pr_run_id, args.pr_label, pr_jobs)

    # 3. Python JUnit timing breakdown
    if args.junit_dir:
        snapshot["junit"] = parse_junit_dir(args.junit_dir, junit_run_id or 0, args.python_version)
    elif junit_run_id:
        with tempfile.TemporaryDirectory(prefix="pc-junit-") as tmp:
            tmp_path = Path(tmp)
            download_junit_artifacts(args.repo, junit_run_id, args.python_version, tmp_path)
            snapshot["junit"] = parse_junit_dir(tmp_path, junit_run_id, args.python_version)

    # 4. Local static test repo metrics
    if args.local_repo:
        snapshot["repo_static"] = analyze_repo(args.local_repo.resolve())

    out_dir = args.output_root / args.label
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "snapshot.json"
    out_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
