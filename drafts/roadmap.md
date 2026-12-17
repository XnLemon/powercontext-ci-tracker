# Working Draft: Issue #3344 Roadmap & Phase 1 Plan (Private Sandbox)

> **Status**: Internal working draft in private tracker repo — **not yet published as an RFC**.
> Iterate freely on target batches, test hypotheses locally, and verify before opening formal RFCs for `@PsiACE`.

---

## North Star (End-State Vision)

Move `oceanbase/powercontext` CI from a monolithic, queue-congested PR gate toward a clean two-tier model:

1. **Fast PR Behavior Gate**:
   - Deterministic, observable-behavior tests covering public HTTP / MCP / SDK / CLI / runtime contracts and core fast regressions.
   - Goal: bring typical green PR wall-clock from **P50 31.6m / P90 99.9m** (and Full-matrix PRs from **P50 74.2m / P90 104.8m**) down to a predictable **~10–15 min** envelope, eliminating the 34–39m Python runner-pool queue tail.
2. **Nightly / Periodic Deep Regression Tier**:
   - Reuses the existing `nightly_suites` pattern in `.github/ci-paths.toml`.
   - Hosts legitimately valuable yet inherently heavy coverage: full historical server migration replays (`test_historical_server_migrations`, `release140`, `full_server_migrations`), full 4-version Python compatibility matrix, heavy multi-process archive/plugin/upgrade recovery, and cross-platform packaging/installation suites.

**Why clean BEFORE splitting PR vs Nightly**:
Moving noisy, ultra-defensive, or abnormally bloated tests straight into Nightly only creates a permanently red Nightly graveyard. Cleaning the suite first directly delivers Issue `#3344` while establishing clean boundaries for Phase 3 tiering.

---

## Phased Roadmap

### Phase 1 (Immediate Focus): Prune Ultra-Defensive Tests & Fix Abnormal Duration Outliers
Pure test-suite and script-test cleanup — no controversial CI architecture changes yet, high immediate ROI:

- **Batch 1 · Collapse Subprocess Cartesian Explosion (`test_automatic_prompt_privacy.py`)**
  - Currently 690 parametrized subprocess + HTTP server cases burning **401s (9.1% of clean passing `unit`)** to re-test the same shared `prompt_privacy` module across 3 hosts.
  - Plan: test 100% of `automatic_prompt_privacy.json` fixtures in-process (<0.5s); keep 2–3 end-to-end subprocess smoke cases per host (capture on/off + redaction forwarding).
- **Batch 2 · Prune Ultra-Defensive CI / Workflow / Script Static-Grep & Hard-Sleep Tests**
  - Target cluster (~16 files / ~6,500 LOC): `test_ci_pipeline.py` (890L, 58.6s, includes `time.sleep(12)`), `test_atomic_memory_migration_shards.py` (`sleep(6)+sleep(8)`), `test_ci_cache.py`, `test_ci_package_cache.py`, `test_ci_runners.py`, `test_e2e_workflow_contract.py`, `test_ci_action_resolution.py`, mirror/buildx/nightly-report script unit tests.
  - Guardrail: preserve `scripts/ci_changes.py` core selection logic and real release-safety gates; remove brittle workflow YAML string locks already covered by `make check` or live CI jobs.
- **Batch 3 · Compress Real-Clock `sleep()` / Retry-Backoff Waits in `unit`**
  - Target single-case unit outliers: `test_service_maintenance.py` (30.0s), `native/test_install_sources.py` (75.4s, 16.9s retry wait), `test_desktop_macos_bundle.py` (16.0s retry wait).
  - Plan: inject short deterministic deadlines / fake clocks instead of waiting 10–30 real seconds in unit tests.
- **Batch 4 · Audit E2E Tail Outliers & `shard 0` Systemic Serial Imbalance (+3.9m P50 across 65 runs)**
  - Inspect `e2e/test_gateway_http1_lifecycle.py` (`test_real_core_uds_staged_shutdown[earlier_request]` = **188s** single case), `e2e/test_worker_logging.py` (**458s**, 46 spawned-worker format permutations), `e2e/test_plugin_archive.py` (**112s** single case), and `serial.xml` (`test_zcode_service_chain` 7-way serial matrix + `test_local_model_persistence_e2e`).
- **Batch 5 · Trim Heavy `test_dashboard*.py` Pseudo-Unit Suites (17 files, 14.8% of passing `unit`)**
  - Audit duplicate coverage across the 17 `test_dashboard*.py` modules and share read-only fixtures where tests only exercise read/render/pagination queries instead of initializing a fresh app + SQLite DB 300 times.

### Phase 2: Enforce `tests/e2e/` Boundaries & Deduplicate Host/CLI Mock Layers
- Move white-box / heavy-mock files (`e2e/test_recall_sufficiency_gate.py` 65 mocks / 25 `._*`, `e2e/test_topic_memory_product_chain.py` 48 mocks / 22 `._*`, etc.) out of `tests/e2e/`.
- Deduplicate mocked host-plugin suites (`codex_plugin/`, `claude_code_plugin/`, `integrations/test_hermes_provider.py`) against real `test_*_service_chain.py` tests.
- De-mock & consolidate fragmented CLI/installer/service suites (`test_system_cli.py` 365 mocks, `test_service.py` 159 mocks, `test_cli.py` 150 mocks).

### Phase 3: PR Fast Gate vs Nightly / Periodic Regression Split (Requires CI RFC)
- Narrow `.github/ci-paths.toml` `full` trigger blast radius (currently **35.1%** of green PRs trigger full 12-job Python matrix).
- Review `needs: [quality, tests]` DAG gate (currently **38/45 jobs** serial-blocked behind `tests`).
- Promote Track C heavy-but-valuable suites (historical migrations, cross-version matrices, heavy install/bundle suites) into Nightly / periodic regression jobs with automated failure triage.

---

## Tracking Links
- Baseline report: [../snapshots/2026-12-17-baseline/report.md](../snapshots/2026-12-17-baseline/report.md)
- Auto-generated file-level triage backlog: [../snapshots/2026-12-17-baseline/triage.md](../snapshots/2026-12-17-baseline/triage.md)
