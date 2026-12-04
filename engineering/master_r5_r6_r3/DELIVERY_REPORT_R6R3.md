# ZYD HALO｜INT-02-CR01-R5-R6-R3 主工程 R3 (`00_MASTER`) 交付报告

> **Date**: 2026-12-04 · **Branch**: `agent/master-r5-r6-r3` · **Governance**: `NOT FROZEN / NOT FOR FAB`  
> **38-Gate Governance Status**: 维持 **`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`**，**`D08` 未批准**；不以仿真替代实体测试，不静默放行任何门禁。

---

## 1. 固定基线与专项只读输入校验

| 锚点 / 专项 | 分支 / 路径 | 固定 Commit / SHA-256 | 核验状态 |
|---|---|---|---|
| 管理锚点 (`main`) | `origin/main` | `f5246ac7ec02c99c6141a1f518358347410feaa0` | `PASS`（已核对远端无新提交） |
| R2 工程锚点 | `research/INT-02/CR01-R5-R6-R2/...` | `366076e02ee057fcca0ee8e22cde7943366c8b95` | `PASS` |
| R2 原始包 ZIP | `ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip` | `3,358,738 B` / `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` | `PASS`（只读提取，未改写历史归档） |
| `01` QA-01 | `origin/agent/qa-01` (PR #3) | `8b83bda3b247a9485adf967d321ba7979502cf3d` | `PASS`（只读引用；早于 EDA-02，故 `SNAP-0` 待 `QA-02` 准入） |
| `02` FW-01 | `origin/agent/fw-01` (PR #1) | `d1ba1449fa435f36ee101dd908352f36471622d5` | `PASS`（已吸收全部硬件冲突与引脚需求） |
| `03` SW-01 | `origin/agent/sw-01` (PR #5) | `d53a5c2cc24e29cb75b2716b903b74355d57b23a` | `PASS`（只读引用，无破坏性协议变更） |
| `04` ME-01 | `origin/agent/me-01` (PR #4) | `81c947e339586f6953c557fc6339ed7da70efa46` | `PASS`（已吸收 `J_TAIL_1` 干涉与限高约束） |
| `05` SCM-01 | `origin/agent/scm-01` (PR #2) | `0bb61a0365580cce815f883fd13f7c383b189379` | `PASS`（已吸收 `Y1` 2016 晶振与 6L 通孔基线） |
| `06` EDA-01 | `origin/agent/eda-01` (PR #6) | `085ed46300eb4f197fb0f26c7879607150d8f3a3` | `PASS`（只读引用） |
| `06` EDA-02 | `origin/agent/eda-02` (PR #7, `engineering/eda/EDA-02/`) | `984155eaf8b183c51fb12f6fd04b9b3caec924f0` | `PASS`（只读 SHA 核验 + 沙箱 Dry-Run，未绕过 `01` 晋升） |

---

## 2. 核心工程成果摘要（逐阶段验证状态）

### 2.1 Phase A0：原生 KiCad 9.0.9 取证真值表与 `PRE-SNAP` 裁定（`PASS_AUDIT / WAIT_QA02_COUNTERSIGN`）
- 详见 [`a0_truth_table/TRUTH_TABLE_A0.md`](a0_truth_table/TRUTH_TABLE_A0.md) 与 [`TRUTH_TABLE_A0.json`](a0_truth_table/TRUTH_TABLE_A0.json)。
- **三板裁定**：
  - `PCB1` (`334,824 B`, SHA256 `d43736d9...`): R2 交付、执行输入、EDA-02 底座三者一致 -> **ADMITTED (`PRE-SNAP`)**。
  - `PCB2-A` (`287,430 B`, SHA256 `7bb422ea...`, R2 `executed_inputs`): 无洗铜退化、与 R2 `RESULTS_SHA256SUMS.txt` 一致 -> **ADMITTED (唯一权威 `PRE-SNAP`)**。
  - `PCB2-B` (`289,760 B`, SHA256 `f2d4b2dc...`, R2 DRC 后 28 秒覆盖): 逐网铜皮比对实证删除 `G_DSG_LB` (`9->0`), `I2S_DOUT` (`13->0`), `SPK_L_N` (`30->0`) 整网铜皮并削减另 `17` 网 -> **REJECTED**。
  - `PCB3` (`41,584 B`, SHA256 `56a8e51d...`): 一致 -> **ADMITTED (`PRE-SNAP`)**。
- **`124` vs `187` 警告完全归因（0 项真实几何修复）**：
  - 含 `../footprints/` 3 板 = **`124`**（`119 lib_footprint_mismatch + 5 track_dangling`）。
  - 缺 `../footprints/` 2 板（EDA-02 口径）= **`187`**（`183 lib_footprint_issues + 4 track_dangling`，漏计 PCB3）。
  - 全部 5 处真实几何告警在两种口径完全一致，已在 `ECO-08` 中清理。
- **原生 `--schematic-parity` 根因**：R2 顶层原理图局部 `(label ...)` 造成 `/NET` 前缀冲突（`199 / 199 / 63` 条 `net_conflict`）；在 `eco_staging_candidate` 升级为 `(global_label ...)` 后实测归 **`0 / 0 / 0`**。
- **EDA-02 补丁 Dry-Run 与 `SNAP-0` 门禁**：两份补丁（`PCB1 d963e6e1...`, `PCB2 3ffbdd02...`）与 `PRE-SNAP` 底座 SHA **100% 匹配**；隔离沙箱预览复现 `PCB1 116->63`、`PCB2 72->44` 且 `0` 旧铜删除；**发现安全加固点**：`apply_halo_v2_patch.py` 内部未强制校验 `base_pcb_sha256`（已提交 `06`/`01`）。严守顺序，**`SNAP-0 = NOT_GENERATED / WAIT_QA02_EDA02_PATCH_ADMISSION`**。

### 2.2 Phase A：共享契约与前置决策（`PUBLISHED_DRAFT / WAIT_PHASE_A_ACKS`）
- 已在仓库唯一规范路径发布 [`contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) 与 [`contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) (`v1.0.0-draft-r6r3`)。
- **零新增器件优先决策**：
  1. **双 `BQ27427 (0x55)` 地址冲突 (`ECO-02`)**：启用 ESP32-S3 原生双 I2C（`I2C0` 留守 PCB1 与眉框 4/5 脚，兼容 EDA-02 既有 `I2C` 走线；`I2C1` 经 `U1.30/31 -> J_FPC_R1.12/13 -> J_FPC_L1.12/13 -> U21`），零 I2C MUX 器件；同步补齐 `J_FPC_L1.11 = 3V3` 供电入口。
  2. **`U3 BMI270` `VDDIO` 电平冲突 (`ECO-03`)**：将 `U3.1` 由 `1V8` 改接 `3V3`（符合 Bosch `1.2–3.6 V` 规格），零电平转换器。
  3. **`U11 MAX98357A` I2S 错接 (`ECO-04`)**：`U11.1` 由 `I2S_DIN` 修正为 `I2S_DOUT`。
  4. **`U35 TUSB320L` 模式 (`ECO-07`)**：默认 GPIO 独立 UFP 模式，消除 PCB3 与 10-pin `J_TAIL` 间孤立 I2C 悬空。
  5. **四电池独立采样诚实声明**：明确标为 **`OPEN / NOT_VERIFIED`（绝不标 PASS）**——当前两颗 `BQ27427` 仅监测 `VSYS`（`SRN/SRP` 未接），且无单电芯电压/NTC/CSA 接入 ESP32-S3 `ADC1 (GPIO1..10)`；已给出纯 `ADC1`（严禁 `ADC2`）扩展提案待 `02` 决策。
  6. **投板前物理封装替换红线**：明确标注 `U1` (`ESP32-S3FH4R2`)、`J_USB` (`USB4110-GF-A`)、`U6/U21`、`U3` 在 R2/PRE-SNAP 中为逻辑占位脚位，须在 `INT-03` 投板前完成厂商物理封装替换（`G01/G31` 阻断项）。

### 2.3 Phase B 电源整改：原生 `ngspice 42` 验证（`FAIL_HISTORICAL_M09_PENDING_D08B / OPEN_EVT_BENCH`）
- 详见 [`b_power_spice/POWER_RECTIFICATION_REPORT_R6R3.md`](b_power_spice/POWER_RECTIFICATION_REPORT_R6R3.md) 与 [`T02_r6r3_strict_verification_summary.json`](b_power_spice/raw_outputs/T02_r6r3_strict_verification_summary.json)。
- **欠压倒灌根治 (`TB7`)**：采用 100% 真实器件 **`MCP6566T-E/LT`** (SC70-5 开漏 UVLO High-Z) + **`MMDT3946V-TP`** (SOT-563 互补 NPN/PNP 单次触发主动关断) + `2x RB521CM-30T2R` + `6x 0201`，在 `Vos=+10 mV MAX` 下将欠压倒灌峰值从 **`-344.864 mA`（推挽 FAIL）** 与 **`-28.917 mA`（R2 朴素开漏 FAIL）** 降至 **`-0.0405 µA` (`-40.5 nA`)**，拔电池反灌 **`-0.517 µA`**，且 `Q_p V_EB = 0.0001 V`、`Q_n V_CE = 4.35 V <= 40 V`。
- **全套原生结果**：14 网表 `exit_code=0`；通用 `15/15 PASS`；扩展 `15/15 PASS`（`TB6` 6/6 全含 `+10mV MAX`、`TB5 EXT1A=0.000713% / EXT1B=0.000476%` 465 样本、`TB3-B` 纹波 `0.00353 mA` 460 样本）；修复 R2 `PZ3-opt` 缺样默认 `0` 漏洞后 **10/10 工艺角 + 2 组步长减半全 PASS**（每角 `460/920` 样本、`99.78%` 覆盖率，真实 `tail_std = 0.00289..0.00834 mA`）；8 项步长减半数值收敛 **`8/8 PASS`**。
- **诚实判据**：`M09_HIST_TB3A = 2.329903 V FAIL` 保留不覆盖，`M09_NEW_TB3B = 4.198225 V PASS` 待 `D08-B` 批准；`overall_status = FAIL_HISTORICAL_M09_PENDING_D08B`；明确 `TPS62A01` 为平均状态空间模型（不含 2.4 MHz 开关纹波），仿真不替代实体电池测试。

### 2.4 Phase B 同步 ECO 暂存候选：原生 KiCad 9.0.9 + FreeCAD 1.1.3 + BOM（`STAGED_ON_PRESNAP`）
- 详见 [`eco_staging_candidate/`](eco_staging_candidate/)、`ECO_CHANGE_LOG.csv`、`BOM_r6r3_master_integrated.csv`、`BOM_COST_DELTA_SUMMARY.json`。
- **原生 KiCad 9.0.9 (`ZONE_FILLER` + `DRC --severity-all --all-track-errors --schematic-parity` + `ERC`)**：
  | 板卡 | 封装数 | 保留既有线段/过孔 | Pre/Post-Fill SHA-256 | DRC (`err/short/warn`) | 原生 `--schematic-parity` | 原生逐网未连接（绝不硬套 107） | ERC (`err/warn`) |
  |---|---:|---|---|---|---|---|---|
  | **PCB1** | `115` (`+18`) | `1126/1212` (`92.9%`) / `117/127` | `84d5df03...` (0 zone) | **`0 / 0 / 104`** | **`0`** (`199 -> 0`) | **`198`** (`66` 网) | **`0 / 124`** |
  | **PCB2** | `104` (`+18`) | `1054/1076` (`98.0%`) / `111/113` | `0ec9750e...` (0 zone) | **`0 / 0 / 64`** | **`0`** (`199 -> 0`) | **`114`** (`34` 网) | **`0 / 98`** |
  | **PCB3** | `7` (`+0`) | `167/168` (`99.4%`) / `27/27` | `3bbdde0f...` (0 zone) | **`0 / 0 / 3`** | **`0`** (`63 -> 0`) | **`0`** (`0` 网) | **`0 / 12`** |
- **原生 FreeCAD 1.1.3 B-Rep 干涉验证**（[`freecad_r6r3_eco_audit_report.json`](eco_staging_candidate/native_verification/freecad_r6r3_eco_audit_report.json)）：
  - `90/90` 内部-壳体 = `0` 碰撞；`153/153` 内部-内部 = `0` 碰撞；`4/4` 电源包络 = `0` 突出。
  - **ME-01 `ECO-06` 实证关闭**：原 `J_TAIL_1 (36.20, 3.90)` 与 `SPK_R_0712` 碰撞 **`6.6933 mm³`**、与 `MK1` 气密环碰撞 **`2.4394 mm³`** -> 迁移至 **`(29.50, 3.90)`** 后两项碰撞均归 **`0.0000 mm³`**！新增 `MMDT3946V-TP (0.55 mm)` 位于 Z3 B.Cu 与 `SPK_R_0712` 碰撞 **`0.0000 mm³`**！
- **同步 BOM 与成本/重量增量**：
  - `R6-R2` 基准：单套 `¥2,066.35` / MOQ 现金 `¥2,736.72` / 整机质量 `40.136 g`。
  - `R6-R3` ECO 暂存：单套 **`¥2,079.21` (`+¥12.86`)** / MOQ 现金 **`¥2,766.62` (`+¥29.90` <= `¥3,000` 上限)** / 整机质量 **`40.168 g` (`+0.032 g` <= `50 g` 上限)**。结合 `SCM-01` (`0bb61a03`) 降本路径可继续向 `¥2,000` 目标优化。
- **工艺红线**：默认沿用 **6 层标准通孔**（`0.20/0.40 mm` 过孔、`0.09/0.09 mm` 线宽线距），不擅自启用 POFV/盲埋孔或变更白名单锁铜。

---

## 3. 原生工具链执行日志汇总

| 工具 | 实测版本 | 执行宿主 | 核心命令 | 退出码 | 日志 / 证据路径 |
|---|---|---|---|---:|---|
| KiCad CLI & `pcbnew` | `9.0.9` | WSL2 Ubuntu 24.04 | `pcbnew.ZONE_FILLER` + `kicad-cli pcb drc --format json --severity-all --all-track-errors --schematic-parity --units mm` + `kicad-cli sch erc` | `0` | `a0_truth_table/native_runs/a0_native_kicad9_results.json`, `eco_staging_candidate/native_verification/eco_staging_kicad9_verification.json` |
| `ngspice` | `ngspice-42` | WSL2 Ubuntu 24.04 | `ngspice -b <14 R6-R3 .cir>` + `solve_pz3_opt_corners_r6r3.py` + `verify_t02_r6r3_strict.py` | `0` | `b_power_spice/raw_outputs/SPICE_EXECUTION_LOG.json`, `T02_r6r3_strict_verification_summary.json` |
| FreeCAD | `1.1.3` | `/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd` | `freecadcmd verify_r6r3_freecad.py` | `0` | `eco_staging_candidate/native_verification/freecad_r6r3_eco_audit_report.json`, `HALO_R6R3_ECO_Staging_Assembly.step` |

---

## 4. 38 项门禁建议与剩余风险

1. **门禁总态维持不变**：`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`；`D08` 未批准；`NOT FROZEN / NOT FOR FAB`。
   - `T01` (PCB 布线/DRC)：维持 `OPEN`（`PRE-SNAP` 188 未连接；`ECO Staging` 0 错误/0 短接/0 原理图一致性冲突，312 未连接待 `SNAP-0 -> SNAP-1 -> EDA-03` 求解清零）。
   - `T02` (电源仿真/实体测试)：维持 `FAIL / OPEN`（仿真层面已根治 UVLO `-344.9 mA` & `-28.8 mA` 倒灌并 8/8 收敛，但 `M09_HIST_TB3A` 仍为 `FAIL` 且 `D08-B` 未批准，且实体电池与开关纹波仍需 EVT 台架测试）。
   - `T03` (3D 机械干涉)：仿真层面 `PASS_FULL90_AND_R6R3_ECO06_ZERO_COLLISION`（`J_TAIL_1` 干涉归零），实体公差与 10k 次铰链弯折仍属 `OPEN_EVT`。
2. **剩余主要风险（诚实披露）**：
   - **投板前逻辑占位封装替换（高）**：`U1` (`ESP32-S3FH4R2`)、`J_USB` (`USB4110-GF-A`)、`U6/U21`、`U3` 须替换为厂商真实物理脚位封装并同步切割 `PCB3` 中置 USB-C 槽后方可进入 `INT-03`。
   - **跨窗口串联依赖（中）**：`SNAP-0` 等待 `01` 独立准入，`SNAP-1` 等待 `01/02/04/05` 确认，`FINAL` 等待 `06` 基于 `SNAP-1` 布线及 `01` 终验（详见 [`WAIT_INPUTS_AND_HANDOFF.md`](WAIT_INPUTS_AND_HANDOFF.md)）。
   - **四电池独立采样缺口（中）**：当前 `OPEN / NOT_VERIFIED`，须 `02` 明确是否在 `SNAP-1` 增加 4 路 `ADC1` 分压采样。
   - **EOL/缺货器件（中）**：`ICS-43434`、`CSD85302L`、`TCA6408ARSVR`、`2450AT18A100E` 待主工程电气核验后方可切换替代料。
   - **6L 标准通孔布线拥塞评估（中）**：新增 36 颗微小器件后 `PCB1/PCB2` 线网密度上升，待 `06` 在 `SNAP-1` 前评估标准通孔布通率；若需工艺/白名单调整须提交证据报中央审批。
