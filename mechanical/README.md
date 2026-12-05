# ZYD HALO ME-02（`IC01-R1-B`）｜最新整机机械增量签认工程（`agent/me-02`）

- **窗口 / 分支**：`04_ME` / `agent/me-02`（唯一写域：`mechanical/`，PR #9 OPEN）
- **机械签认结论**：**`REWORK`**（详见 [`ME_SIGNOFF.json`](./ME_SIGNOFF.json)，绑定 `00_MASTER` `ab28e60` 263 封装实际硬件输入；`257/263` 通过，仅余 4 项 PCB 侧定点整改 `RWK-01..04`，**零外壳重设计**）
- **基线锚点**：中央 `origin/main` `463ca538407612e8be88fa1afe76e46fcd3cb837`｜唯一 `00_MASTER` 输入 `ab28e60cec9fb773c69b2308f06a00530b010cae`（263 封装：`PCB1=b0c4ae773d61`, `PCB2=abd913a6181e`, `PCB3=97a9f68be843`）｜唯一 `05_SCM` 参考 `c3bc430a0e99db8c7c40cc0c83efb1c58f4ce949`
- **治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / IC01-R1B REWORK / SNAP-1 WAIT_INPUT`

---

## 1. `IC01-R1-B` 核心交付目录

| 路径 | 说明 |
|---|---|
| [`ME_SIGNOFF.json`](./ME_SIGNOFF.json) | **机械签认主结论（`REWORK`）**：绑定 `ab28e60` 及三板 SHA-256，列出 4 项阻塞签认的实证整改（`RWK-01..04`）、已批准关闭项与未验证边界 |
| [`PCB_CAD_COORDINATE_MATCH.csv`](./PCB_CAD_COORDINATE_MATCH.csv) | `ab28e60` 全量 **263 颗** PCB 封装与 FreeCAD 1.1.3 世界坐标、实际高度、限高分区及逐件对账结果（`257 PASS / 6 REWORK`） |
| [`ME_ECO_CLOSURE.csv`](./ME_ECO_CLOSURE.csv) | 上一轮 5 项机械 ECO（`ECO-ME-01A..05`）在 `ab28e60` 中的真实落实核查表（`ECO-ME-03/05 CLOSED`，`ECO-ME-01A/02/04 PARTIAL_OPEN`） |
| [`ME_KEEP_OUT_AND_HEIGHT.json`](./ME_KEEP_OUT_AND_HEIGHT.json) | 供 `00_MASTER` / `06_EDA` 直接消费的 `v2.3_IC01_R1B` 机读禁布区、限高分区、公差与 `RWK-01..04` 即插即用坐标 |
| [`ME_INTERFACE_v2.2.json`](./ME_INTERFACE_v2.2.json) & [`MECHANICAL_INTERFACE.json`](./MECHANICAL_INTERFACE.json) | 跨窗口机械接口 SSOT（`v2.3_IC01_R1B`，两者字节级同步）：基准缺口（`25.50/12.00/3.50`）、`GCT USB4505-03-0-A` (`3.16mm` / `9.24mm` / `R=0.40mm` / `4× TH stakes`)、`NTS4101PT1G` (`1.00mm max`)、FPC 与光学预留 |
| [`WEIGHT_BUDGET.csv`](./WEIGHT_BUDGET.csv) | 基于 `ab28e60` 263 封装与最新 BOM 的重量预算（A0 净重 `40.163g` / `+8%` **`43.376g`**，A1 占位 `+8%` `48.494g`）及 D09 `<40g` 差距分析（不缩减四电池容量或功能；**非已批准硬门禁**） |
| [`VOLUME_UTILIZATION.csv`](./VOLUME_UTILIZATION.csv) | FreeCAD 1.1.3 7 分区 B-Rep 空间占用模型（有效利用率 `43.0%`，A0 剩余 `7372.3mm³` 明确区分非连续碎片间隙 vs ~`1780mm³` 最大连续空腔） |
| [`THERMAL_STACKUP_DELTA.md`](./THERMAL_STACKUP_DELTA.md) | `ab28e60` 热路径增量对账：`U1/U11/U20` EPAD 散热过孔、APG 扩散层、`TH_SKIN_R/L` 位于 B.Cu 隔热衬垫内侧的板载代理标定建议（显式 `NOT_RUN / ESTIMATED_ONLY`） |
| [`cad/ZYD_HALO_ME02_Master_Assembly.FCStd`](./cad/ZYD_HALO_ME02_Master_Assembly.FCStd) & [`.step`](./cad/ZYD_HALO_ME02_Master_Assembly.step) | 原生可编辑 FreeCAD 1.1.3 增量主装配体与整机 STEP（263 封装基线、`25.50/12.00/3.50` 基准缺口、44 件 [`cad/step_library/`](./cad/step_library/)） |
| [`reports/ME02_IC01_R1B_MASTER_ab28e60c_AUDIT.json`](./reports/ME02_IC01_R1B_MASTER_ab28e60c_AUDIT.json) | `ab28e60` 263 封装原生 FreeCAD 1.1.3 B-Rep 干涉、公差（`14/14`）、运动学（`0°..90°` + `88°/88°` + QR 拔插）审计证据 |
| [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](./AGENT5_MANUFACTURING_COST_CONSTRAINTS.json) | 与 `05_SCM c3bc430` 完全对齐的制造/成本约束（修正 `NST3946DXV6T1G` & `7D040000E01`，签认 `R=0.40mm` U 槽内角与 PCB3 4L） |
| [`reports/ME02_EXECUTION_LOG.txt`](./reports/ME02_EXECUTION_LOG.txt) & [`reports/SHA256SUMS.txt`](./reports/SHA256SUMS.txt) | 全流程真实命令、FreeCAD 1.1.3 退出码与全目录 SHA-256 校验清单 |

---

## 2. 复验命令（`RWK-01..04` 修复后或 `SNAP-1` 回归）

```bash
# 1. 抽取最新 PCB 只读坐标快照
python mechanical/baseline_snapshot/sync_pcb_snapshot.py --source <PCB_DIR> --out mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json --snapshot-tag SNAP-1

# 2. 在本地 FreeCAD 1.1.3 中执行增量装配、全套验证与回归审计
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me02_assembly.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_verification_suite.py --snapshot mechanical/baseline_snapshot/pcb_layout_snapshot_snap1.json
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me02_ic01_r1b_regression.py
```

> **诚实边界声明**：所有 FreeCAD B-Rep 与解析结果均不代表实物通过；结构强度与跌落（`G33`）、10,000 次铰链/FPC 寿命（`G32`）、声学 SPL/麦克风（`G29`）、35°C 皮肤温升测试（`G26`）、实物称重（`G13/G16`）与佩戴舒适度（`G17`）均为 `NOT_RUN / UNVERIFIED`；D09 `<40g` 仅为未批准优化提案，现行硬门禁仍为 `≤50g`。
