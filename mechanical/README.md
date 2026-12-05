# ZYD HALO ME-02（`IC01-R1-C-VERIFY-04`）｜314 封装联合装配、双电池重量与热管理增量签认（`agent/me-02`）

- **窗口 / 分支**：`04_ME` / `agent/me-02`（唯一写域：`mechanical/`，PR #9 OPEN）
- **机械签认裁定**：**`REWORK`**（详见 [`ME_SIGNOFF.json`](./ME_SIGNOFF.json) 与 [`DELIVERY_SUMMARY.md`](./DELIVERY_SUMMARY.md)）
- **基线锚点**：中央 `c07bf949cba802f962a12e9d8d50810e81f4612f`｜`00_MASTER` 固定输入 `8e0a2cee97a2b8948fa9090ac93d2801814a4d3d`（**314 封装**：`PCB1=164 / PCB2=134 / PCB3=16`）｜起始 HEAD `b00fd78019b48ca0e567f432983d09c4c64a6fa0`
- **治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / IC01-R1C_REWORK / SNAP-1 BLOCKED`

---

## 1. 核心交付索引

| 文件 | 说明 |
|---|---|
| [`DELIVERY_SUMMARY.md`](./DELIVERY_SUMMARY.md) | `IC01-R1-C-VERIFY-04` 完整交付总结（任务 A/B/C、历史 `90/153/4` 覆盖性、双电池、热风险与 ECO 建议） |
| [`ME_SIGNOFF.json`](./ME_SIGNOFF.json) | 机读机械签认裁定（**`REWORK`**）、`RWK-01..04` 矩阵、`ME-R1C-01..06` 阻塞缺陷及近似模型/实测缺口声明 |
| [`ME_ECO_CLOSURE.csv`](./ME_ECO_CLOSURE.csv) | `RWK-01..04` 及本轮新增机械 ECO 逐条核查表 |
| [`PCB_CAD_COORDINATE_MATCH.csv`](./PCB_CAD_COORDINATE_MATCH.csv) | `8e0a2cee` 全部 **314 颗** 封装（164/134/16）的装配映射、世界坐标、模型类别、高度、边距与碰撞对账 |
| [`ME_KEEP_OUT_AND_HEIGHT.json`](./ME_KEEP_OUT_AND_HEIGHT.json) & [`ME_INTERFACE_v2.2.json`](./ME_INTERFACE_v2.2.json) & [`MECHANICAL_INTERFACE.json`](./MECHANICAL_INTERFACE.json) | 跨窗口机读禁布/限高与机械接口 SSOT（`v2.4_IC01_R1C`，后两者字节级同步） |
| [`WEIGHT_BUDGET.csv`](./WEIGHT_BUDGET.csv) | `PACK-142`（优先，A0 `+8%` = `42.767 g`）与 `PACK-149`（备选，A0 `+8%` = `43.361 g`）逐件重量、密度来源与 `<40 g` 减重机会 |
| [`VOLUME_UTILIZATION.csv`](./VOLUME_UTILIZATION.csv) | FreeCAD 1.1.3 B-Rep 7 分区空间利用率（同步覆盖 `PACK-149` 与 `PACK-142`） |
| [`THERMAL_STACKUP_DELTA.md`](./THERMAL_STACKUP_DELTA.md) | 314 封装热路径、有来源材料物性、`TH_SKIN_R` 后移预警与四电池/降级工况热风险分析（`NOT_RUN / ANALYTICAL_ESTIMATE_ONLY`） |
| [`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`](./cad/ZYD_HALO_ME02_Master_Assembly.FCStd) & [`.step`](./cad/ZYD_HALO_ME02_Master_Assembly.step) | 原生可编辑 FreeCAD 1.1.3 装配工程（314 封装、9.24×4.65 R=0.40 U 槽、4×TH 固定脚、APG `MK1` 避让、46 件 [`cad/step_library/`](./cad/step_library/)） |
| [`drawings/`](./drawings/) & [`manufacturing/stl_a0_zero_tooling/`](./manufacturing/stl_a0_zero_tooling/) | 5 套刷新 2D 关键尺寸工程图（`.svg/.png/.dxf`）及 12 件 A0 免开模打样 STL |
| [`reports/ME02_IC01_R1C_MASTER_8e0a2cee_AUDIT.json`](./reports/ME02_IC01_R1C_MASTER_8e0a2cee_AUDIT.json) & [`reports/ME02_EXECUTION_LOG.txt`](./reports/ME02_EXECUTION_LOG.txt) & [`reports/SHA256SUMS.txt`](./reports/SHA256SUMS.txt) | 原生 FreeCAD 1.1.3 全量 314 封装审计证据、公差（`17/17`）/质量/碰撞报告、命令日志与全目录 SHA-256 清单 |

---

## 2. 一键原生复现（FreeCAD 1.1.3）

```bash
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_verification_suite.py
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_ic01_r1c_verify.py
```

> **诚实边界声明**：结构强度/跌落（`G33`）、铰链/FPC 万次疲劳（`G32`）、声学（`G29`）、实体皮肤温升（`G26`）、实体称重（`G13/G16`）与佩戴舒适度（`G17`）全部保持 **`OPEN / NOT_RUN`**；近似模型（`RFQ-01..05` 电池/扬声器/快拆/摄像头及 A1 光学腔）不代表最终装配通过；A0 不等待光学专项。
