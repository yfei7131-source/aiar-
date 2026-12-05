# ZYD HALO `IC01-R1-B-02` 最新硬件接口签认报告（Window `02_FW`）

- **任务编号**：`IC01-R1-B-02`（最新硬件接口签认）
- **执行窗口**：`02-嵌入式固件-FW`（分支 `agent/fw-02`，候选 PR `#12` 保持 `OPEN`）
- **中央管理基线 (`main`)**：`463ca538407612e8be88fa1afe76e46fcd3cb837`
- **唯一 MASTER 输入**：`ab28e60cec9fb773c69b2308f06a00530b010cae`（彻底弃用旧版 `284696a`）
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**｜不修改正式硬件工程｜不伪造目标编译｜不宣称实体板卡通过｜不无依据启动 APP 重构
- **总签认结论**：**`REWORK`**（逻辑架构方向大幅收敛，但三板原生 `.net` / 封装 / 契约 / BOM 中存在 **4 项 `CRITICAL` + 4 项 `HIGH`** 实证硬缺陷，必须由 `00_MASTER` 整改后方能签认 `SNAP-1`）
- **协议 `v1.1.0` 与 `03_SW` 裁定**：**`PASS / 无需变更，保持 03_SW 暂停`**
- **ESP32-S3 目标编译状态**：**`BLOCKED`**（本地 Windows 与 WSL2 均未安装 `idf.py` / `xtensa-esp32s3-elf-gcc`，且 `U1` 物理引脚尚未重映射/冻结）

---

## 1. 接口级签认总览（`PASS` / `REWORK` / `BLOCKED`）

机读真相见 `FW_HARDWARE_SIGNOFF.json`、`PIN_AND_POWER_MAPPING.csv`、`ECO_IMPACT_MATRIX.csv`、`FW_INTERFACE_DELTA.json`。

| 接口编号 | 核对项 | 逻辑架构 | 实板/网表签认结论 | 对应整改项 |
|---|---|---|---|---|
| `IF-01` | 四路 ADC1 电池采样（`1M/1M+100nF`，`RB/RR/LB/LR`） | `PASS` | **`REWORK`** | `M01`, `M04`, `M07` |
| `IF-02` | 双 `BQ27427 (0x55)` 独立 `I2C0/I2C1` 与上拉（`2.2k/4.7k`） | `PASS` | **`REWORK`** | `M01`, `M09`, `M10` |
| `IF-03` | 左右湿水保护（`U27/U36/U28/U37`）、`D_WET_L/R` 与 `WET_INT/WET_EN_L` | `PASS` | **`REWORK`** *(CRITICAL)* | **`M02`**, `M01` |
| `IF-04` | 两路皮肤温度 NTC（`TH_SKIN_R/L` `NCP15XH103F03RC` + `10k`） | `PASS` | **`REWORK`** | `M07`, `M01` |
| `IF-05` | ESP32-S3 引脚复用、40 MHz 无源晶振 `Y1`、Strapping 与 `EN_RST` | `CONDITIONAL` | **`REWORK`** *(CRITICAL)* | **`M01`**, **`M04`** |
| `IF-06` | `BMI270` 3.3 V 电平域与 `IMU_INT1` | `PASS` | **`REWORK`** | `M01`, `M04` |
| `IF-07` | USB-C、`TUSB320L` Standalone 模式与 DFU 接口 | `CONDITIONAL` | **`REWORK`** *(CRITICAL)* | `M01`, `M04`, `M05`, `M06` |
| `IF-08` | `TCA6408A (U2 0x20)` 扩展 IO（`P0..P6`） | `PASS` | **`REWORK`** | `M01`, `M05`, `M08` |
| `IF-09` | 四电池正常/故障/降级拓扑与固件保护一致性 | `CONDITIONAL` | **`REWORK`** *(CRITICAL)* | **`M03`**, **`M02`**, `M09` |
| `IF-10` | 通信协议 `v1.1.0` 兼容性与 `03_SW` 联动判定 | `PASS` | **`PASS`** | 无（保持 `03_SW` 暂停） |
| `IF-11` | ESP32-S3 目标交叉编译与实机验证 | `BLOCKED` | **`BLOCKED`** | 工具链缺失 + `M01` |

---

## 2. 必须由 `00_MASTER` 逐项整改的问题清单（全部基于 `ab28e60` 原生网表/封装/BOM/数据手册实证）

