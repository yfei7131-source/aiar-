# ZYD HALO｜IC01-R1-D-VERIFY-02 快速降载实时性与功耗安全证据报告

> **治理与证据边界声明（`NOT FROZEN / NOT FOR FAB`）**：
> 本报告严格区分 **`STATIC_ANALYSIS` / `HOST_TEST` / `TARGET_BUILD` / `PHYSICAL_BLOCKED`** 四类证据。所有功率与响应时间数值（`400 / 320 / 220 / 100 mW`、`3.0 ms`）均为**未批准候选值（`D08-B UNAPPROVED`）**。严禁将 `ngspice` PWL 仿真预设、固件 API 返回耗时或主机测试耗时当作实体目标板实际功耗下降时间；当前无实体 EVT 板卡，实板实时测量状态严格为 **`PHYSICAL_BLOCKED`**。

- **任务编号**：`IC01-R1-D-VERIFY-02`（窗口：`02-嵌入式固件-FW`）
- **中央基线**：`main @ 5598c9f9df619263907b5635363e2d331b556205`
- **MASTER 固定输入**：`agent/master-r5-r6-r3 @ 3d4ce32749dae698642bde1d545bfbd4ad7fc2ce`（`HARDWARE_INTERFACE v1.4.0-ic01-r1d`）
- **上一轮 FW 基线**：`agent/fw-02 @ f6c03fb2c6eddce65eba578de4e1580f0f588762`

---

## 1. 四阶段端到端执行路径、测量起终点与最坏延迟分解（`STATIC_ANALYSIS`）

在 `IC01-R1-D` 中，硬件快切引擎（`U19 MCP6566T` `V_trip=3.083 V` + `Q_SHED_R/L` 钳位 `SDMODE_R/L -> 0.0063 V` + `D_SHED_OPT` 钳位 `VSYS_OPT_EN`）已在 `< 50 µs` 内自主切除音频与光学负载（约 `105 mW`）；固件核心职责是在 **`HW_SHED_N (U1.40/GPIO35)`** 及 **`DET_R/L_REM (GPIO11/12)`** 中断触发后，以硬件保护优先原则最快中止剩余无线（Wi-Fi TX）与非必要负载，并锁存安全恢复迟滞。

