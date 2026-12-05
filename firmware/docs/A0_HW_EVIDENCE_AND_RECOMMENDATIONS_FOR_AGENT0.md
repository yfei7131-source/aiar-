# ZYD HALO `02_FW` Stage A0｜硬件接口证据、冲突剖析与 ECO 建议（提交 `00_MASTER`）

- **提交窗口**：`02_FW`（分支 `agent/fw-02`，继承 `FW-01 @ d1ba1449fa435f36ee101dd908352f36471622d5`）
- **接收窗口**：`00_MASTER`（唯一正式硬件候选与 `contracts/HARDWARE_INTERFACE.json` 维护者）
- **管理基线锚点**：`f5246ac7ec02c99c6141a1f518358347410feaa0`
- **核查依据（只读取证，未改任何硬件文件）**：
  - R2 工程锚点 `366076e02ee057fcca0ee8e22cde7943366c8b95` 原始包 `research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`（SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`）内三板原生 KiCad 9 文件：`PCB1_Right_Main_r6r2.kicad_pcb`、`PCB2_Left_Sub_30mm_r6r2.kicad_pcb`、`PCB3_Right_Tail_USBC_r6r2.kicad_pcb` 及 `BOM_r6r2_master_integrated.csv`。
  - 原厂数据手册电气边界：`ESP32-S3FH4R2` (Espressif)、`BQ27427YZFR` / `BQ25170DSGR` / `BQ29700/703` / `TCA6408ARSVR` / `TUSB320LAIRWBR` (TI)、`BMI270` (Bosch Sensortec)、`MAX98357A` (ADI)。
- **红线声明**：`NOT FROZEN / NOT FOR FAB`。本文档仅向 `00_MASTER` 提供固件需求与实证问题，**不修改任何 PCB/原理图/BOM**，**不把任何候选引脚视为正式选型**；正式硬件拓扑与 ECO 决策完全归属 `00_MASTER` 并在 `contracts/HARDWARE_INTERFACE.json` 发布。

---

## 1. 阻塞项 A0-1｜双 `BQ27427YZFR` 固定 `0x55` I2C 地址冲突与采样节点缺口

### 1.1 R2 原生网表实证
- **`PCB1_Right_Main_r6r2`**：`U6 (BQ27427YZFR)` — `Pin1=VSYS, Pin2=I2C_SDA, Pin3=I2C_SCL, Pin5=GND`；`J_FPC_R1 (FH35C-25S)` — `Pin4=I2C_SDA, Pin5=I2C_SCL`（已用 12/25 脚，空余 13 脚）。
- **`PCB2_Left_Sub_30mm_r6r2`**：`U21 (BQ27427YZFR)` — `Pin1=VSYS, Pin2=I2C_SDA, Pin3=I2C_SCL, Pin5=GND`；`J_FPC_L1 (FH35C-25S)` — `Pin4=I2C_SDA, Pin5=I2C_SCL`（已用 11/25 脚，空余 14 脚）。
- **冲突根因**：TI `BQ27427` 的 7-bit I2C 从地址 **芯片内部硬编码为 `0x55`**（8-bit 写 `0xAA` / 读 `0xAB`），无地址选择引脚且不可通过 OTP 修改。当前 `U6` 与 `U21` 经眉框 FPC 挂在同一对 `I2C_SDA/I2C_SCL` 上，任意读写均会产生必然的总线 ACK 与数据仲裁冲突。
- **附加发现（`U35 TUSB320LAIRWBR` on `PCB3`）**：R2 中 `U35` 引出 `Pin5=I2C_SDA, Pin6=I2C_SCL`，但 `PCB1↔PCB3` 10-pin 互联座 `J_TAIL_1 / J_TAIL_3` 定义为 `1=VBUS_5V, 2=VSYS, 3=GND, 4=USB_DP, 5=USB_DM, 6=VBAT_SW_RR, 7=NTC_RR, 8=DET_R_REM, 9=WET_INT, 10=GND`，**未走 `I2C_SDA/I2C_SCL`**。请 `00` 明确 `TUSB320L` 是配置为 **GPIO 独立模式**（利用 `PORT/CURRENT_MODE` 硬件电阻配置，省去 I2C）还是通过修改 10-pin 分配将其接入 I2C。

### 1.2 给 `00_MASTER` 的两种候选拓扑建议（均已在 FW-02 `i2c_router` 驱动层预留抽象）
| 选项 | 硬件方案 | 优缺点评估 | 固件适配 |
|---|---|---|---|
| **方案 A（推荐）** | 利用 `ESP32-S3` 原生 **双独立硬件 I2C 控制器（`I2C0` + `I2C1`）**：`I2C0` 留在 PCB1（`U2 TCA6408A` + `U6` 右侧 `BQ27427` + 电平匹配后的 `U3 BMI270`）；`I2C1` 经 `J_FPC_R1 / J_FPC_L1` 现有空余引脚走眉框至 PCB2（`U21` 左侧 `BQ27427` + 眉框摄像头 SCCB）。 | **零新增 IC、零 BOM 增量、零 PCB1 面积增量**，仅多占 2 根眉框 FPC 空闲脚（`J_FPC_R1` 尚余 13 脚）及 MCU 2 个通用 GPIO。 | `HALO_I2C_TOPO_DUAL_BUS`（`bus_id=0/1` 直接隔离两颗 `0x55`） |
| **方案 B（备选）** | 在 PCB1 单 I2C 总线上增加 1 颗超小封装 2 通道 I2C 开关（如 TI `TCA9543A` / `PCA9543A`，7-bit 地址 `0x70`），Ch0 接 `U6`，Ch1 接眉框 `I2C_SDA/SCL` 去 `U21`。 | 保持眉框 FPC 仅 2 根 I2C 走线；但增加 1 颗 IC、上拉电阻及 PCB1 布局面积。 | `HALO_I2C_TOPO_MUX_TCA9543A`（选通通道掩码 `0x01/0x02`） |

---

## 2. 阻塞项 A0-2｜候选主控（`ESP32-S3FH4R2` vs `PICO-1-N8R2/N8R8`）I2C 与引脚能力核查

### 2.1 R2 `U1` 引脚现状与原厂手册差异提醒（供 `00` ECO 核对）
- R2 `PCB1` 中 `U1 (ESP32-S3FH4R2)` 当前存在原理图/封装占位编号痕迹（如 `20=USB_DM, 21=USB_DP`, `25=XTAL_P, 26=XTAL_N`, `30=GPIO_30..55=GPIO_55`）。
- 依据 Espressif `ESP32-S3` QFN-56 原厂数据手册，请 `00` 在生成 `SNAP-1` 真实引脚表与 `contracts/HARDWARE_INTERFACE.json` 时核对以下硬约束：
  1. **I2C 控制器能力**：`ESP32-S3` 具备 **2 路独立硬件 I2C 控制器（`I2C0`, `I2C1`）**，支持标准 100 kHz / 快速 400 kHz，通过 GPIO Matrix 可映射到任意非受限通用 GPIO；内部上拉（~45 kΩ）不足以支撑跨眉框 FPC 电容，每条独立总线必须配外部上拉电阻（2.2–4.7 kΩ，并匹配总线 IO 电平域）。
  2. **ADC1 vs ADC2 与 Wi-Fi 冲突（关键！）**：`ESP32-S3` 启用 Wi-Fi 4 期间 **`ADC2`（`GPIO11–GPIO20`）硬件不可用**。因此所有运行期需要采样的模拟通道（4 路电芯 NTC、2 路皮肤 NTC、`EXT_ID`、可选单芯电压分压）**必须全部落在 `ADC1`（`GPIO1–GPIO10`，共 10 通道）或挂载独立 I2C ADC**！
  3. **USB 原生物理引脚固定**：`USB_D-` 固定为 **`GPIO19`（QFN-56 物理第 13 脚）**，`USB_D+` 固定为 **`GPIO20`（QFN-56 物理第 14 脚）**（不可通过 GPIO Matrix 重映射）。同时作为 USB-Serial/JTAG 调试、CDC 维护及原生 USB DFU 通道。
  4. **内部 Flash / PSRAM 保留引脚（严禁外用）**：
     - `ESP32-S3FH4R2`（4 MB Flash + 2 MB Quad PSRAM）：`GPIO26–GPIO32` 为内部 SPI Flash/PSRAM 专用总线，**禁止对外分配**；`GPIO33–GPIO37` 可作普通 IO。
     - 若选 `ESP32-S3-PICO-1-N8R8`（8 MB Flash + 8 MB Octal PSRAM）：`GPIO33–GPIO37` 亦被内部 Octal PSRAM 占用，**禁止对外分配**。
     - **Flash 空间提示**：4 MB Flash 在双分区 OTA（`ota_0 + ota_1`）+ BLE NimBLE + Wi-Fi 4 + TLS + NVS + 安全引导下每槽上限仅约 `1.5–1.7 MB`；若 A0/A1 需本地 Opus 编解码与扩展语音/UI，8 MB Flash（如 `N8R2/N8R8`）裕量明显更优（最终选型由 `00` 决定）。
  5. **Strapping 启动配置引脚**：`GPIO0`（拉低进 ROM Download Boot，建议复用或配隐蔽物理按键/测试点供 USB-C 砖机恢复）、`GPIO3`（JTAG 源）、`GPIO45`（`VDD_SPI` 电压选择，**`FH4R2` 必须保持悬空/低电平以选 3.3V**，严禁外部强上拉！）、`GPIO46`（ROM 日志/Boot 模式，不可外部上拉）。
  6. **音频 I2S 现状提醒**：`ESP32-S3` 具有 **2 路硬件 I2S（`I2S0`, `I2S1`）**。核查 R2 网表发现 `PCB1` 右功放 `U11 (MAX98357A)` 脚 1 接在 `I2S_DIN`，而 `PCB2` 左功放 `U20 (MAX98357A)` 脚 1 接在 `I2S_DOUT` —— 两者声道数据输入网名不一致，建议 `00` 统一功放数据输入接 `I2S_DOUT`、双麦输出接 `I2S_DIN` 并明确 L/R 声道选通引脚与 `SD_MODE` 静音引脚。

---

## 3. 阻塞项 A0-3｜四电池状态与测量需求（`RB / RR / LB / LR` 可观测性边界）

### 3.1 R2 现有硬件实际可观测能力审计
| 观测对象 | R2 实际硬件现状（来自 R2 网表） | 固件当前可否直接实测 | 给 `00_MASTER` 的 ECO 建议 |
|---|---|---|---|
| **左右可拆电池在位（`DET_R_REM`, `DET_L_REM`）** | 已接入 `U1 (17,18)` 及 `U2 TCA6408A (4,5)` | **可观测**（需确认上下拉极性与消抖） | 保持独立数字中断，明确高/低电平有效极性。 |
| **左右湿态切断（`WET_EN_L`, `WET_EN_R`, `WET_INT`）** | `PCB2 U27` 输出 `WET_EN_L`，`PCB3 U36` 输出 `WET_EN_R`；`U1` 仅见单根 `WET_INT` | **仅汇总告警**（无法区分左/右侧湿态） | 建议将 `WET_EN_L` 与 `WET_EN_R` 分别接入 `TCA6408A` 两个空余位（并保留 OR 中断至 `WET_INT`），便于故障定位与单侧保护提示。 |
| **4 颗电芯独立电压/电流/SOC** | 仅有 2 颗 `BQ27427`（`U6`/`U21`）且当前 Pin1 均挂在 `VSYS` 而非独立电芯 `BAT+SRN/SRP`；无 4 路分压进 MCU ADC1 | **四电芯独立电压/电流/SOC 均不可实测！** | 若需协议真实回报 4 芯电压/SOC，需：(a) 明确 `U6/U21` 测量范围（左/右总母线 vs 单芯）；(b) 可选加 4 路高阻/门控分压至 `ADC1` 或 4 通道 I2C ADC（如 `ADS1115`/`TLA2024`）测 4 芯 `VBAT_SW_*`。**若不做分芯采样，固件协议 v1.1.0 将严格标记该槽位 `measurement_state="unavailable"`，绝不把估算值伪装成实测值！** |
| **4 路 `BQ25170` 充电状态与使能（`STAT` / `CE`）** | `U7, U8, U22, U23` 仅见 `VBUS_5V, VBAT_SW_*, GND, NTC_*`，未见 `STAT`/`CE` 至 MCU/`TCA6408A` | **不可实测/不可软件动态门控** | 如需 D04 动态充电协调（高负载暂停充电、皮肤 ≥41°C 停充、逐芯状态上报），建议将 4 路 `STAT` 与 `CE`（或左右分组 `CE_R/CE_L`）接入 `TCA6408A` 空余位。 |
| **4 路 `BQ29700/703` 硬件保护触发标志** | 纯自主模拟保护 IC，无数字输出脚 | **不可直接数字读取** | 硬件保护始终为第一道独立安全层；若需固件感知，只能通过单芯电压监测 + `DET` 联合推断并在协议标注 `hw_prot_observable=false`。 |
| **6 路 NTC（4 电芯 + 2 皮肤）** | 4 路电芯 NTC 已接 `BQ25170` TS（硬件 JEITA）；2 路皮肤 NTC 尚未见至 MCU `ADC1` 走线 | **MCU 侧不可实测** | D05 35°C/41°C 皮肤温控必须至少有 **左/右 2 路皮肤 NTC 接入 `ESP32-S3 ADC1`**（或低功耗 I2C 温度传感器如 `TMP112`/`PCT2075` 挂在 I2C0/I2C1）。 |
| **`EXT_ID`（日常小镜腿 vs `PACK-EXT`）与 `OPT_DET` / `PRIVACY_LED_SENSE`** | R2 网表尚未分配至 `U1`/`U2` | **不可实测** | 须在 `HARDWARE_INTERFACE.json` 中明确：`EXT_ID` 分压编码（接 `ADC1`）、`OPT_DET` 极性、以及硬件隐私 LED 物理联锁反馈脚（未证实前固件强制锁死拍照）。 |

---

## 4. 阻塞项 A0-4｜`BMI270`（`U3`）电平域冲突与上电启动条件

### 4.1 R2 原生网表实证（高危电气超压风险）
- **`PCB1_Right_Main_r6r2`**：`U3 (BMI270)` — `Pin1=1V8`（由 `U5 LP5907SNX-1.8` 供电），`Pin2=I2C_SDA`，`Pin3=I2C_SCL`，`Pin7=GND`。
- 同总线 `U1 (ESP32-S3)`、`U2 (TCA6408A)` 均为 **`3V3`（3.3 V）IO 域**。
- **原厂手册硬约束（Bosch `BMI270` Datasheet §2.1 & §5.1）**：
  - `VDD` 工作范围 `1.71–3.6 V`，`VDDIO` 工作范围 `1.2–3.6 V`；
  - 所有数字 IO（`SDX/SCX/CSB/INT1/INT2/SDO`）绝对最大耐压为 **`VDDIO + 0.3 V`**。
  - 当 `VDDIO = 1.8 V` 时，允许最大引脚电压仅为 **`2.1 V`**；直接接入 3.3 V I2C 上拉将超压 **`+1.2 V`**，导致内部 ESD 钳位二极管向 `1V8` LDO 倒灌，引发 LDO 抬压、I2C 高电平畸变及器件长期损伤！

### 4.2 给 `00_MASTER` 的 ECO 建议与固件启动条件
1. **电平域 ECO（二选一，由 `00` 决策）**：
   - **选项 1（最简推荐）**：保持 `BMI270 VDD = 1.8 V`（低噪声）或 `3.3 V`，将 **`BMI270 VDDIO` 改接 `3V3`**（`BMI270` 原厂明确支持 `VDD=1.8V, VDDIO=3.3V` 或 `VDD=VDDIO=3.3V`；注意核对上电时序满足手册要求 `VDDIO` 与 `VDD` 斜率/顺序），即可直接无损接入 3.3 V `I2C0` 与 3.3 V `INT1`！
   - **选项 2**：保持 `VDD = VDDIO = 1.8 V`，并在 PCB1 的 `I2C_SDA/I2C_SCL`（及 `INT1`）与 `U3` 之间增加 1.8 V ↔ 3.3 V 双向 I2C 电平转换器（如 `PCA9306` / `TXS0102` / 双 N-MOS `BSS138DW` + 1.8 V 侧上拉）。
2. **必须补全的硬件启动配置引脚**：
   - **`CSB` 引脚**：必须在 `VDDIO` 上电时 **固定拉高至 `VDDIO`**（不可悬空或出现上升沿，否则 `BMI270` 锁存进入 SPI 模式直至掉电重启）。
   - **`SDO` 引脚**：固定接 `GND`（7-bit 地址 `0x68`）或 `VDDIO`（7-bit 地址 `0x69`），并在 `contracts/HARDWARE_INTERFACE.json` 明确记录。
   - **`INT1` 引脚**（若需佩戴/敲击唤醒）：接入 `ESP32-S3` RTC GPIO（匹配 `VDDIO` 电平）以支持 Deep/Light-Sleep 唤醒。
3. **固件启动协议约束（已在 FW-02 `esp32s3_hal_adapter.c` / `i2c_router.c` 中预置状态机守卫）**：
   - 上电等待 `t_POR ≥ 450 µs` → 读取 `CHIP_ID (0x00) == 0x24` → 写 `PWR_CONF (0x7C) = 0x00` 关闭高级省电 → 等待 `≥ 450 µs` → 写 `INIT_CTRL (0x59) = 0x00` → 分块写入 8 KB Bosch 配置固件至 `INIT_DATA (0x5E)` → 写 `INIT_CTRL = 0x01` → 轮询 `INTERNAL_STATUS (0x21)[3:0] == 0x01`（超时 `150 ms`）。若 `HARDWARE_INTERFACE.json` 未确认 `bmi270_vddio_matched == true`，真实硬件适配器拒绝初始化 `BMI270` 并返回 `HALO_ERR_HW_UNFROZEN`。

---

## 5. `02_FW` 显式等待的跨窗口依赖清单（`WAIT_*`）

| 阻塞标签 | 依赖工件与来源窗口 | 未决期间 `02_FW` 处理方式 |
|---|---|---|
| `WAIT_contracts_BASELINE_LOCK.json` | `00_MASTER` 发布 `PRE-SNAP` / `SNAP-0` / `SNAP-1` | 保持基线锚点 `f5246ac7...` & `366076e0...` 记录，不修改任何硬件文件。 |
| `WAIT_contracts_HARDWARE_INTERFACE.json` | `00_MASTER` 确定 MCU、I2C0/I2C1 或 Mux 拓扑、GPIO/ADC1 引脚表、4 芯采样路径、BMI270 电平方案、TUSB320L 模式、隐私 LED 联锁脚 | C11 固件全部 HAL/BSP、I2C 路由抽象、四电池/温控/DFU 状态机在 Host Mock 与协议仿真层完成闭环验证；`esp32s3_hal_adapter.c` 保持编译/运行守卫拦截未冻结硬件。 |
| `WAIT_ESP_IDF_AND_REAL_BOARD` | 本地安装 `ESP-IDF v5.x` (`xtensa-esp32s3-elf-gcc`) + 实板 EVT 样机 | 目标芯片编译与实板测试（含 USB-C 物理传输、真实四电池充放电、隐私 LED 硬件联锁）诚实标记 **`BLOCKED`**，绝不以 Host Mock 冒充实板通过。 |
| `WAIT_03_SW02_v1.1.0_ALIGNMENT` | `03_SW` 消费 `DEVICE_PROTOCOL.json` v1.1.0 | 本轮已完成针对 `SW-01 @ d53a5c2cc2` 的向后兼容端到端实测回归（100% PASS），待 `03_SW` 升级至 v1.1.0 后执行新字段联调回归。 |
