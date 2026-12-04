# ZYD HALO SCM-02 IC01｜跨窗口交接、依赖版本、待输入清单与门禁建议

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`
- **执行窗口**：`05_SCM`（独立分支 `agent/scm-02`，PR #8 OPEN，**绝不自动合并 `main`**）
- **唯一维护目录与契约文件**：`sourcing/`；唯一写入 [`sourcing/SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)（版本 **`SCM-02-IC01-v2.1`**，40 条结构化候选与预警记录）
- **当前出口状态**：
  - **`IC01-1`（新增 36 器件/真实封装/增量 BOM/普通通孔成本/RFQ 台账/换行符修复）**：**`PASS`**（已全部独立完成并实跑自动化验证）
  - **`IC01-3`（`SNAP-1` 正式发布后最终 BOM/工艺/质量/现金回归）**：**`WAIT_INPUT`**（按纪律停止受阻任务，不无限轮询）
  - **本窗口 IC01 综合出口状态**：**`CONDITIONAL / WAIT_INPUT`**（`NOT FROZEN / NOT FOR FAB / NO UNAUTHORIZED PO / 5_RFQS_OPEN`）

---

## 1. IC01 跨窗口只读依赖版本与精确 Commit 清单（严格对齐 `AGENT_INDEX.json @ 81b03afa`）

