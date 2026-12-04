# ZYD HALO SCM-02｜跨窗口交接、依赖版本、待输入清单与门禁建议（R5-R6-R3）

- **执行窗口**：`05_SCM`
- **独立分支**：`agent/scm-02`（严禁自动合并 `main`，零修改正式 BOM/硬件/光学仓库）
- **唯一维护契约文件**：[`sourcing/SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)（版本 `SCM-02-v2.0`，33 条结构化候选与预警记录）
- **治理状态**：`NOT FROZEN / NOT FOR FAB / NO UNAUTHORIZED PURCHASE / 5_RFQS_BLOCKED`

---

## 1. 只读依赖版本与精确 Commit 清单

| 来源 | 分支 / 位置 | 精确 Commit / 哈希 | 引用方式与消费内容 |
|---|---|---|---|
| **中央管理锚点** | `origin/main` (`STATE.md`) | `f5246ac7ec02c99c6141a1f518358347410feaa0` | 只读基线锚点 |
| **R2 工程锚点** | `origin/main` (`research/INT-02/CR01-R5-R6-R2/...`) | `366076e02ee057fcca0ee8e22cde7943366c8b95`｜ZIP `9390b670...` (3,358,738 B) | 只读提取 `BOM_r6r2_master_integrated.csv` (`896fd37c...`)、`BOM_delta_r6r1_to_r6r2.csv` (`bf7edd58...`) 及三板实测过孔统计 |
| **SCM-01 继承底座** | `origin/agent/scm-01` | `0bb61a0365580cce815f883fd13f7c383b189379` | 继承真实现金模型引擎、60 行分类主 BOM、24 条候选与 5 组 RFQ 证据底座（未全量合并分支） |
| **FW-01 硬件依赖** | `origin/agent/fw-01` | `d1ba1449fa435f36ee101dd908352f36471622d5` | 只读引用 `HW-DEP-01`（S3-PICO 选型）、`HW-DEP-04`（双 `BQ27427` 0x55 冲突）、`HW-DEP-09`（`BMI270` 1.8V 电平转换） |
| **ME-01 机械约束** | `origin/agent/me-01` | `81c947e339586f6953c557fc6339ed7da70efa46` | 只读引用 `AGENT5_MANUFACTURING_COST_CONSTRAINTS.json`（采纳 `MECH-05/08/09/10/11`）及新增 `L_QR_FPC_8P` 第 5 块软板 |
| **EDA-02 工艺基线** | `origin/agent/eda-02` | `984155eaf8b183c51fb12f6fd04b9b3caec924f0` | 只读引用 KiCad 9.0.9 主平台选型、188→107 未连接候选分布及现有 `0.35/0.20mm` 过孔规则 |
| **QA-01 / SW-01 / EDA-01** | 只读锚定 | `8b83bda3...` / `d53a5c2c...` / `085ed463...` | 只读版本锚定，未修改其目录 |

---

## 2. 本阶段已完成项 vs 受阻待输入清单（`WAIT_<artifact>`）

### 已完成（Phase A/B 无依赖任务，已实跑自动化验证）
1. **R3 六层普通通孔默认工艺规范与 POFV / 1 阶盲埋孔 HDI 真实成本/风险评估**（[`PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md`](PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md) + [`data/pcb_process_matrix_r3.json`](data/pcb_process_matrix_r3.json)），正式废止历史 ¥150 免费盘中孔假设与 `¥266.78` 虚假余量，实测并暴露三板 91/267 颗焊盘内过孔与 `0.075 mm` 环宽破孔风险。
2. **R6-R2 + FW-01 + ME-01 + R3 PCB 增量 BOM 与 10 组真实含税现金模型**（[`QTY1_CASH_COST_MODEL_R3.md`](QTY1_CASH_COST_MODEL_R3.md) + [`QTY1_CASH_BREAKDOWN_R3.csv`](QTY1_CASH_BREAKDOWN_R3.csv) + [`INCREMENTAL_BOM_R3_ECO.csv`](INCREMENTAL_BOM_R3_ECO.csv) + [`reports/incremental_diff_r6r1_to_r6r2.md`](reports/incremental_diff_r6r1_to_r6r2.md)）。
3. **升级版唯一维护契约 [`SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)**（33 条记录，新增 R6-R2 `NTS2101PT1G` **-8V 而非 -20V** 重大勘误、`DMP2045U-7` 1.10mm 限高冲突、`MMDT3906VC-7` 缺货警示、`ESP32-S3-PICO-1-N8R8` LCSC 0 库存警示、FW-01 `PCA9306`/`TCA9543A` 与 R3 `2×6L+1×4L` 拆层建议）。
4. **5 组 RFQ 诚实闭环台账**（[`RFQ_5GROUPS_CLOSURE_AUDIT_R3.md`](RFQ_5GROUPS_CLOSURE_AUDIT_R3.md)，0 项伪造正式报价）。

### 受阻待输入清单（Phase C/D/E 触发条件，不无限轮询）

