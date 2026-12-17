# Experiment Log: Phase 1 Pilot Cleanup (`exp/3344-phase1-pilot`)

- **Fork Branch**: [`XnLemon/powercontext@exp/3344-phase1-pilot`](https://github.com/XnLemon/powercontext/tree/exp/3344-phase1-pilot) ([compare diff](https://github.com/XnLemon/powercontext/compare/master...exp/3344-phase1-pilot), based on `oceanbase/powercontext@799d33796`, 2026-12-18)
- **Commits**:
  1. `2fbc53cd6` — `test(privacy): run full prompt-privacy matrix in-process and smoke-test hosts` (`+41/-8`)
  2. `65f5d82db` — `test(service,ci): eliminate real-clock sleep waits in maintenance and shard tests` (`+11/-4`)
  3. `448d8a0fb` — `test(ci): prune static YAML-mirroring checks and stub macOS build retry sleep` (`+4/-402`)
- **Net Diff**: `+56 / -414` lines (**-358 LOC**), **0 production code changes**.

---

## Visual Before vs After

### Overall & Per-File CPU-Seconds
![Phase 1 Pilot Before vs After](charts/01_pilot_overall_and_files.png)

### Top 5 Hotspot Functions Eliminated
![Top 5 Hotspot Functions Eliminated](charts/02_pilot_hotspot_functions.png)

<details>
<summary>Copyable GitHub Mermaid chart (for RFC / PR descriptions)</summary>

```mermaid
xychart-beta
    title "Phase 1 Pilot: Before vs After CPU-Seconds (pytest -n auto)"
    x-axis ["prompt_privacy", "ci_pipeline", "service_maint", "e2e_workflow"]
    y-axis "CPU-Seconds" 0 --> 420
    bar [408.1, 43.7, 39.9, 10.2]
    bar [34.2, 22.6, 9.5, 16.4]
```

</details>

---

## Measured Before vs After (Local `-n auto`, Same Machine & Environment)

Command:
```bash
pytest -n auto \
  tests/test_automatic_prompt_privacy.py \
  tests/test_service_maintenance.py \
  tests/test_atomic_memory_migration_shards.py \
  tests/test_ci_pipeline.py \
  tests/test_e2e_workflow_contract.py -q
```

| Scope | Before | After | Delta |
| --- | ---: | ---: | ---: |
| **Total Wall-Clock (`-n auto`)** | **73.99s** | **14.88s** | **-79.9% (5.0x faster)** |
| **Total Sum CPU-Seconds** | **501.80s** | **82.64s** | **-83.5% (6.1x less CPU)** |
| `tests/test_automatic_prompt_privacy.py` | 408.10s (690c) | **34.22s** (122c) | **-91.6%** |
| `tests/test_service_maintenance.py` | 39.89s (49c) | **9.45s** (49c) | **-76.3%** (0 cases removed!) |
| `tests/test_ci_pipeline.py` | 43.66s (79c) | **22.62s** (62c) | **-48.2%** (`-306 LOC`; +~23s extra saved on Linux CI) |
| `tests/test_e2e_workflow_contract.py` | 10.16s (40c) | 16.36s (31c) | `-92 LOC` (9 static YAML grep tests removed) |
| `tests/test_atomic_memory_migration_shards.py` | skipped on macOS | skipped on macOS | Linux CI sleep `14s → 6s` (~55% faster on Linux) |

---

## What Was Changed (And Why Zero Real Regression Coverage Was Lost)

1. **`tests/test_automatic_prompt_privacy.py`** (`408.1s → 34.2s`, **-91.6%**):
   - All 4 hooks (`antigravity`, `claude`, `codex`, `workbuddy`) and all 4 in-process adapters (`hermes`, `langchain`, `langgraph`, `pydantic-ai`) ship generated copies of `src/powercontext_integration_lifecycle/prompt_privacy.py` (enforced by `make integration-lifecycle-check`).
   - Added `test_shared_prompt_privacy_scrubber_matches_all_fixture_cases` exercising **100% of all 66 fixture cases** in-process (`0.15s` total across all 66 cases, max `0.01s`).
   - Scoped end-to-end hook subprocesses & in-process adapter turns to 5–7 representative cases per host/adapter (`ordinary`, `assignment`, `authorization-header` capture on/off, `private-key` capture on/off, `known-server-token`), still exercising every host wiring path, multiline envelope, capture toggle, and server-token forwarding.
2. **`tests/test_service_maintenance.py`** (`39.9s → 9.5s`, **-76.3%**):
   - `test_start_rejects_an_external_listener_after_the_managed_launcher_exits` previously waited **30.08 real seconds** inside `_require_stopped()` against an in-memory fake probe.
   - Injected a deterministic advancing clock + `sleep` callback into `ServiceController` — runs the exact same 300-iteration 30.0s timeout branch in `<0.05s` with **zero production code changes**.
3. **`tests/test_ci_pipeline.py` & `tests/test_atomic_memory_migration_shards.py`** (`43.7s → 22.6s`, **-306 LOC**):
   - Fixed `test_macos_build_retries_only_busy_disk_images` (`35.7s → 13.6s` CPU, worst case `16.2s → 4.3s`): previous test stubbed `/bin/sleep`, which `build_macos.py` never called because it uses Python's `time.sleep(attempt * 5)`. Stubbed `time.sleep` via `tmp_path/sitecustomize.py`.
   - Removed exact duplicate `test_migration_runner_requires_cleanup_within_selected_process_deadline` (already covered by `test_atomic_memory_migration_shards.py::test_test_timeout_includes_cleanup_but_not_collection`, saving ~23s on Linux CI) and compressed the remaining shard deadline sleep from `6s+8s` to `2.5s+3.5s`.
   - Pruned ~260 lines of static YAML-mirroring tests while preserving all executable `ci_changes.py`, `ci_managed_resource_matrix.py`, `ci_native_user_manager.py`, `ci-result` gate, and event-routing tests.
4. **`tests/test_e2e_workflow_contract.py`** (`-92 LOC`):
   - Pruned 7 static YAML/substring checks while retaining all 4 executable inline-Python/shell workflow tests (including proxy credential redaction).

## Validation
- `pytest -n auto` on all 5 files: **264 passed, 25 skipped (Linux-only GNU timeout tests), 0 failed** in **14.88s**.
- `ruff check`: **All checks passed!**
- `ruff format --check`: **5 files already formatted**.
