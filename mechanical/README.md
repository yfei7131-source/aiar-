# ZYD HALO ME-01｜精细机械装配与制造工程（独立成果目录）

**分支**：`agent/me-01`｜**结构版本**：`ME-01-v1.0-CANDIDATE`｜**本地 CAD 工具**：`FreeCAD 1.1.3`（`/mnt/d/ZYD-Toolchain/freecad`）
**治理状态**：`CANDIDATE / NOT FROZEN / NOT FOR FAB / NO_PROCUREMENT / PHYSICAL_STRENGTH_LIFE_COMFORT_UNVERIFIED`

---

## 1. 工程定位与边界

本目录将 PACK149 名义几何盒体模型推进为**具备实际 190 颗器件装配映射、原生 FreeCAD 1.1.3 参数化工程、运动学折叠/快拆验证、WC/RSS 公差栈分析与 A0 免开模制造依据**的独立机械工程候选。

- **严格隔离**：仅交付 `mechanical/` 独立机械工程，**零修改 Agent 0 正式 PCB**、不合并 `main`、不冻结外观、不冻结独立光学项目未决参数、不擅自采购。
- **零冗余计算**：明确继承 T03 已通过的 **247 项名义包络检查（90 壳体 + 153 内部 + 4 功率包络）** 不重复计算；仅对 ME-01 新增与变化的精细几何、运动姿态及器件实体开展 FreeCAD 1.1.3 真实 B-Rep 布尔干涉检查。
- **可变参数化架构**：由于 Agent 0 正在持续修改 PCB，全部三板轮廓及 190 颗器件坐标均通过 [`baseline_snapshot/sync_pcb_snapshot.py`](baseline_snapshot/sync_pcb_snapshot.py) 参数化读取，Agent 0 后续提交稳定快照后可一键重同步并重跑全量 FreeCAD 验证。

---

## 2. 目录结构与关键交付件

