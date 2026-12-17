# PowerContext CI & Test Baseline Report (`2026-12-17-baseline`)

- **Repository**: `oceanbase/powercontext`
- **Tracking Issue**: [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344)
- **Captured At**: `2026-12-17T12:54:28Z`
- **Notes**: Initial baseline before Issue #3344 Phase 1 cleanup (Master run 49548030638 + Dec 17 PR #3347 JUnit run 50048406495)

## 1. Executive Summary

| Metric | Value | Detail |
| --- | ---: | --- |
| Master CI Wall-Clock (Run `49548030638`) | **62.1 min** | 65/92 jobs ran · 411.4m exec + 134.4m queue |
| PR #3347 full-matrix (Run `50048406495`) | **177.5m queue** | vs 115.3m exec across 17 jobs |
| Unit Suite (Py 3.12) | **11,249 CPU-s** | 12,373 cases · 532 modules · Top 20 = 42.1% |
| E2E Suite (Py 3.12) | **11,635 CPU-s** | 2,484 cases · 212 modules · Top 20 = 52.6% |
| Python Test / Src LOC | **1.29x** | 292,608 LOC (781 files) vs 227,645 LOC `src/` |
| Test Coupling Signals | **366 mock / 277 `._*`** | 5,839 mock hits · 1,524 private attr hits |
| `master.yml` DAG Gate | **38/45 jobs** | 206 unique test paths hardcoded in CI/`Makefile` |

## 2. Visual Diagnostics (SVG)

### 00 Dashboard Preview
![00 Dashboard Preview](charts/00_dashboard_preview.png)

### 01 Master Critical Path
![01 Master Critical Path](charts/01_master_critical_path.png)

### 02 Pr Queue Vs Exec
![02 Pr Queue Vs Exec](charts/02_pr_queue_vs_exec.png)

### 03 Unit Thematic Cpu
![03 Unit Thematic Cpu](charts/03_unit_thematic_cpu.png)

### 04 Pareto Concentration
![04 Pareto Concentration](charts/04_pareto_concentration.png)

### 05 E2E Top15 Modules
![05 E2E Top15 Modules](charts/05_e2e_top15_modules.png)

### 06 Repo Test Buckets
![06 Repo Test Buckets](charts/06_repo_test_buckets.png)

## 3. GitHub-Native Mermaid Charts (Copy into RFC / Issue)

```mermaid
xychart-beta horizontal
    title "Unit Suite CPU-Seconds by Domain (Py 3.12, Total 11,249s)"
    x-axis ["Dashboard (in unit)", "Persistence & Migrat", "CLI / Installer / Op", "Other Unit", "Server / HTTP / Obs", "CI / Release / Tooli", "Builtin Other", "Builtin Runtime", "Prompt Privacy Matri", "Host Plugins & Adapt"]
    y-axis "CPU Seconds" 0 --> 2326
    bar [2115, 1748, 1632, 1238, 922, 876, 762, 686, 551, 332]
```

```mermaid
xychart-beta horizontal
    title "E2E Suite Top 10 Slowest Modules (Py 3.12)"
    x-axis ["worker_logging", "applicability_select", "topic_search_authori", "access_control_regre", "gateway_http1_lifecy", "topic_memory_generic", "portable_archive", "context_check_author", "access_ownership_mig", "managed_database_adm"]
    y-axis "CPU Seconds" 0 --> 769
    bar [700, 476, 468, 458, 411, 342, 341, 329, 328, 238]
```

## 4. JUnit XML Breakdown

| XML Artifact | Cases | Skipped | Wall (min) | CPU Sum (s) | Eff. Parallelism |
| --- | ---: | ---: | ---: | ---: | ---: |
| `python-tests-3.12-e2e-0-1/e2e.xml` | 1,265 | 365 | 7.55 | 5,724.2 | 12.63x |
| `python-tests-3.12-e2e-0-1/serial.xml` | 8 | 0 | 3.11 | 177.5 | 0.95x |
| `python-tests-3.12-e2e-1-1/e2e.xml` | 1,211 | 323 | 5.82 | 5,733.6 | 16.41x |
| `python-tests-3.12-unit-0-1/unit.xml` | 12,373 | 421 | 10.12 | 11,249.0 | 18.53x |

### Serial E2E Cases (Shard 0 Bottleneck)

| Test Case | Seconds |
| --- | ---: |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-False-False]` | 9.7s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-False-False-False]` | 9.1s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-True-False-False]` | 10.7s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-False]` | 8.4s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-True]` | 10.8s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[1.2-0-False-False-False-False]` | 12.9s |
| `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-3.5-False-False-False-False]` | 16.9s |
| `e2e.test_local_model_persistence_e2e::test_real_server_model_persistence_generation_embedding_and_migration_gate` | 99.0s |

### Top 20 Slowest Unit Modules

