# ZYD HALO｜INT-02-CR01-R5-R6-R3 跨窗口待输入清单与交接协议 (`WAIT_*` Handoff)

> **Governance**: `NOT FROZEN / NOT FOR FAB`  
> **Sender**: Window `00_MASTER` (branch `agent/master-r5-r6-r3`)  
> **Canonical Contracts Published by `00_MASTER`**:
> - `contracts/BASELINE_LOCK.json`
> - `contracts/HARDWARE_INTERFACE.json` (`v1.0.0-draft-r6r3`)
> - `engineering/master_r5_r6_r3/a0_truth_table/TRUTH_TABLE_A0.md` & `.json`
> - `engineering/master_r5_r6_r3/pre_snap/` (adjudicated read-only `PRE-SNAP`)
> - `engineering/master_r5_r6_r3/eco_staging_candidate/` (Phase B ECO staging preview on `PRE-SNAP`, ready to replay onto `SNAP-0`)

## 1. 当前快照阶段与严格门禁阻断状态

| 快照阶段 | 当前状态 | 路径 / 阻塞代码 | 解锁条件 |
|---|---|---|---|
| **`PRE-SNAP`** | **PUBLISHED (Read-Only, NOT FOR FAB)** | `engineering/master_r5_r6_r3/pre_snap/` | 已完成原生 KiCad 9.0.9 取证裁定 (`PCB1 + PCB2-A + PCB3`)，待 `01` 签认真值表 |
| **`SNAP-0`** | **NOT_GENERATED** | **`WAIT_QA02_EDA02_PATCH_ADMISSION`** | `00` 已完成 EDA-02 补丁只读兼容性 Dry-Run（底座 SHA 100% 匹配）；严守顺序，须等待窗口 `01` (`QA-02`) 独立发布 R3 准入记录后方可晋升 `SNAP-0` |
| **`ECO_STAGING_CANDIDATE`** | **PUBLISHED (Preview on PRE-SNAP)** | `engineering/master_r5_r6_r3/eco_staging_candidate/` | 全部 Phase B ECO 已同步至原理图/PCB/BOM/SPICE/CAD 并通过原生 KiCad 9.0.9 + ngspice 42 + FreeCAD 1.1.3 验证；待 `SNAP-0` 解锁后原脚本重放生成 `SNAP-1` |
| **`SNAP-1`** | **NOT_GENERATED** | **`WAIT_SNAP0_AND_PHASE_A_HANDOFFS_01_02_04_05`** | 须收齐：(1) `01` 的 `SNAP-0` 准入；(2) `02` 对 `HARDWARE_INTERFACE.json` 未决项签认；(3) `04` 对 `J_TAIL_1 (29.50, 3.90)` 与 `MK2` 坐标确认；(4) `05` 对新增功率器件与 6L 通孔工艺确认 |
| **`FINAL`** | **NOT_GENERATED** | **`WAIT_EDA03_SNAP1_PATCH_AND_QA02_ADMISSION`** | `06` 严格基于 `SNAP-1` SHA 输出最终布线补丁 -> `01` 独立验收准入 -> `00` 选择性集成并导出原生 DRC/ERC/网表/Gerber/IPC-D-356 供 `01` 终验 |

## 2. 分窗口待输入清单（供用户/GPT 跨窗口传递）

### 致窗口 `01` (`QA-02` 独立核验与准入)
- **需交付的待输入**：
  1. `WAIT_QA02_TRUTH_TABLE_COUNTERSIGN`：独立复核 `a0_truth_table/TRUTH_TABLE_A0.json` 与 `TRUTH_TABLE_A0.md`（PCB2-A `287,430 B` 裁定、PCB2-B 洗铜证据、`124` vs `187` 警告库路径归因、`199/199/63` `--schematic-parity` 根因）。
  2. `WAIT_QA02_EDA02_PATCH_ADMISSION`：针对 EDA-02 (`984155ea`) 两份增量补丁（`PCB1 d963e6e1...`、`PCB2 3ffbdd02...`）输出 R3 独立原生复验与准入结论，解锁 `SNAP-0`。
  3. 同步纳入安全审视项：`00` 实测发现 EDA-02 `apply_halo_v2_patch.py` 内部缺少 `base_pcb_sha256` 强断言校验，建议在 `VALIDATION_API.md` 中列为 `06` 强制准入门禁。

### 致窗口 `02` (`FW-02` 固件与协议)
- **已吸收的 `FW-01` 输入**：`d1ba1449fa435f36ee101dd908352f36471622d5`（双 BQ27427 冲突、BMI270 1.8V/3.3V、U11 I2S_DIN 缺陷、ADC1 禁 ADC2 原则）。
- **需确认的未决字段（`contracts/HARDWARE_INTERFACE.json`）**：
  1. `WAIT_FW02_I2C1_GPIO_CONFIRM`：确认零新增器件的双 I2C 方案（`I2C0`: PCB1 `U6/U2/U3`; `I2C1`: `U1.30/31 -> J_FPC_R1.12/13 -> J_FPC_L1.12/13 -> U21`）及物理 ESP32-S3 目标 GPIO 映射（建议 `GPIO17/18`，避开 Flash/PSRAM 与 Strapping 脚）。
  2. `WAIT_FW02_ADC1_4CELL_DECISION`：明确当前 `four_cell_independent_sampling = OPEN / NOT_VERIFIED`；请确认 `SNAP-1` 是否需要新增 4 路高阻分压至 `ADC1 (GPIO1..4)`（占用眉框 FPC 14/15 脚），或 A0 维持双 `VSYS` 电量计并在 `EVT-B` 扩展。
  3. `WAIT_FW02_TUSB320L_MODE_CONFIRM`：确认 PCB3 `U35 TUSB320L` 默认采用 GPIO 独立 UFP 模式（零新增 `J_TAIL` 引脚）。

