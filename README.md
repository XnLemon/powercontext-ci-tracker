# PowerContext CI & Test Suite Tracker (`#3344`)

Private tracking repository for [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344) (*Tracking: prune low-value and implementation-coupled tests*).

Stores reproducible measurement scripts, weekly CI & JUnit timing snapshots, high-DPI PNG/SVG charts, GitHub-native Mermaid snippets, and before/after diffs for RFC reviews and weekly DM follow-ups.

---

## Baseline Results (`2026-12-17-baseline`)

> Complete data & tables: [snapshots/2026-12-17-baseline/report.md](snapshots/2026-12-17-baseline/report.md) · Interactive offline dashboard: [snapshots/2026-12-17-baseline/dashboard.html](snapshots/2026-12-17-baseline/dashboard.html)

| Metric | Baseline Value | Detail |
| --- | ---: | --- |
| Master CI Wall-Clock (Run `49548030638`) | **62.1 min** | 65/92 jobs ran · 411.4m exec + 134.4m queue |
| Full-Matrix PR Queue vs Exec (PR `#3347`, Run `50048406495`) | **177.5m queue** | vs 115.3m exec across 17 jobs (12-job Python matrix) |
| Unit Suite (Py 3.12 · 32 vCPU Pod) | **11,249 CPU-s** | 12,373 cases · 532 modules · wall 10.1m · Top 20 = 42.1% |
| E2E Suite (Py 3.12 · 32 vCPU Pod) | **11,635 CPU-s** | 2,484 cases · 212 modules · shard 0 10.7m (含 3.1m serial) vs shard 1 5.8m |
| Python Test / Src LOC | **1.29x** | 292,608 LOC (781 files) vs 227,645 LOC `src/` (+ 22.7k JS/TS tests) |
| Test Coupling Signals | **366 mock / 277 `._*`** | 5,839 mock hits · 1,524 private attr hits |
| `master.yml` DAG Gate | **38 / 45 jobs** | 84% downstream jobs gated on `tests` · 206 unique test paths hardcoded in CI/`Makefile` |

### Dashboard Preview
![Dashboard Preview](snapshots/2026-12-17-baseline/charts/00_dashboard_preview.png)

### 1. Master CI Critical Path (3-Stage Serial Bottleneck)
![Master CI Critical Path](snapshots/2026-12-17-baseline/charts/01_master_critical_path.png)

### 2. Full-Matrix PR Queue vs Execution (PR `#3347`)
![PR Queue vs Execution](snapshots/2026-12-17-baseline/charts/02_pr_queue_vs_exec.png)

### 3. Unit Suite CPU-Seconds by Domain
![Unit Suite CPU by Domain](snapshots/2026-12-17-baseline/charts/03_unit_thematic_cpu.png)

### 4. Test Suite CPU Concentration (Pareto Curves)
![Pareto Concentration](snapshots/2026-12-17-baseline/charts/04_pareto_concentration.png)

### 5. E2E Suite Top 15 Slowest Modules
![E2E Top 15 Slowest Modules](snapshots/2026-12-17-baseline/charts/05_e2e_top15_modules.png)

### 6. Repository Python Test LOC by Issue `#3344` Area
![Repo Test Buckets](snapshots/2026-12-17-baseline/charts/06_repo_test_buckets.png)

---

## Repository Layout

```text
.
├── scripts/
│   ├── analyze_repo_tests.py   # Static audit of local powercontext checkout (LOC, mocks, private refs, CI coupling)
│   ├── collect_snapshot.py     # Collect live CI job timings + Python JUnit XMLs via `gh` -> snapshot.json
│   └── generate_report.py      # Render SVG/PNG charts, report.md (with Mermaid), dashboard.html, and weekly_diff.md
└── snapshots/
    └── 2026-12-17-baseline/
        ├── snapshot.json       # Structured baseline data (Dec 15–17 CI runs + Dec 17 JUnit XML + repo audit)
        ├── report.md           # Full baseline report with tables & copyable GitHub Mermaid blocks
        ├── dashboard.html      # Offline interactive HTML dashboard
        └── charts/             # 2x Retina PNG screenshots + standalone SVG vector charts
```

## Weekly Update Workflow

### 1. Capture a New Weekly Snapshot
Requires authenticated `gh` CLI (`gh auth status`) and optionally a local `powercontext` checkout:

```bash
python3 scripts/collect_snapshot.py \
  --label 2026-12-24-week1 \
  --local-repo /path/to/powercontext \
  --notes "Week 1 after Phase 1 tooling/privacy PRs"
```

You can also pin specific GitHub Actions run IDs:

```bash
python3 scripts/collect_snapshot.py \
  --label 2026-12-24-week1 \
  --master-run-id <MASTER_RUN_ID> \
  --junit-run-id <JUNIT_RUN_ID> \
  --pr-run-id <OPTIONAL_PR_RUN_ID> \
  --local-repo /path/to/powercontext
```

### 2. Generate Charts, Screenshots, Report & Weekly Diff
Zero third-party Python dependencies (pure Python 3.11+ stdlib; `--png-chrome` renders 2x Retina PNG screenshots using local Chrome/Chromium):

```bash
python3 scripts/generate_report.py \
  snapshots/2026-12-24-week1/snapshot.json \
  --baseline snapshots/2026-12-17-baseline/snapshot.json \
  --png-chrome
```

Alternatively, pass `--png` with temporary `matplotlib` via `uv` (`uv run --with matplotlib python scripts/generate_report.py ... --png`).
