# ZYD HALO FW-01 固件依赖硬件接口与未决引脚清单（提交 Agent 0）

- **提交方**：Agent 2（FW-01 嵌入式固件负责人）
- **接收方**：Agent 0（系统架构 / 硬件集成负责人）
- **对应基线**：`aiar-` `main` @ `1474a0d8cefc4644b0863ddca523eb2dde71a8f3`（INT-02 / CR01-R5-R5，NOT FROZEN）
- **治理声明**：本清单仅列出固件所需逻辑接口、约束与阻塞点，**未修改任何正式硬件工程**，**未自行冻结任何主控型号、引脚编号、I2C 地址或寄存器配置**。机读版本见 `firmware/docs/hw_dependencies.json`。

---

## 1. 关键阻塞性架构决策（需硬件冻结前向固件确认）

| ID | 依赖项 | 当前候选状态 | 对固件的直接影响 | 需 Agent 0 确认内容 |
|---|---|---|---|---|
| **HW-DEP-01** | **A0 主控型号与 Flash/PSRAM 容量** | `ESP32-S3FH4R2` (4MB Flash / 2MB Quad PSRAM) vs `ESP32-S3-PICO-1-N8R2/N8R8` (8MB Flash / 2–8MB PSRAM)；U4 优先 / U1 备选，未冻结 | **高**：4MB Flash 启用 BLE NimBLE + Wi-Fi 4 + TLS + 双分区签名 OTA 时分区极紧（历史 EYE AP 镜像已达 1.01 MB）；2MB Quad PSRAM 限制高分辨率 JPEG + 音频并发缓冲；N8R8 内部 Octal PSRAM 会占用 `GPIO33–37`。 | 最终冻结的 MCU MPN、Flash 容量、PSRAM 模式（Quad/Octal）及可用 GPIO 列表。 |
| **HW-DEP-02** | **四电池化学规格与低电截止策略** | `PACK-142` (2×40mAh 4.20V + 2×31mAh 4.35V) / `PACK-149` / `PACK-149-HR` 未冻结；R5-R5/R6 T02 电源环路整改中 | **高**：TB5 表明电芯 3.05 V 时 ESP32-S3 供电跌至 2.958 V (< 3.00 V VDD_min)，需确认是否固定软件 3.20 V 0% SOC 截止或换 Buck-Boost（如 TPS63051）。 | 冻结四颗电芯标称容量、满充电压、持续/脉冲 C 率、R_int、以及 `VSYS -> 3V3` 稳压器拓扑（Buck 100% 直通 vs Buck-Boost）。 |
| **HW-DEP-03** | **硬件保护状态与 MCU 可观测性** | 4× `BQ29700/BQ29703` + 4× `BQ25170` + 2× `BQ27427` + 4× 闭环限流 + 4× 防倒灌 + 2× 湿态切断（`TLV7031`+`TPS22919`） | **高**：电池硬件保护绝不依赖固件作为唯一保护；但固件需要可靠观测：4 路充电状态（`STAT`/`CE`）、2 路可拆在位（`DET_L_REM`/`DET_R_REM`）、2 路湿态切断状态（`WET_EN_L`/`WET_EN_R`）、及单颗电芯电压/电量（注意目前仅 2 颗 `BQ27427` 监测 L/R 母线，单颗固定 vs 可拆独立电压/电流遥测路径待确认！）。 | 确认 4 路电芯各自电压/电流/充电状态如何接入 MCU（ADC 分压 / I2C / `TCA6408A` 扩展），以及 2 颗 `BQ27427` 的精确挂接节点（`VBAT` 侧还是 `VSYS` 侧）与 I2C 地址冲突解法（`BQ27427` 固定地址 `0x55`！两颗挂同一 I2C 总线会地址冲突！）。 |
| **HW-DEP-04** | **双 `BQ27427` I2C 地址冲突风险** | BOM `U5-12` 标明 2× `BQ27427YZFR`（PCB1 + PCB2） | **关键提醒**：TI `BQ27427` 的 7-bit I2C 地址固定为 `0x55`（不可硬件配置）。若 PCB1 与 PCB2 共享单一 `I2C_SDA/I2C_SCL` 总线且无 I2C Mux（如 TCA9543A）或双独立 I2C 控制器，两颗电量计将发生总线冲突！ | 明确 PCB1 与 PCB2 的 I2C 拓扑（独立 I2C0/I2C1 总线、眉框 FPC 走线分配、或增加 I2C Switch）。 |
| **HW-DEP-05** | **6 路 NTC 测温采样通道** | BOM `U5-26`：6× `NCP15XH103F03RC`（4× 电芯 + 2× 皮肤） | **中**：需明确 4 路电芯 NTC 是否直接接入 `BQ25170` TS 引脚（纯硬件 JEITA 保护）还是同时由 MCU ADC / 外部 ADC 采样以支撑 D05 温控与协议遥测。 | 确认 MCU ADC 通道分配（ESP32-S3 使用 Wi-Fi 时 **ADC2 不可用**，所有运行时 NTC/电池采样必须落在 **ADC1** 或独立 I2C ADC 上！）。 |
| **HW-DEP-06** | **摄像头型号与硬件隐私 LED 互锁** | `OV5640-DVP-MOD` 或 `GC2145`（未冻结），眉框 FPC | **高**：固件强制要求硬件隐私 LED 物理联锁（未供电/未亮灯不可采集，软件不可绕过），并需要只读反馈信号 `PRIVACY_LED_SENSE` 或与 `CAM_PWDN/AVDD` 硬件绑定证明。 | 冻结 CIS 型号、DVP 8-bit 数据/PCLK/VSYNC/HREF/XCLK/SCCB 引脚表、以及隐私 LED 硬件联锁原理图与检测信号。 |
| **HW-DEP-07** | **近耳双麦 + 双功放音频拓扑** | 2× `ICS-43434`/`INMP441`（PCB1+PCB2） + 2× `MAX98357A` + 2× `0712`（RFQ-05 待定） | **中**：左右麦/功放跨眉框 FPC 共用 I2S 时钟（`I2S_BCLK`/`I2S_LRCLK`），需确认左右声道 `L/R SEL` 硬件拉高/拉低及 `SD_MODE` 使能引脚，避免功耗泄漏与声道互串；并确认 ESP32-S3 无原生 Classic BT HFP 时 A0 音频验收边界。 | 冻结 I2S0（TX 扬声器）/ I2S1（RX 双麦）GPIO 分配、L/R 选择电阻及静音控制引脚。 |
| **HW-DEP-08** | **USB-C 维护/升级与 Boot 恢复** | PCB3 `GCT USB4110-GF-A` + `TUSB320LAIRWBR` + 10-pin `DF40C` 至 PCB1 | **高**：`TUSB320L` 的 `INT_N`/`ID`/I2C 地址及 `USB_DP`/`USB_DM` 接入 ESP32-S3 原生 USB-Serial/JTAG（`GPIO19/20`）的 ESD 与上电 Boot 模式进入机制（物理按键进入下载模式或 USB CDC 触发复位）。 | 确认 PCB1↔PCB3 10-pin FPC 逐针定义、USB-C 维护进入 Bootloader 的物理触发路径，以及 `TUSB320L` 采用 GPIO 模式还是 I2C 模式。 |
| **HW-DEP-09** | **I2C 扩展器 `TCA6408A` 与 `BMI270` 中断** | PCB1 `TCA6408ARSVR` (U5-02) + `BMI270` (U5-11, 1.8V 供电) | **中**：`BMI270` 工作于 `1.8V`（`LP5907-1.8`），而 ESP32-S3 IO 默认 `3.3V`！若 `BMI270` 的 I2C/INT 引脚直接接 3.3V IO 域且无电平转换，会存在超压风险。 | 确认 `BMI270` IO 电平转换方案（VDDIO 与主控 IO 域匹配）、I2C 地址（`0x68`/`0x69`）、`TCA6408A` 地址（`0x20`/`0x21`）及其 8 个扩展位逐位信号定义。 |
| **HW-DEP-10** | **A1 预留检测信号（`OPT_DET` / `EXT_ID`）** | `ICD-01`/`ICD-04`/`ICD-07`：眉框 2× `DF40C-20P` + 双侧 8-pin 磁吸快拆 | **中**：固件通过 `OPT_DET` 与 `EXT_ID` 控制 A1 光学插件加载及 `M4`/`M5` 高功耗档位硬锁。 | 确认 `OPT_DET` 数字检测上拉/极性、`EXT_ID` 分压电阻阻值编码表（日常小镜腿 vs `PACK-EXT` 后头围电池），以及 `VSYS_OPT` 开关使能引脚。 |

