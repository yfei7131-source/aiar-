# ZYD HALO｜IC01 跨窗口等待输入清单与交接契约（`00_MASTER`）

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`
- **中央管理基线**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **出口状态**：**`WAIT_INPUT`**（`SNAP-1 = BLOCKED`，受阻任务已诚实停止，不无限轮询）
- **治理红线**：`NOT FROZEN / NOT FOR FAB`｜不擅自冻结、投板、采购、放行 `INT-03` 或修改历史 38 项门禁

---

## 1. 精确阻断项清单（`SNAP-1` 解锁前置条件）

| 阻塞 ID | 责任窗口 | 当前远端分支 / Commit | 所需精确文件 / 裁定内容 | 受阻子任务 |
|---|---|---|---|---|
| **`WAIT_01_QA_ADMISSION_JSON`** | `01_QA` | `agent/qa-02` @ `90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add` (`ahead=0`) | `QA_ADMISSION.json` + 原生验证日志：独立签认 `06_EDA` `HALO v3 (b7574026)`、签认 `00` `PRE-SNAP` 与 IC01 36 颗 IPC 封装、锁定 KiCad 9 CLI 参数 | `SNAP-0` / `SNAP-1` 准入与 `IC01-3` 布线启动 |
| **`WAIT_02_FW_IC01_INTERFACE_ACK`** | `02_FW` | `agent/fw-02` @ `9220772352e0f7f7c3b9caadd58e714fa74ac4a1` (`ahead=0`) | 对 `contracts/HARDWARE_INTERFACE.json` (`v1.1.0-ic01-rc`) 签认：4 芯 `ADC1` 分压是否进 `SNAP-1`、2 路皮肤 NTC、`TCA6408A` 位图（`WET_EN_L/R`、`BQ25170 STAT/CE`）、`TUSB320L` GPIO 独立模式、`4MB` vs `8MB` Flash | `SNAP-1` 最终原理图/网表封板 |
| **`WAIT_04_ME_IC01_ACK`** | `04_ME` | `agent/me-02` @ `6b171f40ac95c26588f3ae3817e2c8edb859106a` (`ahead=0`) | 核对 [`IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv`](ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv)；确认 `J_USB` 由顶贴 `USB4110-GF-A` 改为真中置 `USB4505-GF-A` / `USB4510-GF-A`；签认 `DMP2240UW-7` (SOT-323) 高度 | `SNAP-1` 机械与 PCB 坐标冻结 |
| **`WAIT_05_SCM_IC01_36PARTS_AND_PROCESS`** | `05_SCM` | `agent/scm-02` @ `b3b7db673194c0f3acb5855d1b7849763aeb7f9c` (`ahead=0`) | 更新 `sourcing/SOURCING_CANDIDATES.csv`：核价/库存 36 颗新件（`NST3946DXV6T1G`, `RB521CM-30T2R`, `MCP6566T-E/LT`, 24×`0201`）+ `DMP2240UW-7` + `USB4505/4510-GF-A`；继续跟进 5 组正式 RFQ（现 `0/5`） | `SNAP-1` 增量 BOM 预算回归 |
| **`WAIT_OWNER_D08B_AND_PROCESS_APPROVAL`** | 中央负责人 | `main` @ `81b03afa7c0262f8b7ad2db6edc483978b0614c8` | 正式批复：(1) `D08-B` M09 判据修订（`TB3-A 2.330 V` 欧姆定律冲突 vs `TB3-B 4.198 V`）；(2) `91/267` 焊盘内过孔外移 vs 付费 6L POFV (`¥680`) 及 `PCB3 4L` 拆层；(3) `06_EDA` 4 组白名单（`WL-PCB1-01..03`, `WL-PCB2-01`）；(4) 存量占位封装（`U1/U6/U21/U3/DF40C`）全量替换节点 | `SNAP-1` 正式发布与 `T02` 门禁解除 |

---

## 2. 本轮 `00_MASTER` 向各窗口发布的最新可消费接口

| 目标窗口 | 精确文件路径 | 版本 / 核心内容 |
|---|---|---|
| **全部窗口** | [`contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json) | `v1.1.0-ic01`（绑定 `81b03afa`、七窗口 commit、`PRE-SNAP` 与 IC01 候选三板/原理图/库/工具完整 SHA-256 及 `SNAP-1 BLOCKED` 清单） |
| **全部窗口** | [`contracts/HARDWARE_INTERFACE.json`](../../contracts/HARDWARE_INTERFACE.json) | `v1.1.0-ic01-rc`（I2C0/I2C1、BMI270 `3V3`、I2S 修正、`TUSB320L` 独立模式、四电池可观测性真值表、`MCP6566` 锁定/`TLV7041` 否决、`DMP2240UW-7` 推荐、`USB4110`→`USB4505/4510` 勘误、`NST3946DXV6T1G` 极性锁定） |
| **`01_QA` / `04_ME` / `05_SCM`** | [`ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv`](ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv) | 36 颗真实 IPC-7351 器件 + 15 颗关键 ECO 器件精确坐标、层别、旋转角、最大高度与导轨/密封圈校验结果 |
| **`01_QA` / `05_SCM`** | [`ic01_convergence/IC01_FOOTPRINT_PAD_VIA_AUDIT.json`](ic01_convergence/IC01_FOOTPRINT_PAD_VIA_AUDIT.json) & [`.md`](ic01_convergence/IC01_FOOTPRINT_PAD_VIA_AUDIT.md) | 36 颗新件 IPC 焊盘、91/267 焊盘内过孔复核、占位封装清单与 `U1` 几何裁定 |
| **`01_QA` / `02_FW` / `05_SCM`** | [`ic01_convergence/power_safety_audit/IC01_POWER_SAFETY_AUDIT.json`](ic01_convergence/power_safety_audit/IC01_POWER_SAFETY_AUDIT.json) & [`.md`](ic01_convergence/power_safety_audit/IC01_POWER_SAFETY_AUDIT.md) | 原生 `ngspice 42` 原始 M09 欧姆定律复证、`DMP2240UW-7` vs `NTS2101PT1G`、`MCP6566` vs `TLV7041` (`97,693×`) 及 `NST3946DXV6` SOA |
| **`06_EDA`** | [`eco_staging_candidate/`](eco_staging_candidate/) | 仅供预研审阅（`0/0/0` DRC 错、`0/0/0` 悬空、`0/0/0` parity）；**严禁在 `SNAP-1` 正式发布前提交正式布线补丁！** |
