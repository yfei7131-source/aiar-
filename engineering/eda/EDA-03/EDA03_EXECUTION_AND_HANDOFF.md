# ZYD HALO｜06_EDA (`EDA-03` / IC01-R1) 安全缺陷闭环、跨窗口交接契约与待输入清单

- **执行任务**：`IC01-R1-06 EDA`（定向关闭 `HALO EDA Executor v3.1.0` 剩余 P0 安全缺陷与 `01_QA` 独立审计缺陷，交付 `v3.1.1` 候选版）
- **候选分支与 PR**：`agent/eda-03`（Open PR `#13`: `https://github.com/yfei7131-source/aiar-/pull/13`；独立 worktree；**零修改 `engineering/eda/` 以外任何文件**）
- **治理出口状态**：**`WAIT_INPUT`**（`HALO EDA Executor v3.1.1` P0/V3 全部 5 项缺陷已完成定向修复并通过 22/22 原生 KiCad `9.0.9` 测试；**本窗口严禁自我签认安全准入**，`qa_admission_self_signed = false`，且按纪律在 `01_QA` 复验通过与 `00_MASTER` 正式发布 `SNAP-1` 前**未执行正式 PCB 布线**）｜`NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`
- **中央与跨窗口只读锚点核验**：
  - 中央管理 `main`：`72420069cd2ab8ac27e9b2ac2e45d0053932aa71`（`research/INT-02/CR01-R5-R6-R3/IC01/`）✅
  - `06_EDA` 上轮输入 HEAD：`6f13e44cc94765f04e1b8fa7be0f8ee1ddecb02e`（`v3.1.0-ic01`）✅
  - `01_QA` 独立审计输入 (`agent/qa-02`, PR `#11`)：`23f32b1906c1cc6852b3aa209dce26c4e537d36b`（`QA_ADMISSION.json`、`IC01_V3_INDEPENDENT_ADMISSION_AUDIT.json`）✅
  - `00_MASTER` (`agent/master-r5-r6-r3`, PR `#14`)：`284696a2`（`SNAP1_BLOCKED`，尚未正式发布 `SNAP-1`）✅

---

## 1. IC01-R1 安全缺陷闭环与原生 KiCad 9.0.9 验证总表

| 缺陷编号 (`GPT / 01_QA`) | 严重度 | 缺陷摘要 | `v3.1.1` 修复锚点 | 原生 KiCad 9.0.9 测试 ID 与实测退出码 | 当前状态 |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **`P0-01 / V3-DEF-02`** | **BLOCKER** | 目标哈希清单条件绕过（`if expected_manifest:`）及替代 CLI 绕过 | `halo_patch_engine_v3.py` (`validate_target_manifest_strict` L434–565, `apply_patch_v3` L1672–1801) + 全部 5 个 CLI 入口统一封口并移除 `--no-drc` | `T3`–`T6`, `T14`–`T16`（缺参数 rc=`2`，空/不完整/坏 SHA/错版本/`QA-V3-ADV-02`/缺库 rc=`1`，全部 4 个替代 CLI rc=`2`；目标与哨兵字节 100% 不变） | **已修复，待 `01_QA` 独立复验** |
| **`P0-02 / V3-DEF-01B`** | **BLOCKER** | 补丁内置 `approval_id` 伪造拆线授权 | `halo_patch_engine_v3.py` (`verify_external_ripup_authorization` L582–893) + `halo_v3_sipi_router.py` L365–409 + `EXTERNAL_AUTH_MANIFEST_SPEC.md` | `T9`, `T17`–`T19`（补丁伪造 `approval_id`/缺可信基线/篡改授权 SHA/`06_EDA` 自签/过期/旧快照/越界操作/越界网络/几何或 UUID 错配均 rc=`1` 零变更；合法 `00_MASTER` 双文件授权正例 `T19` rc=`0`） | **已修复，待 `01_QA` 独立复验** |
| **`V3-DEF-01A`** | **BLOCKER** | KiCad 9 SWIG `board.Remove()` 拆线迭代崩溃 | `halo_patch_engine_v3.py` L1901 & `halo_v3_sipi_router.py` L400 统一改用 `board.Delete(item)` | `T10`（回滚 rc=`1`）, `T19`（正例拆 1 段+补 2 段+原生保存并重载验证 rc=`0`, DRC `[0,0,59,72]`）, `T20` | **已修复，待 `01_QA` 独立复验** |
| **`V3-DEF-03`** | **HIGH** | 规范化 6 桶 DRC 指纹差分、`--severity-exclusions` 与逐网连通性退化门禁 | `halo_patch_engine_v3.py` L1013–1102, L1328–1381（`GATE4_PER_NET_UNCONNECTED_REGRESSION`） | `T7`–`T8`, `T10`, `T20`（实盘 `CSA_IN_LB: 0->1` 拦截回滚 rc=`1` + 总数由 `72->70` 下降时仍捕获单网退化 `total_drop_masking_caught=true`） | **已修复，待 `01_QA` 独立复验** |
| **`V3-DEF-04`** | **MEDIUM** | 禁布区、铜层使能、`PCB_ARC`、铜区删除、封装值/FPID 及外层盲铺保护 | `halo_patch_engine_v3.py` L131–138, L216–260, L1260–1444 | `T11`–`T13`, `T21`–`T22`（禁布区/铜层变更、`export` 删铜区拒绝、`PCB_ARC` 删除拦截、外层盲铺 `GATE8_BLIND_OUTER_FULL_POUR:1` + 哨兵字节零变化，全部 rc=`1`） | **已修复，待 `01_QA` 独立复验** |