| 阶段 | 测量起点 → 终点 | 实际执行路径（`ESP32-S3FH4R2 @ 240 MHz`） | 标称耗时 | 并发/异常最坏耗时 | 验证层级 |
|---|---|---|---:|---:|---|
| **1. GPIO 中断响应** | `t0`（`HW_SHED_N` 下降沿或 `DET_R/L_REM` 上升沿达到引脚 `VIL/VIH`）→ `t1`（`IRAM_ATTR` Level-3 ISR 第一条指令执行） | `U1.40/GPIO35`（100k PU 至 `3V3`）或 `GPIO11/12` → `halo_r1d_hw_shed_n_isr()`（驻留 IRAM，零 Flash 访问） | `2–8 µs` | **`200–1,500 µs`**（仅当电池态发生 SPI-Flash/NVS 写擦除关 Cache 时；固件已在低电/降级态禁止 Flash 写） | `STATIC_ANALYSIS`（实板 `PHYSICAL_BLOCKED`） |
| **2. 固件降载指令执行** | `t1`（ISR 通知最高优先级安全任务）→ `t2`（Wi-Fi 降功/停 AP、I2S 停 DMA、同步 `U2.P4=0` 命令发出） | `xTaskNotifyFromISR` → `halo_fw_app_on_hw_shed_n_irq()` → `halo_pwr_enforce_rt_safety()` → `halo_esp32s3_r1d_execute_fast_shed()`（**先发 Wi-Fi 停止与音频静音，后同步 `I2C0 U2.P4`**，避免 `I2C0` 阻塞拖慢 Wi-Fi 中止） | `40–150 µs`（Wi-Fi API 返回；`I2C0` 同步 `120–250 µs`） | `300–600 µs`（临界区 `portENTER_CRITICAL` / Wi-Fi+BLE ISR 嵌套；`I2C0` 若忙可至 `1.5–10 ms`，但硬件 `D_SHED_OPT` 已在 `<50 µs` 锁死 `VSYS_OPT_EN`） | `HOST_TEST` 逻辑 PASS / `STATIC_ANALYSIS`（实板 `PHYSICAL_BLOCKED`） |
| **3. 负载实际停止（物理功耗下降）** | `t2`（驱动命令下发）→ `t3`（射频 PA / 音频功放 / 光学轨物理电流真正跌落至目标值） | • 音频 `MAX98357A` & 光学 `VSYS_OPT_EN`：**硬件自主 `< 50 µs` 完成**<br>• **Wi-Fi 4 TX PA 突发**：在途 802.11n MPDU/ACK 帧无法在发包中途硬切断，物理射频电流回落依赖 MAC 帧结束与射频关断 | `1.5–2.5 ms`（短控制帧/无重传） | **`3.5–8.0 ms`**（长聚合 AMPDU/重传或 BLE/Wi-Fi 射频共存仲裁期间） | **`PHYSICAL_BLOCKED`**（绝不将软件返回耗时或 PWL 当作物理下降时间） |
| **4. 电源轨稳定** | `t3`（负载电流实际回落）→ `t4`（`VSYS` 与 `3V3` 越过最低谷并稳定 `>= 3.00 V`） | `VSYS` 本地电容与残余 2 电芯 CC 限流支路充电回升（`T07` 模型：`3 ms` 处 `3V3_min = 3.066 V`，稳态 `3.124 V`） | `1–3 ms`（模型） | 视真实电芯瞬态 ESR / SOA 决定 | **`PHYSICAL_BLOCKED`**（`T02 OPEN_EVT`） |

### 关键并发与最坏情况结论
1. **为何固件必须强制“Wi-Fi 中止先于 I2C0 同步”**：`U2.P4 (VSYS_OPT_EN_MCU)` 位于 `I2C0`，若 `I2C0` 正忙于 `BMI270`/`BQ27427` 传输，同步写入可能耗时 `1.5–10 ms`。在 R1-D 中硬件 `D_SHED_OPT` 已自主拉低 `VSYS_OPT_EN`，因此 `halo_esp32s3_r1d_execute_fast_shed()` 严格按 **`1. Wi-Fi 限功/停 AP → 2. 停 I2S 音频 → 3. 同步 U2.P4=0`** 顺序执行。
2. **禁止电池降级态 Flash 写与长临界区**：`sdkconfig.defaults.esp32s3fh4r2_r1d` 已强制 `CONFIG_GPIO_CTRL_FUNC_IN_IRAM=y`、`CONFIG_ESP_WIFI_IRAM_OPT=y`、`CONFIG_FREERTOS_HZ=1000`，且固件禁止在低电/降级态执行 OTA/NVS Flash 擦写，避免 `1.5 ms` Cache 暂停。
3. **Wi-Fi 无线并发仍是 `3.0 ms` 实板达标的最大物理风险**：在 EVT 实板测试时必须配置短 TXOP / 禁用长 AMPDU 聚合，并实测从 `HW_SHED_N` 下降沿（示波器 CH1）到 `3V3` 电流/电压轨实际回落（CH2/CH3）的物理时间。

---

## 2. `3.0 ms` 候选目标与 `3.5 ms` 边界直接证据核查

