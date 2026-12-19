# Working Notes: Issue #3344 Roadmap & Concrete Code References

> **Status**: Working reference notes backing [rfcs/0000-test-suite-pruning-and-ci-tiering.md](../rfcs/0000-test-suite-pruning-and-ci-tiering.md).
> Every example below links directly to exact files & line ranges in `oceanbase/powercontext` (`master` baseline) for verification before drafting formal RFCs for `@PsiACE`.

---

## North Star (End-State Vision)

Move `oceanbase/powercontext` CI toward a clean two-tier model:

1. **Fast PR Behavior Gate**: Deterministic, observable-behavior tests covering public HTTP / MCP / SDK / CLI / runtime contracts and core fast regressions. Goal: bring typical green PR wall-clock from **P50 31.6m / P90 99.9m** (Full-matrix PRs **P50 74.2m / P90 104.8m**) down to **~10–15 min** and eliminate the 34–39m Python runner queue P90 tail.
2. **Nightly / Periodic Deep Regression Tier**: Reuses `.github/ci-paths.toml`'s existing `nightly_suites` pattern to run legitimately valuable yet inherently heavy suites (historical migration replays, 4-version Python compatibility matrix, cross-platform packaging/installation, heavy multi-process recovery).

**Order of operations**: Clean ultra-defensive & abnormally slow tests first (Phase 1) → enforce E2E & mock boundaries (Phase 2) → tier PR vs Nightly & decouple CI scheduling (Phase 3).

---

## Phase 0: Baseline Metrics & Stop-the-Bleeding Guardrails

**Goal**: Lock an objective weekly measurement baseline and prevent new PRs from re-introducing the same anti-patterns while cleanup is underway.

- **Baseline tracker**:
  - [snapshots/2026-12-17-baseline/report.md](../snapshots/2026-12-17-baseline/report.md) — Repo-wide PR distribution (`n=75` completed / `n=37` green PRs) + clean passing JUnit (`49696364507`, 0 fail) + static coupling audit.
  - [snapshots/2026-12-17-baseline/triage.md](../snapshots/2026-12-17-baseline/triage.md) — File- and case-level triage backlog across all 781 `test_*.py` files.
