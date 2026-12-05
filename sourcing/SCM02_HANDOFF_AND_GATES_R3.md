# ZYD HALO SCM-02 `IC01-R1`｜跨窗口交接、依赖版本、待输入清单与门禁建议

- **任务编号**：`IC01-R1-05 SCM`（`INT-02-CR01-R5-R6-R3-IC01` 定向整改闭环）
- **执行窗口**：`05_SCM`（独立分支 `agent/scm-02`，PR #8 OPEN，**绝不自动合并 `main`**）
- **唯一维护目录与契约文件**：`sourcing/`；唯一写入 [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)（版本 **`SCM-02-IC01-R1-v2.2`**，43 条）
- **本轮出口状态**：**`CONDITIONAL / WAIT_INPUT`**
  - **`IC01-R1-05`（统一 `284696a2` BOM 对账、真实封装核查、单套真实现金核算、5 组 RFQ 诚实审计、D09 增量集成候选清单）**：**`PASS`**
  - **`SNAP-1` 发布后终态成本/质量回归 & 5 组外部正式报价闭环**：**`WAIT_INPUT`**（不无限轮询、不越权联系供应商或采购）

---

## 1. `IC01-R1` 跨窗口只读锚点清单（严格对齐 `main @ 72420069` `AGENT_INDEX.json`）

