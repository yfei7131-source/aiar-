# ZYD HALO｜06_EDA (`EDA-03` / IC01) 执行交付、跨窗口交接契约与待输入清单

- **执行任务**：`INT-02-CR01-R5-R6-R3-IC01`（窗口 `06_EDA`，延续 R3，不启 R4）
- **候选分支与 PR**：`agent/eda-03`（Open PR `#13`: `https://github.com/yfei7131-source/aiar-/pull/13`；独立 worktree；**零修改 `engineering/eda/` 以外任何文件**）
- **治理状态**：`WAIT_INPUT`（`IC01-1` 前置任务 **PASS**；`IC01-3` 正式 `SNAP-1` 布线按规约停机等待前置输入）｜`NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`
- **中央与跨窗口只读锚点核验**：
  - 中央最新管理基线 (`main`)：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`（四份强制输入已全读）✅
  - `00_MASTER` (`agent/master-r5-r6-r3`, PR `#14`)：`79af0b682544151acf443e313ee51a359d41c285`（`ECO_STAGED_NOT_SNAP1`，尚未发布 `SNAP-1`）✅
  - `01_QA` (`agent/qa-02`, PR `#11`)：`90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add`（尚未签发 `QA_ADMISSION.json`）✅
  - `04_ME` (`agent/me-02`, PR `#9`)：`6b171f40ac95c26588f3ae3817e2c8edb859106a`（`MECHANICAL_INTERFACE.json` v2.0，SHA-256 `92939477...`）✅
  - `05_SCM` (`agent/scm-02`, PR `#8`)：`b3b7db673194c0f3acb5855d1b7849763aeb7f9c`（`pcb_process_matrix_r3.json` v2.0，SHA-256 `9a09aaea...`）✅

---

## 1. IC01 分阶段任务验证状态总表

| 阶段 / 子任务 | 任务内容 | 状态 | 退出码 | 真实原生证据与工程变更 |
| :--- | :--- | :---: | :---: | :--- |
| **IC01-1A** | 对齐 `01_QA` (`patch_admission.py` / `drc_erc.py` / `kicad_native_pipeline.py`) 升级 `halo_patch_engine_v3.py` 至 `v3.1.0-ic01`，修复必需缺陷并扩充故障注入自测集（**不自我签认准入**） | **PASS**<br>*(待 `01_QA` 独立签认)* | `0` | 修复 4 项 `01_QA` 对齐缺口 + 1 项 KiCad 9.0.9 SWIG `b.Remove()` 迭代崩溃 Bug（改为安全 `b.Delete()`）；实现 10 字段 `qa_admission_target_hashes`（`PCB1 netlist_sha256 = 3e478a9e...` 与 `01_QA` **逐比特一致**）、6 桶规范化违规 ID 差分（防错误/警告置换）、`--severity-exclusions` 隐藏豁免拦截、封装值/库/禁布区不可变检查、Gate 8 禁 `008004`/防细线供电/过孔工艺门禁及只读 `verify` 子命令。`test_patch_engine_v3_admission.py` **13/13 原生 KiCad 9.0.9 通过**（[`evidence/phase_a_patch_engine_v3_qa_admission.json`](evidence/phase_a_patch_engine_v3_qa_admission.json)，`qa_admission_self_signed = false`）。 |
| **IC01-1B** | 将 `04_ME` v2.0 机械/声学/USB-C 槽约束与 `05_SCM` `JLC06081H` 普通通孔工艺约束动态接入 `HALO v3` 路由器与 SI/PI 审计器 | **PASS** | `0` | 升级 `halo_v3_sipi_router.py` 与 `sipi_return_current_audit.py` 至 `v3.1.0-ic01`：新增 `--mech-spec` 动态加载 `ANT1`、`DN_PCB1/2/3_1`、`0.35 mm` 导轨边距、`PCB3` USB-C U 型槽与实时跟随焊盘坐标的 `MK1/MK2` NPTH/气密环禁布；新增 `--process-manifest` / `--in2-mode signal` 严格对齐 `JLC06081H` 与 `R3_DEFAULT_6L_TH_STD`；独立字节复现证实 `05_SCM` `91/267 (34.1%)` 焊盘内过孔与 `100%` `0.075 mm` 环宽警报。 |
| **IC01-1C** | 完成最小锁铜重布白名单、电源/地平面策略及 `EDA-02` 细线串联供电/地风险复核（严禁将 `107` 或 `312` 当作 `SNAP-1` 基线） | **PASS** | `0` | 交付 [`IC01_PLANE_STRATEGY_AND_MINIMAL_WHITELIST.md`](IC01_PLANE_STRATEGY_AND_MINIMAL_WHITELIST.md)、[`templates/SNAP1_MINIMAL_WHITELIST_PROPOSAL_TEMPLATE.json`](templates/SNAP1_MINIMAL_WHITELIST_PROPOSAL_TEMPLATE.json) 与 [`evidence/ic01_pre_snap1_diagnostic_and_eda02_risk_audit.json`](evidence/ic01_pre_snap1_diagnostic_and_eda02_risk_audit.json)。量化揭露 `EDA-02` `PCB1` `13.684 mm GND + 4.472 mm VSYS` 与 `PCB2-A` `2.574 mm GND + 2.931 mm VSYS` `<0.16 mm` 细线及外层盲铺风险（建议 `SNAP-1` 废止）；提出仅占存量 `0.87%`（20 段 / `31.392 mm`）的 4 组最小白名单；揭示 `In1.Cu` 存量 `181/172` 条非地线占位与 `ECO_STAGED` 预览中 `155/312 (49.7%)` 为 `GND/VSYS/VBUS_5V`。 |
| **IC01-3** | 基于 `00_MASTER` 正式 `SNAP-1` 字节及 `01_QA` 准入版 v3 开展正式布线求解并交付目标哈希绑定增量补丁 | **WAIT_INPUT** | `2` | **未生成任何正式布线补丁**，严格按停机规则停止受阻子任务（不无限轮询）。详见第 2 节精确待输入清单。 |