- **Concrete review-policy refs**:
  - [`AGENTS.md`](https://github.com/oceanbase/powercontext/blob/master/AGENTS.md) (Testing Guidelines) & [`REVIEW.md`](https://github.com/oceanbase/powercontext/blob/master/REVIEW.md) (`Review test changes`) — land explicit anti-pattern guardrails first to stop backsliding on:
    1. Static file/text/structure mirroring (workflow YAML step order & runner labels, Grafana panel IDs/coordinates/UI labels, TOML/manifest snapshots, documentation prose, per-field OpenAPI descriptions & generated-constant copies)
    2. Subprocess Cartesian matrices (`hosts × full fixture matrix × flags`), real-clock `time.sleep()` / production timeouts, and per-test re-parsing of large specs or full app lifespans
    3. White-box `._*` monkeypatching or harness meta-tests inside `tests/e2e/`

---

## Phase 1 (Immediate Focus): Prune Ultra-Defensive Tests & Fix Abnormal Duration Outliers

**Target**: Pure test/script cleanup without touching top-level CI topology. High ROI, low review friction.
**Exit metrics**: Unit CPU-seconds `-25% ~ -35%`; `e2e shard 0` vs `shard 1` P50 gap `+3.9m → <1m`; CI/script static-grep test LOC `-50%+`.

### Batch 1.1 · Collapse Subprocess Cartesian Explosion (Highest Single-File ROI)
- **Ref**: [`tests/test_automatic_prompt_privacy.py#L37-L130`](https://github.com/oceanbase/powercontext/blob/master/tests/test_automatic_prompt_privacy.py#L37-L130)
  - **What happens**: `@pytest.mark.parametrize("host", HOOKS)` (3 hosts) × 230 fixture/toggle combinations = **690 cases**, each starting a fresh `ThreadingHTTPServer`, calling `shutil.copytree` (for Codex), and cold-spawning a new Python subprocess — even though all 3 hooks share the exact same generated `prompt_privacy.py`.
  - **Measured cost**: **401 CPU-s (9.1% of the entire passing 12,924-case `unit` suite)**; 551 CPU-s on Python 3.12.
  - **Proposed fix**: Run 100% of `automatic_prompt_privacy.json` in-process against `prompt_privacy` (<0.5s); retain 2–3 subprocess smoke cases per host (capture on + credential blocked, capture off + redacted query forwarded, benign prompt allowed). **690 subprocesses → ~9; zero coverage loss.**

### Batch 1.2 · Eliminate Real-Clock `sleep()` & Default Production Timeouts in `unit`
- **Ref 1**: [`tests/test_service_maintenance.py#L514-L547`](https://github.com/oceanbase/powercontext/blob/master/tests/test_service_maintenance.py#L514-L547) (`test_start_rejects_an_external_listener_after_the_managed_launcher_exits`)
  - Uses 100% in-memory fake `adapter` & `probe`, but constructs `ServiceController(adapter, probe=probe, readiness_probe=probe)` without overriding the production readiness timeout → polls in memory for **30.0 real seconds** (#1 slowest single unit case!). Passing a short timeout / fake clock drops it to `<0.1s`.
- **Ref 2**: [`tests/test_ci_pipeline.py#L127-L164`](https://github.com/oceanbase/powercontext/blob/master/tests/test_ci_pipeline.py#L127-L164)
  - Writes a fake fixture calling `time.sleep(12)` inside a unit test to exercise a shell runner timeout (23s across 2 parameter pairs).
- **Ref 3**: [`tests/test_atomic_memory_migration_shards.py#L166-L180`](https://github.com/oceanbase/powercontext/blob/master/tests/test_atomic_memory_migration_shards.py#L166-L180)
  - Injects `time.sleep(6)` in `collectonly` + `time.sleep(8)` in test body = **14.5s + 11.2s** real wall-clock sleep just to test a shard wrapper CLI.
- **Ref 4**: [`tests/native/test_install_sources.py#L555`](https://github.com/oceanbase/powercontext/blob/master/tests/native/test_install_sources.py#L555) (`16.9s` single case / `75.4s` file) & [`tests/test_desktop_macos_bundle.py#L81-L138`](https://github.com/oceanbase/powercontext/blob/master/tests/test_desktop_macos_bundle.py#L81-L138) (duplicates `test_ci_pipeline.py::test_macos_build_retries_only_busy_disk_images` without stubbing `time.sleep`, burning 30+ real seconds across 6 cases).

### Batch 1.3 · Prune Ultra-Defensive Static Mirrors (CI / YAML / OpenAPI / Grafana / Manifest / Docs)
- **Ref 1 (Workflow YAML mirrors)**: [`tests/test_ci_pipeline.py#L366-L891`](https://github.com/oceanbase/powercontext/blob/master/tests/test_ci_pipeline.py#L366-L891), [`tests/test_e2e_workflow_contract.py#L26-L163`](https://github.com/oceanbase/powercontext/blob/master/tests/test_e2e_workflow_contract.py#L26-L163), [`tests/test_oceanbase_ci.py#L240-L451`](https://github.com/oceanbase/powercontext/blob/master/tests/test_oceanbase_ci.py#L240-L451) (210L static timeout arithmetic locks + 2× `pytest --collect-only` subprocesses), plus targeted YAML slices in `test_upgrade_release_gate.py#L536-L586` & `test_ci_cache.py#L338-L386`.
- **Ref 2 (OpenAPI field/description mirror & 31× YAML re-parse)**: [`tests/test_api_contract.py`](https://github.com/oceanbase/powercontext/blob/master/tests/test_api_contract.py) (1,241 LOC, **48.3 CPU-s**, Unit Top 20) — parses `openapi/powercontext.yaml` 31 times per run and mirrors schema properties, English descriptions, and `_generated/operations.py` constants. Cache YAML once per module; keep auth/401/403/503 security invariants, Pydantic `ValidationError` regressions, and `create_app().openapi() == contract`.
- **Ref 3 (Grafana JSON layout/label locks)**: [`tests/test_observability_connect.py#L55-L210`](https://github.com/oceanbase/powercontext/blob/master/tests/test_observability_connect.py#L55-L210) (155L locking panel IDs `[20,100,2]`, `gridPos`, collapsed state, Chinese UI override matchers) & [`tests/test_observability_cli.py#L104-L157`](https://github.com/oceanbase/powercontext/blob/master/tests/test_observability_cli.py#L104-L157) (re-checks static `pc-gateway.json` titles/legends inside a 7× parametrized CLI test). Keep syntax check (`{{.`), datasource rewrite, and secret redaction.
- **Ref 4 (Manifest & docs prose mirrors)**: [`tests/test_integration_manifest.py#L58-L104,#L158-L180`](https://github.com/oceanbase/powercontext/blob/master/tests/test_integration_manifest.py#L158-L180) (hardcoded 12-host `capabilities.toml` dict mirror; keep probes & schema validation), [`tests/builtin/persistence/test_mysql_schema.py#L185-L204`](https://github.com/oceanbase/powercontext/blob/master/tests/builtin/persistence/test_mysql_schema.py#L185-L204) (`re.findall` on `troubleshoot.md`), [`tests/test_release_version.py#L109-L133`](https://github.com/oceanbase/powercontext/blob/master/tests/test_release_version.py#L109-L133) (hardcoded EN/ZH doc prose).
- **Verified keep-list (DO NOT prune)**: `test_knowledge_base_install_docs.py`, `test_agent_install_storage.py`, `test_cli_workbuddy.py#L319`, `test_docker_contract.py`, `test_helm_chart.py`, `test_ci_runners.py`, `test_workflow_actions.py`, `test_ci_changes.py`, `test_ci_docker_release.py`, `test_ci_release_verification.py`, `test_ci_tool_setup.py`, `test_ci_package_cache.py`, `test_ci_python_mirror.py`, `test_ci_node_mirror.py`, `test_scan_e2e_evidence.py`, `test_integration_lifecycle.py`, `test_api_generation.py`.

### Batch 1.4 · Audit `e2e` Tail Outliers & `shard 0` Serial Imbalance (+3.9m P50 across 65 PR runs)
- **Ref 1 (Single 3-minute E2E case)**: [`tests/e2e/test_gateway_http1_lifecycle.py#L506-L580`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_gateway_http1_lifecycle.py#L506-L580)
  - `test_real_core_uds_staged_shutdown[earlier_request]` takes **188.2s** (hardcoded `provider.hold_timeout = 40`, `timeout=32` connection/shutdown waits).
- **Ref 2 (Spawned-worker format matrix)**: [`tests/e2e/test_worker_logging.py#L396-L1050`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_worker_logging.py#L396-L1050)
  - **458 CPU-s** (#2 slowest E2E module): 46 cases repeatedly spawning fresh Python workers across `log_format` (`json`/`console`) and edge-case permutations.
- **Ref 3 (`serial.xml` on `shard 0`)**: [`tests/e2e/test_zcode_service_chain.py#L400`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_zcode_service_chain.py#L400) (7 serial parameterized server+hook runs) + `tests/e2e/test_local_model_persistence_e2e.py` (**49–99s** serial).

### Batch 1.5 · Slim Heavy `test_dashboard*.py` Pseudo-Unit Suites
- **Ref**: [`tests/test_dashboard.py#L48-L63`](https://github.com/oceanbase/powercontext/blob/master/tests/test_dashboard.py#L48-L63) + 16 sibling `tests/test_dashboard_*.py` files
  - **650 CPU-s (14.8% of passing `unit`)**; up to 2,115 CPU-s on 3.12: ~300 tests each spin up a fresh `create_server_app` + SQLite schema init + FastAPI `TestClient` lifespan. Audit duplicates and share read-only fixtures for query/render/pagination checks.

---

## Phase 2: Enforce `tests/e2e/` Boundaries & Deduplicate Host / CLI Mock Layers

**Target**: Make `tests/e2e/` strictly black-box cross-component acceptance, slim over-mocked host/CLI suites, and label Track C heavy suites for Phase 3.
**Exit metrics**: Zero white-box/heavy-mock files left in `tests/e2e/`; mock & private `._*` counts drop `-30%+`.

### 2.1 · Move White-Box & Harness Meta-Tests Out of `tests/e2e/`
- **Ref 1 (White-box runtime monkeypatching inside `e2e/`)**: [`tests/e2e/test_recall_sufficiency_gate.py#L115-L253`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_recall_sufficiency_gate.py#L115-L253) (1,759 LOC, **65 mocks + 25 `._*`**)
  - Directly patches private `ScopedContextApplication._recall_round`, reads `runtime._provider`, and invokes private `application._prepare_build(...)` rather than testing through public boundaries.
- **Ref 2 (Test-harness meta-tests + `MagicMock` inside `e2e/`)**: [`tests/e2e/test_topic_memory_product_chain.py#L108-L222`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_topic_memory_product_chain.py#L108-L222) (608 LOC, **48 mocks + 22 `._*`**)
  - Patches `PowerContextClient` & `Client` with `MagicMock` and unit-tests internal harness validator `harness._validate_codex_search_get_binding(...)`.

### 2.2 · Deduplicate Heavily Mocked Host-Plugin Unit Suites Against Real Service Chains
- **Ref 1**: [`tests/codex_plugin/test_recall.py#L184-L255`](https://github.com/oceanbase/powercontext/blob/master/tests/codex_plugin/test_recall.py#L184-L255) (1,679 LOC, **152 mocks + 42 `._*`**) vs [`tests/e2e/test_codex_host_service_chain.py`](https://github.com/oceanbase/powercontext/blob/master/tests/e2e/test_codex_host_service_chain.py)
  - Monkeypatches 5–6 internal `prompt_flow` functions + `sys.stdout` per test while the real Codex service-chain E2E already exercises the hook end-to-end. Keep only uncovered edge regressions.
- **Ref 2**: `tests/claude_code_plugin/test_hook.py` (1,295 LOC, **104 mocks + 19 `._*`**) vs `tests/e2e/test_claude_code_host_service_chain.py`.
- *Note from inspection*: Check carefully before trimming — e.g., `tests/integrations/test_hermes_provider.py` has 96 `._*` hits mainly inside its own fake client helper (`self._memory_entries`), not production privates, so verify real overlap before cutting.

### 2.3 · De-Mock & Consolidate Fragmented CLI / Installer / Service Suites
- **Ref 1**: [`tests/test_system_cli.py#L66-L174`](https://github.com/oceanbase/powercontext/blob/master/tests/test_system_cli.py#L66-L174) (2,571 LOC, **365 mocks + 27 `._*` + 15 `assert_called`**)
  - Patches internal helpers (`system_cli._prepare_codex_plugin_runtime`, `_codex_path_executable`, `_run_codex_json`, `authorization_cli.*`) per test.
- **Ref 2**: `tests/test_service.py` (2,153 LOC, **159 mocks + 13 `assert_called`**), `tests/test_cli.py` (1,786 LOC, **150 mocks**), `tests/test_setup_remove.py` (1,380 LOC, **134 mocks**).

---

## Phase 3: End-State Tiering — PR Fast Gate vs Nightly / Periodic Regression (CI RFC)

**Target**: Leverage clean Phase 1–2 boundaries + repo-wide PR cohort data to structurally lower PR wall-clock and runner-pool queue spikes.

### 3.1 · Move High-Value Heavy Suites to Path-Gated PR / Nightly Tier (Track C)
- **Ref 1 (Full historical SQLite migration replays inside `unit`)**: [`tests/builtin/persistence/test_historical_server_migrations.py#L96-L324`](https://github.com/oceanbase/powercontext/blob/master/tests/builtin/persistence/test_historical_server_migrations.py#L96-L324) (**244s in 3.11 / 605s in 3.12**, plus `test_release140_server_migrations.py` & `test_full_server_migrations.py`)
  - High regression value — do NOT delete! Instead, run on PRs **only when persistence/migrations/schema paths change**, and run unconditionally in Nightly.
- **Ref 2 (Existing Nightly mechanism to reuse)**: [`.github/ci-paths.toml#L3`](https://github.com/oceanbase/powercontext/blob/master/.github/ci-paths.toml#L3) (`nightly_suites = ["database", "oceanbase_acceptance", "seekdb_lock"]`). Extend the same contract for heavy packaging/bundle/cross-version suites.

### 3.2 · Narrow `.github/ci-paths.toml` `full` Blast Radius
- **Ref**: [`.github/ci-paths.toml#L5-L13`](https://github.com/oceanbase/powercontext/blob/master/.github/ci-paths.toml#L5-L13)
  - Currently **35.1% (13/37)** of green PRs hit `full` (e.g., touching `Makefile`, `master.yml`, `ci-paths.toml`, `tests/conftest.py`, `tests/fixtures/**`), blasting 12 Python pods at once and driving Python runner queue P90 to **34.3–39.0 min** and Full-matrix PR wall-clock P50 to **74.2 min**.
  - Split truly global dependency/runtime changes from routine test-routing or single-fixture edits.

### 3.3 · Decouple `master.yml` Serial DAG Gate (38 / 45 Jobs Blocked on `tests`)
- **Ref**: [`.github/workflows/master.yml#L1788-L1845`](https://github.com/oceanbase/powercontext/blob/master/.github/workflows/master.yml#L1788-L1845) (`gateway-validation`, `pc-mate-validation`, `desktop-validation`, `managed-resource-candidates` all declare `needs: [quality, tests]`)
  - Because of this gate, Stage 3 (24–35m of desktop/gateway/macOS/Windows jobs) cannot even enter the queue until the slowest Python `e2e shard 0` finishes (~26m in Master Run `49548030638`). Allowing orthogonal subsystems to depend only on `quality` collapses the 3-stage serial critical path into 2 overlapping stages.

### 3.4 · Long-Tail Core `tests/builtin/` Governance (Rolling / Ongoing)
- 100k+ LOC across `tests/builtin/` (`runtime`, `persistence`, `artifacts`, `inference`) contains critical concurrency, locking, crash-recovery, and authz invariants. Govern via domain-scoped rolling cleanups paired with module-owner feature work rather than a single disruptive sweep.
