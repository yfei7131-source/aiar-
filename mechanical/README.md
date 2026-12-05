# ZYD HALO ME-02（`IC01-R1`）｜精细机械装配、整机对账与极限堆叠工程（`agent/me-02`）

- **窗口 / 分支**：`04_ME` / `agent/me-02`（唯一写域：`mechanical/`，PR #9 OPEN）
- **基线锚点**：中央 `origin/main` `72420069cd2ab8ac27e9b2ac2e45d0053932aa71`｜审计 `00_MASTER` `284696a2eaba8f5ec571d78a3637cde177cfd4d5`（228 封装）｜对齐 `05_SCM` `c06ee9d2` / `02_FW` `9a7a83e9`
- **治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / IC01-R1 RECONCILED / SNAP-1 WAIT_INPUT`

---

## 1. `IC01-R1` 核心交付目录

| 路径 | 说明 |
|---|---|
| [`ME_INTERFACE_v2.2.json`](./ME_INTERFACE_v2.2.json) & [`MECHANICAL_INTERFACE.json`](./MECHANICAL_INTERFACE.json) | `ME_INTERFACE_v2.2` 候选 SSOT（两者字节级同步）：三板外框/基准缺口（采纳 `19.50/15.00/3.80`）、`GCT USB4505-GF-A` (`3.16mm`) 首选批准与 `9.50×3.60mm` 扩宽壳开口、`DMP2240UW-7` 分区签认、FPC/光学预留与 `WAIT_INPUT` |
| [`ME_ECO_CLOSURE.csv`](./ME_ECO_CLOSURE.csv) | 上一轮 5 项机械 ECO（`ECO-ME-01A..05`）在 `284696a2` 中的逐条落实核查表与剩余 3 项极小收口动作 |
| [`ME_KEEP_OUT_AND_HEIGHT.json`](./ME_KEEP_OUT_AND_HEIGHT.json) | 供 `00_MASTER` / `06_EDA` 直接消费的机读坐标、包络、禁布区、限高分区及 `C2/C3/Q_REV_RR/C5` 即插即用整改建议 |
| [`VOLUME_UTILIZATION.csv`](./VOLUME_UTILIZATION.csv) | FreeCAD 1.1.3 B-Rep 精确计算的 7 分区空腔模型（镜腿/迷你腿/前框眉框/A1光学腔/鼻托），严格区分有效、禁用与剩余空间 |
| [`WEIGHT_BUDGET.csv`](./WEIGHT_BUDGET.csv) | 基于 A0 `43.332g`→`43.360g` 与 A1 `48.45g`→`48.478g` 的 D09 `<40g` 差距分析（保留全部四电池容量与功能；**非审批硬门禁**） |
| [`THERMAL_STACKUP_PROPOSAL.md`](./THERMAL_STACKUP_PROPOSAL.md) | 主芯片热源、外排导热路径（TIM+APG 避让 ANT1）、内侧隔热与 2× 皮肤 NTC 候选方案（显式 `ESTIMATED / NOT_RUN`） |
| [`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`](./cad/ZYD_HALO_ME02_Master_Assembly.FCStd) & [`.step`](./cad/ZYD_HALO_ME02_Master_Assembly.step) | 原生可编辑 FreeCAD 1.1.3 增量主装配体与整机 STEP（228 封装基线、44 件 [`cad/step_library/`](./cad/step_library/) 含 `CONN_GCT_USB4505_MIDMOUNT.step`） |
| [`reports/ME02_IC01_R1_MASTER_284696a2_AUDIT.json`](./reports/ME02_IC01_R1_MASTER_284696a2_AUDIT.json) & [`ME02_IC01_R1_DELIVERY_SUMMARY.md`](./reports/ME02_IC01_R1_DELIVERY_SUMMARY.md) | `284696a2` 全量 228 封装 FreeCAD B-Rep 审计证据与 `IC01-R1` 工程总结报告 |
| [`drawings/`](./drawings/) & [`manufacturing/stl_a0_zero_tooling/`](./manufacturing/stl_a0_zero_tooling/) | 5 套刷新 2D 关键尺寸工程图（`.svg/.png/.dxf`）及 12 件 A0 免开模打样 STL |
| [`reports/ME02_EXECUTION_LOG.txt`](./reports/ME02_EXECUTION_LOG.txt) & [`reports/SHA256SUMS.txt`](./reports/SHA256SUMS.txt) | 全流程真实命令、工具版本、退出码与全目录 SHA-256 清单 |

---

## 2. `SNAP-1` / 新 ECO 增量复验一键命令

```bash
# 1. 抽取新 PCB 只读坐标快照
python mechanical/baseline_snapshot/sync_pcb_snapshot.py --source <SNAP1_DIR> --out mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json --snapshot-tag SNAP-1

# 2. 在本地 FreeCAD 1.1.3 中执行增量装配、全套验证与体积/干涉审计
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_verification_suite.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_ic01_r1_audit_and_volumes.py
```

> **诚实边界声明**：所有 FreeCAD B-Rep 与解析结果均不代表实物通过；结构强度、跌落、10,000 次铰链/FPC 寿命、声学 SPL、35°C 热测试（`G26`）、实物称重（`G13/G16`）与佩戴舒适度均为 `NOT_RUN / UNVERIFIED`；D09 `<40g` 为未批准优化提案，现行硬门禁仍为 `≤50g`。
