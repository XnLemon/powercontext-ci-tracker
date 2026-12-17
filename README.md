# PowerContext CI & Test Suite Tracker (`#3344`)

Public tracking repository for [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344) (*Tracking: prune low-value and implementation-coupled tests*).

> **RFC Proposal (Ready for Discussion)**: [rfcs/0000-test-suite-pruning-and-ci-tiering.md](rfcs/0000-test-suite-pruning-and-ci-tiering.md)

Tracks **repo-wide PR CI distributions (P50 / P90 / Max across tiers & job families)**, clean passing JUnit module timings, static test-suite coupling metrics, high-DPI PNG/SVG charts, and weekly before/after diffs for RFC reviews and weekly DM follow-ups.

---

## Latest Fork Pilot Experiment (`exp/3344-phase1-pilot`)

> Full experiment log & Mermaid block: [experiments/2026-12-18-phase1-pilot.md](experiments/2026-12-18-phase1-pilot.md) · Fork branch: [XnLemon/powercontext@exp/3344-phase1-pilot](https://github.com/XnLemon/powercontext/tree/exp/3344-phase1-pilot) (`+56 / -414`, net `-358 LOC`, `0` production code edits)

| Metric | Before | After | Delta |
| --- | ---: | ---: | ---: |
| **Wall-Clock (`pytest -n auto`, 5 files)** | **73.99s** | **14.88s** | **-79.9% (5.0x faster)** |
| **Sum CPU-Seconds** | **501.80s** | **82.64s** | **-83.5% (6.1x less CPU)** |
| **Prompt-Privacy Matrix (`test_automatic_prompt_privacy.py`)** | 408.10s (690c) | **34.22s** (122c) | **-91.6%** (100% of 66 rules kept in-process in `0.15s`) |
| **Service Maintenance (`test_service_maintenance.py`)** | 39.89s (49c) | **9.45s** (49c) | **-76.3%** (0 cases removed; 30.1s sleep → `<0.01s`) |
| **CI Pipeline (`test_ci_pipeline.py`)** | 43.66s (79c) | **22.62s** (62c) | **-48.2%** (`-306 LOC`; +~23s extra saved on Linux CI) |

### Pilot Before vs After: Overall & Per-File CPU-Seconds
![Phase 1 Pilot Overall and Per-File Before vs After](experiments/charts/01_pilot_overall_and_files.png)

### Pilot Before vs After: Top 5 Hotspot Functions Eliminated
![Phase 1 Pilot Top 5 Hotspot Functions Eliminated](experiments/charts/02_pilot_hotspot_functions.png)

---

## Baseline Results (`2026-12-17-baseline`)

> Full tables & copyable GitHub Mermaid blocks: [snapshots/2026-12-17-baseline/report.md](snapshots/2026-12-17-baseline/report.md) · File-level triage backlog: [snapshots/2026-12-17-baseline/triage.md](snapshots/2026-12-17-baseline/triage.md) · RFC proposal: [rfcs/0000-test-suite-pruning-and-ci-tiering.md](rfcs/0000-test-suite-pruning-and-ci-tiering.md) · Offline dashboard: [snapshots/2026-12-17-baseline/dashboard.html](snapshots/2026-12-17-baseline/dashboard.html)

### Key Baseline Numbers

| Metric | Baseline Value | Sample / Scope |
| --- | ---: | --- |
| **Repo-Wide Green PR Wall-Clock** | **P50 31.6m / P90 99.9m** | `n=37` green PR runs (Max 134.2m), window `2026-12-15 16:39 .. 12-17 11:51 UTC` |
| **All Completed PR Runs (pass + fail)** | **P50 20.8m / P90 79.6m** | `n=75` completed PR runs (39 pass / 36 fail) |
| **Full-Matrix PR Share (12 Py jobs)** | **35.1% (13 / 37)** | Wall **P50 74.2m / P90 104.8m** · med 64 jobs · med queue **243.5m** + exec **432.2m** |
| **Scoped Python PR (4 Py jobs)** | **35.1% (13 / 37)** | Wall **P50 34.1m / P90 94.6m** · med 55 jobs · med exec **352.8m** |
| **Docs / Non-Python PR (0 Py jobs)** | **29.7% (11 / 37)** | Wall **P50 18.4m / P90 29.4m** · med 6 jobs |
| **Python Test Job Queue Tail (P90)** | **34.3m – 39.0m** | `tests (unit)` qP90 34.3m · `e2e shard 0` qP90 37.1m · `e2e shard 1` qP90 39.0m |
| **E2E Shard 0 vs Shard 1 Imbalance** | **9.7m vs 5.8m (P50)** | Systemic **+3.9m** slower on shard 0 across `n=65` job executions (serial bottleneck) |
| **Clean Passing JUnit (Run `49696364507`, 0 fail)** | **4,392s Unit / 9,774s E2E** | 12,924 unit cases (560 mods, Top 20 = 42.5%) · 2,486 E2E cases (212 mods, Top 20 = 53.6%) |
| **Master CI Critical Path (Run `49548030638`)** | **62.1 min** | 65/92 jobs · 411.4m exec + 134.4m queue · **38/45 jobs** gated behind `tests` |
| **Python Test / Src LOC** | **1.29x** | 292,608 LOC (781 files) vs 227,645 LOC `src/` · 366 mock files / 277 `._*` files |

### Dashboard Preview
![Dashboard Preview](snapshots/2026-12-17-baseline/charts/00_dashboard_preview.png)

### 1. Repo-Wide PR CI Wall-Clock Distribution (By Trigger Tier)
![Repo-Wide PR Tier Distribution](snapshots/2026-12-17-baseline/charts/01_pr_tier_distribution.png)

### 2. Job Family Execution vs Queue Tail Across 37 Green PRs (P50 & P90)
![Job Family P50 vs P90](snapshots/2026-12-17-baseline/charts/02_pr_job_family_p50_p90.png)

### 3. Master CI Critical Path (3-Stage Serial Gate)
![Master CI Critical Path](snapshots/2026-12-17-baseline/charts/03_master_critical_path.png)

### 4. Unit Suite CPU-Seconds by Domain (Clean Passing Run `49696364507`)
![Unit Suite CPU by Domain](snapshots/2026-12-17-baseline/charts/04_unit_thematic_cpu.png)

### 5. Test Suite CPU Concentration (Pareto Curves)
![Pareto Concentration](snapshots/2026-12-17-baseline/charts/05_pareto_concentration.png)

### 6. E2E Suite Top 15 Slowest Modules (Clean Passing Run `49696364507`)
![E2E Top 15 Slowest Modules](snapshots/2026-12-17-baseline/charts/06_e2e_top15_modules.png)

### 7. Repository Python Test LOC by Issue `#3344` Area
![Repo Test Buckets](snapshots/2026-12-17-baseline/charts/07_repo_test_buckets.png)

---

## Repository Layout

```text
.
├── rfcs/
│   └── 0000-test-suite-pruning-and-ci-tiering.md  # Polished RFC proposal (Discussion-ready, with baseline & pilot charts)
├── drafts/
│   └── roadmap.md              # Working roadmap & exact code refs (Cleanup -> E2E Boundary -> PR/Nightly)
├── experiments/
│   ├── 2026-12-18-phase1-pilot.md  # Fork Phase 1 pilot experiment log & Before/After metrics
│   └── charts/                 # 2x Retina PNG & SVG charts for experiment diffs
├── scripts/
│   ├── analyze_repo_tests.py   # Static audit of local powercontext checkout (LOC, mocks, private refs, CI coupling)
│   ├── audit_candidates.py     # Generate file-level triage backlog (Ultra-defensive / Slow outliers / E2E whitebox / Nightly)
│   ├── collect_snapshot.py     # Collect repo-wide PR cohort stats + master run + clean passing JUnit via `gh`
│   ├── generate_report.py      # Render SVG/PNG charts, report.md (with Mermaid), dashboard.html, and weekly_diff.md
│   └── plot_experiment_diff.py # Render Before vs After SVG/PNG charts from two pytest JUnit XML files
└── snapshots/
    └── 2026-12-17-baseline/
        ├── snapshot.json       # Structured repo-wide PR cohort + passing JUnit + static repo audit
        ├── report.md           # Full baseline report with tables & copyable GitHub Mermaid blocks
        ├── triage.md           # Auto-generated file- and case-level cleanup & nightly triage backlog
        ├── dashboard.html      # Offline interactive HTML dashboard
        └── charts/             # 2x Retina PNG screenshots + standalone SVG vector charts
```

## Weekly Update Workflow

### 1. Capture a New Weekly Snapshot
Requires authenticated `gh` CLI (`gh auth status`) and optionally a local `powercontext` checkout:

```bash
python3 scripts/collect_snapshot.py \
  --label 2026-12-24-week1 \
  --pr-cohort-limit 40 \
  --local-repo /path/to/powercontext \
  --notes "Week 1 after Phase 1 cleanup"
```

### 2. Generate Charts, 2x PNG Screenshots, Report & Weekly Diff
Zero third-party Python dependencies (pure Python 3.11+ stdlib; `--png-chrome` renders crisp 2x PNG screenshots using local Chrome/Chromium):

```bash
python3 scripts/generate_report.py \
  snapshots/2026-12-24-week1/snapshot.json \
  --baseline snapshots/2026-12-17-baseline/snapshot.json \
  --png-chrome
```

### 3. Plot Experiment Before / After JUnit Diffs

```bash
python3 scripts/plot_experiment_diff.py \
  --before before.xml \
  --after after.xml \
  --out-dir experiments/charts \
  --png-chrome
```