### CRITICAL（阻断 `SNAP-1` 与投板）
1. **`FW02-R1-M01` — 7 类核心 IC 仍为逻辑占位引脚号且缺失必配外围电路**
   - `U1 (ESP32-S3FH4R2)`：`PCB1.net` 仍使用 `1/2=3V3, 3=EN_RST, 20/21=USB, 25/26=XTAL, 27=RF, 33..39=ADC`，而非 Espressif 真实 QFN-56 引脚（`Pin 1=LNA_IN`, `Pin 2/3=VDD3P3`, `Pin 4=CHIP_PU`, `Pin 53=XTAL_N`, `Pin 54=XTAL_P`, `Pin 57=GND EPAD`；另 `HARDWARE_INTERFACE.json` 第 183 行本身也写错 ESP32-S3 物理引脚号）。
   - `U6/U21 (BQ27427YZFR)`：`DSBGA9_BQ27427YZFR_IPC` 仍为 `1/2/3/5` 占位，且**缺失数据手册必配 `B3 VDD 0.47 µF` LDO 退耦电容、`C3 BAT 1 µF` 电容及 `B1 BIN` 电池插入检测端配置**。
   - `U2 (TCA6408ARSVR)`：缺失真实 UQFN-16 引脚 `Pin 14 RESET#` 上拉、`Pin 15 VCCP=3V3`、`Pin 16 ADDR=GND`。
   - `U3 (BMI270)`：缺失真实 LGA-14 `Pin 5 VDDIO=3V3`、`Pin 8 VDD=3V3`、`Pin 12 CSB=3V3`（I2C 模式必接）、`Pin 1 SDO=GND (0x68)`、`Pin 6/7 GND`、`Pin 13/14 SCX/SDX`。
   - `U35 (TUSB320LAIRWBR)`：`PCB3.net` 仅连 `1=CC1, 2=CC2, 3=VBUS_5V, 4=GND`，缺失 X2QFN-12 真实引脚 `Pin 3 PORT=GND`（UFP 模式）、`Pin 4 VBUS_DET` **必串 `900 kΩ` 电阻**（不得直连 `VBUS_5V`）、`Pin 11 EN_N=GND`、`Pin 12 VDD (2.7–5.0 V)`。
   - `U27/U36 (TLV7031DCKR)` 与 `U28/U37 (TPS22919DCKR)`：仍为逻辑占位引脚，需替换为真实 SC70-5 (`1=OUT,2=GND,3=IN+,4=IN-,5=VCC`) 与 SC70-6 (`1=VIN,2=GND,3=ON,4=NC,5=QOD,6=VOUT`)。
2. **`FW02-R1-M02` — 全部 10 颗 `RB521CM-30T2R` 肖特基二极管（含 `D_WET_L/R` 与 8 颗理想二极管关断管）封装极性反向 180°**
   - 实证：`SOD923_VMN2M_ROHM_IPC.kicad_mod` 明确写为 `1=A 2=K`，且 `PCB1/2/3.net` 按 `1=Anode, 2=Cathode` 连线（如 `D_WET_R: 1=WET_INT, 2=WET_EN_R`）。但 **ROHM `RB521CM-30T2R` (VMN2M / JEDEC SOD-923) 官方数据手册标准为 `Pin 1 = Cathode (K，丝印极性杠)`、`Pin 2 = Anode (A)`**！
   - 后果：标准 SMT 贴片将把全部 10 颗二极管贴反，干态下 `4.35 V VSYS` 经 `D_WET_R` 正偏倒灌入 `3.3 V U1.19 (WET_INT)` 损毁 ESD 钳位，湿态永不触发中断，且 4 路防倒灌主动关断电路全部失效。
   - 整改：修正封装为 `1=K`（加极性丝印杠）/`2=A`，并在三板原理图/PCB 对调全部 10 颗 `RB521CM-30T2R` 的 1/2 脚网络。
3. **`FW02-R1-M03` — 右后可换电池负极 `BAT_RR_N` 跨板完全开路（`PCB3 <-> PCB1` 断路）**
   - 实证：`PCB3.net` 中 `BAT_RR_N` 仅接 `J_POGO_R.3`（1 针孤网）；`PCB1.net` 中 `BAT_RR_N` 仅接 `Q2.1`（`U10 BQ2970x` 保护双 MOS，1 针孤网）；同时触发 PCB1/PCB3 两条 KiCad ERC `global_label_dangling` 告警！`J_TAIL_1/J_TAIL_3`（10 Pin）根本没有 `BAT_RR_N` 引脚。
   - 整改：经 `J_TAIL` 补齐 `BAT_RR_N`（如在载流评估通过前提下复用冗余 `Pin 10 GND` 或将 `J_TAIL` 升级至 12P），或将 `U10 + Q2` 迁至 `PCB3` 紧邻 `J_POGO_R`。
