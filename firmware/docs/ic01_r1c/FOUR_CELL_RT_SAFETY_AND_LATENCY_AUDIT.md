# ZYD HALO｜IC01-R1-C 四电池实时安全保护、端到端最坏响应分析与硬件快速保护 ECO 建议

> **治理与状态声明（NOT FROZEN / NOT FOR FAB）**：
> 本文档中涉及的所有功率与响应时间数值（`PACK-142 400 mW`、`PACK-149 545 mW`、三电池 `320 mW / 2 ms`、双电池 `220 mW / 0.5 ms`、单电池 `120 mW` 安全关机）均为**待负责人批准的候选值（UNAPPROVED CANDIDATES）**，**不是已冻结产品判据**。主机模拟、理论最坏延迟分析与目标架构交叉编译**均不能代替实体目标板卡实时性能测试**（当前无实体板卡，实测状态严格标记为 **`BLOCKED`**）。

- **任务编号**：`IC01-R1-C-VERIFY-02`（窗口：`02-嵌入式固件-FW`）
- **中央管理基线**：`c07bf949cba802f962a12e9d8d50810e81f4612f`
- **唯一 MASTER 固定输入**：`8e0a2cee97a2b8948fa9090ac93d2801814a4d3d`

---

## 1. PACK-142 `400 mW` vs `450 mW` 口径不一致核查（`FW02-R1C-D04`）

对 `00_MASTER @ 8e0a2cee` 全部源码与报告逐行核查确认：

| 来源位置 | 记载口径 | `ngspice-42` 原生实测依据 | 核查结论 |
| :--- | :--- | :--- | :--- |
| `POWER_M09_T02_NATIVE_RESULTS.json:84` | `PACK-142 4c 450 mW` | `3V3_min = 2.900337 V < 3.00 V` | **明确 FAIL** |
| `POWER_M09_T02_NATIVE_RESULTS.json:85-86` | `PACK-142 4c 400 mW` | `3.023414 V`（标称）/ `3.057381 V`（+30% ESR） | **PASS（待批候选）** |
| **`POWER_M09_T02_NATIVE_RESULTS.json:103`** | **`"PACK-142 450mW"`（文字段落误写）** | 与同文件第 84 行自身数据直接矛盾 | **文档口径错误，需 MASTER 修正** |
| `D08B_UNIFIED_CRITERIA_PROPOSAL.md:71-72, 82` | `450 mW FAIL` / `<= 400 mW PASS` | 引用同一 `T05A` 数据 | 一致（`400 mW`） |
| `contracts/HARDWARE_INTERFACE.json:1928`、`UPDATED_BOM.csv:36`、`MECHANICAL_DELTA_AND_THERMAL.md:36` | `PACK-142 <= 400 mW @ 3.20 V` | 与 `T05A` 一致 | 一致（`400 mW`） |

**固件侧保守裁定**：禁止静默选用更宽松的 `450 mW`。`halo_bsp_get_candidate_ic01_r1c_unfrozen_config(HALO_PACK_PACK142)` 严格锁定保守候选上限 **`400 mW`**（且 `power_criteria_frozen = false`），在电池供电下直接拒绝 `M1_A0_WIFI4 (480 mW)`，并已通过 `test_ic01_r1c_real_pinout_bsp_and_pack142_400mw_conservative_cap` 回归验证。

---

## 2. 确定性五级四电池安全控制路径（已实装于固件源码）

在 `firmware/src/core/battery_mgr.c`、`power_mgr.c`、`fw_app.c` 中实现零动态内存分配、O(1) 确定性快速路径（`halo_fw_app_on_rt_safety_irq()` / `halo_bat_on_rt_gpio_irq()` / `halo_pwr_enforce_rt_safety()`），完全绕过 `100 ms` 周期轮询：

| 安全等级 | 健康电芯数 | 候选功率上限（未冻结） | 候选响应预算 | 确定性固件动作 |
| :--- | :---: | :---: | :---: | :--- |
| `HALO_TIER_4CELL_NORMAL` | 4 | `PACK-142 <= 400 mW` / `PACK-149 <= 545 mW` | 稳态 | 正常运行于保守上限内 |
| `HALO_TIER_3CELL_DEGRADED` | 3 | `<= 320 mW` | `<= 2.0 ms` | `DET_R/L_REM` 边沿中断直入 -> 强制切回 `M0_A0_IDLE`、关闭 `VSYS_OPT_EN`、停止 Wi-Fi AP 并限流 |
| `HALO_TIER_2CELL_DEGRADED` | 2 | `<= 220 mW` | `<= 0.5 ms` | 同上 + 强制静音音频输出（`audio_muted_for_shed = true`）；**纯软件无法保证 `<= 0.5 ms` 实际降载，须硬件协同** |
| `HALO_TIER_1CELL_EMERGENCY` | 1 | `<= 120 mW` | 立即 | 触发强制受控安全关机（`emergency_shutdown_initiated = true`），关闭一切外设并锁存安全态 |
| `HALO_TIER_0CELL_LOCKOUT` | 0 / 湿水 / 硬件保护 / WDT | `0 mW` | 立即 | 硬件 `TLV7031+TPS22919` / `BQ2970x` 主保护 + 固件 `WET_INT (GPIO13)` 立即锁存 `FAULT`、撤销隐私/媒体与充电 |

---

