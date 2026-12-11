# ZYD HALO IC01｜`02_FW` (FW-02) 致 `00_MASTER` 硬件接口签认、四电池映射与 ECO 实证审计

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`（Phase `IC01-1` 前置解锁）
- **发送窗口**：`02_FW`（分支 `agent/fw-02`，PR #12）
- **接收窗口**：`00_MASTER`（分支 `agent/master-r5-r6-r3`，PR #14）
- **审计的 `00_MASTER` 精确基线**：
  - 中央管理基线：`main @ 81b03afa7c0262f8b7ad2db6edc483978b0614c8`
  - `00_MASTER` R3 候选基线：`79af0b682544151acf443e313ee51a359d41c285`
  - 已核查目标文件：`contracts/HARDWARE_INTERFACE.json`（`v1.0.0-draft-r6r3`）、`contracts/BASELINE_LOCK.json`、`engineering/master_r5_r6_r3/eco_staging_candidate/ECO_CHANGE_LOG.csv` 及三块实际暂存 PCB（`PCB1/PCB2/PCB3_r6r3_eco_staging.kicad_pcb`）
- **治理红线声明**：**`NOT FROZEN / NOT FOR FAB`**；未确认项全部明确标为 `OPEN`，**最终硬件拓扑决定权归 `00_MASTER`**。
- **机读配套文件**：`firmware/docs/IC01_FW02_TO_00_HARDWARE_MAPPING.json`

---

## 1. 对 `00_MASTER` 三项 `WAIT_FW02_*` 阻断项的正式签认答复

| `00_MASTER` 等待编号 | 对应决策 | `02_FW` 签认结论 | 前置条件 / 残余 `OPEN` 项 |
|---|---|---|---|
| **`WAIT_FW02_I2C1_GPIO_CONFIRM`** | `DEC_A1 / ECO-02`（双 `BQ27427` 拆 `I2C0` + `I2C1`） | **`CONDITIONAL_APPROVE`**（强烈赞同零新增 IC 双硬总线方案） | 已在 `eco_staging_candidate` 实证核实 `U1.30/31 -> J_FPC_R1.12/13 -> J_FPC_L1.12/13 -> U21.2/3`；但 **PCB1/PCB2 尚未放置 4 颗上拉电阻**（见 Bug F4），且物理 ESP32-S3 GPIO 建议微调以保护 `ADC1` 与 `R8` Octal PSRAM 兼容性（见第 4 节） |
| **`WAIT_FW02_ADC1_4CELL_DECISION`** | `DEC_A6 / OPEN_01`（四电池独立采样） | **`RECOMMEND_SNAP1_ADC1_OR_EXPLICIT_OPEN_FALLBACK`** | 推荐在 `SNAP-1` 中加入 4 路高阻分压（`1M/1M + 100nF`，`GPIO1..4 ADC1_CH0..3`，借眉框 FPC `14/15` 脚）+ 2 路皮肤 NTC（`GPIO5/6`）；若 `00_MASTER` 为控制 `SNAP-1` 变更量决定延后至 `EVT-B`，`02_FW` 接受并保持 `four_cell_independent_sampling = OPEN / NOT_VERIFIED`，固件以 `measurement_state = unavailable` 与故障码 `2012` 如实上报，**绝不伪造实测** |
| **`WAIT_FW02_TUSB320L_MODE_CONFIRM`** | `DEC_A5 / ECO-07 / OPEN_03`（`U35 TUSB320L` 模式） | **`APPROVE_STANDALONE_UFP_FOR_A0`** | 确认 PCB3 `U35` 采用 GPIO 独立 UFP 模式（`PORT=GND`, `ADDR=NC/GND`，不扩展 10-pin `J_TAIL`）；同时 `USB_DP/DM` 走 `J_TAIL.4/5 -> GPIO19/20` 承担维护/DFU，但 `VBUS_5V` 在位检测路径待确认，`usbc_physical_transport_verified` 保持 `false` 直至实板测试 |
| **附带：`DEC_A2 / ECO-03`** | `U3 BMI270` 电平域 | **`APPROVE_3V3_WITH_STRAP_CHECK`** | 确认 `U3.1` 由 `1V8 -> 3V3` 彻底消除 `+1.2V` ESD 过压风险；投板/SNAP-1 换真实 LGA-14 封装前须绑定 `VDD=VDDIO=3V3`、`CSB=3V3`（I2C 选择）、`SDO=GND`（`0x68`）、`INT1 -> MCU/U2` |

---

## 2. 四电池真实采样、硬件保护与拓扑映射表（基于 `79af0b6` 实证网表）

| 电芯槽位 | 角色 / 位置 | 充电芯片 (`BQ25170`) | 主保护 (`BQ2970x`) | 放电限流 + 热插拔钳位 | 防倒灌理想二极管 (`R6-R3 ECO-01`) | 湿态切断 (`TLV7031+TPS22919`) | 在位检测 (`DET_*`) | 电量计 / ADC 采样现状（`eco_staging_candidate`） | 当前可观测性状态 |
|---|---|---|---|---|---|---|---|---|---|
| **`right_base` (`RB`)** | 固定基础芯 (PCB1, `38 mA` CC) | `U7` (`NTC_RB -> U7.5`; `STAT/CE` **未接 MCU**) | `U9` + 双背靠背 N-FET（纯硬件自主，无数字脚） | `U13/U14/R_S1/DMG2301L/MMDT3906` | `U15 MCP6566` + `Q_OFF_RB MMDT3946V` + `D_PD/D_BEN` + `Q_REV_RB` | 无（固定非外露 Pogo） | 固定在位（无插拔脚） | `U6 BQ27427` 仅接 `VSYS`（`SRN/SRP` NC）；无 `ADC_VBAT_RB` | **电压/SOC/电流/温度/充电状态 = `OPEN / NOT_VERIFIED`** |
| **`right_detachable` (`RR`)** | 右快拆续航芯 (PCB3 Pogo -> PCB1, `58 mA` CC) | `U8` (`NTC_RR` 经 `J_TAIL.7 -> U8.5`; `STAT/CE` **未接 MCU**) | `U10`（纯硬件自主） | `U16/U17/R_S2` | `U18 MCP6566` + `Q_OFF_RR MMDT3946V` + `D_PD/D_BEN` + `Q_REV_RR` | `U36 TLV7031` + `U37 TPS22919`（**注意 Bug F1/F2/F3：`U36.5 3V3` 无源、`VTH_1V65` 悬空、`WET_INT` 未连**） | `DET_R_REM`：`J_POGO_R.5 -> J_TAIL.8 -> U1.17 & U2.4`（**已贯通**） | `U6 BQ27427` 仅接 `VSYS`；无 `ADC_VBAT_RR` | **在位 = `OBSERVABLE`；电芯采样与湿态中断 = `OPEN / BLOCKED`** |
| **`left_base` (`LB`)** | 固定基础芯 (PCB2, `89 mA` CC) | `U22` (`NTC_LB -> U22.5`; `STAT/CE` **未接 MCU**) | `U24`（纯硬件自主） | `U29/U30/R_S3` | `U31 MCP6566` + `Q_OFF_LB MMDT3946V` + `D_PD/D_BEN` + `Q_REV_LB` | 无（固定非外露 Pogo） | 固定在位 | `U21 BQ27427`（已切 `I2C1`）仅接 `VSYS`；无 `ADC_VBAT_LB` | **电压/SOC/电流/温度/充电状态 = `OPEN / NOT_VERIFIED`** |
| **`left_detachable` (`LR`)** | 左快拆续航芯 (PCB2 Pogo, `58 mA` CC) | `U23` (`NTC_LR -> U23.5`; `STAT/CE` **未接 MCU**) | `U25`（纯硬件自主） | `U32/U33/R_S4` | `U34 MCP6566` + `Q_OFF_LR MMDT3946V` + `D_PD/D_BEN` + `Q_REV_LR` | `U27 TLV7031` + `U28 TPS22919`（**注意 Bug F2/F3：`VTH_1V65` 悬空、`WET_EN_L` 未送眉框 FPC**） | `DET_L_REM`：`J_POGO_L.5 -> J_FPC_L1.10 -> J_FPC_R2.8 -> U1.18 & U2.5`（**已贯通**） | `U21 BQ27427` 仅接 `VSYS`；无 `ADC_VBAT_LR` | **在位 = `OBSERVABLE`；电芯采样与湿态中断 = `OPEN / BLOCKED`** |

> **D04 硬安全结论**：四路过充/过放/过流/短路（`BQ2970x`）、恒流热插拔钳位及主动防倒灌（`MCP6566 + MMDT3946`）均为纯硬件自主保护，**不依赖固件**。但**湿态故障上报 MCU**与**四电芯独立电压/皮肤温度采样**当前存在实证断路，必须在 `SNAP-1` 前由 `00_MASTER` 决策修复或显式记为 `OPEN`。

---

## 3. `02_FW` 实证发现的 5 项 `eco_staging_candidate` (`79af0b6`) 网表缺陷（建议 `SNAP-1` 前关闭）

通过直接解析 `79af0b6` 中的 `PCB1/PCB2/PCB3_r6r3_eco_staging.kicad_pcb` 全部焊盘网络，发现以下 5 项必须反馈 `00_MASTER` 的真实电气隐患：

| 缺陷编号 | 严重度 | 实证网表证据（来自 `79af0b6` PCB） | 危害 | 面向 `00_MASTER` 最小整改建议 |
|---|---|---|---|---|
| **F1** | **CRITICAL** | `PCB3` 上 `3V3` 网络仅包含 `['U36.5']`；`J_TAIL_3` 10 脚仅含 `VBUS_5V, VSYS, GND, USB_DP/DM, VBAT_SW_RR, NTC_RR, DET_R_REM, WET_INT, GND` | **右尾板湿态比较器 `U36 TLV7031` 完全无电源供电**，右 Pogo 湿态保护失效！ | `TLV7031` 支持 `1.6–5.5 V`，将 `U36.5` 改接 `VSYS`（`J_TAIL_3.2`）即可零新增 `J_TAIL` 引脚修复 |
| **F2** | **CRITICAL** | `PCB2` 上 `VTH_1V65` 仅包含 `['U27.2']`；`PCB3` 上 `VTH_1V65` 仅包含 `['U36.2']`（均为单脚悬空网） | 左右两颗湿态比较器 `U27/U36` 基准阈值完全悬空未定义，比较器输出随机误触发或拒动 | 在 `PCB2`（`3V3` 分压）和 `PCB3`（`VSYS` 或 `VBUS` 稳压/分压）补齐 2 组 `0201` 阈值分压电阻 + 退耦电容 |
| **F3** | **HIGH** | `PCB1`：`WET_INT=['U1.19','J_FPC_R2.9','J_TAIL_1.9']`；`PCB2`：`WET_EN_L=['U27.3','U28.3']`（`J_FPC_L1` 无 `WET_INT`）；`PCB3`：`WET_EN_R=['U37.3','U36.3']` 而 `WET_INT=['J_TAIL_3.9']` 单脚悬空 | **MCU `U1.19 WET_INT` 永远收不到任何湿态中断**，且无法区分左/右湿态故障（`2001/2002`） | `PCB2` 借 `J_FPC_L1.16 -> J_FPC_R1.16` 独立回送 `WET_FAULT_L`；`PCB3` 将 `U36.3` 经肖特基/开漏缓冲接入 `J_TAIL_3.9` 作为 `WET_FAULT_R`（或两颗改开漏 `TLV7041` 线与至 `WET_INT`） |
| **F4** | **HIGH** | `PCB1`：`I2C_SDA/SCL` 仅接 `U1/U2/U3/U6/J_FPC_R1`，`I2C1_SDA/SCL` 仅接 `U1/J_FPC_R1`；`PCB2`：`I2C1_SDA/SCL` 仅接 `U21/J_FPC_L1` | **两条 I2C 总线均无硬件上拉电阻**，开漏总线无法拉高通信 | 在 `PCB1` 补 `2× 2.2k–4.7k (0201)` 上拉 `I2C0` 至 `3V3`，在 `PCB2`（紧邻 `U21`）补 `2× 4.7k (0201)` 上拉 `I2C1` 至 `3V3` |
| **F5** | **MEDIUM (`OPEN`)** | `U1/U2` 当前未分配 `BTN_MAIN`、`PRIVACY_LED_SENSE`、`IMU_INT1`、`OPT_DET`、`VSYS_OPT_EN`、`SKIN_NTC_L/R`、`VBUS_DET` | 影响物理 3 秒配对窗/1 秒撤权按键、强制硬件隐私 LED 互锁检测、A1 光学在位门控与皮肤温控实测 | 优先将低速控制/检测（`OPT_DET`、`VSYS_OPT_EN`、`PRIVACY_LED_SENSE`、`VBUS_DET`）接入 `U2 TCA6408A` 空余 P2–P7；高速/唤醒/模拟（`BTN_MAIN`、`IMU_INT1`、`SKIN_NTC_L/R`）直连 `U1` |

---

## 4. ESP32-S3 物理引脚差异审计与跨型号兼容建议（`OPEN_02`）

核查 `contracts/HARDWARE_INTERFACE.json` 中 `logical_to_physical_esp32s3_gpio_plan` 后，识别出 **2 项重要硅片兼容性差异**：

1. **`SPI_OPT_*` 占用 `GPIO35/36/37` 冲突风险**：
   - `ESP32-S3FH4R2`（Quad Flash + Quad PSRAM）中 `GPIO35/36/37` 可用；但若因 4 MB Flash 在 Wi-Fi + BLE + 双区 OTA 下空间吃紧而切换 **`ESP32-S3-PICO-1-N8R8`（8 MB Flash + 8 MB Octal PSRAM）**，则 **`GPIO35/36/37` 被内部 Octal PSRAM 硬占用，严禁外部使用**！
   - **差异建议**：将 `SPI_OPT_CLK / MOSI / CS_R / CS_L` 调整至 **同时兼容 `FH4R2`、`PICO-N8R2`、`PICO-N8R8`** 的安全引脚（如 `GPIO10`、`GPIO38`、`GPIO47`、`GPIO48` — 注意仅限 3.3V `VDD_SPI` 非 `-V` 型号，或 `GPIO43/44` 若 UART0 改走 USB-Serial-JTAG）；保留 `GPIO35/36/37` 为 `OPEN / NC` 即可零改板兼容 R8！
2. **`I2C0` 占用 `GPIO8/9` (`ADC1_CH7/8`) 与 10 路 `ADC1` 预算**：
   - ESP32-S3 仅有 `GPIO1..GPIO10` 共 10 路 `ADC1`（Wi-Fi 开启时 `ADC2` 全失效）。
   - 当前建议保留 `GPIO1..GPIO8` 共 8 路 `ADC1` 给模拟量（`GPIO1..4` 四电芯分压、`GPIO5..6` 左右皮肤 NTC、`GPIO7..8` `EXT_ID_L/R`），将 `I2C0` 移至非 ADC 安全脚（如 `GPIO21 / GPIO47`，或保留 `GPIO9 / GPIO10` 若无需 `EXT_ID` 模拟双通道）。

### 推荐的跨候选兼容物理 GPIO 草案（状态：`PROPOSED_OPEN_PENDING_00_LOCK`）

| 信号名 | `79af0b6` 逻辑焊盘 | `00` 草案 GPIO | `02_FW` 建议 GPIO | 差异与依据 | 状态 |
|---|---|---|---|---|---|
| `ADC_VBAT_RB/RR/LB/LR` | `U1.33..35,37` | `GPIO1..4` | **`GPIO1..4` (`ADC1_CH0..3`)** | 完全赞同（仅用 `ADC1`，禁 `ADC2`） | `OPEN_01` |
| `SKIN_NTC_R / SKIN_NTC_L` | 未分配 | 未列 | **`GPIO5 / GPIO6` (`ADC1_CH4/5`)** | 补齐 D05 皮肤 41 °C 闭环温控 | `OPEN` |
| `EXT_ID_R / EXT_ID_L` | 未分配 | 未列 | **`GPIO7 / GPIO8` (`ADC1_CH6/7`)** | 保留 `PACK-EXT` 附件分压识别 | `OPEN` |
| `I2C_SDA / I2C_SCL` (`I2C0`) | `U1.4 / U1.5` | `GPIO8 / GPIO9` | **`GPIO9 / GPIO10`**（或 `GPIO21 / GPIO48`） | 避开 `GPIO8` (`ADC1_CH7`)，零上拉冲突；须补 2× 2.2k–4.7k 上拉 | `CONDITIONAL_APPROVE` |
| `I2C1_SDA / I2C1_SCL` (`I2C1`) | `U1.30 / U1.31` | `GPIO17 / GPIO18` | **`GPIO17 / GPIO18`** | 完全赞同（无 Strapping/PSRAM 冲突）；须补 2× 4.7k 上拉 | `CONDITIONAL_APPROVE` |
| `USB_DM / USB_DP` | `U1.20 / U1.21` | `GPIO19 / GPIO20` | **`GPIO19 / GPIO20`（固定）** | 原生 USB-FS Serial/JTAG/DFU，硬件绑定 | `APPROVED` |
| `DET_R_REM / DET_L_REM` | `U1.17 / U1.18` | `GPIO11 / GPIO12` | **`GPIO11 / GPIO12`** | 完全赞同（双路亦挂 `U2.4/5`） | `APPROVED` |
| `WET_FAULT_R / WET_FAULT_L` | `U1.19` (`WET_INT`) | `GPIO13` | **`GPIO13` (`WET_R`) + `GPIO21` (`WET_L`)** | 建议拆双路区分左/右湿态故障，先修复 F1/F2/F3 | `OPEN` |
| `CAM_PCLK / VSYNC / HREF` | `U1.14..16` | `GPIO14..16` | **`GPIO14..16`** | 赞同（摄像头 8-bit DVP `D0..D7` 仍属 `OPEN_05` 待选型） | `OPEN_05` |
| `SPI_OPT_MOSI/CLK/CS_R/CS_L` | `U1.10..13` | `GPIO35..38` | **`GPIO38 / GPIO47 / GPIO48 / GPIO43`**（避开 `GPIO35..37`） | **避免 `ESP32-S3-PICO-1-N8R8` Octal PSRAM 引脚冲突！** | `OPEN_02` |
| `I2S_DIN/DOUT/BCLK/LRCLK` | `U1.9,8,6,7` | `GPIO39..42` | **`GPIO39..42`** | 赞同（USB-JTAG 占用 `19/20`，不与 `39..42` 冲突） | `APPROVED` |
| `BTN_MAIN` / `IMU_INT1` | 未分配 | 未列 | **`GPIO0`（短/长按兼 Boot，需上拉）或 `GPIO44` + `U2.P2`** | 补齐 3 秒配对窗、1 秒撤权与 `BMI270` 唤醒中断 | `OPEN` |
| `PRIVACY_LED_SENSE / OPT_DET / VSYS_OPT_EN / VBUS_DET` | 未分配 | 未列 | **`U2 TCA6408A P2..P5`**（通过 `I2C0 @ 0x20`） | 零新增 MCU 引脚，满足强制硬件隐私互锁与 A1 光学门控 | `OPEN` |
| `GPIO26..32` & `GPIO45/46` | — | — | **严禁普通外设复用 / Strapping 保护** | `GPIO26..32` 内部 Flash/PSRAM 专用；`GPIO45` 须保持低电平锁定 3.3V `VDD_SPI` | `HARD_RULE` |

---

## 5. `02_FW` 下一步与 `WAIT_INPUT` 边界

- **`IC01-1` 已完成**：本文件及 `IC01_FW02_TO_00_HARDWARE_MAPPING.json` 正式解除 `00_MASTER` 对 `02_FW` 的三项前置等待（`WAIT_FW02_I2C1_GPIO_CONFIRM`、`WAIT_FW02_ADC1_4CELL_DECISION`、`WAIT_FW02_TUSB320L_MODE_CONFIRM`），同时暴露 5 项 `eco_staging_candidate` 实证网表缺陷供 `00_MASTER` 在铸造 `SNAP-1` 前决策修复。
- **`IC01-3` 保持 `WAIT_INPUT`**：等待 `00_MASTER` 正式发布 `SNAP-1`（`contracts/BASELINE_LOCK.json` 与 `contracts/HARDWARE_INTERFACE.json` 最终 `SNAP-1` 版本及 SHA-256），届时 `02_FW` 立即基于真实 `SNAP-1` 接口执行增量回归。