*(注：前期已完成的 Phase A0 谱系真值表、KiSkill 最小说明、Phase A/B 隔离实验与 KiCad 10 只读一致复核结果全部保留未丢弃，详见 [`A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md`](A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md) 与 [`CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md`](CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md)。)*

---

## 2. IC01-3 跨窗口精确待输入清单（`WAIT_INPUT`，解锁正式布线的必要条件）

| 待输入代码 | 责任窗口 / 分支 | 所需精确文件 / 契约 | 版本与校验要求 | 当前观测状态 |
| :--- | :--- | :--- | :--- | :--- |
| **`WAIT_01_QA_ADMISSION`** | `01_QA` (`agent/qa-02`, PR `#11`) | `QA_ADMISSION.json` 及原生故障注入验证日志 | 针对 `06_EDA` `agent/eda-03` 最新提交中的 `halo_patch_engine_v3.py` (`v3.1.0-ic01`) 独立签认，锁定 KiCad 9.0.9 CLI 参数并签认 `EDA-02` 历史补丁适用性 | `agent/qa-02` @ `90aae2d8` 尚未包含针对 v3 的 `QA_ADMISSION.json` |
| **`WAIT_00_SNAP1`** | `00_MASTER` (`agent/master-r5-r6-r3`, PR `#14`) | `contracts/BASELINE_LOCK.json`、`contracts/HARDWARE_INTERFACE.json` 及正式 `SNAP-1` 三板完整 KiCad 工程包（`.kicad_pcb/.kicad_sch/.kicad_pro/.kicad_dru` + 库表/库目录 + 实测原生 DRC/ERC/未连接分布） | 须显式标注 `SNAP_1.status == PUBLISHED` 并附全部文件 SHA-256；发布后 `00` 冻结网表/几何并发编辑 | `agent/master-r5-r6-r3` @ `79af0b68` 中 `SNAP_1.status == "NOT_GENERATED"`（当前仅为 `ECO_STAGED_NOT_SNAP1`） |
| **`WAIT_05_00_PROCESS_LOCK`** | `05_SCM` (`agent/scm-02`) + `00_MASTER` + 中央 | 在 `SNAP-1` `BASELINE_LOCK.json` 中书面锁定的 PCB 工艺档位（`R3_DEFAULT_6L_TH_STD` `0.40/0.20 mm` 禁盘中孔 vs 经批准的 `CONDITIONAL_6L_TH_PAID_POFV`）及对应 `pcb_process_matrix_r3.json` SHA-256 | 明确 91 颗现有焊盘内过孔与 `0.075 mm` 环宽的处置策略（未批准前 `06` 严格锁定默认普通通孔） | `05_SCM` @ `b3b7db67` 已给报价对比（`¥620` vs `¥680`），待 `00`/中央在 `SNAP-1` 拍板 |
| **`WAIT_00_APPROVED_WHITELIST`** | `00_MASTER` | 针对 `SNAP-1` 实板坐标签署 `approval_id` 的局部锁铜重布白名单 JSON（参考 `templates/SNAP1_MINIMAL_WHITELIST_PROPOSAL_TEMPLATE.json` 20 段最小方案） | 若 `00` 不批准任何拆线，请显式签发 `approval_id = "NONE_ZERO_MUTATION"`，则 `06` 零改旧铜并如实记录物理死锁 | 等待 `SNAP-1` 同步审批 |

---

## 3. 一键原生复现命令与工具版本

- **工具版本**：WSL2 Ubuntu 24.04｜`KiCad 9.0.9` (`/usr/bin/kicad-cli` + `pcbnew`)｜Windows 只读隔离 `KiCad 10.0.7`｜`FastRoute v0.1.16`｜Python `3.12`。
- **一键执行 13/13 原生 KiCad 9.0.9 故障注入测试、仓内范围隔离检查与 `SHA256SUMS.txt` 生成**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
  ```

---

## 4. 剩余缺陷与门禁建议

1. **工具安全准入**：`halo_patch_engine_v3.py` (`v3.1.0-ic01`) 已通过 `06_EDA` 自测 13/13 并对齐 `01_QA` 全部 8 门禁与 10 字段哈希算法，**待 `01_QA` 独立复验签发 `QA_ADMISSION.json` 后可关闭工具准入阻塞**。
2. **正式硬件布线与 SI/PI 门禁**：因 `SNAP-1` 尚未发布，整机 PCB 连通、电源/地平面缝合、`USB/XTAL/RF` 阻抗与回流门禁均维持 **`OPEN / WAIT_INPUT`**，维持 **`NOT FROZEN / NOT FOR FAB`**。
3. **关键前置风险提醒**：
   - `EDA-02` 历史补丁含细线串电源地与外层盲铺铜，强烈建议不带入 `SNAP-1`。
   - 现有 `91/267 (34.1%)` 过孔落入 SMD 焊盘且 `100%` 为 `0.075 mm` 环宽，须在 `SNAP-1` 明确“外移 dog-bone + 扩 `0.40 mm`”还是“付费 6L POFV (`+¥60`)”，否则无法在投板前通过制造 EQ。