- 完整机器可读闭环矩阵：[`DEFECT_CLOSURE_MATRIX.json`](DEFECT_CLOSURE_MATRIX.json)
- 完整 22/22 CLI 安全与回归结果：[`evidence/CLI_SECURITY_TEST_RESULTS.json`](evidence/CLI_SECURITY_TEST_RESULTS.json)（退出码 `0`，耗时 `64.77s`）
- 原生 KiCad `9.0.9` 执行日志：[`evidence/NATIVE_KICAD9_TEST_LOG.txt`](evidence/NATIVE_KICAD9_TEST_LOG.txt)
- 外部授权清单规范与示例模板：[`EXTERNAL_AUTH_MANIFEST_SPEC.md`](EXTERNAL_AUTH_MANIFEST_SPEC.md)、[`templates/TARGET_MANIFEST_EXAMPLE.json`](templates/TARGET_MANIFEST_EXAMPLE.json)、[`templates/MASTER_RIPUP_AUTH_EXAMPLE.json`](templates/MASTER_RIPUP_AUTH_EXAMPLE.json)、[`templates/MASTER_TRUSTED_BASELINE_EXAMPLE.json`](templates/MASTER_TRUSTED_BASELINE_EXAMPLE.json)
- `01_QA` 独立复验交接单：[`QA_HANDOFF.json`](QA_HANDOFF.json)

*(注：前期 IC01 完成的 `04_ME`/`05_SCM` 约束集成、最小锁铜白名单与电源地平面策略报告 `IC01_PLANE_STRATEGY_AND_MINIMAL_WHITELIST.md` 及历史隔离实验全部完整保留。)*

---

## 2. 跨窗口精确待输入清单（`WAIT_INPUT`，解锁正式 PCB 布线的必要前提）

| 待输入代码 | 责任窗口 / 分支 | 所需精确文件 / 契约 | 校验要求 | 当前观测状态 |
| :--- | :--- | :--- | :--- | :--- |
| **`WAIT_01_QA_REVERIFICATION`** | `01_QA` (`agent/qa-02`, PR `#11`) | 针对 `agent/eda-03` 最新提交 `HALO EDA Executor v3.1.1` 的独立 `QA_ADMISSION.json` (`overall_status: PASS`) | 独立复验 `P0-01/V3-DEF-02`、`P0-02/V3-DEF-01B`、`V3-DEF-01A`、`V3-DEF-03`、`V3-DEF-04` 及全部 5 个 CLI 入口；本窗口不自签准入 | 等待 `01_QA` 拉取 `agent/eda-03` 最新提交复验 |
| **`WAIT_00_SNAP1`** | `00_MASTER` (`agent/master-r5-r6-r3`, PR `#14`) | 正式发布的 `SNAP-1` 三板完整 KiCad 工程包 + `contracts/BASELINE_LOCK.json` + 经 `00_MASTER` 冻结的 `halo_target_manifest_v1` | `SNAP_1.status == PUBLISHED` 且含完整文件 SHA-256 与原始 M09/电源安全验收通过 | 当前中央索引显示 `284696a2` 仍为 `SNAP1_BLOCKED` |
| **`WAIT_00_MASTER_RIPUP_AUTH`** *(仅在需拆线时)* | `00_MASTER` | 基于真实 `SNAP-1` 字节签发的 `halo_master_ripup_authorization_v1` + `halo_master_trusted_baseline_v1`（`approved_by == "00_MASTER"`, `status == "APPROVED"`） | 若不批准任何拆线，执行器严格按零拆线增量模式运行 | 仅在 `SNAP-1` 发布后按需签发 |

---

## 3. `01_QA` 一键复验命令与工具版本

- **工具版本**：WSL2 Ubuntu 24.04｜`KiCad 9.0.9` (`/usr/bin/kicad-cli` + `pcbnew`)｜Python `3.12.3`。
- **校验 `SHA256SUMS.txt`**：
  ```bash
  cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
  ```
- **运行全部 22 项原生 KiCad `9.0.9` 回归与 P0 安全反例测试**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py
  ```
- **一键复验 R2 基线哈希、22/22 安全测试、治理文档完整性、仓内范围隔离及 `SHA256SUMS.txt`**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
  ```