| # | Module | Category | Cases | Avg (s) | CPU-s | Share |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | `builtin.persistence.test_historical_server_migrations` | Persistence & Migrations | 73 | 8.3 | 605.0 | 5.4% |
| 2 | `test_automatic_prompt_privacy` | Prompt Privacy Matrix | 690 | 0.8 | 551.1 | 4.9% |
| 3 | `test_dashboard` | Dashboard (in unit) | 57 | 8.9 | 506.6 | 4.5% |
| 4 | `test_dashboard_artifact_processing` | Dashboard (in unit) | 48 | 6.8 | 326.6 | 2.9% |
| 5 | `builtin.test_native_code` | Builtin Other | 63 | 4.8 | 301.7 | 2.7% |
| 6 | `test_dashboard_profile_handoff` | Dashboard (in unit) | 43 | 6.4 | 275.4 | 2.5% |
| 7 | `test_managed_maintenance_evidence` | CLI / Installer / Ops | 29 | 8.5 | 245.5 | 2.2% |
| 8 | `test_server` | Server / HTTP / Obs | 86 | 2.5 | 214.0 | 1.9% |
| 9 | `test_dashboard_profile_prompts` | Dashboard (in unit) | 34 | 5.6 | 190.8 | 1.7% |
| 10 | `builtin.persistence.test_release140_server_migrations` | Persistence & Migrations | 19 | 8.9 | 169.7 | 1.5% |
| 11 | `test_managed_startup_admission` | CLI / Installer / Ops | 22 | 6.9 | 152.8 | 1.4% |
| 12 | `native.test_install_sources` | CI / Release / Tooling | 39 | 3.9 | 151.9 | 1.4% |
| 13 | `builtin.artifacts.atomic_memory.test_prefixed_extraction` | Builtin Artifacts | 36 | 4.2 | 151.6 | 1.4% |
| 14 | `test_bundle_dependencies` | CI / Release / Tooling | 9 | 15.4 | 138.5 | 1.2% |
| 15 | `builtin.runtime.test_artifact_processing` | Builtin Runtime | 41 | 3.2 | 133.4 | 1.2% |
| 16 | `builtin.portability.test_bundle` | Builtin Other | 58 | 2.2 | 129.6 | 1.1% |
| 17 | `test_ops_database_admission` | CLI / Installer / Ops | 15 | 8.4 | 125.3 | 1.1% |
| 18 | `test_bub_compose_startup` | Offline Eval / Bub | 12 | 10.4 | 124.6 | 1.1% |
| 19 | `test_dashboard_context_capture` | Dashboard (in unit) | 15 | 8.1 | 122.0 | 1.1% |
| 20 | `builtin.persistence.test_full_server_migrations` | Persistence & Migrations | 19 | 6.4 | 121.1 | 1.1% |

### Top 20 Slowest E2E Modules

| # | Module | Category | Cases | Avg (s) | CPU-s | Share |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | `e2e.test_worker_logging` | Logging & Observability | 46 | 15.2 | 700.0 | 6.0% |
| 2 | `e2e.test_applicability_selection` | Topic & Memory Lifecycle | 48 | 9.9 | 475.6 | 4.1% |
| 3 | `e2e.test_topic_search_authorization_snapshot` | Access Control & Authz | 68 | 6.9 | 467.7 | 4.0% |
| 4 | `e2e.test_access_control_regressions` | Access Control & Authz | 65 | 7.0 | 457.6 | 3.9% |
| 5 | `e2e.test_gateway_http1_lifecycle` | Gateway & UDS | 10 | 41.1 | 411.2 | 3.5% |
| 6 | `e2e.test_topic_memory_generic_api` | Topic & Memory Lifecycle | 34 | 10.1 | 341.6 | 2.9% |
| 7 | `e2e.test_portable_archive` | Archive & Managed Ops | 186 | 1.8 | 340.8 | 2.9% |
| 8 | `e2e.test_context_check_authorization` | Access Control & Authz | 50 | 6.6 | 328.9 | 2.8% |
| 9 | `e2e.test_access_ownership_migration` | Access Control & Authz | 45 | 7.3 | 327.6 | 2.8% |
| 10 | `e2e.test_managed_database_admission` | Archive & Managed Ops | 15 | 15.9 | 238.0 | 2.0% |
| 11 | `e2e.test_dashboard_source_consumption` | Dashboard E2E | 41 | 5.8 | 235.6 | 2.0% |
| 12 | `e2e.test_artifact_dreaming` | Topic & Memory Lifecycle | 178 | 1.3 | 225.1 | 1.9% |
| 13 | `e2e.test_source_plugins` | Plugins & Reload | 3 | 70.3 | 210.9 | 1.8% |
| 14 | `e2e.test_plugin_reload` | Plugins & Reload | 4 | 52.6 | 210.6 | 1.8% |
| 15 | `e2e.test_gateway_authentication` | Gateway & UDS | 34 | 6.0 | 205.7 | 1.8% |
| 16 | `e2e.test_plugins` | Plugins & Reload | 5 | 39.8 | 199.1 | 1.7% |
| 17 | `e2e.test_codex_service_chain` | Host Service Chains | 13 | 15.0 | 195.3 | 1.7% |
| 18 | `e2e.test_server_uds` | Gateway & UDS | 8 | 24.3 | 194.2 | 1.7% |
| 19 | `e2e.test_access_control_http` | Access Control & Authz | 18 | 10.6 | 190.0 | 1.6% |
| 20 | `e2e.test_managed_worker_startup` | Archive & Managed Ops | 14 | 11.9 | 166.8 | 1.4% |

## 5. Repository Static Audit (Issue #3344 Buckets)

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