### 致窗口 `03` (`SW-02` 联调与上位机)
- **通知与影响**：`00_MASTER` 本轮硬件接口变更对现有蓝牙/串口通信协议无破坏性变更；请注意四电池独立单体采样当前明确标为 **`OPEN / NOT_VERIFIED`**，上位机/App 端不得在无实体采样证据前将四单体电压/SOC 展示为已实测通过。

### 致窗口 `04` (`ME-02` 机械与结构)
- **已吸收的 `ME-01` 输入**：`81c947e339586f6953c557fc6339ed7da70efa46`（`J_TAIL_1` 与 `SPK_R_0712` `5.960 mm³` 干涉、`MK1` 气密环冲突、高度区限制）。
- **已验证并需 `ME-02` 确认的坐标/变更**：
  1. `WAIT_ME02_JTAIL1_AND_POWER_HEIGHT_ACK`：`J_TAIL_1` 已在 `eco_staging_candidate` 移至 PCB1 B.Cu `(29.50, 3.90)`（原生 FreeCAD 1.1.3 实测与 `SPK_R_0712` 及 `MK1` 干涉均归 `0.000 mm³`）；新增 `MMDT3946V-TP` (`0.55 mm`)、`RB521CM-30T2R` (`0.40 mm`) 与 `0201` (`0.25 mm`) 均严格满足 `Z3 B.Cu <= 0.85 mm` 及 `PCB2 <= 1.85 mm` 限高。请 `04` 同步刷新 `MECHANICAL_INTERFACE.json` 快照。
  2. `WAIT_ME02_MK2_SYMMETRY_DECISION`：确认 PCB2 `MK2` 在 `SNAP-1` 中保持 `(6.20, 1.90)` 还是迁移至 `x = 24.50 mm` 对称靠耳位。
  3. `PCB3` 中置 USB-C U 型槽（`x=4.80..13.90, y=2.75..7.40`）与 `DN_PCB1/2/3_1` 定位缺口已绑定至投板前物理封装替换门禁（`G01/G31`），须与 `J_USB` 实体 GCT 封装同步落地。

### 致窗口 `05` (`SCM-02` 供应链与降本)
- **已吸收的 `SCM-01` 输入**：`0bb61a0365580cce815f883fd13f7c383b189379`（`Y1` 改为真 2016 晶振 `OT201640MJBA4SL`、6 层标准通孔工艺基线、成本工具链）。
- **需核价与工艺确认的增量输入**：
  1. `WAIT_SCM02_R6R3_BOM_DELTA_QUOTE`：核价 R6-R3 电源整改增量（`4x MCP6566T-E/LT` 替换 `TLV3201` + 新增 `4x MMDT3946V-TP` + `8x RB521CM-30T2R` + `24x 0201`，主工程测算单套 `+¥12.86` / MOQ 现金 `+¥29.90`，单套现金仍严格低于 `¥3000` 上限）。
  2. `WAIT_SCM02_6L_TH_PROCESS_LOCK`：确认默认 **6 层 FR-4 0.8 mm 标准通孔（`0.20/0.40 mm` 过孔、`0.09/0.09 mm` 线宽线距）** 工艺条件；若 `06` 后续提出 POFV 或盲埋孔请求，须由 `05` 提供真实增量报价并报中央审批，绝不在 `SNAP-1` 前擅自升级工艺。
  3. EOL/缺货替代料（`ICS-43434`、`CSD85302L`、`TCA6408ARSVR`、`2450AT18A100E`）保持 `CANDIDATE` 状态，待主工程电气/声学验证后方可转正式 BOM。

### 致窗口 `06` (`EDA-03` 布线求解与工具加固)
- **当前明确指令**：
  1. **在 `SNAP-1` 正式发布前，严禁提交正式布线补丁！** 本阶段（Phase A/B）仅做工具安全加固、阻塞分析与隔离实验。
  2. `WAIT_EDA03_APPLIER_SHA_HARDENING`：请在 `apply_halo_v2_patch.py` 内部增加强制 `base_pcb_sha256` 校验，杜绝错底座应用风险。
  3. 提前参考 `eco_staging_candidate/`（实测原生未连接基线 `PCB1 = 197..201` 项 / `PCB2 = 119` 项 / `PCB3 = 0` 项，严禁硬套旧值 `107`）评估 `6L 标准通孔` 下的布通可行性；若需白名单锁铜或工艺调整，须在 `SNAP-1` 定版前提交定量证据报中央审批。
  4. `SNAP-1` 发布后，`00_MASTER` 将彻底冻结 PCB/网表并发编辑，等待 `06` 严格按 `SNAP-1` SHA 交付最终补丁并经 `01` 独立验收。
