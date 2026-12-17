# PowerContext CI & Test Baseline Report (`2026-12-17-baseline`)

- **Repository**: `oceanbase/powercontext`
- **Tracking Issue**: [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344)
- **Captured At**: `2026-12-17T13:08:21Z`
- **Notes**: Repo-wide PR cohort baseline (excluding #3347) + clean passing JUnit run + Master run 49548030638

## 1. Executive Summary

| Metric | Value | Detail |
| --- | ---: | --- |
| Repo-Wide Green PR Wall-Clock (`n=37`) | **P50 31.6m / P90 99.9m** | Max 134.2m · Window `2026-12-15T16:39 .. 2026-12-17T11:51` UTC |
| All Completed PR Runs (`n=75`) | **P50 20.8m / P90 79.6m** | 39 pass / 36 fail (latest attempt wall-clock) |
| Full-Matrix PR Frequency | **35.1% (13/37)** | P50 74.2m · P90 104.8m · Med queue 243.5m + exec 432.2m |
| Master CI Wall-Clock (Run `49548030638`) | **62.1 min** | 65/92 jobs ran · 411.4m exec + 134.4m queue |
| Clean Passing Unit JUnit (Run `49696364507`) | **4,392 CPU-s** | 12,924 cases (0 fail) · 560 modules · Top 20 = 42.5% |
| Clean Passing E2E JUnit (Run `49696364507`) | **9,774 CPU-s** | 2,486 cases (0 fail) · 212 modules · Top 20 = 53.6% |
| Python Test / Src LOC | **1.29x** | 292,608 LOC (781 files) vs 227,645 LOC `src/` |
| Test Coupling Signals | **366 mock / 277 `._*`** | 5,839 mock hits · 1,524 private attr hits |
| `master.yml` DAG Gate | **38/45 jobs** | 206 unique test paths hardcoded in CI/`Makefile` |

## 2. Repo-Wide PR CI Distribution

### By CI Trigger Tier (Green PRs)

| PR CI Tier | Count (Share) | Med Jobs | Wall P50 | Wall P90 | Wall Max | Med Queue Sum | Med Exec Sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Docs / Non-Python PR (0 Py jobs) | 11 (29.7%) | 6 | **18.4m** | **29.4m** | 34.0m | 3.2m | 19.0m |
| Scoped Python PR (4 Py jobs) | 13 (35.1%) | 55 | **34.1m** | **94.6m** | 127.1m | 5.8m | 352.8m |
| Full-matrix PR (12 Py jobs) | 13 (35.1%) | 64 | **74.2m** | **104.8m** | 134.2m | 243.5m | 432.2m |

### By Job Family (Across 37 Green PRs)

| Job Family | Samples | Run P50 | Run P90 | Queue P50 | Queue P90 | Total P50 | Total P90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `gateway-validation` | 6 | 15.9m | 19.2m | 0.9m | **8.0m** | 18.3m | **24.1m** |
| `desktop-validation` | 96 | 16.0m | 26.2m | 0.1m | **8.7m** | 16.9m | **32.4m** |
| `windows-unit-portability` | 26 | 15.9m | 17.9m | 0.0m | **0.0m** | 15.9m | **17.9m** |
| `tests (e2e, shard 0)` | 65 | 9.7m | 13.1m | 0.6m | **37.1m** | 13.8m | **46.8m** |
| `managed-resource-candidates` | 132 | 8.8m | 20.2m | 0.1m | **16.8m** | 12.9m | **34.2m** |
| `tests (unit)` | 78 | 9.8m | 13.0m | 0.5m | **34.3m** | 12.5m | **45.6m** |
| `tests (e2e, shard 1)` | 65 | 5.8m | 8.9m | 3.6m | **39.0m** | 10.4m | **43.3m** |
| `check-website` | 32 | 9.2m | 11.2m | 0.4m | **0.5m** | 9.6m | **11.7m** |
| `script-installation` | 75 | 8.2m | 10.6m | 0.0m | **5.4m** | 8.9m | **14.2m** |
| `native-service` | 66 | 5.5m | 10.3m | 0.0m | **5.1m** | 6.6m | **11.1m** |
| `knowledge-base` | 5 | 6.2m | 6.8m | 0.5m | **0.5m** | 6.2m | **7.0m** |
| `harness-validation` | 44 | 4.9m | 6.0m | 0.5m | **1.8m** | 5.2m | **7.1m** |
| `host / package suites` | 358 | 4.0m | 8.1m | 0.5m | **1.7m** | 4.6m | **9.3m** |
| `upgrade-acceptance` | 132 | 3.8m | 4.9m | 0.5m | **1.4m** | 4.1m | **5.9m** |
| `CI preflight` | 37 | 3.2m | 3.7m | 0.5m | **0.6m** | 3.5m | **4.1m** |

## 3. Visual Diagnostics

### 00 Dashboard Preview
![00 Dashboard Preview](charts/00_dashboard_preview.png)

### 01 Pr Tier Distribution
![01 Pr Tier Distribution](charts/01_pr_tier_distribution.png)

### 02 Pr Job Family P50 P90
![02 Pr Job Family P50 P90](charts/02_pr_job_family_p50_p90.png)

### 03 Master Critical Path
![03 Master Critical Path](charts/03_master_critical_path.png)

### 04 Unit Thematic Cpu
![04 Unit Thematic Cpu](charts/04_unit_thematic_cpu.png)

### 05 Pareto Concentration
![05 Pareto Concentration](charts/05_pareto_concentration.png)

### 06 E2E Top15 Modules
![06 E2E Top15 Modules](charts/06_e2e_top15_modules.png)

### 07 Repo Test Buckets
![07 Repo Test Buckets](charts/07_repo_test_buckets.png)

## 4. GitHub-Native Mermaid Charts (Copy into RFC / Issue)

```mermaid
xychart-beta
    title "Repo-Wide Green PR Wall-Clock by Tier (n=37, P50 bar vs P90 line)"
    x-axis ["Docs / Non-Python PR", "Scoped Python PR", "Full-matrix PR"]
    y-axis "Minutes" 0 --> 120
    bar [18.4, 34.1, 74.2]
    line [29.4, 94.6, 104.8]
```

```mermaid
xychart-beta horizontal
    title "Unit Suite CPU-Seconds by Domain (Passing Run 49696364507, unit 3.11 / e2e 3.12)"
    x-axis ["Persistence & Migrat", "Dashboard (in unit)", "CLI / Installer / Op", "CI / Release / Tooli", "Other Unit", "Prompt Privacy Matri", "Builtin Runtime", "Server / HTTP / Obs", "Host Plugins & Adapt", "Builtin Other"]
    y-axis "CPU Seconds" 0 --> 807
    bar [702, 650, 520, 434, 411, 401, 355, 332, 197, 181]
```

```mermaid
xychart-beta horizontal
    title "E2E Suite Top 10 Slowest Modules (Passing Run 49696364507)"
    x-axis ["applicability_select", "worker_logging", "portable_archive", "access_control_regre", "context_check_author", "gateway_http1_lifecy", "access_ownership_mig", "topic_search_authori", "dashboard_source_con", "topic_memory_generic"]
    y-axis "CPU Seconds" 0 --> 529
    bar [461, 458, 434, 417, 352, 337, 305, 302, 256, 217]
```

## 5. Clean Passing JUnit XML Breakdown (Run `49696364507`)

| XML Artifact | Cases | Skipped | Failed | Wall (min) | CPU Sum (s) | Eff. Parallelism |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `python-tests-3.11-unit-0-1/unit.xml` | 12,924 | 381 | 0 | 5.11 | 4,391.8 | 14.32x |
| `python-tests-3.12-e2e-0-1/e2e.xml` | 1,267 | 365 | 0 | 5.17 | 3,166.2 | 10.20x |
| `python-tests-3.12-e2e-0-1/serial.xml` | 8 | 0 | 0 | 1.91 | 108.1 | 0.94x |
| `python-tests-3.12-e2e-1-1/e2e.xml` | 1,211 | 322 | 0 | 5.82 | 6,499.9 | 18.62x |

### Serial E2E Cases (Shard 0 Bottleneck)

| Test Case | Seconds |
| --- | ---: |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-False-False]` | 7.2s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-False-False-False]` | 7.5s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-True-False-False]` | 8.3s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-False]` | 6.6s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-True]` | 7.3s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[1.2-0-False-False-False-False]` | 8.1s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-3.5-False-False-False-False]` | 13.8s |
| `e2e.test_local_model_persistence_e2e::test_real_server_model_persistence_generation_embedding_and_migration_gate` | 49.3s |

### Top 20 Slowest Unit Modules

| # | Module | Category | Cases | Avg (s) | CPU-s | Share |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | `test_automatic_prompt_privacy` | Prompt Privacy Matrix | 690 | 0.6 | 400.7 | 9.1% |
| 2 | `builtin.persistence.test_historical_server_migrations` | Persistence & Migrations | 65 | 3.8 | 244.2 | 5.6% |
| 3 | `test_dashboard` | Dashboard (in unit) | 57 | 2.4 | 137.9 | 3.1% |
| 4 | `test_dashboard_profile_handoff` | Dashboard (in unit) | 43 | 2.5 | 106.0 | 2.4% |
| 5 | `test_dashboard_artifact_processing` | Dashboard (in unit) | 48 | 1.8 | 86.3 | 2.0% |
| 6 | `test_dashboard_profile_prompts` | Dashboard (in unit) | 34 | 2.3 | 77.5 | 1.8% |
| 7 | `native.test_install_sources` | CI / Release / Tooling | 39 | 1.9 | 75.4 | 1.7% |
| 8 | `test_bundle_dependencies` | CI / Release / Tooling | 9 | 7.7 | 69.4 | 1.6% |
| 9 | `test_managed_maintenance_evidence` | CLI / Installer / Ops | 29 | 2.1 | 61.6 | 1.4% |
| 10 | `builtin.runtime.test_artifact_processing` | Builtin Runtime | 38 | 1.6 | 61.6 | 1.4% |
| 11 | `test_server` | Server / HTTP / Obs | 86 | 0.7 | 61.3 | 1.4% |
| 12 | `test_ci_pipeline` | CI / Release / Tooling | 79 | 0.7 | 58.6 | 1.3% |
| 13 | `builtin.persistence.test_release140_server_migrations` | Persistence & Migrations | 19 | 3.0 | 56.6 | 1.3% |
| 14 | `builtin.artifacts.atomic_memory.test_prefixed_extraction` | Builtin Artifacts | 36 | 1.5 | 55.5 | 1.3% |
| 15 | `test_bub_compose_startup` | Offline Eval / Bub | 12 | 4.6 | 55.2 | 1.3% |
| 16 | `builtin.test_native_code` | Builtin Other | 63 | 0.9 | 54.2 | 1.2% |
| 17 | `builtin.portability.test_bundle` | Builtin Other | 58 | 0.9 | 54.1 | 1.2% |
| 18 | `test_server_logging` | Server / HTTP / Obs | 52 | 1.0 | 50.8 | 1.2% |
| 19 | `test_service_maintenance` | CLI / Installer / Ops | 49 | 1.0 | 50.0 | 1.1% |
| 20 | `test_api_contract` | CLI / Installer / Ops | 62 | 0.8 | 48.3 | 1.1% |

### Top 20 Slowest E2E Modules

| # | Module | Category | Cases | Avg (s) | CPU-s | Share |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | `e2e.test_applicability_selection` | Topic & Memory Lifecycle | 48 | 9.6 | 460.5 | 4.7% |
| 2 | `e2e.test_worker_logging` | Logging & Observability | 46 | 9.9 | 457.9 | 4.7% |
| 3 | `e2e.test_portable_archive` | Archive & Managed Ops | 186 | 2.3 | 434.4 | 4.4% |
| 4 | `e2e.test_access_control_regressions` | Access Control & Authz | 65 | 6.4 | 416.7 | 4.3% |
| 5 | `e2e.test_context_check_authorization` | Access Control & Authz | 50 | 7.0 | 351.7 | 3.6% |
| 6 | `e2e.test_gateway_http1_lifecycle` | Gateway & UDS | 10 | 33.7 | 337.2 | 3.5% |
| 7 | `e2e.test_access_ownership_migration` | Access Control & Authz | 45 | 6.8 | 304.9 | 3.1% |
| 8 | `e2e.test_topic_search_authorization_snapshot` | Access Control & Authz | 68 | 4.5 | 302.4 | 3.1% |
| 9 | `e2e.test_dashboard_source_consumption` | Dashboard E2E | 43 | 5.9 | 255.5 | 2.6% |
| 10 | `e2e.test_topic_memory_generic_api` | Topic & Memory Lifecycle | 34 | 6.4 | 216.6 | 2.2% |
| 11 | `e2e.test_access_control_http` | Access Control & Authz | 18 | 11.5 | 207.1 | 2.1% |
| 12 | `e2e.test_managed_database_admission` | Archive & Managed Ops | 15 | 13.2 | 198.3 | 2.0% |
| 13 | `e2e.test_gateway_authentication` | Gateway & UDS | 34 | 5.5 | 188.4 | 1.9% |
| 14 | `e2e.test_artifact_dreaming` | Topic & Memory Lifecycle | 178 | 1.0 | 182.1 | 1.9% |
| 15 | `e2e.test_codex_service_chain` | Host Service Chains | 13 | 13.7 | 177.8 | 1.8% |
| 16 | `e2e.test_dashboard_topic_processing` | Topic & Memory Lifecycle | 22 | 7.1 | 156.6 | 1.6% |
| 17 | `e2e.test_source_plugins` | Plugins & Reload | 3 | 51.8 | 155.4 | 1.6% |
| 18 | `e2e.test_owner_recovery_http` | Other E2E | 22 | 6.7 | 146.6 | 1.5% |
| 19 | `e2e.test_plugin_reload` | Plugins & Reload | 4 | 36.4 | 145.6 | 1.5% |
| 20 | `e2e.test_atomic_memory_prepare_lifecycle` | Other E2E | 18 | 7.7 | 139.3 | 1.4% |

## 6. Repository Static Audit (Issue #3344 Buckets)

| Bucket | Files | LOC | Test Functions |
| --- | ---: | ---: | ---: |
| `1A_offline_eval` | 31 | 11,699 | 319 |
| `1B_ci_tooling_scripts` | 25 | 8,664 | 321 |
| `1C_release_packaging_guidance` | 18 | 6,040 | 175 |
| `2A_host_plugins_adapters` | 34 | 15,320 | 433 |
| `2B_cli_installer_service` | 71 | 34,936 | 1,142 |
| `3A_server_bg_obs` | 49 | 15,872 | 423 |
| `3B_core_builtin_kb` | 229 | 81,655 | 2,213 |
| `3B_core_other` | 96 | 29,053 | 795 |
| `3C_e2e` | 228 | 89,369 | 1,058 |