| 路径 | 用途与面向对象 |
|---|---|
| [`MECHANICAL_INTERFACE.json`](MECHANICAL_INTERFACE.json) | **跨窗口核心接口（Agent 0 / Agent 6 直接读取）**：三板轮廓与 USB-C 沉板槽、分区限高、RF/声学/导轨禁布区、连接器与插拔空间、FPC 路径与 IPC-2223 弯曲限制、可调双目光机预留、版本及未决参数 |
| [`AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](AGENT5_MANUFACTURING_COST_CONSTRAINTS.json) / [`.md`](AGENT5_MANUFACTURING_COST_CONSTRAINTS.md) | **跨窗口制造与成本约束（与 Agent 5 `agent/scm-01` `MECH-01..11` 对齐）**：A0 免开模混合制造工艺（采纳 `MECH-05 / MECH-08 / MECH-09 / MECH-10 / MECH-11`）、材料密度、零件精简及 RFQ-01..05 机械硬门槛 |
| [`cad/ZYD_HALO_ME01_Master_Assembly.FCStd`](cad/ZYD_HALO_ME01_Master_Assembly.FCStd) | **原生可编辑 FreeCAD 1.1.3 总装工程**（6 大结构子装分组 `SA01..SA06` + 全部 190 颗实装器件） |
| [`cad/ZYD_HALO_ME01_Master_Assembly.step`](cad/ZYD_HALO_ME01_Master_Assembly.step) | 完整 AP214/AP203 STEP 总装模型 + [`cad/subassemblies/SA01..SA06.step`](cad/subassemblies/) 分组子装 STEP |
| [`cad/step_library/`](cad/step_library/) | 可追溯器件 STEP 库（42 份独立 STEP）与 [`COMPONENT_STEP_MANIFEST.csv`](cad/step_library/COMPONENT_STEP_MANIFEST.csv)（严格区分 `REAL_COMPONENT_MODEL`、`INTERIM_ENVELOPE_MODEL`、`ADJUSTABLE_OPTICAL_RESERVATION`、`ACCESSORY_INTERFACE_RESERVATION`） |
| [`drawings/`](drawings/) | 5 张多视图二维关键尺寸工程图（`DWG_01..DWG_05`，每张同时提供 `.svg` + `.png` + AutoCAD R12 `.dxf`） |
| [`manufacturing/stl_a0_zero_tooling/`](manufacturing/stl_a0_zero_tooling/) | 12 份 A0 免开模结构件 STL（供 Agent 5 上传嘉立创 3D/SLS/SLA 做 `RFQ-04` 实价核验，**NOT FOR FAB**） |
| [`manufacturing/PART_LIST_DFM_PROCESS_MATRIX.csv`](manufacturing/PART_LIST_DFM_PROCESS_MATRIX.csv) | 逐件 CAD 体积、质量、材料、工艺、公差与 DFM 明细 |
| [`manufacturing/ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md`](manufacturing/ASSEMBLY_DISASSEMBLY_SERVICEABILITY_SOP.md) | 12 步装配顺序、紧固件清单、无损维修与 A0→A1 零改板升级拆装路径 |
| [`reports/ME01_INTERFERENCE_KINEMATICS_REPORT.json`](reports/ME01_INTERFERENCE_KINEMATICS_REPORT.json) | FreeCAD 1.1.3 真实 B-Rep 干涉检查、0°–90° 折叠运动学、88°/88° 双腿叠折、快拆轨迹与 FPC 应变原始结果 |
| [`reports/ME01_TOLERANCE_STACKUP_REPORT.json`](reports/ME01_TOLERANCE_STACKUP_REPORT.json) | 13 链 WC/RSS 公差栈实算结果（量化证明历史 PA12 MJF `±0.30 mm` 失败及 ME-01 方案收敛） |
| [`reports/ME01_MASS_COG_BUDGET_REPORT.json`](reports/ME01_MASS_COG_BUDGET_REPORT.json) | 基于 FreeCAD 实体体积 × 密度 + BOM 核算的整机质量（≤50 g）与三维重心分布 |
| [`reports/ME01_SENSOR_ACOUSTIC_IO_AUDIT.md`](reports/ME01_SENSOR_ACOUSTIC_IO_AUDIT.md) | 摄像头、近耳双麦、开放式扬声器与 USB-C 专项核查（含实测发现的 PCB 冲突整改项） |
| [`reports/ME01_ENGINEERING_SUMMARY_AND_GATES.md`](reports/ME01_ENGINEERING_SUMMARY_AND_GATES.md) | 总工程总结、与 PACK149/T03 增量差分、门禁影响与诚实未验证边界声明 |

---

## 3. 一键复现与 Agent 0 新 PCB 快照同步流程（本地 FreeCAD 1.1.3）

```bash
# 1. （当 Agent 0 提交新的稳定 PCB 快照后）重新解析三板坐标（不修改 PCB 源文件）
python mechanical/baseline_snapshot/sync_pcb_snapshot.py --pcb-dir <AGENT0_KICAD_DIR> --snapshot-tag <TAG>

# 2. 使用本地 FreeCAD 1.1.3 Python 重建原生总装、STEP/STL 库、跑 B-Rep 干涉/公差/质量并重出二维图
export MPLCONFIGDIR=/tmp/mpl
export XDG_CACHE_HOME=/tmp/cache
export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib:/mnt/d/ZYD-Toolchain/freecad/Mod
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/build_halo_me01_assembly.py
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/run_me01_verification_suite.py
/mnt/d/ZYD-Toolchain/freecad/bin/python mechanical/cad/generate_2d_drawings.py
```

---

## 4. 诚实工程边界声明（严禁超前宣称通过）

- **实物结构强度、跌落冲击、10,000 次铰链与动态 FPC 弯折疲劳寿命、声学 SPL/漏音曲线、35 °C 实测壳温及长时间佩戴舒适性均未经实物样机验证**，不得宣称物理门禁通过。
- `RFQ-01..05` 涉及的电芯（含 PCM 实际长度）、8-Pin 磁吸快拆、壳体实盘 DFM 与 0712 扬声器在供应商正式报价及实测称重回执前保持 `INTERIM_ENVELOPE_MODEL` 与 `OPEN` 状态。
- 独立光学项目的微显示器路线、光波导方案、FOV、眼盒、光机精确尺寸与质量保持 `TBD_DO_NOT_FREEZE`。
