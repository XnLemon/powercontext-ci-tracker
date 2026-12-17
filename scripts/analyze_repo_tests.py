#!/usr/bin/env python3
"""Scan a local oceanbase/powercontext checkout for test suite size, coupling, and CI reference metrics."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

MOCK_RE = re.compile(r"\b(monkeypatch|unittest\.mock|MagicMock|AsyncMock|patch\(|Mock\()")
PRIV_RE = re.compile(r"\._[a-zA-Z0-9_]+")
STATIC_GREP_RE = re.compile(
    r"(\.github/workflows|docs/(?:en|zh)|README(?:_CN)?\.md|Makefile|pyproject\.toml|capabilities\.toml|\.read_text\()"
)
TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+test_", re.M)
REAL_SERVER_RE = re.compile(r"(real_server|TestClient|httpx|uvicorn|subprocess|RealServer|live_server)")
TEST_PATH_RE = re.compile(r"tests/[A-Za-z0-9_./-]+")


def git_head_info(repo: Path) -> dict[str, str]:
    info: dict[str, str] = {}
    for key, args in (
        ("head_sha", ["git", "rev-parse", "HEAD"]),
        ("head_date", ["git", "log", "-n", "1", "--format=%cI", "HEAD"]),
        ("upstream_master_sha", ["git", "rev-parse", "upstream/master"]),
        ("upstream_master_date", ["git", "log", "-n", "1", "--format=%cI", "upstream/master"]),
    ):
        res = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            info[key] = res.stdout.strip()
    return info


def classify_bucket(rel: str, name: str) -> str:
    if rel.startswith("evaluation/") or any(
        k in name
        for k in (
            "locomo",
            "longmemeval",
            "benchmark",
            "eval_",
            "_eval",
            "bub_docker",
            "bub_capture",
            "swebench",
            "workload_catalog",
            "evaluation_",
        )
    ):
        return "1A_offline_eval"
    if re.search(
        r"(^test_ci_|_ci_|workflow|shard|probe|mirror|cache_coverage|runner|nightly_report|buildx|preflight|public_content|license|contributors|ops_resources|managed_resource)",
        name,
    ) and not rel.startswith(("e2e/", "builtin/")):
        return "1B_ci_tooling_scripts"
    if re.search(
        r"(release|upgrade_publication|packaging|manifest|guidance|wheel|sdist|desktop_candidate|desktop_macos_bundle|desktop_fixture|install_sources|installation_contract|installation_roles)",
        name,
    ) and not rel.startswith("e2e/"):
        return "1C_release_packaging_guidance"
    if rel.startswith(
        (
            "codex_plugin/",
            "claude_code_plugin/",
            "workbuddy_plugin/",
            "antigravity_plugin/",
            "integrations/",
            "integration_conformance/",
            "pydantic_ai_adapter/",
            "langchain_middleware/",
            "deepagents_adapter/",
            "langgraph_adapter/",
        )
    ):
        return "2A_host_plugins_adapters"
    if not rel.startswith(("e2e/", "builtin/")) and re.search(
        r"(cli|setup|install|config|wizard|doctor|service|host|lifecycle|guidance|authorization|native_transport|codex|claude|dsh|zcode|kimi|openclaw|opencode|hermes|minimax|workbuddy|pi_|cindy|dify|antigravity)",
        name,
    ):
        return "2B_cli_installer_service"
    if rel.startswith("e2e/"):
        return "3C_e2e"
    if re.search(
        r"(server|background|worker|metric|health|observab|logging|telemetry|trace|audit|ready|status|http|access_http|cursor)",
        name,
    ):
        return "3A_server_bg_obs"
    if rel.startswith(("builtin/", "knowledge_base/")):
        return "3B_core_builtin_kb"
    return "3B_core_other"


def analyze_repo(repo: Path) -> dict[str, Any]:
    tests_root = repo / "tests"
    src_root = repo / "src"

    src_files = list(src_root.rglob("*.py")) if src_root.exists() else []
    src_loc = sum(len(f.read_text(errors="ignore").splitlines()) for f in src_files)

    js_tests = []
    for ext in ("*.test.mjs", "*.test.ts", "*.test.js", "*.spec.ts", "*.spec.js"):
        for p in repo.rglob(ext):
            if "node_modules" in p.parts or "website" in p.parts:
                continue
            js_tests.append((str(p.relative_to(repo)), len(p.read_text(errors="ignore").splitlines())))

    all_py = sorted(tests_root.rglob("*.py"))
    test_files = [f for f in all_py if f.name.startswith("test_")]

    total_loc = 0
    total_funcs = 0
    mock_files = mock_hits = 0
    priv_files = priv_hits = 0
    static_files = static_hits = 0

    by_subdir: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "loc": 0, "tests": 0})
    by_bucket: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "loc": 0, "tests": 0})
    e2e_summary = {"files": 0, "loc": 0, "tests": 0, "with_mocks": 0, "with_priv": 0, "without_real_srv_hint": 0}
    e2e_whitebox_top = []

    for f in test_files:
        rel = str(f.relative_to(tests_root))
        txt = f.read_text(errors="ignore")
        loc = len(txt.splitlines())
        nt = len(TEST_DEF_RE.findall(txt))
        nm = len(MOCK_RE.findall(txt))
        np = len(PRIV_RE.findall(txt))
        ns = len(STATIC_GREP_RE.findall(txt))

        total_loc += loc
        total_funcs += nt
        if nm:
            mock_files += 1
            mock_hits += nm
        if np:
            priv_files += 1
            priv_hits += np
        if ns:
            static_files += 1
            static_hits += ns

        top = rel.split("/")[0] if "/" in rel else "(root)"
        by_subdir[top]["files"] += 1
        by_subdir[top]["loc"] += loc
        by_subdir[top]["tests"] += nt

        b = classify_bucket(rel, f.name)
        by_bucket[b]["files"] += 1
        by_bucket[b]["loc"] += loc
        by_bucket[b]["tests"] += nt

        if rel.startswith("e2e/"):
            e2e_summary["files"] += 1
            e2e_summary["loc"] += loc
            e2e_summary["tests"] += nt
            if nm:
                e2e_summary["with_mocks"] += 1
            if np:
                e2e_summary["with_priv"] += 1
            has_srv = bool(REAL_SERVER_RE.search(txt))
            if not has_srv or "fixture" in f.name:
                e2e_summary["without_real_srv_hint"] += 1
            if nm + np >= 10:
                e2e_whitebox_top.append(
                    {"file": rel, "loc": loc, "tests": nt, "mocks": nm, "priv": np, "has_srv_hint": has_srv}
                )

    e2e_whitebox_top.sort(key=lambda x: -(x["mocks"] + x["priv"]))

    # CI / Makefile hardcoded test references
    ci_targets = [repo / "Makefile"]
    if (repo / ".github").exists():
        ci_targets += sorted((repo / ".github").rglob("*.yml"))
        ci_targets += sorted((repo / ".github").rglob("*.yaml"))
        ci_targets += sorted((repo / ".github").rglob("*.toml"))
    if (repo / "scripts").exists():
        ci_targets += sorted((repo / "scripts").rglob("*.py"))

    ref_counter: Counter[str] = Counter()
    refs_by_file: dict[str, int] = {}
    for p in ci_targets:
        if not p.exists():
            continue
        found = set(TEST_PATH_RE.findall(p.read_text(errors="ignore")))
        if found:
            refs_by_file[str(p.relative_to(repo))] = len(found)
            for m in found:
                ref_counter[m] += 1

    # Count jobs gated on 'tests' in master.yml
    master_yml = repo / ".github/workflows/master.yml"
    master_jobs_total = 0
    master_jobs_gated = 0
    if master_yml.exists():
        in_jobs = False
        cur = None
        needs_map: dict[str, str] = {}
        for line in master_yml.read_text(errors="ignore").splitlines():
            if line == "jobs:":
                in_jobs = True
                continue
            if in_jobs and re.match(r"^  [a-zA-Z0-9_-]+:\s*$", line):
                cur = line.strip().rstrip(":")
                needs_map[cur] = ""
            elif cur and re.match(r"^    needs:", line):
                needs_map[cur] = line.strip()
        master_jobs_total = len(needs_map)
        master_jobs_gated = sum(1 for v in needs_map.values() if "tests" in v)

    return {
        "git": git_head_info(repo),
        "python_src": {"files": len(src_files), "loc": src_loc},
        "python_tests": {
            "all_py_files": len(all_py),
            "test_files": len(test_files),
            "loc": total_loc,
            "test_functions": total_funcs,
            "test_to_src_loc_ratio": round(total_loc / src_loc, 2) if src_loc else 0.0,
        },
        "js_ts_tests": {"files": len(js_tests), "loc": sum(x[1] for x in js_tests)},
        "coupling": {
            "mock_files": mock_files,
            "mock_hits": mock_hits,
            "private_attr_files": priv_files,
            "private_attr_hits": priv_hits,
            "static_grep_files": static_files,
            "static_grep_hits": static_hits,
        },
        "e2e_static": {**e2e_summary, "top_whitebox": e2e_whitebox_top[:20]},
        "ci_coupling": {
            "files_referencing_tests": len(refs_by_file),
            "unique_test_paths_referenced": len(ref_counter),
            "master_yml_test_refs": refs_by_file.get(".github/workflows/master.yml", 0),
            "master_yml_total_jobs": master_jobs_total,
            "master_yml_jobs_gated_on_tests": master_jobs_gated,
            "refs_by_file": dict(sorted(refs_by_file.items(), key=lambda x: -x[1])[:15]),
        },
        "by_subdir": dict(sorted(by_subdir.items(), key=lambda x: -x[1]["loc"])),
        "by_issue_3344_bucket": dict(sorted(by_bucket.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Path to local powercontext repository")
    parser.add_argument("--output", type=Path, help="Optional output JSON path")
    args = parser.parse_args()

    result = analyze_repo(args.repo.resolve())
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
