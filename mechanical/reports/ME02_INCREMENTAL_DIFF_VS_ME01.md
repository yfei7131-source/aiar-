# ZYD HALO ME-02｜增量差异报告（ME-01 `81c947e` / R6-R1 → ME-02 `agent/me-02` / R6-R2 `366076e`）

- **执行窗口**：`04_ME`（ME-02 精细联合装配）
- **基线来源**：继承 `ME-01`（`origin/agent/me-01` = `81c947e339586f6953c557fc6339ed7da70efa46`），基线重锚定至 `origin/main`（`f5246ac7ec02c99c6141a1f518358347410feaa0`）及官方 R5-R6-R2 MASTER 归档（`366076e02ee057fcca0ee8e22cde7943366c8b95`，ZIP SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`）。
- **未重复项**：T03 已通过的 **247 项名义包络检查** 保持 `INHERITED_PASS_NOT_RERUN`，未重复运行。

---

## 1. PCB 基线增量审计（R6-R1 → R6-R2 MASTER + PCB2 谱系核查）

| 审计维度 | ME-01 基线（R6-R1） | ME-02 实测（R6-R2 MASTER `366076e`） | 机械工程影响与处理 |
|---|---|---|---|
| **归档完整性** | 本地快照 | `3,358,738 B`，319 条目 CRC `PASS`，SHA-256 精确吻合 | 直接由 `sync_pcb_snapshot.py` 从只读 ZIP 抽取 `pcb_layout_snapshot_r6r2.json`（不修改归档） |
| **三板尺寸与 190 封装坐标** | PCB1 `42.0×7.8`（97）、PCB2 `30.0×7.4`（86）、PCB3 `17.0×7.4`（7） | **0 板框变化、0 封装坐标/旋转/层面变化** | R6-R2 未处理 `J_TAIL_1`（仍 `B.Cu 36.20, 3.90`）、未补 `PCB3` USB-C 沉板槽、未移 `MK2` |
| **PCB2 交付 vs 执行谱系差异**（支撑 Phase A0 真值表） | 未审计 | 交付态 `PCB2`（`289,760 B`, `f2d4b2dc...`）vs 执行态 `PCB2`（`287,430 B`, `7bb422ea...`）实测 **0 板框差异、0 封装坐标差异**（仅走线/过孔差异） | 两份 PCB2 机械装配 **100% 等价**；当前快照以官方交付包 `f2d4b2dc...` 为准 |
| **封装库前缀变更** | `HALO_R5R4:*` / `HALO_R6R1:*` | 全量切换为 **`HALO_R6R2:*`**（37 类短名） | 升级 `component_package_catalog.json` 为前缀无关短名索引（`v2.0`），原生兼容 `SNAP-0/SNAP-1/FINAL` |
| **R6-R2 BOM 器件高度增量** | `0201` 按 `0.25 mm`；`DMP2160UW-7`（0.95 mm） | `U5-05H`（`GRM0335C1E472JE01` 0201 C0G/NP0）升至 **`0.33 mm`**；`SCM-01` 提出 `NTS2101PT1G`（0.95 mm）替代 NRND `DMP2160UW-7`、`MCP6566/TLV7041`（1.00 mm） | 同步更新目录 `PASSIVE_0201 = 0.33 mm` 并在 FreeCAD 重跑全检（`0` 碰撞、`TOL-03A` 由 `+0.65` 微调至 `+0.62 mm WC` 仍 `PASS`）；经 `ECO-ME-05` 严正否决 `SCM-01 CAND-23-WARN`（1.80 mm `T520A107`）与 `CAND-24-WARN`（1.10 mm `DMP2035U-7`） |

---

## 2. Phase A 机械先行让位研究与跨窗 ECO 交付增量

| 项目 | ME-01 状态 | ME-02 增量进展 |
|---|---|---|
| **`J_TAIL_1` vs `SPK_R_0712` 干涉（5.960 mm³）** | 仅发现冲突并建议移位 PCB | **新增 FreeCAD 1.1.3 5 方案实算对比**（`M0/M1/M2/M3A/M3B`）：证明纯结构前移扬声器腔 + 后导声管（`M2`）可在 **不改 PCB** 条件下将碰撞由 `5.960 → 0.0000 mm³`，但定量暴露两项结构无法单独消除的根因：① `J_TAIL_1` 在板内直接压盖 `MK1` 底孔密封圈（`1.049 mm³`）；② `Q3/Q4 (1.10 mm)` 区域 X 向 `WC = -0.15 mm`。据此给出主推 **`ECO-ME-01A`** 与最小改动兜底 **`ECO-ME-01B`**。 |
| **R6-R2 表格漏报根因定位** | 未溯源 R6-R2 CSV | 定位到 `DEVICE_TO_ENVELOPE_TRACEABILITY_r6r2.csv` 第 34/37 行按未插合 `0.90 mm` 估算 `J_TAIL_1`（漏算对插 `DF40C-10DS` 达 `1.50 mm`）且漏算对侧 `MK1 (0.98 mm)`，将真实 `3.28 mm` 局部堆叠低估为 `2.03 mm`。 |
| **Pre-SNAP-1 结构化 ECO 包** | 散落在 JSON 备注中 | 正式发布 [`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json`](../PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json) / [`.md`](../PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.md)（含 `ECO-ME-01A/01B, 02, 03, 04, 05` 位号/当前坐标/允许区间/禁布限高/物理理由/装配影响）。 |

---

## 3. 质量、置信度、接口与工程资产增量

| 工程指标 | ME-01（`81c947e`） | ME-02（`agent/me-02`） | 增量说明 |
|---|---|---|---|
| **A0 制造工艺与密度锚定** | 前框按 PA12 `1.01`、主镜腿按 `1.05 g/cm³` | 100% 对齐 `SCM-01` **`MECH-05`**（`JLC Black SLA 1.15` 前框 + `3201PA-F SLS 1.01` 镜腿） | CAD 密度与 `AGENT5_MANUFACTURING_COST_CONSTRAINTS.json v2.0` 完全一致 |
| **A0 净重 / 含 +8% 裕量** | `38.872 g` / `41.982 g` | **`40.091 g`** / **`43.298 g`**（距 50 g 裕量 **`6.702 g`**） | `+1.219 g` 全部来自前框 `SLA 1.15` 真实密度更新；仍显著低于 50 g 红线 |
| **A1 投影（含未验证 11.30 g 光学占位）** | `43.634 g` / `47.124 g` | **`44.830 g`** / **`48.416 g`**（`BLOCKED_OPTICAL_MASS_TBD`） | 显式标注独立光学仓未冻结、严禁当实测闭环 |
| **模型与质量置信度分层** | 仅区分 REAL / INTERIM | **新增显式置信度统计**：`70.7%` FreeCAD B-Rep 实体计算 / `4.5%` 原厂规格书 / **`24.8%`（9.95 g）待 RFQ-01..05 称重暂估** | 写入 `COMPONENT_STEP_MANIFEST.csv` 与 `ME02_MASS_COG_BUDGET_REPORT.json` |
| **公差链覆盖** | 13 链（12 候选 + 1 历史 MJF） | **14 链**（新增 `TOL-03B` 定量对比 M2 纯机械腔 `WC=-0.15 mm` vs `ECO-ME-01A` `WC=+0.62 mm`；`TOL-12` 使用 FreeCAD 实测 `1.186 mm` 净距） | 12/12 主方案公差链 WC+RSS 全 `PASS` |
| **坐标文本一致性修复** | `MECHANICAL_INTERFACE.json` 局部文本存在 0.50 mm 世界 Y 偏差（`-16.50 / -89.85 / -105.00`） | **全量统一至 FreeCAD SSOT**（`PCB1/2 Y_front=-17.00`、`PCB3 Y_front=-81.00`、`J_USB Y=-90.35`、`QR split=-105.50`） | 消除跨窗消费坐标歧义，同步刷新全部 5 套 2D 工程图（`.svg/.png/.dxf`） |
| **主装配体与脚本** | `ZYD_HALO_ME01_Master_Assembly.FCStd/.step` | `ZYD_HALO_ME02_Master_Assembly.FCStd`（`637,043 B`）/`.step`（`4,888,435 B`），支持 `--snapshot` 一键重算 `SNAP-1`/`FINAL` | 已移除冗余 ME-01 二进制副本（ME-01 永久保留于 `origin/agent/me-01`） |
