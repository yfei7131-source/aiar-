# ZYD HALO｜IC01-R1-O-04（`engineering/me/ic01_r1o/`）

本目录为 `ZYD-HALO-04-ME` 按 `DEC-48` 与固定任务计划 `d249bea4`（Blob `e60d9baf01460d9b75a299506ad094b64b219aaa`）生成的**隔离增量机械、热管理及质量可实现性评估证据**。

- **治理状态**：`NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized=false`｜**不修改正式 338-FP PCB、不扩板、不批准 APG 切口、不冻结机械方案**。
- **核心裁定**：**`REWORK`（固定 Route A 与 Route B 在现有 `42×7.8 / 30×7.4 mm` 板框内均无法完成物理工程集成）**。
- **复现命令**（WSL2 原生 FreeCAD `1.1.3`）：
  ```bash
  export PYTHONDONTWRITEBYTECODE=1
  export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib
  export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
  /mnt/d/ZYD-Toolchain/freecad/bin/python -u -B engineering/me/ic01_r1o/run_me_ic01_r1o_verify.py
  ```

## 目录文件清单
- `PREFLIGHT_CHECK.json` / `R1O_INPUT_LOCK.json` — 固定输入 Commit、Blob SHA-1、SHA-256 及工具版本锁
- `run_me_ic01_r1o_verify.py` — 完整可复现原生 FreeCAD `1.1.3` 验证脚本
- `FREECAD_NATIVE_R1O.log` — 原生执行日志（退出码 `0`）
- `ME_R1O_OM1_OM2_OM3_VERIFICATION.json` — OM1/OM2/OM3 全量结构化数据、碰撞详情、公差链、热/质量分析与最小布局约束矩阵
- `ROUTE_AB_COMPONENT_AND_COLLISION_MATRIX.csv` — Route A/B 逐器件坐标、包络依据、放置状态、2D/3D 间隙及碰撞清单
- `ME_R1O_MASS_LEDGER.csv` — Route A / Route B / R1-L 独立质量账本（TR90/SLA 互斥、`+8%` 仅乘一次、A0/A1 6/7/8 g 分列）
- `HALO_R1O_RouteA_Isolated_Feasibility.FCStd` / `.step` — Route A 隔离可行性 CAD 与回读核实 STEP（`81` 实体）
- `HALO_R1O_RouteB_Isolated_Feasibility.FCStd` / `.step` — Route B 隔离可行性 CAD 与回读核实 STEP（`76` 实体）
- `CAD_VIEW_R1O_ROUTE_AB_FEASIBILITY.png` — 4 面板原生 3D B-Rep、抽屉原理溢出、高度公差与 2D 碰撞图
- `SIGNOFF.json` / `DELIVERY_SUMMARY.md` — 正式签认与中文摘要