| 窗口 / 来源 | 分支 / PR | 精确 Commit SHA | IC01 实际消费与核验内容（只读，未修改任何他窗文件） |
|---|---|---|---|
| **中央管理基线** | `origin/main` | `81b03afa7c0262f8b7ad2db6edc483978b0614c8` | 读取 4 份固定输入：`STATE.md`、`CENTRAL_REVIEW.md`、`AGENT_INDEX.json`、`IC01_TASK_PLAN.md` |
| **`00_MASTER`** | `agent/master-r5-r6-r3` (PR #14) | `79af0b682544151acf443e313ee51a359d41c285` | 实读 `BOM_r6r3_master_integrated.csv` (`409970c7...`)、`BOM_delta_r6r2_to_r6r3.csv` (`a10233a3...`)、`ECO_CHANGE_LOG.csv` (`6569f00b...`)、`PCB1...kicad_dru` (`3d74160b...`)、5 份 `.kicad_mod` 封装与 `WAIT_INPUTS_AND_HANDOFF.md` (`a475b39d...`) |
| **`01_QA`** | `agent/qa-02` (PR #11) | `90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add` | 版本锚定；同步转呈 `OT201640MJBA4SL` 有源 XO、4 份 `.kicad_mod` 焊盘与 `.kicad_dru` 冲突供独立准入复核 |
| **`02_FW`** | `agent/fw-02` (PR #12) | `9220772352e0f7f7c3b9caadd58e714fa74ac4a1` | 实读 `A0_HW_EVIDENCE_AND_RECOMMENDATIONS_FOR_AGENT0.md` (`e6cca05e...`)，对齐双 I2C/`BMI270 VDDIO=3.3V` 并预核 4 芯分压/I2C ADC 成本 |
| **`03_SW`** | `agent/sw-02` (PR #10) | `25aa20bb151f396937a6b3b458f42ab0142330c1` | 版本锚定（无 BOM 影响） |
| **`04_ME`** | `agent/me-02` (PR #9) | `6b171f40ac95c26588f3ae3817e2c8edb859106a` | 实读 `AGENT5_MANUFACTURING_COST_CONSTRAINTS.json` (`a111bffc...`)、`ME02_MASS_COG_BUDGET_REPORT.json` (`91e3f4b6...`)、`PRE_SNAP1_PCB_ECO_REQUEST_FOR_00.json` (`d6a09913...`)，对齐 `MECH-05/11`、质量报告与高度/导轨红线，并纠偏 `ME-02` 误引 `-8V NTS2101PT1G` |
| **`06_EDA`** | `agent/eda-03` (PR #13) | `b7574026d975a7edf1d95a07ec4011dcab1c63a5` | 实读 `phase_ab_v3_sipi_isolated_summary.json` (`f753edf3...`) 与 `PCB1_d43736d9_v3_sipi_isolated.kicad_dru` (`3d74160b...`)，证实其仍沿用 `0.35/0.20 mm` POFV 规则 |
| **历史底座** | `main` (`R6-R2`) / `agent/scm-01` | `366076e0...` / `0bb61a03...` | 保持 100% 回归兼容（SCM-01 11/11 单测零退化） |

---

## 2. 本轮向 `00_MASTER`、`04_ME`、`06_EDA`、`01_QA` 交付的 IC01-1 工程闭环输入

1. **答复 `WAIT_SCM02_R6R3_BOM_DELTA_QUOTE`**（详见 [`IC01_36PARTS_AND_FOOTPRINT_AUDIT.md`](IC01_36PARTS_AND_FOOTPRINT_AUDIT.md) + [`QTY1_CASH_COST_MODEL_R3.md`](QTY1_CASH_COST_MODEL_R3.md)）：
   - 完成 36 颗新增器件（`U5-05J` +4、`U5-05K` +8、`U5-05L` +24）及 `U5-05A/U5-20/U5-29` 实盘核价、库存、封装焊盘与 SMT 工艺风险核查。
   - 精确对账 `00_MASTER` 名义 `¥2,766.62` → `05_SCM` 审计基线 `IC01-S1 = ¥3,617.96`（低估 **`+¥851.34`**）；提供不依赖免费 PCB 券的可执行路线 **`IC01-S2B = ¥2,902.53`**（PACK-142）/ **`¥2,977.53`**（PACK-149）与 **`IC01-S2C = ¥2,744.83`**。
   - **阻断级纠偏（P0）**：发现并主动自纠 `ECO-05` **`OT201640MJBA4SL` 实为有源 CMOS 振荡器（XO）** 必致 ESP32-S3 无法启动，提供实盘现货真无源晶振 **`CAND-34` (`7D040000E01`, LCSC `C648970`)** 与 **`CAND-35` (`Epson FA-128 40.0000MF10Z-K3`)**；并暴露 `XTAL_2016`/`SC70-5`/`SOT-563`/`SOD-923` 焊盘缺陷及 10 颗 `y=0.41 mm` 0201 导轨禁布区违例。
   - **跨窗口规格纠偏（P1）**：同时向 `00_MASTER` 与 `04_ME` 提供 `U5-05B` 真在产 `-20 V` `SOT-323 (0.90 mm ≤ 0.95 mm)` 替代料 **`CAND-36` (`onsemi NTS4101PT1G`)**，纠正双方误引 `-8 V NTS2101PT1G` 及超限高 `1.10 mm DMP2045U-7`。
2. **答复 `WAIT_SCM02_6L_TH_PROCESS_LOCK`**：
   - 确认默认 **6 层 FR-4 0.8 mm 普通通孔（`0.20/0.40 mm` 过孔、`0.10 mm` 环宽、`0.09/0.09 mm` 线宽间距，无免费 POFV 假设）**，强烈推荐 `PCB1+PCB2` 6L 合拼 + `PCB3` 降 4L（含 USB-C U 型槽）=`¥560`。
   - **暴露冲突**：`00_MASTER` 与 `06_EDA` 的 `.kicad_dru` 文件（SHA `3d74160b...`）仍保留 `0.35/0.20 mm`（`0.075 mm` 环宽）POFV 规则，须在 `SNAP-1` 发布前同步修订。
3. **修复 `CENTRAL_REVIEW.md` 点名的 28 项换行符差异**：
   - 新增 `sourcing/.gitattributes`（`* text=auto eol=lf`，仅对上游只读 `data/baseline_*_readonly.csv` 保留 `-text` 原字节），全量统一自研文件为 LF，并在单测中新增强制门禁验证 `SHA256SUMS.txt` 与磁盘/Git 字节 0 差异。

---

## 3. IC01-3 受阻待输入清单（`WAIT_INPUT`，明确所需文件、Commit、版本与 SHA-256，不无限轮询）

| 阻塞标签 | 责任窗口 | 明确所需工件与版本/哈希字段 | 受影响任务 | 解除条件 |
|---|---|---|---|---|
| **`WAIT_MASTER_SNAP1_RELEASE`** | `00_MASTER` | 正式发布的 `SNAP-1` 版本 Commit + `contracts/BASELINE_LOCK.json` + `contracts/HARDWARE_INTERFACE.json` + 修正 `OT201640MJBA4SL`、4 份 `.kicad_mod`、`.kicad_dru (0.20/0.40mm)`、`PACK-142 vs PACK-149` 与 `U5-05B (NTS4101PT1G)` 后的 **`SNAP-1` BOM CSV 及 SHA-256** | `IC01-3` 正式 `SNAP-1` 增量 BOM 复算与成本/质量回归 | `00_MASTER` 在 `01_QA` 准入 `SNAP-0` 并吸收本轮反馈后正式发布 `SNAP-1` |
| **`WAIT_EDA03_SNAP1_PROCESS_DECISION`** | `06_EDA` + `00_MASTER` | 基于 `SNAP-1` 实板字节输出的布线收敛报告、去盘中孔结果与最终工艺批复（Commit + 报告 SHA-256） | 锁定 `R3_DEFAULT_6L_TH_STD`（`¥560–¥620`）还是报中央批复 `CONDITIONAL_6L_TH_PAID_POFV`（`¥680`） | `06_EDA` 完成 `SNAP-1` 路由实证并由中央明确工艺档位 |
| **`WAIT_ME02_SNAP1_REGRESSION_STL`** | `04_ME` | `SNAP-1` 回归后的 `mechanical/MECHANICAL_INTERFACE.json`、`ME02_MASS_COG_BUDGET_REPORT.json` 及可上传 `JLC3DP` 的最终 STL 哈希清单 | `RFQ-04` 实盘计价与 `PACK-142/149` 最终质量/成本对齐 | `04_ME` 完成 `SNAP-1` 联合装配回归并同步修正 `NTS2101PT1G` 笔误 |
| **`WAIT_5GROUPS_FORMAL_RFQ`** | 负责人 / 供应商 | 5 组供应商正式含税报价单与规格书 PDF（`RFQ-01..05`） | 将 `SUPPLIER_QUOTE` 从 `0.0%` 提升至正式闭环并推进 `G04/G14/G18/G19/G30` | 负责人对外取得 5 组正式报价与样品实称重量（本窗口不越权对外下单或虚构报价） |

---

## 4. 38 项历史门禁状态声明（严守 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`，不修改历史门禁、不批准 `D08`、不放行 `INT-03`）

| 门禁 ID | 领域 | 历史基线状态 | IC01 本窗口证据与建议（不擅自更改状态） |
|---|---|---|---|
| **`G14`** | A0 QTY=1 现金 ≤ ¥3,000 硬上限 | `OPEN` | **维持 `OPEN`（条件可达）**：63 行 R6-R3 真实基线 `IC01-S1 = ¥3,617.96` 违例；可执行路线 `IC01-S2B = ¥2,902.53`（PACK-142）/ `¥2,977.53`（PACK-149）与 `IC01-S2C = ¥2,744.83` 可在付费通孔下满足 ≤ ¥3,000，但因 5 组 RFQ 为 `0.0%` 正式报价且 `SNAP-1` 未定版，严禁提前关闭。 |
| **`G15`** | A0 现金向 ¥2,000 优化目标 | `OPEN` | **维持 `OPEN`（QTY=1 诚实阻塞）**：付费 6L 通孔下单套假设下界 `IC01-S3 = ¥2,566.83`（差 `+¥566.83`）；仅 `QTY=5` 均摊 `IC01-S5 = ¥1,420.63/套` 达标。 |
| **`G18 / G19 / G30 / G04`** | 五组外部 RFQ (`RFQ-01..05`) | `OPEN` | **全部维持 `OPEN`**（`0/5` 正式书面报价）；`RFQ-03/04` 零模具工程方案已与 `ME-02` 收口。 |
| **`G01 / G31 / G07`** | 物理封装、BOM-PCB 同步与电源安全 | `OPEN` | **维持 `OPEN`（IC01 新增 3 项硬拦截）**：须先修复 `OT201640MJBA4SL` 有源 XO、4 份 `.kicad_mod` 占位焊盘、10 颗 `y=0.41 mm` 0201 违例及 `.kicad_dru` `0.35/0.20 mm` 冲突；**全部 18 项 `UNDER_REWORK` 电源件继续硬锁禁止采购**。 |
| **`G13 / G16`** | ≤50 g 整机质量物理称重 | `OPEN` | **维持 `OPEN`**：BOM 净重 `40.168 g` / ME-02 含 8% 裕量 `43.298 g`，但 24.8% 模块未实物称重，严禁宣称 ≤50 g 物理验证通过。 |
