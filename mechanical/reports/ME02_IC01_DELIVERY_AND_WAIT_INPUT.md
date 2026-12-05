# ZYD HALO ME-02（IC01）｜前置解锁交付报告与 `WAIT_INPUT` 交接清单

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`｜**执行窗口**：`04_ME`（独立分支 `agent/me-02`，PR #9 OPEN，唯一写域 `mechanical/`）
- **中央管理基线**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`（已完整读取 `STATE.md`、`CENTRAL_REVIEW.md`、`AGENT_INDEX.json`、`IC01_TASK_PLAN.md`）
- **本轮出口状态**：**`WAIT_INPUT`**（`IC01-1` 前置机械包络/跨窗审计与 ECO 交接 **`PASS`**；`IC01-3` `SNAP-1` 正式联合装配回归 **`WAIT_INPUT`**，严格等待 `00_MASTER` 正式发布 `SNAP-1` 后启动）
- **历史 38 项门禁**：维持 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`（D08 未批准；不合并 `main`、不投板、不采购、不冻结、不修改独立光学仓）

---

## 1. IC01 增量工程成果（相对 `6b171f40` 的实质推进）

1. **对窗口 `00` 暂存 ECO 三板（`79af0b68`，226 封装 = 190 基线 + 36 颗新增电源器件）完成真实 FreeCAD 1.1.3 全量 B-Rep 审计**：
   - 新增精确快照 [`pcb_layout_snapshot_r6r3_eco_staging.json`](../baseline_snapshot/pcb_layout_snapshot_r6r3_eco_staging.json)（精确绑定 `PCB1=84d5df03ecec`、`PCB2=0ec9750e4fa9`、`PCB3=3bbdde0fa277` 字节 SHA-256）。
   - 升级器件目录 [`component_package_catalog.json`](../baseline_snapshot/component_package_catalog.json) 至 `v2.1_IC01`（新增 38 号封装 **`DIODE_SOD923_VMN2M`** = `ROHM RB521CM-30T2R 1.00×0.60×0.40 mm` 并导出真实 STEP [`DIODE_SOD923_VMN2M_RB521CM.step`](../cad/step_library/DIODE_SOD923_VMN2M_RB521CM.step)，同步更新 `MMDT3946V-TP`/`NST3906DXV6T1G`、`MCP6566T-E/LT`、`OT201640MJBA4SL`）。
2. **机械优先让位消除 `79af0b68` 中 3 项碰撞（零 PCB 改动）**：
   - 将 `TAIL_FPC_10P_R` 前段内移 `0.25 mm` 至 `X=[67.70, 67.85]`（仍距 `SPK_R_0712` `+0.20 mm`，将 FPC 下方 B.Cu 净高由 `0.45 → 0.70 mm`），**将 `Q_OFF_RR (0.1143 mm³)` 与 `Q_OFF_RB (0.0041 mm³)` 碰撞直接归零**；
   - 将三板顶边基准缺口 `DN_PCB1/2/3_1` 调整至无件区 **`(25.50 / 12.00 / 3.50 mm)`**，**将 `PCB2 R_BEN_LR` 缺口碰撞由 `1 → 0`**；
   - 重建 [`ZYD_HALO_ME02_Master_Assembly.FCStd`](../cad/ZYD_HALO_ME02_Master_Assembly.FCStd)（`637,048 B`）/`.step`（`4,888,436 B`）及 43 件 STEP 库，860 对静态全检 `0` 碰撞、单/双臂折叠 `0.0000 mm³`、12/12 主公差链 WC+RSS `PASS`。
3. **在 `SNAP-1` 锁定前捕获并量化 `79af0b68` 残留的 5 项必改项（[`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.md`](../PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.md)）**：
   - **`IC01-ECO-01`（P0）**：`ECO-06` 挤入 `PCB1_Z3 B.Cu (38.415, 3.765)` 的 `Q_REV_RR (0.95 mm)` 穿透 `TAIL_FPC_10P_R` **`0.2812 mm³`**、超 `Z3 ≤ 0.85 mm` 限高、距 `SPK_R` 仅 `0.10 mm`（`WC = -0.30 mm` 必撞）；须移回 `Z2 (x ≤ 31.0)` 或换 `-20 V DFN ≤ 0.60 mm`。
   - **`IC01-ECO-02`（P0）**：`PCB3` 仍缺 `GCT USB4110-GF-A` 中置沉板 U 槽（`9.10×4.65 mm`, `J_USB y=5.30`），须于 `SNAP-1` 前落地以防 `06_EDA` 走线穿越开槽区。
   - **`IC01-ECO-03`（P0 DFM）**：`79af0b68` 有 **24 颗新/移器件** 距板边仅 `0.105–0.265 mm`（同时违背夹持导轨与嘉立创 `0.25–0.30 mm` 铜距边底线）；最简改法为将 `90°` 边沿 `0201` 旋转至 `0°`。
   - **`IC01-ECO-04`（P0 声学）**：① `PCB1 MK1` 密封圈内残留 `R_FB_RR (0.36 mm)`、`R_GREV_RR (0.71 mm)`；② 正式裁定 `WAIT_ME02_MK2_SYMMETRY_DECISION`：**`PCB2 MK2 (6.20, 1.90)` 背面距 `J_FPC_L1` 仅 `0.20 mm`，物理上不可密封**，给出 `MK2-A` 后移（`x∈[20.5, 25.0]`）与 `MK2-B` 兜底方案。
   - **`IC01-ECO-05`（P1 同步 `SCM-02 b3b7db67`）**：撤回 `-8 V NTS2101PT1G`、否决 `1.10 mm DMP2045U-7` / `1.80 mm T520A107`、正式批准 `PCB3` 4 层 `0.80 mm` 降本叠层及 `6L` 标准通孔默认工艺。
4. **36 颗新增器件质量回归（真实/暂估明确区分）**：
   - 新增 36 颗器件实算增重仅 **`+0.0312 g`** → 纳入 36 颗新增器件后 A0 净重 **`40.122 g`**、+8% 制造裕量 **`43.332 g ≤ 50.0 g`**（余量 `6.668 g`）；
   - **置信度分层不变**：`70.6%` FreeCAD B-Rep 实体计算 / `4.6%` 规格书（含 226 颗 PCB 器件）/ **`24.8%`（9.95 g）未称重 `RFQ-01..05` 暂估**；A1 光学预留（`11.30 g` 未验证占位 → `44.86 g / 48.45 g +8%`）仍为 `TBD` 未冻结。
   - 保持双侧快拆、眉框 FPC、后头围 600 mAh 电池接口（质量单列）及双目 A1 光学可调预留。

---

## 2. 跨窗口交接接口与 `IC01-3` 精确 `WAIT_INPUT` 清单

- **本窗口发布契约**：
  - [`mechanical/MECHANICAL_INTERFACE.json`](../MECHANICAL_INTERFACE.json) — 版本 **`ZYD_HALO_MECHANICAL_INTERFACE_v2.1_IC01`**（结构版 `ME-02-v2.1-IC01-PRE-SNAP1`）
  - [`mechanical/PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json`](../PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json) — 版本 **`v2.0_IC01`**
  - [`mechanical/AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`](../AGENT5_MANUFACTURING_COST_CONSTRAINTS.json) — 版本 **`v2.1_IC01`**

| 阻塞标签 | 责任窗口 | 所需精确文件 / Commit / 版本 / SHA-256 | 受阻子任务 |
|---|---|---|---|
| **`WAIT_INPUT` (`SNAP-1`)** | **`00_MASTER`** | 1) 更新 `contracts/BASELINE_LOCK.json`（`SNAP_1.status = PUBLISHED`）与冻结版 `contracts/HARDWARE_INTERFACE.json`；<br>2) 正式发布含 `IC01-ECO-01..05` 整改的 `SNAP-1` 三板 `.kicad_pcb` 及同步 BOM CSV，并提供对应 **Git 分支、精确 Commit SHA、版本号及每份文件的完整 SHA-256**（当前 `79af0b68` 仍为 `ECO_STAGED_NOT_SNAP1`，`SNAP-1` 尚未生成） | `IC01-3`：基于正式 `SNAP-1` 坐标与 BOM 的公差、FPC、B-Rep 干涉与质量回归 |
| **`WAIT_INPUT` (`RFQ-01..05`)** | **`05_SCM`** | `RFQ-01..05` 供应商正式 STEP、实称质量与含税报价单（附 SHA-256） | 将 `24.8%`（`9.95 g`）暂估模型及 `TOL-05/06/07/09` 升级为供应商实测闭环（不得默认 ≤50 g / ≤¥3000 达标） |
| **`WAIT_INPUT` (`FINAL`)** | **`00_MASTER` + `01_QA`** | 锁定 `FINAL` 候选包（附精确 Commit 与全部文件 SHA-256） | 最终机械联合签收 |

> **诚实边界声明**：所有 FreeCAD B-Rep 零干涉与解析计算均不构成实物验证；实体结构强度、跌落、10,000 次铰链/FPC 寿命、开放声学 SPL、35 ℃ 壳温、实物称重与佩戴舒适度均为 **`NOT_RUN / UNVERIFIED`**。