4. **`FW02-R1-M04` — 缺失 `GPIO0` 硬件 BOOT/DFU 救砖通道、Strapping/UART0 引脚冲突与 `C_X1/C_X2` 未定值**
   - `GPIO0` 完全未引出（无按键/测试点/上拉）：一旦固件崩溃破坏 USB-Serial/JTAG，板卡将永久变砖。
   - `GPIO3`（JTAG Strapping 引脚）接常通 `ADC_VBAT_LB`（上电复位期悬在 `1.50–2.175 V` CMOS 不定区），建议改用 `GPIO7 (ADC1_CH6)`。
   - `GPIO43 (U0TXD)` 接 `SPI_OPT_CS_L` 将在 ROM 启动日志期抖动光机片选，`GPIO44 (U0RXD)` 接 `IMU_INT1` 阻塞 UART0 救砖调试口，建议移至非 UART0 GPIO（如 `GPIO8` 等）并保留 `GPIO43/44` 调试测试点。
   - `C_X1/C_X2` 在 `PCB1.net` 仍为占位值 `"0201 Passive"`，需按 `7D040000E01 (CL=7.5 pF)` 锁定为 **`9 pF` 或 `10 pF` 0201 C0G/NP0 5%**。

### HIGH（阻断 `SNAP-1`）
5. **`FW02-R1-M05` — `VBUS_DET` 分压在合法 `4.50 V` USB-C 电压下低于 `TCA6408A V_IH(min)`**
   - `100k/100k` 在 `VBUS = 4.50 V` 时仅得 `2.25 V < 0.7 × 3.30 V = 2.31 V`（`3.40 V` 上限时需 `2.38 V`），导致插充漏检与 D09 边充边用热降载失效。整改：改为 **`100 kΩ / 150 kΩ`**（比值 `0.60`，`4.5–5.5 V` → `2.70–3.30 V`）。
6. **`FW02-R1-M06` — `J_USB` 料号与引脚表在 `PCB3.net` 与 `HARDWARE_INTERFACE.json` / `BOM` 之间矛盾**
   - `PCB3.net` 为 `GCT_USB4505_MIDMOUNT_CAND`（沉板 16P），但 `HARDWARE_INTERFACE.json` 第 1502–1671 行与 `BOM` 行 `U5-16` 仍残留顶贴式 `GCT USB4110-GF-A` 与旧引脚/旧坐标。须与 `04_ME`/`05_SCM` 锁定单一沉板料号并三处 1:1 同步。
7. **`FW02-R1-M07` — 两路皮肤 NTC 缺失滤波电容 & `500 kΩ` 高阻 `ADC1` 跨板噪声风险**
   - `ADC_SKIN_R/L` 零滤波电容（`ADC_SKIN_L` 跨 ~120 mm 眉弓 FPC 紧邻数字/RF 线）；`C_ADCLB/R` 位于 `PCB2`。整改：在 `PCB1` 侧为 `ADC_SKIN_R/L` 补 `2× 100 nF 0201`（建议同时为 `ADC_VBAT_LB/LR` 补 `10 nF` 就近退耦）并锁定 `1%` 电阻精度。
8. **`FW02-R1-M08` — `TCA6408A` 输入/输出缺少确定性外部上下拉电阻 + `DET_R_REM` 缺 ESD**
   - TI `TCA6408A` **无内部上下拉电阻**；A0 无光机/未接摄像头时 `P2 (PRIVACY_LED_SENSE)` 与 `P3 (OPT_DET)` 悬空将导致隐私灯硬联锁与 A0/A1 识别随机误触发，`P4 (VSYS_OPT_EN)` 在 MCU 复位期悬空存在光机误上电风险。整改：补 `PRIVACY_LED_SENSE` `100k` 下拉、`OPT_DET` `100k` 上拉、`VSYS_OPT_EN` `100k` 下拉，并为 `PCB3 DET_R_REM` 补 ESD 保护。

### MEDIUM（D09 差距登记 / 契约清理）
9. **`FW02-R1-M09` — D09 低功耗与热管理硬件观测/控制差距**（详见 `FW_HARDWARE_SIGNOFF.json` `d09_firmware_optimization_gaps`：`4× BQ25170 STAT/CE` 未连 MCU、`U6/U21` 仅接 `VSYS` 无 `SRN/SRP` 单芯电流、`4 MB` Flash 双槽 OTA 上限 `1.5 MiB`、`TPS62A01` 低电直通迫使 `3.20 V` 软截断）。
10. **`FW02-R1-M10` — `HARDWARE_INTERFACE.json` 残留旧 `"Always-off/NC"` 描述与 `PCB2 J_FPC_L1.4/5` 孤网清理**。