| 阻塞标签 | 依赖工件与责任窗口 | 受影响子任务 | 解除条件 |
|---|---|---|---|
| **`WAIT_BASELINE_LOCK_AND_SNAP1`** | `00_MASTER`: `contracts/BASELINE_LOCK.json`、`contracts/HARDWARE_INTERFACE.json`、`SNAP-1` 同步 BOM | Phase C 精确 SNAP-1 增量 BOM 复算 | `00_MASTER` 发布 SNAP-1 并明确电源开漏比较器（`MCP6566` vs `TLV7041`）、`U5-05B` -20V SC70-3 替代料、I2C 双总线 vs 开关、1.8V 电平转换及 MCU 选型 |
| **`WAIT_EDA03_PROCESS_DECISION`** | `06_EDA`: `engineering/eda/` R3 路由结果与 `00_MASTER` 工艺批复 | 锁定 `R3_DEFAULT_6L_TH_STD`（去盘中孔 `0.20/0.40mm`）还是批准 `CONDITIONAL_6L_TH_PAID_POFV`（¥680） | `06_EDA` 基于 SNAP-1 实测去盘中孔与 `0.40mm` 焊盘能否收敛；如需 POFV 须由中央批准并计入付费报价 |
| **`WAIT_ME02_MECHANICAL_INTERFACE`** | `04_ME`: `mechanical/MECHANICAL_INTERFACE.json` R3 更新及 STL | 复核 `L_QR_FPC_8P` 配套连接器、壳体实测体积/质量及 RFQ-04 报价输入 | `04_ME` 发布 R3 机械接口与可上传 JLC3DP 的最终 STL |
| **`WAIT_5GROUPS_FORMAL_RFQ`** | 负责人 / 供应商书面回执（`RFQ-01`–`RFQ-05`） | 将 `SUPPLIER_QUOTE` 占比从 `0.0%` 提升至正式闭环并关闭 `G14/G18/G19/G30` | 负责人取得 5 组供应商正式含税报价单与电芯/扬声器规格书 |
| **`WAIT_FINAL_HARDWARE_CANDIDATE`** | `00_MASTER`: Phase D/E `FINAL` 硬件候选 | Phase E 仅对 `FINAL` 变更项做成本与供应回归（不改正式 BOM） | `01_QA` 独立验收通过且 `00_MASTER` 锁定 `FINAL` |

---

## 3. 38 项门禁建议状态（严守历史基线 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`，不自行批准 `D08`）

| 门禁 ID | 领域 | 历史状态 | SCM-02 本轮证据与建议状态 |
|---|---|---|---|
| **`G14`** | A0 QTY=1 现金 ≤ ¥3,000 硬上限 | `OPEN` | **维持 `OPEN`（条件可达）**：真实付费 6L 通孔基线 `R3-S1 = ¥3,564.32` 违例；叠加 `2×6L+1×4L` + 精选核心 SMT + ME-01 零模具结构后 `R3-S2B = ¥2,919.49` / `R3-S2C = ¥2,761.79` 可在无免费 PCB 假设下满足 ≤ ¥3,000，但因 5 组 RFQ 仍无正式报价，**严禁提前关闭**。 |
| **`G15`** | A0 现金向 ¥2,000 优化目标 | `OPEN` | **维持 `OPEN`（QTY=1 诚实阻塞）**：真实付费 PCB 下单套最佳假设 `R3-S3 = ¥2,583.79`（差距 `+¥583.79`）；仅 QTY=5 小批均摊（`R3-S5 = ¥1,436.41/套`）可达标。 |
| **`G18`** | `RFQ-03` 8-Pin 磁吸快拆 | `OPEN` | **维持 `OPEN`**：`MECH-11` 解除几何死锁与开模 NRE，待 Pogo 供应商报价与实测保持力。 |
| **`G19`** | `RFQ-04` 壳体 DFM 与实价 | `OPEN` | **维持 `OPEN`**：`MECH-05` 混合壳体解除 `G34` 公差风险并降本 ¥120，待最终 STL 上传 JLC3DP 正式计价。 |
| **`G30`** | `RFQ-01` Grepow 电芯实测与报价 | `OPEN` | **维持 `OPEN`**：缺正式规格书（PCM 长度、DCIR、倍率）及含税书面报价。 |
| **`G04/G07`** | `RFQ-05` 0712 扬声器 / 电源件 | `OPEN` | **维持 `OPEN`**：15 项 `UNDER_REWORK` 电源件继续硬锁禁止出采购单，并附 `NTS2101PT1G (-8V)` 与 `DMP2045U-7 (1.10mm)` 关键勘误给 `00_MASTER`。 |

---

## 4. 剩余主要供应与制造风险清单

1. **R3 付费 6L PCB 与 91 颗焊盘内过孔的二难冲突**：若 91 颗过孔全部外移导致 `06_EDA` 无法收敛、被迫切付费 POFV 且切二供华秋，裸板费将由 ¥560 暴增至 ¥1,500–¥2,400，直接击穿 ¥3,000 红线。
2. **`U5-05B` NRND 替代空窗**：`DMP2160UW-7` 已 NRND，而 R6-R2 候选 `NTS2101PT1G` 实测耐压仅 `-8V`、`DMP2045U-7` 高 `1.10mm` 超限高，须 `00_MASTER` 确认 `-8V` 瞬态安全或另选 `-20V` SC70-3 现货料。
3. **`ESP32-S3-PICO-1-N8R8` 散片断货**：若 `02_FW` 因 4MB Flash 双区 OTA 紧张要求升 8MB Flash，仅 `N8R2` 在 DigiKey 有散片库存（~620 颗，+¥47.84 现金 + 跨境运费），`N8R8` 在 LCSC 为 0 库存。
4. **0% 正式供应商报价覆盖**：5 组 RFQ 均停留在公开参考/工程估算，在取得正式含税报价前存在最高 `+¥400–¥700` 价格波动风险（已在 `R3-S4 = ¥5,099.64` 中完整暴露）。