---

## 2. 固件逻辑信号表（全部引脚待硬件冻结后填入 `bsp_board_config_t`）

当前固件在 `firmware/include/halo/hal/hal_gpio.h` 中仅使用逻辑信号 ID，所有物理 GPIO 在 `bsp_profiles.c` 中保持 `HALO_PIN_UNASSIGNED (-1)`：

| 逻辑信号 ID | 方向 | 所在板/链路 | 用途说明 | 当前状态 |
|---|---|---|---|---|
| `HALO_SIG_BTN_MAIN` | IN (IRQ/Wake) | PCB1 / 壳体按键 | 短按拍照/语音触发、1s 撤销同意、≥3s 开启 30s 物理配对窗口、组合进入恢复模式 | `PIN_UNASSIGNED` |
| `HALO_SIG_DET_L_REM` | IN (IRQ) | PCB2 -> 眉框 -> PCB1 | 左侧可拆续航电池在位检测（热插拔事件） | `PIN_UNASSIGNED` |
| `HALO_SIG_DET_R_REM` | IN (IRQ) | PCB3 -> 10P FPC -> PCB1 | 右侧可拆续航电池在位检测（热插拔事件） | `PIN_UNASSIGNED` |
| `HALO_SIG_WET_FAULT_L` | IN (IRQ) | PCB2 (`TLV7031`/`WET_EN_L`) | 左侧 Pogo 湿态硬件切断告警（只读观测，硬件主导切断） | `PIN_UNASSIGNED` |
| `HALO_SIG_WET_FAULT_R` | IN (IRQ) | PCB3 (`TLV7031`/`WET_EN_R`) | 右侧 Pogo 湿态硬件切断告警（只读观测，硬件主导切断） | `PIN_UNASSIGNED` |
| `HALO_SIG_CHG_EN_BASE_R` / `_L` | OUT | PCB1 / PCB2 (`BQ25170`) | 基础电池动态充电使能/暂停（受温控/负载策略控制） | `PIN_UNASSIGNED` |
| `HALO_SIG_CHG_EN_REM_R` / `_L` | OUT | PCB1 / PCB2 (`BQ25170`) | 可拆电池动态充电使能/暂停 | `PIN_UNASSIGNED` |
| `HALO_SIG_CHG_STAT_ANY` | IN | PCB1/PCB2/TCA6408A | 4 路 `BQ25170` 充电状态汇总/逐路状态 | `PIN_UNASSIGNED` |
| `HALO_SIG_PRIVACY_LED_SENSE` | IN | Brow FPC | 摄像头硬件隐私 LED 供电/点亮反馈检测（不可软件绕过） | `PIN_UNASSIGNED` |
| `HALO_SIG_CAM_PWDN` / `_RESET` | OUT | Brow FPC -> CIS | 摄像头掉电/复位控制（须与隐私 LED 硬件联锁） | `PIN_UNASSIGNED` |
| `HALO_SIG_SPK_SD_MODE` | OUT | PCB1/PCB2 (`MAX98357A`) | 功放关断节能控制 | `PIN_UNASSIGNED` |
| `HALO_SIG_IMU_INT1` | IN (Wake) | PCB1 (`BMI270`) | 敲击/佩戴/低功耗唤醒中断（注意 1.8V 电平匹配） | `PIN_UNASSIGNED` |
| `HALO_SIG_USBC_INT` | IN (IRQ) | PCB3 (`TUSB320L`) | USB-C 插拔/电流能力/CC 方向变化中断 | `PIN_UNASSIGNED` |
| `HALO_SIG_OPT_DET` | IN | Brow FPC (`ICD-01`) | A1 光学模组在位检测（A0 默认未插装） | `PIN_UNASSIGNED` |
| `HALO_SIG_VSYS_OPT_EN` | OUT | PCB1 -> Brow FPC | A1 光学电源门控（仅在 `OPT_DET` 有效且通过功耗检查时使能） | `PIN_UNASSIGNED` |
| `HALO_ADC_NTC_CELL_0..3` | ADC1 | PCB1 + PCB2 | 4 颗电芯温度采样（避开 ESP32-S3 ADC2 Wi-Fi 冲突） | `CH_UNASSIGNED` |
| `HALO_ADC_NTC_SKIN_L/R` | ADC1 | PCB1 + PCB2 | 左右镜腿近皮肤温区采样（35°C / 41°C 温控依据） | `CH_UNASSIGNED` |
| `HALO_ADC_EXT_ID_L/R` | ADC1 | 8-Pin 磁吸快拆 | 识别日常小镜腿 vs `PACK-EXT` 后头围电池 | `CH_UNASSIGNED` |

---

## 3. 未冻结声明与下一步协同

- 在上述 `HW-DEP-01` 至 `HW-DEP-10` 冻结并输出正式原理图/网表/引脚表前，固件仅通过 **Host Mock HAL** 完成构建、状态机、电源/温控算法、故障注入与通信协议自动化验证；`firmware/src/drivers/esp32s3_stub/` 仅提供 SDK 适配骨架且默认编译拦截未配置引脚，**绝不宣称真实硬件驱动已通过实板验证**。
- 请 Agent 0 在 INT-02 电源闭环及硬件冻结评审中逐项确认上表（特别是 **HW-DEP-04 双 `BQ27427` 固定 `0x55` I2C 地址冲突**、**HW-DEP-05 ESP32-S3 ADC2 与 Wi-Fi 冲突** 以及 **HW-DEP-09 `BMI270` 1.8V IO 电平匹配**）。
