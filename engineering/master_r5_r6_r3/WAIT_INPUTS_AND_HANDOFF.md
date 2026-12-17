# ZYD HALO｜IC01-R1 跨窗口等待输入清单与交接契约（`00_MASTER`）

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01-R1`
- **中央管理基线**：`72420069cd2ab8ac27e9b2ac2e45d0053932aa71`
- **出口状态**：**`WAIT_INPUT`**（Window `00` 定向整改与原生验证 **`PASS`**；**`SNAP-1 = BLOCKED / NOT PUBLISHED`**，严格遵守不无限轮询、不虚构通过纪律）
- **治理红线**：`NOT FROZEN / NOT FOR FAB`｜历史 38 项门禁维持 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`｜不自批 `D08-B`、不关闭 `T02`、不自动合并 `main`、不采购/投板/放行 `INT-03`

---

## 1. `SNAP-1` 精确阻断项清单（`SNAP1_READINESS.json`）

| 阻塞 ID | 责任窗口 | 当前远端分支 / Commit (`AGENT_INDEX.json @ 72420069`) | 所需精确文件 / 裁定与 SHA-256 绑定 | 受阻子任务 |
|---|---|---|---|---|
| **`WAIT_01_QA_V3_1_INDEPENDENT_ADMISSION`** | `01_QA` + `06_EDA` | `agent/qa-02 @ 23f32b19` / `agent/eda-03 @ 6f13e44c` | `06_EDA` 修复外部 `expected_manifest` 与外部签名白名单后，由 `01_QA` 独立签发 `QA_ADMISSION.json`（含 `HALO v3.x` 准入及 `00_MASTER` IC01-R1 三板复验哈希） | `SNAP-1` 准入解锁与 `IC01-3` 正式布线启动 |
| **`WAIT_02_FW_IC01_R1_INTERFACE_SIGNOFF`** | `02_FW` | `agent/fw-02 @ 9a7a83e9` | 签认 `contracts/HARDWARE_INTERFACE.json v1.2.0-ic01-r1`（核实 `F1..F5` 闭环、4 芯 `ADC1`、2 路皮肤 NTC、`U2` P2..P6 位图、`SPI_OPT`/`I2C0` GPIO 调整及 4MB vs 8MB Flash 结论） | `SNAP-1` 最终网表与固件接口冻结 |
| **`WAIT_04_ME_IC01_R1_BREP_AND_USBC_ACK`** | `04_ME` | `agent/me-02 @ 1fc5cd71` | 针对 IC01-R1 实板（[`IC01_R1_PARTS_PLACEMENT_AND_BOM.csv`](ic01_r1_convergence/IC01_R1_PARTS_PLACEMENT_AND_BOM.csv)）复核 `Q_REV_RR -> Z2 F.Cu`、`DN_PCB1/2/3_1 (25.5/12.0/3.5)`、`NTS4101PT1G (0.90 mm)`，并锁定 `GCT USB4505/4510` 真中置料号与 `R=0.30/0.40 mm` 槽角 | `SNAP-1` 机械与 PCB 坐标冻结 |
| **`WAIT_05_SCM_IC01_R1_BOM_AND_RFQS`** | `05_SCM` | `agent/scm-02 @ c06ee9d2` | 复核 IC01-R1 BOM 增量（`7D040000E01`, `NTS4101PT1G`, `+2× RB521CM`, `+31× 0201`, `¥560` `2×6L+1×4L`）、确认 `PACK-142` 锁定建议，并推进 5 组外部正式 RFQ（现 `0/5`） | `SNAP-1` 增量预算回归与 `G14/G18/G19/G30` |
| **`WAIT_OWNER_D08B_PROCESS_AND_WHITELIST_RULING`** | 中央负责人 | `main @ 72420069` | 正式批复：(1) `D08-B`（M09 `TB3-A 2.330 V` vs `TB3-B 4.198 V`）；(2) `91/267` 焊盘内过孔外移 vs 付费 6L POFV (`¥680`) 及 `PCB3 4L` 拆层；(3) `PACK-142` vs `PACK-149` 电池构型锁定；(4) `06_EDA` `WL-PCB1-01..03`/`WL-PCB2-01` 白名单授权 | `SNAP-1` 正式签发与 `T02` 解除 |

---

## 2. 本轮 `00_MASTER` 向各窗口发布的 IC01-R1 交接契约与中间版本

| 目标窗口 | 精确文件路径 | 版本 / 核心交付内容 |
|---|---|---|
| **全部窗口** | [`contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) | `v1.2.0-ic01-r1`（消费全部 6 窗最新 commit、全量 `F1..F5` + 4 芯 `ADC1` + 2 路皮肤 NTC + `U2` 位图 + `ESP32-S3` GPIO 更新、彻底清除 `BAT54S` & `OT201640MJBA4SL`） |
| **全部窗口** | [`contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) | `v1.2.0-ic01-r1`（绑定 IC01-R1 三板/原理图/网表/符号库/封装库精确 SHA-256；**`SNAP_1.status = BLOCKED / NOT_PUBLISHED`**） |
| **全部窗口** | [`ic01_r1_convergence/MASTER_ECO_DELTA.json`](ic01_r1_convergence/MASTER_ECO_DELTA.json) | `284696a2 -> IC01-R1` 完整机读差分、坐标与哈希清单 |
| **全部窗口** | [`ic01_r1_convergence/SNAP1_READINESS.json`](ic01_r1_convergence/SNAP1_READINESS.json) | `SNAP-1` 逐项门禁就绪检查表（`snap1_ready = false`） |
| **全部窗口** | [`ic01_r1_convergence/D09_GAP_REGISTER.csv`](ic01_r1_convergence/D09_GAP_REGISTER.csv) | D09 极限小型化 / 热管理 / 高密度集成 10 项差距台账（`<40 g` 优化目标 vs `≤50 g` 现行硬门禁） |
| **`01_QA` / `06_EDA`** | [`ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json`](ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json) & [`.csv`](ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.csv) | 385 项历史未连接与 525 项当前未连接的电源/地/高速/普通信号/制造阻塞逐项分类 |
| **`01_QA` / `02_FW` / `05_SCM`** | [`ic01_r1_convergence/power_topology_audit/IC01_R1_POWER_TOPOLOGY_AUDIT.json`](ic01_r1_convergence/power_topology_audit/IC01_R1_POWER_TOPOLOGY_AUDIT.json) | 原生 `ngspice-42`：M09 原始 `2.330 V FAIL` 保留 + 四路并联 `4.328 V` 拓扑证明 + `NTS4101PT1G` + `F1/F2/F3` 湿检验证 |
| **`04_ME` / `05_SCM`** | [`ic01_r1_convergence/IC01_R1_PARTS_PLACEMENT_AND_BOM.csv`](ic01_r1_convergence/IC01_R1_PARTS_PLACEMENT_AND_BOM.csv) & [`eco_staging_candidate/BOM_r6r3_master_integrated.csv`](eco_staging_candidate/BOM_r6r3_master_integrated.csv) | 全量 36+35 颗新增器件与 31 颗关键器件精确坐标/焊盘边距/高度，以及同步 64 行 BOM CSV |
