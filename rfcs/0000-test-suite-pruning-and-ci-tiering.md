- Proposal Name: `test_suite_pruning_and_ci_tiering`
- Start Date: 2026-12-18
- RFC PR: 待创建（先于 GitHub Discussion 收集维护者共识，达成一致后再按 `docs/{en,zh}/rfcs/` 双语规范提交）
- Tracking Issue: [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344)

# Summary

本提案围绕 [oceanbase/powercontext#3344](https://github.com/oceanbase/powercontext/issues/3344)（*Tracking: prune low-value and implementation-coupled tests*），提出一套**数据驱动、分阶段落地**的测试套件清理与 CI 分层治理路线，最终将仓库 CI 收敛为清晰的两层模型：

1. **PR 快速行为门禁（Fast PR Behavior Gate）**：保留确定性、面向外部可观测行为的核心契约与回归测试，将普通绿 PR 的端到端耗时从当前 **P50 31.6m / P90 99.9m**（Full-matrix PR **P50 74.2m / P90 104.8m**）压降至 **~10–15 min**，消除 Python runner 池 34–39m 的排队尾延迟。
2. **Nightly / 周期深度回归（Nightly Deep Regression）**：复用 `.github/ci-paths.toml` 现有的 `nightly_suites` 机制，承接高价值但天然重型的套件（全版本历史 SQLite 迁移回放、4 版本 Python 全矩阵、跨平台打包与长时恢复等），PR 仅在命中敏感路径时按需触发。

为了先拿确定性最高、评审摩擦最低的收益，实施顺序为：**Phase 1 先清理极防御性测试与异常耗时尖刺** → **Phase 2 校准 `tests/e2e/` 黑盒边界与重 Mock 冗余** → **Phase 3 推进 PR / Nightly 分层与 CI DAG 解耦**。我们已在公开跟踪仓库 [XnLemon/powercontext-ci-tracker](https://github.com/XnLemon/powercontext-ci-tracker) 建立可复现的基线采集工具链，并在个人 fork 分支 [`exp/3344-phase1-pilot`](https://github.com/XnLemon/powercontext/tree/exp/3344-phase1-pilot) 完成了首批 5 个文件的清理试点（**0 行生产代码改动、零覆盖损失，本地 `pytest -n auto` 墙钟耗时 73.99s → 14.88s，下降 79.9%；总 CPU-s 下降 83.5%**）。

> 本文是设计提案，不代表已发布行为或既定合并计划；各阶段均拆分为独立小 PR 推进，并按周向维护者同步量化前后对比。

---

# Motivation

## 1. 全库 PR CI 基线现状：高尾延迟与高频全矩阵触发

基于 `2026-12-15 16:39 UTC .. 2026-12-17 11:51 UTC` 窗口内 **75 个已完结 PR 运行（含 37 个全绿 PR）**、主干推送运行 [`49548030638`](https://github.com/oceanbase/powercontext/actions/runs/49548030638)、以及 0 失败完整 JUnit 产物运行 [`49696364507`](https://github.com/oceanbase/powercontext/actions/runs/49696364507) 的实测基线（完整报表与原始 JSON 见 [2026-12-17-baseline/report.md](https://github.com/XnLemon/powercontext-ci-tracker/blob/main/snapshots/2026-12-17-baseline/report.md)）：

| 基线指标 | 实测值 | 样本与说明 |
| --- | ---: | --- |
| **全库全绿 PR 端到端耗时** | **P50 31.6m / P90 99.9m** | `n=37` 全绿 PR（Max `134.2m`）；全量 75 个已完结 PR 为 P50 `20.8m` / P90 `79.6m` |
| **Full-matrix PR（12 个 Python 任务）占比** | **35.1% (13 / 37)** | 墙钟 **P50 74.2m / P90 104.8m** · 中位 64 jobs · 中位总排队 **243.5m** + 总执行 **432.2m** |
| **Scoped Python PR（4 个 Python 任务）占比** | **35.1% (13 / 37)** | 墙钟 **P50 34.1m / P90 94.6m** · 中位 55 jobs · 中位总执行 **352.8m** |
| **Docs / 非 Python PR（0 Python 任务）** | **29.7% (11 / 37)** | 墙钟 **P50 18.4m / P90 29.4m** · 中位 6 jobs |
| **Python 测试池排队尾延迟（P90）** | **34.3m – 39.0m** | `unit` qP90 `34.3m` · `e2e shard 0` qP90 `37.1m` · `e2e shard 1` qP90 `39.0m` |
| **E2E 分片系统性偏斜（`shard 0` vs `shard 1`）** | **9.7m vs 5.8m (P50)** | 跨 `n=65` 次任务执行，`shard 0` 稳定慢 **+3.9m**（受 `serial.xml` 串行瓶颈拖累） |
| **0 失败 JUnit 耗时（Run `49696364507`）** | **4,392s Unit / 9,774s E2E** | 12,924 unit cases（560 模块，Top 20 占 **42.5%**）· 2,486 E2E cases（212 模块，Top 20 占 **53.6%**） |
| **主干 CI 关键路径（Run `49548030638`）** | **62.1 min** | 65/92 jobs · `411.4m` 执行 + `134.4m` 排队 · **38/45 jobs** 串行阻塞在 `tests` 之后 |
| **Python 测试 / 源码规模与耦合度** | **1.29x LOC** | `292,608` LOC（781 文件）vs `227,645` LOC `src/` · `366` 个文件含 mock / `277` 个文件访问 `._*` 私有符号 |

![Repo-Wide PR CI Wall-Clock Distribution by Trigger Tier](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/01_pr_tier_distribution.png)

![Job Family Execution vs Queue Tail Across 37 Green PRs](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/02_pr_job_family_p50_p90.png)

## 2. 测试耗时呈显著二八分布：少数反模式吞噬大量算力

对 `49696364507` 的全绿 JUnit XML 做模块级拆解可以看到，耗时高度集中在极少数文件与反模式上：

![Unit Suite CPU-Seconds by Domain](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/04_unit_thematic_cpu.png)

![Test Suite CPU Concentration Pareto Curves](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/05_pareto_concentration.png)

<details>
<summary>展开查看更多基线诊断图（E2E Top 15 慢模块 & 全库测试代码规模分布）</summary>

![E2E Top 15 Slowest Modules](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/06_e2e_top15_modules.png)

![Repository Python Test LOC by Issue 3344 Area](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/07_repo_test_buckets.png)

</details>

## 3. 四类需要优先解决的根因

1. **子进程笛卡尔积爆炸**：例如 `tests/test_automatic_prompt_privacy.py` 对同一套由 `make integration-lifecycle` 生成的共享脱敏规则，跨多个宿主重复冷启动 `ThreadingHTTPServer` + Python 子进程，单文件消耗 **401 CPU-s**，占全部 12,924 个 `unit` 用例总算力的 **9.1%**。
2. **单元测试里的真实时钟等待与默认生产超时**：部分 `unit` 用例对纯内存 fake 对象沿用 30s 生产就绪超时，或在 fixture 中硬编码 `time.sleep(6..12)` / 未拦截子进程内 `time.sleep(attempt * 5)`，造成单个用例空等 **12–30 秒**。
3. **极防御性静态镜像测试**：除部分 CI / workflow / docs 单元测试通过 `read_text()` 或加载 `master.yml` 锁死步骤索引、runner 标签名、环境变量字符串和文档正文格式外，还存在多处跨领域静态镜像——例如 `tests/test_api_contract.py` 在 31 个用例中重复 `yaml.safe_load` 解析整份 OpenAPI 并逐字段/逐英文 `description` 镜像 schema 与自动生成常量（单文件 **48.3 CPU-s**），`tests/test_observability_connect.py` 用 155 行硬锁 Grafana JSON 的 panel ID / `gridPos` 坐标 / 中文 UI override 名称，`tests/test_integration_manifest.py` 逐宿主镜像 `capabilities.toml` 字典。这类测试不验证运行时行为，却在常规重构、调布局或改文案时高频误报。
4. **E2E 边界混杂 + CI 拓扑放大排队效应**：`tests/e2e/` 中混入了数十个重 mock / 直接调用私有方法（`._*`）的白盒文件；同时超过三分之一的绿 PR 命中 `.github/ci-paths.toml` 的 `full` 规则，单 PR 瞬间拉起 12 个 Python pod，叠加 `master.yml` 上 **38/45** 个后续任务串行等待 `tests` 完成，直接把 PR 排队 P90 推高到近 40 分钟。

---

# Guide-level explanation

## 1. 测试保留、改写与清理的判定口径

本提案遵循 `AGENTS.md` 中的 Testing Guidelines，不以“删用例数量”为目标，而是以**“是否保护独特且外部可观测的契约/回归”**为唯一标准：

| 处置类别 | 判定标准 | 典型动作 |
| --- | --- | --- |
| **保留（Keep）** | 验证公开 HTTP / MCP / SDK / CLI / Runtime / Gateway 行为契约；保护并发、锁、权限、崩溃恢复或历史真实 Bug 回归 | 保持用例；若本身重型（如历史全版本迁移回放），Phase 3 迁入路径门控 + Nightly，**不删覆盖** |
| **改写 / 压缩（Refactor）** | 覆盖目标有价值，但测试手段导致耗时异常（子进程笛卡尔积、真实 `sleep()`、每用例重建整套 FastAPI + SQLite lifespan） | 将“全量纯逻辑规则验证”沉入进程内毫秒级单测 + 保留每宿主最小端到端冒烟；注入假时钟/短超时；只读查询复用共享 fixture |
| **清理（Prune）** | 锁死实现细节而非可观测行为：静态镜像 YAML 步骤/标签文本、Grafana 面板 ID/坐标/UI 文案、OpenAPI 逐字段 `description` 与生成常量副本、TOML 字典镜像、正则抓取文档段落、重复拷贝的相同回归用例、已被真实 E2E 链路覆盖且深度耦合 `._*` 的纯 mock 镜像 | 直接删除或收敛为最小语义不变量；**严格保留**安全/漂移门控（如生成物新鲜度、Action SHA pin、runner 路由、可执行文档命令检查） |

## 2. 终态两层 CI 分工（目标模型）

- **PR 快速行为门禁**：
  - 覆盖范围：核心 `unit` 行为回归 + 精简后的真黑盒 `e2e` 烟测与契约测试 + 变更路径命中的专项套件。
  - 体验预期：绝大多数 PR 在 **10–15 分钟** 内获得确定性反馈，不再因为改一个脚本或测试 fixture 就拉起 12 个 Python 矩阵任务并排队 35+ 分钟。
- **Nightly / 周期深度回归**：
  - 覆盖范围：复用 `.github/ci-paths.toml` 现有 `nightly_suites` 体系，承载历史 SQLite 全版本迁移回放、4 版本 Python（3.11–3.14）全量兼容性矩阵、跨平台安装包/恢复验证、长时多进程异常恢复等。
  - 触发策略：Nightly 无条件全量执行；PR 仅在修改持久化迁移、依赖锁、安装器等敏感路径时按需触发。

## 3. Fork 试点实测效果（Phase 1 PoC）

在提交正式拆分 PR 之前，我们基于最新 `oceanbase/powercontext@799d33796` 在个人 fork 分支 [`XnLemon/powercontext@exp/3344-phase1-pilot`](https://github.com/XnLemon/powercontext/tree/exp/3344-phase1-pilot)（[查看完整 diff](https://github.com/XnLemon/powercontext/compare/master...exp/3344-phase1-pilot)）对 Phase 1 首批 5 个热点文件做了真实验证（**3 个独立 commit，净减 `-358 LOC`（`+56 / -414`），0 行生产代码修改**）：

- **总墙钟耗时（`pytest -n auto`）**：**73.99s → 14.88s（-79.9%，5.0× 加速）**
- **总 CPU-Seconds**：**501.80s → 82.64s（-83.5%，6.1× 算力下降）**
- **覆盖零损失**：
  - `test_automatic_prompt_privacy.py`（`408.1s → 34.2s`，**-91.6%**）：新增 `test_shared_prompt_privacy_scrubber_matches_all_fixture_cases`，**0.15s** 进程内跑完 `automatic_prompt_privacy.json` 全部 **66 条规则**；同时保留全部 4 个宿主（`antigravity` / `claude` / `codex` / `workbuddy`）与 4 个进程内适配器的代表性端到端冒烟（覆盖普通文本、赋值密钥、Header 开关、私钥多行信封、已知服务端 token）。
  - `test_service_maintenance.py`（`39.9s → 9.5s`，**-76.3%**）：**49/49 用例一个未删**，通过向 `ServiceController` 注入确定性推进假时钟，使 `test_start_rejects_an_external_listener_after_the_managed_launcher_exits` 走完完全相同的 300 次 / 30.0s 超时路径，耗时从 **30.08s 降至 0.00s**。
  - `test_ci_pipeline.py` & `test_e2e_workflow_contract.py` & `test_atomic_memory_migration_shards.py`（`-398 LOC`，CPU `-48.2%` 且 Linux CI 额外再省 ~23s）：修正 `test_macos_build_retries_only_busy_disk_images` 误 stub `/bin/sleep` 却未拦截 Python `time.sleep(attempt * 5)` 的问题（单 case 峰值 `16.2s → 4.3s`），删去重复的 `sleep(12)` 超时用例与静态 YAML 文本镜像测试，同时完整保留所有可执行脚本与发布门控测试。

![Phase 1 Pilot Before vs After Overall and Per-File](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/experiments/charts/01_pilot_overall_and_files.png)

![Phase 1 Pilot Top 5 Hotspot Functions Eliminated](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/experiments/charts/02_pilot_hotspot_functions.png)

> 完整实验记录与校验结果见 [experiments/2026-12-18-phase1-pilot.md](https://github.com/XnLemon/powercontext-ci-tracker/blob/main/experiments/2026-12-18-phase1-pilot.md)。其中 `test_atomic_memory_migration_shards.py` 依赖 Linux GNU `timeout`，在 macOS 本地跳过，其 14s→6s 的真实加速效果将在正式 PR 的 Linux CI 上实测验证。

---

# Reference-level explanation

整体工作拆为 4 个阶段，每个阶段有清晰的源码范围、退出指标和独立评审边界。

## Phase 0：度量基线与防回流护栏（优先落地）

- **公开量化基线**：维护于 [XnLemon/powercontext-ci-tracker](https://github.com/XnLemon/powercontext-ci-tracker)，包含全库 PR 分档分布脚本（`collect_snapshot.py`）、自动 6 轨分拣清单（`audit_candidates.py` → [triage.md](https://github.com/XnLemon/powercontext-ci-tracker/blob/main/snapshots/2026-12-17-baseline/triage.md)）与实验前后对比绘图脚本（`plot_experiment_diff.py`）。
- **防回流规则落地（对齐 `AGENTS.md` & `REVIEW.md`）**：先以独立轻量文档 PR 补齐 `AGENTS.md`（*Testing Guidelines*）与 `REVIEW.md`（新增 *Review test changes* 章节），第一时间拦住增量回流：
  1. 禁止将受控文件镜像为静态文本/结构断言（workflow YAML 步骤顺序与 runner 标签、Grafana panel ID/坐标/UI 文案、TOML/manifest 字典镜像、文档正文原句、OpenAPI 逐字段 `description` 与生成常量副本）；
  2. 要求 `unit` 保持快速且确定性：共享纯逻辑在进程内全量覆盖，子进程/多宿主仅跑代表性冒烟；注入假时钟或短超时替代真实 `sleep()` 与生产超时；大规格配置/只读 app fixture 跨用例复用而非逐测试重建或重复解析；
  3. 明确 `tests/e2e/` 仅走公共边界，禁止放入 `._*` 白盒 monkeypatch、重 mock 镜像或测试框架自测；
  4. 明确区分**必须保留的静态漂移与安全门控**（生成物新鲜度、Action 40 位 SHA pin、runner 路由校验、权限/401/403/503 覆盖、可执行文档片段检查）与脆弱文本锁，在 Review 中统一使用 `Test hygiene (non-blocking)` 标签分级处理。

## Phase 1（当前主攻）：清理极防御性测试与异常耗时尖刺

**范围约束**：纯测试层改动，**不修改顶层 CI 拓扑与生产逻辑**，按主题拆分为独立小 PR 依次提交。

| Batch | 目标与代表性源码位置（`master@d05047e5c`） | 现状实测开销 | 改造 / 清理策略 |
| --- | --- | --- | --- |
| **1.1** | **拆解子进程笛卡尔积**<br>[`tests/test_automatic_prompt_privacy.py#L37-L150`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_automatic_prompt_privacy.py#L37-L150) | `401 CPU-s`（`unit` 9.1%，690 cases） | 纯函数全量覆盖 66 条规则（`0.15s`）+ 每宿主/适配器 5–7 条代表性冒烟（已在 fork 验证 **-91.6%**） |
| **1.2** | **消除 `unit` 真时钟 `sleep()`、默认超时与重试测试重叠**<br>[`tests/test_service_maintenance.py#L514-L547`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_service_maintenance.py#L514-L547)<br>[`tests/test_ci_pipeline.py#L63-L165`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_ci_pipeline.py#L63-L165)<br>[`tests/test_desktop_macos_bundle.py#L81-L138`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_desktop_macos_bundle.py#L81-L138)（与 `test_ci_pipeline.py` 重叠测试 `build_macos.py` 重试且未 stub `time.sleep`，6 用例空睡 30+ 秒）<br>[`tests/test_atomic_memory_migration_shards.py#L166-L185`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_atomic_memory_migration_shards.py#L166-L185)<br>[`tests/native/test_install_sources.py`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/native/test_install_sources.py) | 单 case 空等 `12s–30s`；文件合计 `230+ CPU-s` | 注入推进式假时钟 / `sitecustomize` stub 重试 sleep / 去重 `build_macos.py` 重试与重复超时测试 / 缩短测试专用超时阈值 |
| **1.3a** | **裁剪 CI / Workflow 静态 YAML 镜像**<br>[`tests/test_ci_pipeline.py#L366-L891`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_ci_pipeline.py#L366-L891)<br>[`tests/test_e2e_workflow_contract.py#L26-L163`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_e2e_workflow_contract.py#L26-L163)<br>[`tests/test_oceanbase_ci.py#L240-L451`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_oceanbase_ci.py#L240-L451)（210L 静态 timeout 公式锁 + 两次 `pytest --collect-only` 子进程）<br>局部静态锁：[`tests/test_upgrade_release_gate.py#L536-L586`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_upgrade_release_gate.py#L536-L586)、[`tests/test_ci_cache.py#L338-L386`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_ci_cache.py#L338-L386) | 合计 ~700+ LOC 静态 YAML 镜像；`CI / Release / Tooling` 占 `434 CPU-s` | 删去步骤顺序、runner 标签、`if` 字符串与静态超时算术镜像；**保留**各文件内的可执行脚本、进程超时、发布门控与凭据脱敏测试 |
| **1.3b** | **裁剪 OpenAPI / Grafana / Manifest / 文档静态镜像**<br>[`tests/test_api_contract.py`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_api_contract.py)（1,241L / **48.3 CPU-s**：31 次重复 `yaml.safe_load` + 逐字段/`description` 文案/22 路径全集/生成常量镜像）<br>[`tests/test_observability_connect.py#L55-L210`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_observability_connect.py#L55-L210) & [`tests/test_observability_cli.py#L104-L157`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_observability_cli.py#L104-L157)（Grafana panel ID/`gridPos`/中文 UI 文案锁，后者在 7 次参数化中重复跑 7 遍）<br>[`tests/test_integration_manifest.py#L58-L104,#L158-L180`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_integration_manifest.py#L158-L180)（12 宿主 `capabilities.toml` 字典镜像）<br>[`tests/builtin/persistence/test_mysql_schema.py#L185-L204`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/builtin/persistence/test_mysql_schema.py#L185-L204)、[`tests/test_release_version.py#L109-L133`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_release_version.py#L109-L133) | `test_api_contract` 单文件 `48.3s`；Grafana/Manifest/文档硬锁合计 400+ LOC | `test_api_contract` 模块级缓存 OpenAPI 解析并仅保留安全边界（401/403/503/Bearer）、Pydantic 回归与 `openapi() == contract`；Grafana 仅留语法/datasource 改写/不泄漏；Manifest 仅留漂移探针与 schema 校验；文档去掉固定原句与正则层数锁 |
| **1.4** | **治理 `e2e` 尾部长刺与 `shard 0` 串行偏斜**<br>[`tests/e2e/test_gateway_http1_lifecycle.py#L506-L580`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/e2e/test_gateway_http1_lifecycle.py#L506-L580)<br>[`tests/e2e/test_worker_logging.py`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/e2e/test_worker_logging.py)<br>`serial.xml`：`test_zcode_service_chain.py` + `test_local_model_persistence_e2e.py` | 单 case `188.2s`；`worker_logging` `458 CPU-s`；`shard 0` 稳定慢 `+3.9m` | 缩短测试专用 hold/shutdown 超时；压缩子进程日志格式笛卡尔矩阵；审视 `serial` 标记必要性并重平衡分片 |
| **1.5** | **瘦身 `tests/test_dashboard*.py` 伪单测**<br>[`tests/test_dashboard.py`](https://github.com/oceanbase/powercontext/blob/d05047e5c/tests/test_dashboard.py) 及 16 个同族文件 | `650 CPU-s`（`unit` 14.8%） | 合并重复路由渲染断言；对只读查询/分页/导出场景共享模块级 `TestClient` + 已初始化 SQLite fixture |

**逐文件源码复核后明确保留的安全/契约测试（不列入清理范围）**：
- 可执行文档回归：`test_knowledge_base_install_docs.py`、`test_agent_install_storage.py`、`test_cli_workbuddy.py#L319`（实际通过 `bash` / `CliRunner` 执行文档片段）；
- 容器与部署真实契约：`test_docker_contract.py`（实测 `HTTPServer` `HEALTHCHECK`）、`test_helm_chart.py`（实测 `helm template` + `ServerSettings` 安全约束）；
- CI 路由/供应链/发布/缓存与脱敏核心工具：`test_ci_runners.py`、`test_workflow_actions.py`、`test_ci_changes.py`、`test_ci_docker_release.py`、`test_ci_release_verification.py`、`test_ci_tool_setup.py`、`test_ci_package_cache.py`、`test_ci_python_mirror.py`、`test_ci_node_mirror.py`、`test_scan_e2e_evidence.py`；
- 生成物防漂移契约：`test_integration_lifecycle.py`、`test_api_generation.py`。

**Phase 1 量化退出指标**：
- `unit` 套件总 CPU-s 下降 **25% – 35%**；
- `e2e shard 0` 与 `shard 1` 的执行时间 P50 差值从 **+3.9m 压至 <1m**；
- CI / 脚本静态文本锁测试代码量下降 **50%+**。

## Phase 2：校准 `tests/e2e/` 边界与去重重 Mock 宿主/CLI 套件

**目标**：让 `tests/e2e/` 回归纯粹的跨组件黑盒验收定位，并清理与真实链路重复的高耦合 mock 单测。

- **2.1 迁出 `tests/e2e/` 中的白盒 monkeypatch 与测试框架自测**：
  - [`tests/e2e/test_recall_sufficiency_gate.py#L109-L254`](https://github.com/oceanbase/powercontext/blob/799d33796/tests/e2e/test_recall_sufficiency_gate.py#L109-L254)（1,767 LOC，65 处 mock + 25 处 `._*`，直接 patch 私有 `ScopedContextApplication._recall_round` 与调用 `_prepare_build`）→ 下沉为核心行为单测或改写为公共 API 黑盒验收。
  - [`tests/e2e/test_topic_memory_product_chain.py#L108-L222`](https://github.com/oceanbase/powercontext/blob/799d33796/tests/e2e/test_topic_memory_product_chain.py#L108-L222)（608 LOC，48 处 mock + 22 处 `._*`，包含对测试 harness 内部方法 `_validate_codex_search_get_binding` 的 `MagicMock` 单测）→ 剥离 harness 元测试。
- **2.2 对照真实 service-chain E2E 去重宿主插件单测**：
  - [`tests/codex_plugin/test_recall.py#L213-L265`](https://github.com/oceanbase/powercontext/blob/799d33796/tests/codex_plugin/test_recall.py#L213-L265)（1,679 LOC，152 mocks + 42 `._*`）对照 `tests/e2e/test_codex_host_service_chain.py`；
  - `tests/claude_code_plugin/test_hook.py`（1,295 LOC，104 mocks）对照 `tests/e2e/test_claude_code_host_service_chain.py`。
  - *人工核验原则*：不按静态扫描计数机械删减（例如 `tests/integrations/test_hermes_provider.py` 的 `._*` 命中主要属于测试文件自身的 fake client 属性 `self._memory_entries`，而非生产私有符号，需逐文件确认覆盖等价性）。
- **2.3 整合高耦合 CLI / Installer / Service 单测**：
  - 聚焦 `tests/test_system_cli.py`（2,571 LOC / 365 mocks）、`tests/test_service.py`（2,153 LOC / 159 mocks）、`tests/test_cli.py`（1,786 LOC / 150 mocks）、`tests/test_setup_remove.py`（1,380 LOC / 134 mocks），将逐函数 patch 内部 helper + `assert_called` 的断言收敛为对 CLI 退出码、标准输出与状态变更的可观测行为测试。

**Phase 2 量化退出指标**：`tests/e2e/` 中零重 mock / 私有符号白盒测试；目标宿主与 CLI 目录 mock / `._*` 命中下降 **30%+**。

## Phase 3：PR 快速门禁 vs Nightly 分层与 CI 拓扑解耦（届时提交专项 CI RFC）

在 Phase 1–2 完成测试面“去噪”后，再结合实测数据推进结构性 CI 分层：

1. **高价值重套件进入“路径门控 + Nightly”**：
   - 例如 [`tests/builtin/persistence/test_historical_server_migrations.py#L97-L324`](https://github.com/oceanbase/powercontext/blob/799d33796/tests/builtin/persistence/test_historical_server_migrations.py#L97-L324)（单文件 244s / Py 3.12 下 605s）及 `test_release140_server_migrations.py`、`test_full_server_migrations.py`。这类测试保护极高，**绝不删除**，而是调整为“命中持久化/迁移/schema 路径时 PR 必跑 + Nightly 全量兜底”，直接复用 [`.github/ci-paths.toml#L3`](https://github.com/oceanbase/powercontext/blob/799d33796/.github/ci-paths.toml#L3) 的 `nightly_suites` 契约。
2. **收窄 `.github/ci-paths.toml` `full` 爆炸半径**：
   - 当前 [`.github/ci-paths.toml#L5-L13`](https://github.com/oceanbase/powercontext/blob/799d33796/.github/ci-paths.toml#L5-L13) 将 `Makefile`、`master.yml`、`ci-paths.toml`、`tests/conftest.py`、`tests/fixtures/**` 全部归入 `full`，导致 **35.1%** 的绿 PR 一次性触发 12 个 Python pod，制造了严重的 runner 队列尖刺。后续将真正的全局运行时依赖改动与常规测试/单 fixture 改动解耦。
3. **解耦 `master.yml` 三段串行 DAG 门控**：
   - 当前 [`.github/workflows/master.yml#L1807-L1845`](https://github.com/oceanbase/powercontext/blob/799d33796/.github/workflows/master.yml#L1807-L1845) 中，`gateway-validation`、`pc-mate-validation`、`desktop-validation`、`managed-resource-candidates` 等共 **38 / 45** 个 job 均声明 `needs: [quality, tests]`，导致耗时 24–35m 的 Stage 3 必须枯等最慢的 Python `e2e shard 0` 全部结束才能排队启动。若正交子系统改为仅依赖 `quality`，可将主干与大型 PR 的三段串行关键路径折叠为两段并行：

![Master CI Critical Path 3-Stage Serial Gate](https://raw.githubusercontent.com/XnLemon/powercontext-ci-tracker/main/snapshots/2026-12-17-baseline/charts/03_master_critical_path.png)

4. **`tests/builtin/` 长尾核心套件治理（滚动进行）**：
   - `tests/builtin/`（100k+ LOC）承载核心并发、锁、权限与崩溃恢复不变量，不做一次性大扫荡，而是随各模块 owner 的迭代滚动演进。

---

# Prior art

- 仓库现有测试原则：[`AGENTS.md`](https://github.com/oceanbase/powercontext/blob/master/AGENTS.md)（*Testing Guidelines*）已明确提出“保护外部可观测行为、不冻结私有实现细节、不为显而易见的脚本叠加噪音测试”。
- 仓库现有 Nightly 机制：[`.github/ci-paths.toml`](https://github.com/oceanbase/powercontext/blob/master/.github/ci-paths.toml) 已实践 `nightly_suites = ["database", "oceanbase_acceptance", "seekdb_lock"]`，Phase 3 可直接延续该约定，无需发明第二套调度框架。
- 公开基线与追踪实践：[XnLemon/powercontext-ci-tracker](https://github.com/XnLemon/powercontext-ci-tracker) 提供纯标准库可复现脚本，任何维护者均可一键重跑最新周报与前后对比。