| 窗口 / 来源 | 分支 / PR | 精确 Commit SHA | `IC01-R1` 实际消费与对账内容（只读） |
|---|---|---|---|
| **中央管理 `main`** | `origin/main` | `72420069cd2ab8ac27e9b2ac2e45d0053932aa71` | 读取 `CENTRAL_REVIEW.md`、`D09_TECHNICAL_TARGETS_PROPOSAL.md`、`IC01_R1_TASK_PLAN.md`、`AGENT_INDEX.json`、`LIFECYCLE_ROADMAP.md`、`STATE.md` |
| **`00_MASTER`** | `agent/master-r5-r6-r3` (PR #14) | `284696a2eaba8f5ec571d78a3637cde177cfd4d5` | 实读最新 `BOM_r6r3_master_integrated.csv` (`e2588ed3...`)、`BOM_COST_DELTA_SUMMARY.json` (`13f0d360...`)、`IC01_FOOTPRINT_PAD_VIA_AUDIT.json` (`20512078...`)、`IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv` (`46dd6d0f...`)、`IC01_POWER_SAFETY_AUDIT.json` (`61802179...`) 及 5 份 `HALO_R6R3_REAL.pretty/*.kicad_mod` |
| **`04_ME`** | `agent/me-02` (PR #9) | `1fc5cd71f022fb81bed2afdc49448f2cc9be657c` | 实读 `AGENT5_MANUFACTURING_COST_CONSTRAINTS.json` (`0be06f26...`) 与 `ME02_MASS_COG_BUDGET_REPORT.json` (`179c4be9...`)，对齐 `MECH-05/11`、`PCB3 4L` 认可、`43.332 g` 估算质量与限高红线 |
| **`01_QA` / `02_FW` / `03_SW` / `06_EDA`** | PR #11 / #12 / #10 / #13 | `23f32b19...` / `9a7a83e9...` / `6b7d4934...` / `6f13e44c...` | 版本锚定，未越权修改其目录 |
| **本窗口输入 HEAD** | `agent/scm-02` (PR #8) | `c06ee9d2799cf8aaa89e17522edb2a3563c84f19` | 在此基础上增量演进，禁止 `reset/force` |

---

## 2. 本轮向 `00_MASTER` 与 `04_ME` 交付的关键收口清单

1. **致 `00_MASTER`（`SNAP-1` 发布前 5 项必改项，详见 [`FOOTPRINT_VERIFIED.csv`](FOOTPRINT_VERIFIED.csv) 与 [`BOM_RECONCILIATION.csv`](BOM_RECONCILIATION.csv)）**：
   - `U5-20` (`Y1`)：**`284696a2` 仍未修复 P0 有源晶振 `OT201640MJBA4SL` (DOA!) 与 `0.22×0.30 mm` Z 字占位焊盘** → 立即替换为无源 `7D040000E01` (`C648970`) 或 `Epson FA-128 40.0000MF10Z-K3` + IPC 2016 逆时针封装；
   - `U5-16` (`J_USB`)：BOM CSV 仍列顶贴 `USB4110-GF-A` → 锁死 **`GCT USB4505-03-0-A`**（0.80 mm 板厚专用，DigiKey 27k+）并**立即在 `USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod` 中补齐 4 颗通孔（TH）壳体锚脚槽**；
   - `U5-05J` (`Q_OFF`)：修正 `NST3946DXV6T1G` 实盘单价（`$0.47` → MOQ 10 `¥38.51`，非 `¥5.10`）、删除不兼容 `SOT-363` 备选、保留 `MMDT3946V-TP (180°)` 二供；
   - `U5-05A` (`MCP6566`) / `U5-07B` (`CSD85302L` 0 库存 → `FS8205A` B.Cu 或 `CSD85301Q2` 0.55 mm) / `U5-14` (EOL → `MSM261S4030H0R`) / 占位封装 (`U1/U3/U6/U21/DF40C-10P`) / `.kicad_dru (0.20/0.40 mm)` 与 `PACK-142 vs PACK-149` 裁定；
   - `U5-29`：同步废止 BOM CSV 中 `¥150` 免费盘中孔价，采用付费 `2×6L+1×4L` (`¥560`) 或付费 3 款 6L 通孔 (`¥620`)。
2. **致 `04_ME`（`1fc5cd71` 核验反馈）**：
   - 请签认 `U5-05B` **`DMP2240UW-7`**（SOT-323 `0.90–1.10 mm` max，`284696a2` SPICE 已过）在 Z2/Z3 高度余量，或与 `00_MASTER` 联合切换至 **`0.90 mm` `onsemi NTS4101PT1G` (`CAND-36`)**；
   - 请更正 `AGENT5_MANUFACTURING_COST_CONSTRAINTS.json` 中两处笔误：① line 15 将双 PNP `NST3906DXV6T1G` 误列为 `U5-05J` 替代料（应为互补管 `NST3946DXV6T1G`）；② line 17 仍列有源晶振 `OT201640MJBA4SL`（应为无源 `7D040000E01`/`FA-128`）；
   - 请复核 `PCB3` U 槽内角 `R=0.30 mm` 能否放宽至标准 0.8 mm 铣刀 `R=0.40 mm` 及 `PCB3 J_TAIL_3` `DF40C-10P` 对配 `1.50 mm` vs `1.35 mm` Z2 高度；
   - `D09` `<40 g` 目标已归档至 [`D09_INTEGRATION_CANDIDATES.csv`](D09_INTEGRATION_CANDIDATES.csv)，不改变当前 IC01 边界。

---

## 3. 受阻待输入清单（`WAIT_INPUT`）

| 阻塞 ID | 责任窗口 | 明确所需输入（文件 / Commit / SHA-256） | 解除条件 |
|---|---|---|---|
| `WAIT_MASTER_SNAP1_RELEASE` | `00_MASTER` | 正式 `SNAP-1` Commit + `contracts/BASELINE_LOCK.json` + 修正上述 5 项 P0/P1 后的 `SNAP-1` 统一 BOM CSV & SHA-256 | `01_QA` 独立准入且 `00_MASTER` 发布 `SNAP-1` |
| `WAIT_EDA03_SNAP1_PROCESS_DECISION` | `06_EDA` + 中央 | 基于 `SNAP-1` 的布线收敛报告与 `6L TH` vs `付费 POFV (¥680)` 正式批复 | 明确最终 PCB 工艺档位 |
| `WAIT_ME02_SNAP1_REGRESSION_AND_HEIGHT_ACK` | `04_ME` | `DMP2240UW-7` 高度签认、`USB4505-03-0-A` U 槽确认、`SNAP-1` 回归后最终 STL 清单 | 完成机械/封装联合闭环 |
| `WAIT_5GROUPS_FORMAL_RFQ` | 负责人 / 供应商 | 5 组正式含税书面报价单、规格书 PDF 与电芯/扬声器实称克重 | 将 `SUPPLIER_QUOTE` 由 `0.0%` 推进闭环 |

---

## 4. 38 项历史门禁声明

严格沿用 `main @ 72420069` `CENTRAL_REVIEW.md` 裁定：**`6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`** 全部保持不变；不宣称 `≤¥3,000` 或 `≤50 g` 已验证通过，不关闭 `T02`，不批准 `D08`，不放行 `INT-03`。
