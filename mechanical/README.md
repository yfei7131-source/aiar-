# ZYD HALO ME-02（IC01）｜精细联合机械装配与制造工程（`agent/me-02`）

**窗口 / 分支**：`04_ME` / `agent/me-02`（唯一写域：`mechanical/`，PR #9 OPEN）
**基线锚点**：中央基线 `81b03afa7c0262f8b7ad2db6edc483978b0614c8`；R2 归档 `366076e`（ZIP `9390b670...`）；审计 `00_MASTER` 暂存 ECO `79af0b68`（226 封装）；对齐 `05_SCM` `b3b7db67`
**治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / IC01-1 PASS / IC01-3 WAIT_INPUT (SNAP-1)`

---

## 1. 核心交付目录

| 路径 | 说明 |
|---|---|
| [`MECHANICAL_INTERFACE.json`](./MECHANICAL_INTERFACE.json) | 跨窗结构接口 SSOT（`ZYD_HALO_MECHANICAL_INTERFACE_v2.1_IC01`）：三板外框/6L 通孔+PCB3 4L 认可、分区限高、禁布与零冲突基准缺口、FPC 弯折限制、双目 A1 光学预留及 `WAIT_INPUT` 清单 |
| [`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json`](./PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json) / [`.md`](./PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.md) | 基于 `79af0b68` 实测审计的 Pre-SNAP-1 ECO 请求（`IC01-ECO-01..05`）与 `MK2` 正式裁定 |
| [`reports/ME02_IC01_ECO_STAGING_79af0b68_AUDIT.json`](./reports/ME02_IC01_ECO_STAGING_79af0b68_AUDIT.json) & [`ME02_IC01_DELIVERY_AND_WAIT_INPUT.md`](./reports/ME02_IC01_DELIVERY_AND_WAIT_INPUT.md) | 226 封装全量 FreeCAD 1.1.3 B-Rep 审计结果、IC01 增量交付报告与 `WAIT_INPUT` 交接清单 |
| [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](./AGENT5_MANUFACTURING_COST_CONSTRAINTS.json) / [`.md`](./AGENT5_MANUFACTURING_COST_CONSTRAINTS.md) | 对齐 `05_SCM`（`b3b7db67`）的 A0 免开模工艺路线（`MECH-05/08/09/10/11`）、6L 通孔/PCB3 4L 认可与 BOM 限高联审 |
| [`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`](./cad/ZYD_HALO_ME02_Master_Assembly.FCStd) & [`.step`](./cad/ZYD_HALO_ME02_Master_Assembly.step) | 原生可编辑 FreeCAD 1.1.3 主装配体与整机 STEP（含 6 大子装配、43 件可追溯 [`cad/step_library/`](./cad/step_library/) 含新增 `DIODE_SOD923_VMN2M_RB521CM.step` 及置信度清单） |
| [`manufacturing/stl_a0_zero_tooling/`](./manufacturing/stl_a0_zero_tooling/) | 12 件 A0 免开模直接询价/打样 STL（`RFQ-04` / `MECH-05`）及 [`PART_LIST_DFM_PROCESS_MATRIX.csv`](./manufacturing/PART_LIST_DFM_PROCESS_MATRIX.csv)、[`ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md`](./manufacturing/ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md) |
| [`drawings/`](./drawings/) | 5 套 ME-02 二维关键尺寸工程图（`DWG_01..DWG_05`：`.svg` + `.png` + `.dxf`） |
| [`reports/ME02_EXECUTION_LOG.txt`](./reports/ME02_EXECUTION_LOG.txt) & [`reports/SHA256SUMS.txt`](./reports/SHA256SUMS.txt) | 实跑工具版本、完整命令、退出码、原始日志与全量 SHA-256 校验清单 |

---

## 2. `IC01-3` (`SNAP-1`) / `FINAL` 一键复算命令

当窗口 `00` 正式发布 `SNAP-1` 或 `FINAL` 官方三板 `.kicad_pcb` 后，在本地复用 FreeCAD 1.1.3（`/mnt/d/ZYD-Toolchain/freecad`）依次执行：

```bash
# 1. 从新 PCB 目录或 ZIP 抽取不可变坐标快照（前缀无关，不修改 PCB 原文件）
python mechanical/baseline_snapshot/sync_pcb_snapshot.py --source <SNAP1_DIR_OR_ZIP> --out mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json --snapshot-tag SNAP-1

# 2. 在 FreeCAD 1.1.3 中重建装配体并执行全套 B-Rep 干涉/运动学/公差/质量复验
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_verification_suite.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json

# 3. 刷新 5 套 2D 关键尺寸工程图
python mechanical/cad/generate_2d_drawings.py
```

> **诚实边界声明**：所有 FreeCAD B-Rep 零干涉与解析计算均不构成实物验证；结构强度、跌落、10,000 次铰链/FPC 疲劳寿命、开放声学 SPL、35 ℃ 壳温、实物称重与佩戴舒适度均为 `NOT_RUN / UNVERIFIED`。
