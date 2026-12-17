# Issue #3344 Automated Test Triage Backlog (`2026-12-17-baseline`)

> Generated from static scan of `tests/` + clean passing CI JUnit timings (Run `49696364507`, 0 fail).
> This is an automated working triage list in [XnLemon/powercontext-ci-tracker](https://github.com/XnLemon/powercontext-ci-tracker) to guide Phase 1–3 cleanup and PR/Nightly tiering.

## Triage Summary

| Track | Candidate Files | Primary Action | Target Phase |
| --- | ---: | --- | --- |
| **A1 · CI / YAML / Docs static grep & script wrappers** | 28 | Prune redundant YAML/text locks & hard-sleep script tests | Phase 1 |
| **A2 · White-box / mock-heavy tests inside `tests/e2e/`** | 24 | Demote out of `e2e/` or deduplicate against real chains | Phase 1–2 |
| **A3 · Heavy mock / `._*` / `assert_called` coupling (non-E2E)** | 38 | Deduplicate against E2E / de-mock to observable outcomes | Phase 2 |
| **B1 · Abnormal duration outliers in `unit`** | 43 | Collapse Cartesian subprocesses, kill real `sleep()`, share read-only fixtures | Phase 1 |
| **B2 · Long-tail & serial bottleneck in `e2e`** | 22 | Shrink hardcoded timeouts, trim format matrices, rebalance `shard 0` | Phase 1–2 |
| **C · High-value heavy suites (Future Nightly candidates)** | 43 | Keep coverage intact; candidate for Phase 3 Nightly / periodic tier | Phase 3 |

## Track B1: Abnormal Duration Outliers in `unit` (Highest Immediate CI ROI)

Targets burning excessive CPU-seconds or blocking on real wall-clock `sleep()` inside the `unit` suite.

| File | JUnit CPU-s | Cases | Avg (s) | LOC | Subproc | Sleep (max) | Mocks / `._*` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `tests/builtin/inference/test_subscription_models.py` | **0.0s** | 0 | 0.0 | 395 | 0 | 2 (300.0s) | 21 / 2 |
| `tests/builtin/test_code_publication.py` | **0.0s** | 0 | 0.0 | 549 | 2 | 1 (120.0s) | 6 / 1 |
| `tests/test_automatic_prompt_privacy.py` | **400.7s** | 690 | 0.6 | 214 | 1 | 0 | 6 / 0 |
| `tests/builtin/runtime/test_artifact_processing.py` | **61.6s** | 38 | 1.6 | 890 | 0 | 10 (60.0s) | 25 / 38 |
| `tests/test_oceanbase_ci.py` | **23.4s** | 42 | 0.6 | 451 | 3 | 3 (60.0s) | 8 / 0 |
| `tests/builtin/runtime/test_extraction_diagnostics.py` | **0.0s** | 0 | 0.0 | 196 | 0 | 3 (60.0s) | 0 / 1 |
| `tests/test_native_command.py` | **0.0s** | 0 | 0.0 | 294 | 6 | 7 (60.0s) | 8 / 2 |
| `tests/test_seekdb_test_runner.py` | **0.0s** | 0 | 0.0 | 60 | 1 | 1 (60.0s) | 0 / 0 |
| `tests/test_upgrade_release_gate.py` | **0.0s** | 0 | 0.0 | 1531 | 6 | 7 (60.0s) | 59 / 4 |
| `tests/builtin/persistence/test_historical_server_migrations.py` | **244.2s** | 65 | 3.8 | 755 | 0 | 0 | 2 / 0 |
| `tests/test_dashboard_artifact_processing.py` | **86.3s** | 48 | 1.8 | 847 | 0 | 1 (30.0s) | 20 / 0 |
| `tests/builtin/test_native_code.py` | **54.2s** | 63 | 0.9 | 1196 | 4 | 3 (30.0s) | 14 / 1 |
| `tests/test_ops_database_admission.py` | **47.2s** | 15 | 3.1 | 206 | 1 | 2 (30.0s) | 8 / 2 |
| `tests/test_atomic_memory_migration_shards.py` | **36.7s** | 25 | 1.5 | 264 | 3 | 3 (30.0s) | 2 / 0 |
| `tests/evaluation/chaos/test_runner.py` | **0.0s** | 0 | 0.0 | 274 | 4 | 1 (30.0s) | 0 / 1 |
| `tests/test_ci_python_mirror.py` | **0.0s** | 0 | 0.0 | 359 | 4 | 2 (30.0s) | 0 / 0 |
| `tests/test_opencode_cli.py` | **0.0s** | 0 | 0.0 | 667 | 2 | 2 (30.0s) | 59 / 4 |
| `tests/test_dashboard.py` | **137.9s** | 57 | 2.4 | 1541 | 0 | 0 | 13 / 6 |
| `tests/test_ci_pipeline.py` | **58.6s** | 79 | 0.7 | 890 | 11 | 1 (12.0s) | 6 / 0 |
| `tests/test_dashboard_profile_handoff.py` | **106.0s** | 43 | 2.5 | 1149 | 0 | 0 | 2 / 12 |
| `tests/test_dashboard_profile_prompts.py` | **77.5s** | 34 | 2.3 | 1947 | 0 | 0 | 18 / 36 |
| `tests/native/test_install_sources.py` | **75.4s** | 39 | 1.9 | 578 | 5 | 0 | 0 / 0 |
| `tests/test_process_inventory_metrics.py` | **0.0s** | 0 | 0.0 | 74 | 1 | 1 (15.0s) | 0 / 0 |
| `tests/test_bundle_dependencies.py` | **69.4s** | 9 | 7.7 | 240 | 7 | 0 | 0 / 0 |
| `tests/test_managed_maintenance_evidence.py` | **61.6s** | 29 | 2.1 | 223 | 0 | 0 | 3 / 1 |

### Slowest Single `unit` Test Cases (Passing Run)

| Seconds | Test Case |
| ---: | --- |
| **30.0s** | `test_service_maintenance::test_start_rejects_an_external_listener_after_the_managed_launcher_exits` |
| **16.9s** | `native.test_install_sources::test_bootstrap_recovers_after_transient_download_failure[tls-timeout]` |
| **16.6s** | `builtin.portability.test_bundle::test_restore_keeps_large_bundle_payloads_out_of_process_memory` |
| **16.0s** | `test_desktop_macos_bundle::test_macos_packaging_recovery[persistent]` |
| **15.7s** | `test_ci_pipeline::test_macos_build_retries_only_busy_disk_images[failures4-17-3]` |
| **14.5s** | `test_atomic_memory_migration_shards::test_test_timeout_includes_cleanup_but_not_collection[15-True]` |
| **12.5s** | `test_ci_pipeline::test_migration_runner_requires_cleanup_within_selected_process_deadline[25-True]` |
| **11.8s** | `builtin.runtime.test_processing_scheduler::test_retry_residency_budget_serves_healthy_suffix_after_large_failure_population` |
| **11.5s** | `test_registered_source_maintenance_cli::test_release140_compatibility_commands_preserve_source_and_share_full_upgrade[True-False]` |
| **11.2s** | `test_atomic_memory_migration_shards::test_test_timeout_includes_cleanup_but_not_collection[5-False]` |
| **10.9s** | `test_bundle_dependencies::test_locked_source_build_installs_offline_with_derived_wheel_hash[bundle1]` |
| **10.7s** | `test_bundle_dependencies::test_locked_source_build_installs_offline_with_derived_wheel_hash[bundle2]` |
| **10.6s** | `test_bundle_dependencies::test_locked_source_build_installs_offline_with_derived_wheel_hash[bundle0]` |
| **10.3s** | `test_bub_compose_startup::test_oceanbase_compose_does_not_start_server_after_migration_failure[verify]` |
| **10.3s** | `test_ci_pipeline::test_migration_runner_requires_cleanup_within_selected_process_deadline[10-False]` |

## Track A1: Ultra-Defensive CI / Workflow / Docs Static-Grep & Script Tests

Tests asserting workflow YAML text, docs prose, or straightforward CI/shard/mirror wrapper scripts.

| File | LOC | YAML/Doc refs | Subproc | Max Sleep | JUnit CPU-s |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tests/test_api_contract.py` | 1241 | 29 | 1 | 0.0s | 48.3s |
| `tests/test_upgrade_release_gate.py` | 1531 | 17 | 6 | 60.0s | 0.0s |
| `tests/test_ci_pipeline.py` | 890 | 4 | 11 | 12.0s | 58.6s |
| `tests/test_ci_changes.py` | 689 | 40 | 4 | 0.0s | 0.0s |
| `tests/test_cli_minimax.py` | 993 | 11 | 0 | 0.0s | 26.5s |
| `tests/test_oceanbase_ci.py` | 451 | 13 | 3 | 60.0s | 23.4s |
| `tests/test_ci_cache.py` | 841 | 4 | 17 | 0.0s | 0.0s |
| `tests/test_ci_package_cache.py` | 598 | 0 | 0 | 0.0s | 31.1s |
| `tests/test_observability_cli.py` | 714 | 6 | 10 | 0.0s | 0.0s |
| `tests/test_integration_manifest.py` | 645 | 5 | 0 | 0.0s | 0.0s |
| `tests/test_release_version.py` | 226 | 24 | 1 | 0.0s | 0.0s |
| `tests/test_ci_runners.py` | 442 | 12 | 1 | 0.0s | 0.0s |
| `tests/test_observability_connect.py` | 494 | 7 | 0 | 0.0s | 0.0s |
| `tests/test_atomic_memory_migration_shards.py` | 264 | 0 | 3 | 30.0s | 36.7s |
| `tests/test_e2e_workflow_contract.py` | 341 | 12 | 5 | 0.0s | 0.0s |
| `tests/test_ci_action_resolution.py` | 286 | 11 | 5 | 0.0s | 0.0s |
| `tests/test_ci_release_verification.py` | 312 | 4 | 1 | 0.0s | 0.0s |
| `tests/test_ci_python_mirror.py` | 359 | 0 | 4 | 30.0s | 0.0s |
| `tests/test_helm_chart.py` | 230 | 6 | 1 | 0.0s | 0.0s |
| `tests/test_ci_pytest_diagnostics.py` | 340 | 0 | 0 | 0.0s | 0.0s |
| `tests/test_ci_node_mirror.py` | 312 | 0 | 2 | 0.0s | 0.0s |
| `tests/test_ci_tool_setup.py` | 218 | 1 | 2 | 0.0s | 0.0s |
| `tests/test_ci_nightly_report.py` | 173 | 2 | 0 | 0.0s | 0.0s |
| `tests/test_ci_buildx.py` | 189 | 1 | 1 | 0.0s | 0.0s |
| `tests/test_ci_ubuntu_packages.py` | 194 | 0 | 0 | 0.0s | 0.0s |
| `tests/test_check_atomic_memory_migration_shards.py` | 177 | 0 | 1 | 0.0s | 0.0s |
| `tests/test_ci_installation_roles.py` | 151 | 0 | 3 | 0.0s | 0.0s |
| `tests/test_ci_shard_collection.py` | 76 | 0 | 0 | 0.0s | 0.0s |

## Track B2: Long-Tail & Serial Outliers in `e2e`

Slowest E2E modules driving `e2e shard 0` (+3.9m systemic lag) and tail wall-clock latency.

| File | JUnit CPU-s | Cases | Avg (s) | LOC | Subproc | Sleep (max) | Mocks / `._*` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `tests/e2e/test_applicability_selection.py` | **460.5s** | 48 | 9.6 | 935 | 3 | 0 | 4 / 2 |
| `tests/e2e/test_worker_logging.py` | **457.9s** | 46 | 9.9 | 1143 | 2 | 13 (60.0s) | 9 / 0 |
| `tests/e2e/test_portable_archive.py` | **434.4s** | 186 | 2.3 | 2654 | 0 | 0 | 8 / 0 |
| `tests/e2e/test_access_control_regressions.py` | **416.7s** | 65 | 6.4 | 2252 | 0 | 0 | 18 / 10 |
| `tests/e2e/test_context_check_authorization.py` | **351.7s** | 50 | 7.0 | 520 | 0 | 0 | 0 / 0 |
| `tests/e2e/test_gateway_http1_lifecycle.py` | **337.2s** | 10 | 33.7 | 608 | 2 | 4 (0.1s) | 0 / 1 |
| `tests/e2e/test_access_ownership_migration.py` | **304.9s** | 45 | 6.8 | 1592 | 0 | 0 | 11 / 5 |
| `tests/e2e/test_topic_search_authorization_snapshot.py` | **302.4s** | 68 | 4.5 | 542 | 0 | 0 | 2 / 10 |
| `tests/e2e/test_dashboard_source_consumption.py` | **255.5s** | 43 | 5.9 | 703 | 0 | 1 (6.0s) | 18 / 6 |
| `tests/e2e/test_topic_memory_generic_api.py` | **216.6s** | 34 | 6.4 | 1042 | 0 | 2 (0.1s) | 10 / 0 |
| `tests/e2e/test_access_control_http.py` | **207.1s** | 18 | 11.5 | 1031 | 0 | 1 (0.0s) | 2 / 0 |
| `tests/e2e/test_managed_database_admission.py` | **198.3s** | 15 | 13.2 | 310 | 0 | 0 | 4 / 1 |
| `tests/e2e/test_gateway_authentication.py` | **188.4s** | 34 | 5.5 | 286 | 3 | 1 (0.1s) | 0 / 0 |
| `tests/e2e/test_artifact_dreaming.py` | **182.1s** | 178 | 1.0 | 3465 | 0 | 3 (0.2s) | 17 / 27 |
| `tests/e2e/test_codex_service_chain.py` | **177.8s** | 13 | 13.7 | 813 | 6 | 1 (20.0s) | 2 / 1 |
| `tests/e2e/test_dashboard_topic_processing.py` | **156.6s** | 22 | 7.1 | 583 | 0 | 0 | 17 / 0 |
| `tests/e2e/test_source_plugins.py` | **155.4s** | 3 | 51.8 | 595 | 0 | 0 | 13 / 0 |
| `tests/e2e/test_owner_recovery_http.py` | **146.6s** | 22 | 6.7 | 770 | 0 | 1 (0.1s) | 6 / 0 |
| `tests/e2e/test_plugin_reload.py` | **145.6s** | 4 | 36.4 | 473 | 0 | 5 (30.0s) | 0 / 0 |
| `tests/e2e/test_atomic_memory_prepare_lifecycle.py` | **139.3s** | 18 | 7.7 | 340 | 0 | 0 | 14 / 4 |
| `tests/e2e/test_atomic_memory_search_authorization_snapshot.py` | **137.9s** | 40 | 3.5 | 447 | 0 | 0 | 6 / 2 |
| `tests/e2e/test_observability.py` | **131.0s** | 18 | 7.3 | 1611 | 0 | 0 | 19 / 16 |

### Slowest Single `e2e` Test Cases & `serial.xml` Bottleneck

| Seconds | Type | Test Case |
| ---: | --- | --- |
| **7.2s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-False-False]` |
| **7.5s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-False-False-False]` |
| **8.3s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-True-True-False-False]` |
| **6.6s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-False]` |
| **7.3s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-0-False-False-True-True]` |
| **8.1s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[1.2-0-False-False-False-False]` |
| **13.8s** | `serial` | `e2e.test_zcode_service_chain::test_zcode_source_is_processed_and_recalled_in_a_new_session[0-3.5-False-False-False-False]` |
| **49.3s** | `serial` | `e2e.test_local_model_persistence_e2e::test_real_server_model_persistence_generation_embedding_and_migration_gate` |
| **188.2s** | `parallel` | `e2e.test_gateway_http1_lifecycle::test_real_core_uds_staged_shutdown[earlier_request]` |
| **111.6s** | `parallel` | `e2e.test_plugin_archive::test_cli_restores_plugin_history_and_custom_sources_without_running_plugins` |
| **77.3s** | `parallel` | `e2e.test_source_plugins::test_server_and_device_runners_collect_assigned_targets` |
| **61.6s** | `parallel` | `e2e.test_plugin_reload::test_each_host_startup_phase_has_its_own_time_limit` |
| **58.9s** | `parallel` | `e2e.test_managed_database_admission::test_start_restart_and_program_repair_retain_exact_memory_and_configuration` |
| **58.1s** | `parallel` | `e2e.test_plugin_storage::test_plugin_storage_is_shared_by_host_and_workers_and_survives_a_restart[sqlite]` |
| **52.0s** | `parallel` | `e2e.test_plugin_change_evidence::test_a_background_write_does_not_revise_a_draft_forgotten_after_it_was_read` |
| **49.3s** | `parallel` | `e2e.test_local_model_persistence_e2e::test_real_server_model_persistence_generation_embedding_and_migration_gate` |
| **43.0s** | `parallel` | `e2e.test_source_plugins::test_device_runner_keeps_its_name_and_a_failing_plugin_does_not_stop_the_others` |
| **38.8s** | `parallel` | `e2e.test_artifact_supervisor_real::test_supervisor_acceptance_retrieves_scope_owned_topics` |

## Track A2: White-Box / Mock-Heavy Files Inside `tests/e2e/`

`tests/e2e/` should remain cross-component black-box acceptance. These files show heavy mocking or private attribute access.

| File | LOC | Mocks | Private `._*` | `assert_called` | JUnit CPU-s |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tests/e2e/test_recall_sufficiency_gate.py` | 1759 | 65 | 25 | 0 | 0.0s |
| `tests/e2e/test_topic_memory_product_chain.py` | 608 | 48 | 22 | 0 | 0.0s |
| `tests/e2e/test_artifact_dreaming.py` | 3465 | 17 | 27 | 0 | 182.1s |
| `tests/e2e/test_observability.py` | 1611 | 19 | 16 | 0 | 131.0s |
| `tests/e2e/test_candidate_review.py` | 477 | 2 | 22 | 0 | 0.0s |
| `tests/e2e/test_local_model_persistence_e2e.py` | 570 | 2 | 21 | 0 | 0.0s |
| `tests/e2e/test_access_control_regressions.py` | 2252 | 18 | 10 | 0 | 416.7s |
| `tests/e2e/test_kimi_code_gateway_chain.py` | 460 | 2 | 18 | 0 | 0.0s |
| `tests/e2e/test_openclaw_service_chain.py` | 596 | 0 | 19 | 0 | 0.0s |
| `tests/e2e/real_experience_skill/test_memory_routing.py` | 347 | 0 | 15 | 0 | 0.0s |
| `tests/e2e/test_dashboard_source_consumption.py` | 703 | 18 | 6 | 0 | 255.5s |
| `tests/e2e/test_atomic_memory_reconciliation_retry.py` | 691 | 24 | 0 | 0 | 0.0s |
| `tests/e2e/test_context_text_assembly.py` | 687 | 19 | 2 | 0 | 117.4s |
| `tests/e2e/test_atomic_memory_prepare_lifecycle.py` | 340 | 14 | 4 | 0 | 139.3s |
| `tests/e2e/test_reference_observability_stack.py` | 557 | 12 | 5 | 0 | 0.0s |
| `tests/e2e/test_topic_search_authorization_snapshot.py` | 542 | 2 | 10 | 0 | 302.4s |
| `tests/e2e/test_access_ownership_migration.py` | 1592 | 11 | 5 | 0 | 304.9s |
| `tests/e2e/test_atomic_memory_temporal_retention.py` | 370 | 18 | 0 | 0 | 0.0s |
| `tests/e2e/test_dashboard_topic_processing.py` | 583 | 17 | 0 | 0 | 156.6s |
| `tests/e2e/test_minimax_host.py` | 649 | 12 | 1 | 0 | 0.0s |
| `tests/e2e/test_worker_otlp.py` | 509 | 14 | 0 | 0 | 0.0s |
| `tests/e2e/test_source_plugins.py` | 595 | 13 | 0 | 0 | 155.4s |
| `tests/e2e/test_background_startup_admission.py` | 111 | 10 | 1 | 0 | 0.0s |
| `tests/e2e/test_topic_memory_generic_api.py` | 1042 | 10 | 0 | 0 | 216.6s |