## 3. ESP32-S3 端到端最坏响应延迟分解（检测 → 中断/调度 → 控制输出 → 实际降载）

| 阶段 | 标称延迟 | 并发/异常最坏延迟 | 物理与架构根因分析 |
| :--- | :---: | :---: | :--- |
| 1. Pogo 断开检测与触点抖动（`DET_R/L_REM`） | `1–5 µs`（不消抖直触） | `1,000–3,000 µs`（若消抖） | 固件采用**下降/断开瞬时锁存降载 + 消抖恢复**策略，避免消抖延迟；但机械接触抖动期间电源已开始跌落 |
| 2. GPIO 边沿 ISR 入口（`IRAM_ATTR` Level-3） | `2–8 µs` | **`200–1,500 µs`** | 若发生 SPI-Flash/NVS 写擦除，`esp_flash` 临时关 Cache/中断可达 `0.2–1.5 ms` |
| 3. FreeRTOS ISR 唤醒最高优先级安全任务 | `15–50 µs` | **`150–400 µs`** | Wi-Fi/BLE 高频中断嵌套 + PSRAM/Flash Cache Miss |
| 4A. 控制输出：关断 `VSYS_OPT_EN`（经 `U2 TCA6408A` `I2C0 400 kHz`） | `120–250 µs`（总线空闲） | **`1,500–10,000 µs`** | `VSYS_OPT_EN` 挂在 `I2C0` 扩展器 `U2.P4`；若 `I2C0` 正与 `BMI270`/`BQ27427` 通信或发生 NACK/总线恢复，阻塞数毫秒 |
| 4B. 实际降载：关断音频功放（`MAX98357A`） | `1,000 µs` | **`2,000 µs`** | `SD_MODE` 经电阻硬接，MCU 无硬件关断引脚，停止 I2S DMA 需等待当前音频帧结束 |
| 4C. **实际降载：中止在途 Wi-Fi 4 TX PA 突发（`300–400 mW`）** | **`1,500 µs`** | **`8,000 µs`** | ESP-IDF Wi-Fi 协议栈无法在 802.11n MPDU/ACK 发射中途硬切断射频功放，物理电流回落需 `1.5–8.0 ms` |
| **端到端实际降载合计（纯软件）** | `~220 µs`（仅无 Wi-Fi/无 Flash/总线空闲理想态） | **`2,500–12,000 µs`** | **双电池 `<= 0.5 ms` 纯软件物理上不可保证；三电池 `<= 2.0 ms` 在并发 Wi-Fi/Flash 下亦存在违约风险** |

### 诚实结论
1. **双电池 `220 mW / <= 0.5 ms`**：**纯固件不可保证（`REWORK_HW_ASSIST_REQUIRED`）**，必须引入硬件快速保护辅助。
2. **三电池 `320 mW / <= 2.0 ms`**：**有条件边缘（`MARGINAL`）**，仅在禁止电池态 Flash 写入、将 `VSYS_OPT_EN`/`SD_MODE` 改为直连 GPIO 且预限制 Wi-Fi TX 突发时接近达标，仍建议硬件快速保护兜底。
3. **单电池 `120 mW` 安全关机与异常容错**：固件逻辑覆盖并发负载、I2C 通信异常（瞬态降级 `220 mW`、连续 `>=3` 次升级 `120 mW` 关机）、ADC 传感器开路/短路故障、看门狗异常与湿水中断，已在主机故障注入测试 `16/16 PASS`；**实体目标板实测状态为 `BLOCKED`**。

---

## 4. 交由 `00_MASTER` 评估的硬件快速保护 ECO 建议（本窗口不修改正式硬件）

1. **`ECO-FW02-RT-01`（HIGH，硬件 `< 50 µs` 快速切载门控）**：在 `VSYS_OPT_EN` 与 `MAX98357A SD_MODE` 路径增加硬件与门 / 快速 `VSYS` 欠压比较器（如 `~3.15 V` 阈值，`TLV7031` 级 `< 50 µs`），或直接用 `DET_R_REM & DET_L_REM` 硬件联锁关断光学与功放重负载，彻底绕开 MCU/RTOS/I2C0 延迟。
2. **`ECO-FW02-RT-02`（HIGH，扩展 `VSYS` 本地低 ESR 储能电容）**：在 `VSYS`/降压输入侧增加 `47–100 µF` 低 ESR 储能电容，将双电池 `545 -> 220 mW` 跌落维持时间从 `0.5 ms` 放宽至 `>= 3.0–5.0 ms`，覆盖 Wi-Fi PA 在途发包尾延迟。
3. **`ECO-FW02-RT-03`（MEDIUM，重负载使能直连 MCU GPIO 与 `U2_INT_N` 接入）**：将 `VSYS_OPT_EN` 从 `U2.P4 (I2C0)` 移至 ESP32-S3 直连 GPIO、增加 `SD_MODE` 直连关断控制，并将 `U2.11 (INT#)` 接入 `U1` 空闲 GPIO，消除 `I2C0` 阻塞与轮询延迟。
4. **`ECO-FW02-RT-04`（MEDIUM，系统级预保守策略）**：在任意可拆卸电池 SOC `< 20%` 或少于 4 颗电芯时预先将 Wi-Fi TX 功率/模式限制在 `<= 220 mW` 以内，且禁止电池低电/降级状态下执行 NVS/OTA Flash 写入（固件 `halo_bat_is_safe_for_ota()` 已强制）。
