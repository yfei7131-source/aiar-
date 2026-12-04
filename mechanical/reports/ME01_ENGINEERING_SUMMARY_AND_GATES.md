# ZYD HALO ME-01｜精细机械装配与制造工程总结与门禁审计报告

**日期**：2026-12-04｜**分支**：`agent/me-01`｜**结构版本**：`ME-01-v1.0-CANDIDATE`
**CAD 引擎**：本地 `FreeCAD 1.1.3`（`/mnt/d/ZYD-Toolchain/freecad/bin/python`，原生 B-Rep 实跑验证）
**治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / PHYSICAL_STRENGTH_LIFE_COMFORT_UNVERIFIED`

---

## 1. 相对 PACK149 / T03 的核心工程增量（零重复 247 项名义检查）

本轮严格遵循「**不重复已通过的 247 项名义包络检查（90 壳体 + 153 内部 + 4 R6-R1 功率包络）**」原则，明确将其标记为 `INHERITED_PASS_NOT_RERUN`，并将全部工程投入聚焦于真实器件实体装配、运动学验证、公差栈与免开模制造工程：

| 工程维度 | PACK149 / T03 历史基线 | ME-01 精细机械工程候选 | 证据路径 |
|---|---|---|---|
| **CAD 工程形态** | 18 个名义长方体盒 + 5 个直棱中空盒（无原生 `.FCStd`） | **原生可编辑 `FreeCAD 1.1.3` 总装（`.FCStd` `637 KB`）+ `4.88 MB` STEP 总装 + 6 个分装 STEP + 42 份可追溯器件 STEP 库 + 12 份 A0 免开模 STL** | [`cad/ZYD_HALO_ME01_Master_Assembly.FCStd`](../cad/ZYD_HALO_ME01_Master_Assembly.FCStd) |
| **器件映射与模型分级** | 仅 PCB 分段包络盒，未映射单颗器件 | 完整参数化读取 R5-R6-R1 三板 **190 颗器件** + 40 项结构/机电模块（**230 行清册**），严格区分 `REAL_COMPONENT_MODEL` / `INTERIM_ENVELOPE_MODEL` / `ADJUSTABLE_OPTICAL_RESERVATION` / `ACCESSORY_INTERFACE_RESERVATION` | [`cad/step_library/COMPONENT_STEP_MANIFEST.csv`](../cad/step_library/COMPONENT_STEP_MANIFEST.csv) |
| **新增/变更区域 B-Rep 干涉检查** | 247 项名义包络检查（已继承不重跑） | 新增 **860 对精细 B-Rep 实体检查**：ME-01 合规候选 **`0 干涉（0.0000 mm³）`**；同时在未改动的 R6-R1 PCB1 快照上真实捕获 **`J_TAIL_1` 与 `SPK_R_0712` 的 `5.960 mm³` 硬干涉**并推送至 Agent 0 | [`ME01_INTERFERENCE_KINEMATICS_REPORT.json`](ME01_INTERFERENCE_KINEMATICS_REPORT.json) |
| **隐藏式铰链与折叠运动学** | 仅 180° 静态半圆柱占位，无真实铰链与折叠检查 | 钛合金（Ti-6Al-4V）同轴双耳-关节-Ø1.00 mm 销钉-0°/90° 止挡隐藏式微铰链；**±5.0° 同轴差动倾角**实现展开 0° 完全水平、单臂 `0°/30°/60°/88°/90°` 全程 **`0.000 mm³` 碰撞**（90° 距 A1 光机槽余量 `+1.186 mm`）、双臂同时 `88°/88°` 叠折 **`0.000 mm³` 碰撞（余量 `+0.226 mm`）** | [`DWG_03_Hidden_Hinge_FPC_Kinematics.png`](../drawings/DWG_03_Hidden_Hinge_FPC_Kinematics.png) |
| **双侧快拆与后头围接口** | 单一方盒占位 | 采纳 Agent 5 `MECH-11` 免开模方案：`2×4 1.27 mm` SMT Pogo（**Pin 7 `DET_INT#` 缩进 0.18 mm 后通先断**）+ N52SH 防反插磁铁 + 机械滑扣 + IPX4 密封圈；`0/2/5/12 mm` 拔出轨迹 **`0.000 mm³` 碰撞**；同接口直接兼容 D03 后头围 600 mAh 电池扩展（重量单列） | [`DWG_04_QuickRelease_8Pin_RearHeadband.png`](../drawings/DWG_04_QuickRelease_8Pin_RearHeadband.png) |
| **声学、摄像头与 USB-C 核查** | `SPK_R` 错置外侧、USB-C 开孔偏心 1.65 mm、缺左腿 `L_QR_FPC` 通道 | 修复左右扬声器对称内侧朝耳布置与偶极防漏音通道；精确对正 USB-C 开孔（`Y=-90.35 mm`）并下发 `PCB3` 沉板槽接口；补齐左腿 `L_QR_FPC_8P` 通道；发现并上报 `MK1` 进音孔冲突与 `MK2` 前后 29.7 mm 不对称 | [`ME01_SENSOR_ACOUSTIC_IO_AUDIT.md`](ME01_SENSOR_ACOUSTIC_IO_AUDIT.md) |
| **公差栈分析（WC/RSS）** | 定性备注 G34 紧配合 | **13 条实算公差链**：量化证明纯 PA12 MJF `±0.30 mm` 导致 PCB1 `-0.20 mm` 硬干涉（`TOL-01A FAIL`）；ME-01 **12/12 条公差链 WC 与 RSS 全部 PASS** | [`ME01_TOLERANCE_STACKUP_REPORT.json`](ME01_TOLERANCE_STACKUP_REPORT.json) |
| **免开模样机优化（协同 Agent 5）** | 仅 PA12 MJF（¥240/2套）+ 定制快拆（¥134，开模风险 >¥1500） | 与 Agent 5（`agent/scm-01`）闭环对齐，采纳 **`MECH-05`（JLC Black SLA 前框 + 3201PA-F SLS 镜腿局部 15 mm U1 槽修铰 = ¥120/2套）+ `MECH-11` 免开模快拆（¥50）+ `MECH-08/09/10`**，结构件精简至 18 件，模具 NRE = ¥0 | [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.md`](../AGENT5_MANUFACTURING_COST_CONSTRAINTS.md) |
| **整机质量与重心（≤50 g）** | 名义估算 40.64 g（+8% = 43.89 g） | **FreeCAD 实体体积×密度 + BOM 实算**：A0 净重 **`38.872 g`**，含 +8% 制造裕量 **`41.982 g`**（≤45 g A0 目标，距 50 g 硬红线余量 **`+8.018 g`**）；CoG `(+0.82, -41.22, -4.55) mm`（鼻托/耳廓分配约 `62.7% / 37.3%`） | [`ME01_MASS_COG_BUDGET_REPORT.json`](ME01_MASS_COG_BUDGET_REPORT.json) |

---

## 2. 面向跨窗口协同的明确待办（不修改其他 Agent 文件）

### 2.1 给 Agent 0（PCB 设计）— 详见 [`MECHANICAL_INTERFACE.json`](../MECHANICAL_INTERFACE.json)
1. **`ME01-PCB-01 / 02`（高优硬冲突）**：将 `PCB1` 的 `J_TAIL_1`（`DF40C-10DP`，配接高 1.50 mm）由 `B.Cu (36.20, 3.90)` 迁移至 **`B.Cu (29.50, 3.90)`**（扬声器舱前缘之外，距隔热衬 `+1.31 mm`），一次性消除与 `SPK_R_0712` 的 **`5.960 mm³` 硬干涉**及 `MK1` 底进音孔 `Ø2.20 mm` 密封环冲突。
2. **`ME01-PCB-04`（高优必改）**：在 `PCB3` 底边（`y_pcb = 7.40 mm`）增加 `GCT USB4110-GF-A` 中置沉板 U 槽：**`x_pcb = 4.80..13.90 mm`（宽 `9.10 mm`）、深 `4.65 mm`（`y_pcb = 2.75..7.40 mm`）、R0.30**。
3. **`ME01-PCB-03`（建议优化）**：将 `PCB2` 的 `MK2` 由 `(6.20, 1.90)` 后移至 **`(24.50, 2.00)`**（缩小与 `MK1` 29.7 mm 轴向差，改善近耳双麦波束成形对称性）；在 `PCB1/2/3` 顶边增加 `1.20 × 0.45 mm` 防呆定位缺口；动态 FPC 条 2 走线避开 `ANT1 (0..5.0, 0..3.8)` 全层净空。
4. **参数化同步**：Agent 0 后续提交稳定布局快照后，仅需运行 `sync_pcb_snapshot.py` 即可自动重算全部机械装配与干涉验证。

### 2.2 给 Agent 5（供应链与成本）— 详见 [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](../AGENT5_MANUFACTURING_COST_CONSTRAINTS.json)
- 已采纳 `MECH-05 / MECH-08 / MECH-09 / MECH-10 / MECH-11` 并否决 `MECH-06 / MECH-07`；
- 12 份 A0 免开模 STL 已就绪于 [`manufacturing/stl_a0_zero_tooling/`](../manufacturing/stl_a0_zero_tooling/)，可直接用于 `RFQ-04` 实价核验（**NOT FOR FAB**）；
- 维持 `RFQ-01..05` 机械尺寸红线（特别是 `GRP220535` 含 PCM 总长 `≤39.5 mm`、`GRP220550` 含 PCM 总长 `≤52.0 mm`、`0712` 厚度 `≤2.00 mm`）。

### 2.3 给独立光学项目（DO NOT FREEZE）
- ME-01 仅保留可调整的双目光机安装空间（名义 `16.0 × 14.5 × 7.2 mm`，含 `±2.0 mm` 调节裕量）、`0.8–2.5 mm` 波导镜圈槽（支持 `PD 58–72 mm`、`0°–8°` 前倾角）及 2 颗预贴 `DF40C-20DP-0.4V(51)`，**不擅自冻结微显示器技术、波导方案、FOV、眼盒、分辨率、光机精确尺寸或重量**。

---

## 3. 历史门禁影响与诚实未验证声明（严禁虚假关闭门禁）

| 门禁 | 历史状态 | ME-01 增量机械证据 | 建议门禁状态（严禁越权自动关闭） |
|---|---|---|---|
| `G02` (USB-C 下出与沉板槽) | `OPEN_FULL_EDA_CAD` | 壳底开孔精确对正 + `PCB3` 沉板 U 槽接口已下发 | **维持 OPEN**（待 Agent 0 更新 PCB3 并跑通原生 DRC） |
| `G03 / G26 / G34` (3D CAD 与 PCB1 公差) | `OPEN_CAD / OPEN_OWNER` | FreeCAD 1.1.3 860 对新检查 0 碰撞 + 0°–90°/88°双折 0 碰撞 + 12/12 公差链 PASS | **维持 OPEN**（待 Agent 0 新 PCB 快照回读与 `RFQ-04` 实盘 DFM） |
| `G13 / G16` (整机 ≤50 g) | `OPEN_RFQ_AND_WEIGHING` | FreeCAD 体积实算 A0 净重 `38.872 g`（+8% `41.982 g`）；A1 含未验证光学假设 `47.124 g` | **维持 OPEN**（未经实物样机称重与光学重量确认） |
| `G18 / G19 / G30` (RFQ-01/03/04) | `OPEN_RFQ` | 导出 12 份 STL 及 `MECH-05/11` 免开模规格 | **维持 OPEN**（未获供应商正式盖章报价） |
| `G22` (USB-C / 近耳麦 / 扬声器 3D) | `OPEN_CAD` | 3D 声学通道、进音孔与 USB-C 建模完成并暴露 3 项 PCB 接口修正项 | **维持 OPEN**（待 Agent 0 同步及实物声学测试） |
| `G24 / G27` (A1 零改板光学预留) | `OPEN_OPT_ICD` | 双目光机可调槽 + 可换镜片框 + 2×DF40C-20DP 空间闭环 | **维持 OPEN**（待独立光学项目 ICD 冻结） |
| `G32` (10,000 次动态 FPC 与铰链寿命) | `OPEN_BENCH` | IPC-2223 单层中性轴 `12 µm RA` 铜 `R≥1.85 mm`、应变 `≤0.324%` 几何验证通过 | **维持 OPEN**（未经 10,000 次实体弯折台架测试） |

> **强制诚实声明**：本候选仅完成 FreeCAD 1.1.3 几何装配、运动学碰撞、公差栈与理论质量重心核算。**实物结构强度、跌落冲击、铰链与 FPC 疲劳寿命、声学 SPL/漏音性能、35 °C 实测壳温及长时间佩戴舒适性均未经实物验证，严禁宣称通过。**