## Track A3: Heavy Mock / Private-Symbol Coupling (Non-E2E)

Primary Phase 2 candidates for deduplication against real service-chain tests and de-mocking.

| File | LOC | Mocks | Private `._*` | `assert_called` | JUnit CPU-s |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tests/test_system_cli.py` | 2571 | 365 | 27 | 11 | 0.0s |
| `tests/integrations/test_hermes_provider.py` | 2436 | 56 | 96 | 0 | 0.0s |
| `tests/codex_plugin/test_recall.py` | 1679 | 152 | 42 | 0 | 26.6s |
| `tests/test_service.py` | 2153 | 159 | 11 | 11 | 0.0s |
| `tests/test_cli.py` | 1786 | 150 | 17 | 6 | 0.0s |
| `tests/test_setup_remove.py` | 1380 | 134 | 5 | 0 | 0.0s |
| `tests/claude_code_plugin/test_hook.py` | 1295 | 104 | 19 | 0 | 0.0s |
| `tests/test_server.py` | 1469 | 125 | 4 | 0 | 61.3s |
| `tests/codex_plugin/test_scope_binding.py` | 788 | 91 | 12 | 0 | 0.0s |
| `tests/builtin/runtime/test_artifact_processing.py` | 890 | 25 | 38 | 2 | 61.6s |
| `tests/codex_plugin/test_bootstrap.py` | 669 | 84 | 6 | 0 | 0.0s |
| `tests/builtin/runtime/test_topic_memory_processing.py` | 3467 | 2 | 46 | 0 | 30.4s |
| `tests/claude_code_plugin/test_bootstrap.py` | 649 | 79 | 6 | 0 | 0.0s |
| `tests/test_dashboard_profile_prompts.py` | 1947 | 18 | 36 | 0 | 77.5s |
| `tests/test_setup_transport.py` | 558 | 79 | 3 | 0 | 0.0s |
| `tests/builtin/persistence/test_database_migration_connections.py` | 805 | 48 | 17 | 0 | 0.0s |
| `tests/test_locomo_plus_runner.py` | 1715 | 70 | 6 | 0 | 0.0s |
| `tests/test_desktop_linux_installed.py` | 565 | 71 | 4 | 0 | 0.0s |
| `tests/test_cli_zcode.py` | 489 | 76 | 1 | 0 | 0.0s |
| `tests/workbuddy_plugin/test_hook.py` | 741 | 76 | 1 | 0 | 0.0s |
| `tests/test_dsh_transport.py` | 1244 | 77 | 0 | 0 | 0.0s |
| `tests/test_observability_cli.py` | 714 | 73 | 2 | 0 | 0.0s |
| `tests/claude_code_plugin/test_statusline.py` | 688 | 57 | 8 | 0 | 0.0s |
| `tests/builtin/inference/test_pydantic_ai.py` | 1825 | 0 | 36 | 0 | 0.0s |
| `tests/test_openclaw_cli.py` | 785 | 72 | 0 | 0 | 0.0s |

## Track C: High-Value Heavy Suites (Phase 3 Nightly / Periodic Candidates)

Do NOT blindly prune: these protect migrations, upgrades, packaging, or cross-backend guarantees, making them ideal candidates for Nightly/periodic execution after Phase 1–2 cleanup.

| File | JUnit CPU-s | Cases | Avg (s) | LOC | Subproc | Sleep (max) | Mocks / `._*` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `tests/e2e/test_portable_archive.py` | **434.4s** | 186 | 2.3 | 2654 | 0 | 0 | 8 / 0 |
| `tests/builtin/persistence/test_historical_server_migrations.py` | **244.2s** | 65 | 3.8 | 755 | 0 | 0 | 2 / 0 |
| `tests/builtin/test_native_code.py` | **54.2s** | 63 | 0.9 | 1196 | 4 | 3 (30.0s) | 14 / 1 |
| `tests/test_upgrade_release_gate.py` | **0.0s** | 0 | 0.0 | 1531 | 6 | 7 (60.0s) | 59 / 4 |
| `tests/native/test_install_sources.py` | **75.4s** | 39 | 1.9 | 578 | 5 | 0 | 0 / 0 |
| `tests/builtin/persistence/test_release140_server_migrations.py` | **56.6s** | 19 | 3.0 | 387 | 0 | 0 | 0 / 0 |
| `tests/test_bundle_dependencies.py` | **69.4s** | 9 | 7.7 | 240 | 7 | 0 | 0 / 0 |
| `tests/builtin/persistence/test_full_server_migrations.py` | **41.9s** | 19 | 2.2 | 360 | 0 | 0 | 2 / 1 |
| `tests/e2e/test_native_code_seekdb.py` | **0.0s** | 0 | 0.0 | 694 | 3 | 3 (0.1s) | 8 / 5 |
| `tests/test_oceanbase_ci.py` | **23.4s** | 42 | 0.6 | 451 | 3 | 3 (60.0s) | 8 / 0 |
| `tests/test_desktop_macos_bundle.py` | **32.9s** | 12 | 2.7 | 227 | 6 | 0 | 0 / 0 |
| `tests/e2e/real_experience_skill/test_context_text_assembly.py` | **0.0s** | 0 | 0.0 | 524 | 5 | 0 | 0 / 2 |
| `tests/e2e/real_experience_skill/test_access_control.py` | **0.0s** | 0 | 0.0 | 508 | 0 | 0 | 0 / 0 |
| `tests/e2e/real_experience_skill/test_native_code.py` | **0.0s** | 0 | 0.0 | 495 | 3 | 0 | 0 / 2 |
| `tests/builtin/persistence/test_oceanbase_profile.py` | **0.0s** | 0 | 0.0 | 441 | 0 | 0 | 21 / 8 |
| `tests/builtin/persistence/test_oceanbase_migration_lock.py` | **0.0s** | 0 | 0.0 | 412 | 1 | 1 (0.0s) | 3 / 0 |
| `tests/builtin/persistence/test_topic_memory_oceanbase.py` | **0.0s** | 0 | 0.0 | 372 | 0 | 0 | 11 / 0 |
| `tests/e2e/real_experience_skill/test_memory_routing.py` | **0.0s** | 0 | 0.0 | 347 | 1 | 0 | 0 / 15 |
| `tests/builtin/persistence/test_seekdb_profile.py` | **0.0s** | 0 | 0.0 | 322 | 0 | 4 (0.0s) | 19 / 4 |
| `tests/builtin/test_native_code_multilanguage.py` | **0.0s** | 0 | 0.0 | 308 | 1 | 0 | 0 / 0 |
| `tests/e2e/real_experience_skill/test_profile_context_assembly.py` | **0.0s** | 0 | 0.0 | 281 | 0 | 0 | 0 / 2 |
| `tests/builtin/persistence/test_oceanbase_atomic_memory_fts.py` | **0.0s** | 0 | 0.0 | 253 | 0 | 0 | 5 / 1 |
| `tests/e2e/test_server_metrics_oceanbase.py` | **0.0s** | 0 | 0.0 | 250 | 3 | 1 (0.1s) | 0 / 0 |
| `tests/e2e/test_real_experience_skill_harness.py` | **0.0s** | 0 | 0.0 | 231 | 0 | 1 (0.0s) | 5 / 2 |
| `tests/test_config_wizard_seekdb.py` | **0.0s** | 0 | 0.0 | 217 | 0 | 0 | 10 / 2 |
| `tests/native/test_oceanbase_engine_recovery.py` | **0.0s** | 0 | 0.0 | 211 | 3 | 2 (1.0s) | 0 / 0 |
| `tests/e2e/test_seekdb_restart_recovery.py` | **0.0s** | 0 | 0.0 | 192 | 0 | 0 | 2 / 2 |
| `tests/test_seekdb_migration_probe.py` | **0.0s** | 0 | 0.0 | 185 | 7 | 0 | 16 / 2 |
| `tests/test_upgrade_publication.py` | **0.0s** | 0 | 0.0 | 182 | 1 | 0 | 12 / 0 |
| `tests/e2e/test_real_experience_skill_persistence.py` | **0.0s** | 0 | 0.0 | 174 | 0 | 0 | 0 / 7 |

