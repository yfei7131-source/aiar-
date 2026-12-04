# ZYD HALO ME-02｜精细联合机械装配与制造工程（`agent/me-02`）

**窗口 / 分支**：`04_ME` / `agent/me-02`（唯一写域：`mechanical/`）
**基线锚点**：`origin/main = f5246ac7ec02c99c6141a1f518358347410feaa0`；`R5-R6-R2 MASTER = 366076e02ee057fcca0ee8e22cde7943366c8b95`（ZIP SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`）；继承 `ME-01`（`81c947e339586f6953c557fc6339ed7da70efa46`）
**治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / WAIT_SNAP-1 & WAIT_FINAL`

---

## 1. 核心交付目录

| 路径 | 说明 |
|---|---|
| [`MECHANICAL_INTERFACE.json`](./MECHANICAL_INTERFACE.json) | 跨窗结构接口 SSOT（`ME-02-v2.0-R3-PHASE-A-CANDIDATE`）：三板外框/厚度/坐标变换、分区限高、禁布与基准缺口、连接器与 FPC 弯折限制、双目 A1 光学预留及 `WAIT_SNAP-1` 门禁状态 |
| [`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json`](./PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json) / [`.md`](./PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.md) | 致窗口 `00` 的结构化 Pre-SNAP-1 ECO 请求（`ECO-ME-01A/01B, 02, 03, 04, 05`） |
| [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](./AGENT5_MANUFACTURING_COST_CONSTRAINTS.json) / [`.md`](./AGENT5_MANUFACTURING_COST_CONSTRAINTS.md) | 对齐 `05_SCM`（`0bb61a0`）的 A0 免开模工艺路线（`MECH-05/08/09/10/11`）与 BOM 限高联审 |
| [`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`](./cad/ZYD_HALO_ME02_Master_Assembly.FCStd) & [`.step`](./cad/ZYD_HALO_ME02_Master_Assembly.step) | 原生可编辑 FreeCAD 1.1.3 主装配体与整机 STEP（含 6 大子装配 [`cad/subassemblies/`](./cad/subassemblies/) 与 42 件可追溯 [`cad/step_library/`](./cad/step_library/) 及置信度清单 [`COMPONENT_STEP_MANIFEST.csv`](./cad/step_library/COMPONENT_STEP_MANIFEST.csv)） |
| [`manufacturing/stl_a0_zero_tooling/`](./manufacturing/stl_a0_zero_tooling/) | 12 件 A0 免开模直接询价/打样 STL（`RFQ-04` / `MECH-05`）及 [`PART_LIST_DFM_PROCESS_MATRIX.csv`](./manufacturing/PART_LIST_DFM_PROCESS_MATRIX.csv)、[`ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md`](./manufacturing/ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md) |
| [`drawings/`](./drawings/) | 5 套 ME-02 二维关键尺寸工程图（`DWG_01..DWG_05`：`.svg` + `.png` + `.dxf`） |
| [`reports/ME02_PHASE_A_CAVITY_RELIEF_TRADE_STUDY.json`](./reports/ME02_PHASE_A_CAVITY_RELIEF_TRADE_STUDY.json) | Phase A 机械先行腔体让位 FreeCAD 1.1.3 5 方案实体对比（`M0..M3B`） |
| [`reports/ME02_INTERFERENCE_KINEMATICS_REPORT.json`](./reports/ME02_INTERFERENCE_KINEMATICS_REPORT.json) | 860 对定向静态 B-Rep 检查、ANT1 RF 净距、0–90° 折叠与 88°/88° 共折、快拆轨迹及 IPC-2223 应变报告 |
| [`reports/ME02_TOLERANCE_STACKUP_REPORT.json`](./reports/ME02_TOLERANCE_STACKUP_REPORT.json) | 14 链 WC & RSS 公差栈（含 `TOL-03A` ECO-ME-01A vs `TOL-03B` M2 纯机械腔定量对比） |
| [`reports/ME02_MASS_COG_BUDGET_REPORT.json`](./reports/ME02_MASS_COG_BUDGET_REPORT.json) | A0 `MECH-05` 实算质量（`40.091 g` 净重 / `43.298 g` +8%）、3D 质心与显式置信度分层（70.7% B-Rep / 4.5% 规格书 / 24.8% 未称重 RFQ） |
| [`reports/ME02_INCREMENTAL_DIFF_VS_ME01.md`](./reports/ME02_INCREMENTAL_DIFF_VS_ME01.md) | ME-01 → ME-02 增量差异与 PCB2 谱系审计 |
| [`reports/ME02_ENGINEERING_SUMMARY_AND_GATES.md`](./reports/ME02_ENGINEERING_SUMMARY_AND_GATES.md) | 综合验证总表、`WAIT_SNAP-1`/`WAIT_FINAL` 待输入清单与 Gate 建议 |
| [`reports/ME02_EXECUTION_LOG.txt`](./reports/ME02_EXECUTION_LOG.txt) & [`reports/SHA256SUMS.txt`](./reports/SHA256SUMS.txt) | 实跑工具版本、完整命令、退出码、原始日志与全量 SHA-256 校验清单 |

---

## 2. Phase C (`SNAP-1`) / Phase D (`FINAL`) 一键复算命令

当窗口 `00` 发布 `SNAP-1` 或 `FINAL` 官方三板 `.kicad_pcb` 后，在本地复用 FreeCAD 1.1.3（`/mnt/d/ZYD-Toolchain/freecad`）依次执行：

```bash
# 1. 从新 PCB 目录或 ZIP 抽取不可变坐标快照（前缀无关，不修改 PCB 原文件）
python mechanical/baseline_snapshot/sync_pcb_snapshot.py --src <SNAP1_DIR_OR_ZIP> --out mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json --tag SNAP-1

# 2. 在 FreeCAD 1.1.3 中重建装配体并执行全套 B-Rep 干涉/运动学/公差/质量复验
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_verification_suite.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json

# 3. 刷新 5 套 2D 关键尺寸工程图
python mechanical/cad/generate_2d_drawings.py
```

> **诚实边界声明**：所有 FreeCAD B-Rep 零干涉与解析计算均不构成实物验证；结构强度、跌落、10,000 次铰链/FPC 疲劳寿命、开放声学 SPL、35 ℃ 壳温、实物称重与佩戴舒适度均为 `NOT_RUN / UNVERIFIED`。