对 `POWER_M09_T02_NATIVE_RESULTS_R1D.json`（`t07_hw_fast_shed_4c_3c_2c_1c`）逐项核查：
- **`3.0 ms`（PWL 预设）**：`p142_2c_hw_fw3ms_v3v3_min = 3.066239 V`（`v3v3_end = 3.123912 V`）→ **MODEL PASS**。
- **`3.5 ms`**：**`T07` 中无直接 `3.5 ms` 仿真采样点**（仅存在 `3.0 ms` 与 `5.0 ms` 两点）！依据中央评审要求，不得用线性插值宣称 `3.5 ms` 已获直接边界证明；**固件严格锁定 `3.0 ms` (`tier2_hw_assisted_shed_budget_us = 3000`) 为唯一候选设计上限**，并将 `3.5 ms` 缺失直接边界证据登记为 `FW02-R1D-F02`。
- **`5.0 ms`（PWL 预设）**：`p142_2c_hw_fw5ms_v3v3_min = 2.974420 V`（`< 3.00 V` 短暂跌落，`+30% ESR = 2.965169 V`；稳态恢复 `3.123912 V`）。
- **`12.0 ms` 与纯软件 `5.0 ms` 对照**：`2.350180 V` / `0.108186 V`（**FAIL 反例原样保留**）。

---

## 3. 候选功耗挡位继承与 `100 mW / 120 mW` 单电池应急口径统一（`D08-B` 未冻结）

| 挡位 | 候选上限（未批准） | 直接工程依据（`3d4ce327` `T05A/T07`） | 固件策略与反例保留 |
|---|---:|---|---|
| **4 电芯** | `PACK-142 <= 400 mW`<br>（`PACK-149 <= 545 mW`） | `PACK-142 400 mW`: `3.023–3.153 V` PASS；`450 mW`: **`2.900337 V` FAIL** | 拒绝 `450 mW`；保留 `450 mW` 及原始 `M09 (2.329902 V)` FAIL 反例 |
| **3 电芯 `N-1`** | `<= 320 mW` | `p142_3c_hw_fw5ms_v3v3_min = 3.106757 V` | `DET_R/L_REM` 中断即切回 `M0_A0_IDLE`、关光学与 Wi-Fi AP |
| **2 电芯** | `<= 220 mW`（`<= 3.0 ms` 目标） | `PACK-142` 硬件快切 + `3 ms`: `3.066239 V` PASS；`PACK-149` 2c `2 ms`: **`2.735457 V` FAIL** | 硬件保护优先；保留 `PACK-149` 双电池 FAIL 反例 |
| **1 电芯应急安全关机** | **统一保守锁定 `<= 100 mW`** | `T07` 仅实证 `100 mW` 稳态关机 `3.142393 V` PASS；单节 `PACK-142` `38 mA` 物理极限 `0.038 A × 3.15 V × 0.88 ≈ 105.3 mW < 120 mW`；满载 `400 mW` 实时跌落至 1 电芯为 **`1.179305 V` FAIL** | 淘汰未验证的 `120 mW` 口径，在 R1-D BSP 统一为 `tier1_emergency_cap_mw = 100`，立即锁存受控关机并保留 `1.179 V` FAIL 反例 |

---

## 4. 硬件保护优先与安全恢复逻辑（绝不绕过、绝不提前恢复）

1. **`HW_SHED_N (GPIO35)` 低电平时**：固件进入 `HALO_SHED_STATE_HW_ACTIVE`，立即中止 Wi-Fi、静音 I2S 音频、同步清零 `U2.P4 (VSYS_OPT_EN_MCU)`，且在 `halo_pwr_request_mode()` 与 `halo_esp32s3_tca6408a_set_opt_en()` 双层硬拒绝一切重负载与光学重新使能（返回 `HALO_ERR_SAFETY_LOCKOUT / 1401`）。
2. **`HW_SHED_N` 释放高电平时**：**绝不立即恢复负载**，而是进入 `HALO_SHED_STATE_RECOVERY_HOLD` 并记录释放时间戳；必须同时满足 **(a) `HW_SHED_N` 持续为高 `>= 500 ms` 稳定驻留 + (b) `VSYS >= 3450 mV`（或已接入 USB-C）+ (c) 无湿水/无硬件保护/无 WDT 故障 + (d) 健康电芯数 `>= 3`**，方由 `halo_bat_evaluate_safe_recovery()` 解锁恢复至 `NORMAL`（已由 `test_ic01_r1d_hw_shed_n_priority_safe_recovery_and_no_bypass` 全路径验证）。
