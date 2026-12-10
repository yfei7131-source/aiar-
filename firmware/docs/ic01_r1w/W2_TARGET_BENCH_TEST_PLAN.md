# ZYD HALO｜IC01-R1-W-02（W2）真实目标硬件快速降载台架测试方案

> **治理与状态声明**：`DESIGN_ONLY / PHYSICAL_TEST = NOT_RUN / NO_PROCUREMENT_OR_LIVE_TEST_AUTHORIZED`  
> 执行窗口：`02_FW`（分支 `agent/fw-02`，唯一授权写入目录 `firmware/docs/ic01_r1w/`），依据授权 `DEC-114`、`DEC-117`。  
> 本方案仅作为未来实体 EVT 硬件与台架获批后的可执行测试规范；**本轮不采购任何设备、不烧录任何板卡、不实施任何实体带电测试**。  
> 所有候选门槛（`2 ms`、`3.5 ms`、`35 ms` POR、`D08-B 80/100 mW`、`3.05 V` U19 候选及 `R1-Q` 写 Flash 门槛）均保持 **未冻结（NOT FROZEN）**；严禁以主机测试、理论 WCET 或核心编译代替实体台架实测。

---

## 1. 测试目的与绑定基线

验证真实 **ESP32-S3FH4R2**（4 MB Quad-SPI Flash + 2 MB Quad-SPI PSRAM；严禁 Octal PSRAM）在 ZYD HALO 实际四电池电源树（PCB1 + PCB2 + PCB3）上的端到端快速降载物理时延 `max(t5 - t0)`、实际电源轨谷值 `V3V3_min` / `VBUS_min`、硬件 Plane A 钳位响应、无线并发（Wi-Fi 4 / BLE 2M）实测射频停止时间 `t4`、以及不安全工况下零 Flash/NVS/OTA 写入与异常恢复安全性。

- **端到端时延合同**：`firmware/docs/ic01_r1w/W0_SHED_LATENCY_CONTRACT.json`
- **候选可行性与代码审计基线**：`firmware/docs/ic01_r1w/W1_SHED_FEASIBILITY_MATRIX.json`
- **固定电源参考模型**：`00_MASTER` `e118f40b`（`V0_DERATE_SAFETY_BOUNDARY.json` Blob `39c08b58...`、`V1_CAUSAL_AND_REPORT_EVIDENCE.json` Blob `d8c6cbf1...`）
- **固定固件只读基线**：`0ca5e6a9`（生产核心）与 `de0dd2d0`（`02_FW R1-Q`）

### 1.1 进入实体台架测试的前置门禁（缺一不可）
1. 获得负责人对实体 EVT 板卡制造/台架设备与带电测试的明确书面授权（解除 `GAP-W2-AUTH-01`）。
2. 本地构建环境具备完整 **ESP-IDF v5.x** 工具链与可烧录镜像（解除 `BLK-R1Q-IDF-01`）。
3. 在未来获准的正式固件整改轮次中，完成 `W1-CODE-01`（Level-3 IRAM ISR + `xTaskNotifyFromISR`）、`W1-CODE-02`（非阻塞快速 RF 停止与 Wi-Fi TXOP/A-MPDU 限制）、`W1-CODE-03`（修正 `power_mgr.c:54-62` 先 RF 后 I2C0 顺序）及 `W1-CODE-04`（合入 `QF1` NV 准入与 `QF2` OTA 准入）；同时保留“未改基准对照组镜像”用于前后因果对比。
4. 硬件板卡需先通过上电前无源通断、短路排查及 `00_MASTER` 静态限流/反灌基础验电。

---

## 2. 触发注入矩阵（Trigger Injection）

严禁仅做人工手拔或与系统时钟同步的周期性触发。所有触发必须由可重复电子开关/注入器产生，且触发时刻必须叠加 **异步伪随机相位延迟（均匀分布 `[0, 100 ms]`，与 802.11 信标/TXOP、BLE 连接事件、FreeRTOS `1 ms` Tick 完全非同步）**，确保充分采样到最坏无线帧/临界区相位。

| 触发 ID | 物理激励机制 | 模拟故障场景 | 关键验证点 |
|---|---|---|---|
| `TRG-01` | 低抖动高速 MOSFET 电子开关（`< 50 ns` 关断）单调断开 `DET_L_REM` 或 `DET_R_REM`（分别测左右两侧对称性） | 4 节 -> 3 节 / 2 节单调热拔出（对应 `V0`） | 对比 `V0` 模型；测 `t0..t5`、`V3V3_min` 与限流退出饱和 |
| `TRG-02` | 可编程 4 周期金属 Pogo 弹跳开关（50 ns 边沿、`300..900 µs` 弹跳序列、串联 `L_pogo = 3..10 nH` 寄生夹具） | 金属 Pogo 断续接触弹跳（对应 `V1` `v1_c01..c05`） | 监测支路反向峰值 `|I_reverse| < 10 mA`（00 硬件联合）；验证 FW 弹跳合并、无 ISR 风暴且 `500 ms RECOVERY_HOLD` 不提前释放 |
| `TRG-03` | `DET_L_REM + DET_R_REM` 双侧同步电子断开（偏斜 `< 1 µs`） | 4 节 `400 mW` 直跌 2 节基础小电芯 `RB+LB`（`72.57 mA` 最坏限流） | 严苛电压谷值测试：`min(V3V3_min) >= 3.000 V` 硬底线及 `3.050 V` 候选 |
| `TRG-04` | 跌至 1 节基础电芯 `RB`（`38.1 mA` 限流）或注入 `WET_INT` 低有效脉冲 | 单电芯应急关机（`<= 80/100 mW` 候选）或湿水故障 | 验证立即降载、`< 1 µs` RTC 锁存、不安全态 **0 次 SPI Flash 写入** 及 `S1/S3` 安全进入 |
| `TRG-05` | 保持电芯连接，由受控脉冲负载拉低 `VSYS` 触发 `U19` UVLO 比较器 | `U19` 欠压触发 `HW_SHED_N`（`3.0531..3.0815 V` 频带） | 验证非拔插欠压下 `HW_SHED_N` 硬件-固件协同及迟滞防震荡恢复 |

---

## 3. 统一时间基准、测试点与示波器通道映射

### 3.1 仪表最低时间基准要求
- **混合信号示波器（MSO）**：`>= 4` 模拟通道 + `>= 8` 数字逻辑通道，模拟带宽 `>= 200 MHz`。
- **主降载捕获采样率**：`>= 100 MSa/s`（时间分辨率 `<= 10 ns`），单次捕获记录长度 `>= 50 ms`（`>= 5 Mpts/ch`，覆盖触发前 `5 ms` 至触发后 `45 ms` 稳态建立）。
- **Pogo 弹跳反灌捕获采样率**：`>= 500 MSa/s`（`<= 2 ns` 分辨率，窗口 `2 ms`），确保无混叠捕捉 `80..600 ns` 比较器延迟与纳秒级反灌电流尖峰。
- **统一时间零点 `t0`**：硬件边沿触发设在 `CH1`（`GPIO35 / HW_SHED_N`）下降沿 `1.65 V`；后处理脚本精确插值 `CH1` 穿越 `V_IL = 0.25 × VDD3P3 = 0.825 V` 的时刻作为 **`t0 = 0.000 ms`**，所有其余通道均与该同一采集时钟锁定。

### 3.2 通道接线矩阵

| 通道 | 被测物理信号 | 探头与接入方式 | 定义/核查的合同节点 |
|---|---|---|---|
| `CH1` | `PCB1:U1.40` (`GPIO35`, `HW_SHED_N`) | 10× 低容无源探头 + 短地弹簧（禁止长鳄鱼夹地线） | **`t0`**（穿越 `0.825 V`） |
| `CH2` | `VDD3P3`（紧邻 `U1 VDD3P3_CPU` 退耦电容焊盘） | 低感同轴微探针或高压差分探头（20 MHz 带宽限制仅作辅助对比，主测全带宽） | **`V3V3_min`、`t_vmin`**（`>= 3.000 V` 硬门禁；`>= 3.050 V` 候选） |
| `CH3` | `3V3 / VSYS` 总有效负载电流 | `>= 10 MHz` 霍尔电流探头 或 `50 mΩ 0.1%` 低感 Kelvin 采样电阻 + 差分探头 | **`t4_start`、`t4_end`、`t5`**（真实负载电流跌入目标包络） |
| `CH4` | `2.4 GHz` RF 射频包络 | `>= 2.5 GHz` 宽带对数/二极管检波器（接传导定向耦合器或标定近场环） | **`t4_end`**（RF 包络跌至 `<= -30 dBm` 噪声基底，独立验证 PA 物理关断） |
| `D0` | `DET_L_REM` / `DET_R_REM`（或电子开关门极同步） | MSO 逻辑通道 | **`t_ev`**（物理断开起始零点） |
| `D1` | `SDMODE_R` / `SDMODE_L`（MAX98357A） | MSO 逻辑通道（阈值验证另用模拟通道抽检 `< 0.16 V`） | **`t_hw_plane_a`**（Plane A 音频 `< 50 µs` 硬件钳位） |
| `D2` | `VSYS_OPT_EN`（光机使能负载侧） | MSO 逻辑通道（抽检 `< 0.40 V`） | **`t_hw_plane_a`**（Plane A 光学 `< 50 µs` 硬件钳位） |
| `D3` | `TP_FW_ISR`（仅台架专用测试固件允许的空闲 GPIO 直接寄存器翻转，开销 `< 50 ns`） | MSO 逻辑通道 | 上升沿=**`t1`**（ISR 第一条指令），下降沿=**`t2`**（`xTaskNotifyFromISR` 返回前） |
| `D4` | `TP_FW_TASK_CMD`（台架测试 GPIO 翻转） | MSO 逻辑通道 | 上升沿=**`t3`**（安全任务发起 RF 停止指令），下降沿=I2C0 `U2.P4` 同步完成 |
| `D5` | `SPI0_CS` / `FLASH_WRITE_EN`（或测试钩子观测点） | MSO 逻辑通道 + 逻辑分析仪协议解码 | 核查不安全态下 **SPI Flash 写/擦命令计数严格 = 0** |
| **辅助组 B** | `VSYS/VBUS`、`I_RB`、`I_LB`（支路分流器两端差分） | 独立复测组或 8 通道示波器同步接入 | 验证 `72.57 mA`（WC60C）限流饱和退出、`>= 5%` 稳态裕量及 `TB6 < 10 mA` |

> **关键防伪原则**：`D3`（`t1/t2`）与 `D4`（`t3`）仅用于故障分解定位，**严禁**将 `t2 - t0` 或 `t3 - t0` 报告为降载完成时间；唯一合法端到端时延是 **`t5 - t0`**（结合 `CH3` 实际电流与 `CH4` 实际 RF 包络共同裁定）！

---

## 4. 负载与环境角矩阵（Load & PVT Corner Matrix）

### 4.1 供电与环境角（至少 2 个基准角）
- **`CORNER_NOM_25C`**：室温 `25 ± 2 °C`，`V_batt = 3.60 V`（及低 SOC 临界点 `3.20 V`），标称 `1.0× ESR`（`R_cell_small = 0.871 Ω`）。
- **`CORNER_WC60C_ESR130`**：温箱 `60 °C`（或最坏低限流角 `I_shunt_cap ≈ 72.57 mA`）+ 串联精密无感电阻模拟 `1.3×` 老化 ESR（`R_cell_small = 1.1323 Ω`）+ `V_batt = 3.20 V` 低电量初始态。
- 若 Route A（1.8 V Buck）与 Route B（1.8 V LP5907 LDO）均存在 EVT 样板，必须分别成套测试，严禁混版拼表。

### 4.2 负载场景矩阵

| 负载 ID | 系统运行工况 | 典型/峰值电流特征 | 重点覆盖的风险模式 |
|---|---|---|---|
| `L0_IDLE_NO_RF` | MCU `160 MHz` 活跃，Wi-Fi/BLE 关闭，无 Flash 写入 | `30..60 mA` | 验证无无线基线下限（对应 `C0`）及 ISR/任务切换开销 |
| `L1_BLE_2M_ACTIVE` | BLE 2M 满负载连续 GATT 通知 + 音频播放 | `93..202 mA` 突发 | 验证 BLE 射频事件中止时间（对应 `C1`） |
| `L2a_WIFI4_BOUNDED` | Wi-Fi 4 `802.11n` 满发射功率连续 UDP/TCP TX（启用短 TXOP / 禁用长 A-MPDU）+ 1 kHz 立体声音频 + 光学假负载（`400 mW` 4 电池基线） | `187..350 mA` 突发 | 验证候选 `2.0 ms` / `3.5 ms` 是否在真实阶跃型 RF 负载下守住 `V3V3_min >= 3.000 V`（及 `3.050 V` 候选） |
| `L2b_WIFI4_UNBOUNDED` | 同 `L2a` 但保持默认未限制 `802.11n` A-MPDU（对照组） | `187..350 mA` 长包（可达 `5.484 ms`） | 负控制实证：量化未限流 A-MPDU 对 `t4` 与 `V3V3_min` 的破坏程度 |
| `L3_RF_I2C_SPINLOCK` | `L2a` 叠加 BLE 广播共存 + 最高频 `I2C0`（`BQ27427` + `BMI270`）轮询与临界区压力 | 复合高突发 + 总线锁竞争 | 验证临界区自旋锁抖动及 `W1-CODE-03` 整改后 `I2C0` 阻塞不再拖慢 RF 关断 |
| `L4_FLASH_ADMISSION` | (A) 不安全态（1 节电芯 / `RB+LB` 双小电芯 / `HW_SHED_N` / `RECOVERY_HOLD` / 刚切换供电 `<200 ms`）强制触发应急记录与 OTA 请求；(B) 合法 4 节稳态执行 NVS/OTA 写入同时触发 `TRG-01` | 写入尖峰 `45..65 mA` + SPI0 缓存关闭风险 | (A) 验证 `D5` SPI Flash 写命令严格 `= 0`；(B) 实测若启用 `CONFIG_SPI_FLASH_AUTO_SUSPEND` 的真实恢复延迟上限（否则验证必须禁止高风险态写 Flash） |
| `L5_SINGLE_CELL_S1_S3` | 1 节基础电芯 `RB` 下验证 `S1` 深度休眠事件唤醒与 `S3` 安全关机 | 目标 `<= 80/100 mW` 候选，实测 Quad PSRAM 唤醒浪涌与 `1V8 CAM_PWDN` 漏流 | 填补 `R1-Q QF3` 中 `FH4R2` PSRAM 唤醒尖峰与鼻梁 `1V8` 漏电的 `UNKNOWN` 实测缺口 |

---

## 5. 样本量、最大值与异常判据（严禁平均值掩盖）

### 5.1 最低统计样本量
- 每个（触发 × 负载 × 温度/ESR 角）有效组合至少执行 **`N >= 1,000` 次** 独立随机相位触发；核心无线风险工况（`L2a`、`L3`）建议 **`N = 2,000` 次**。
- 统计含义：在 `0 / 1,000` 失败时，95% 单侧 Clopper-Pearson 上界对应单次失效概率 `< 0.30%`（`0 / 2,000` 对应 `< 0.15%`）。**严禁**以 `N < 100`、均值或中位数宣称实时性达标。

### 5.2 分级通过/失败判据（零异常容忍）

| 判据层级 | 指标项 | 判定规则 | 性质 |
|---|---|---|---|
| **硬门禁（强制）** | `min_{i=1..N}(V3V3_min)` | 全部 `N` 样本严格 `>= 3.000 V` | **HARD_FLOOR**（单次 `< 3.000 V` 即 FAIL） |
| **硬门禁（强制）** | 异常复位计数 | `BOD` 复位 `= 0`、WDT 复位 `= 0`、Panic/Guru Meditation `= 0` | **HARD_GATE**（任意 1 次即 FAIL） |
| **硬门禁（强制）** | Plane A 硬件钳位 | `max(t_hw_plane_a - t_ev) <= 50 µs`（`SDMODE < 0.16 V`, `VSYS_OPT_EN < 0.40 V`） | **HARD_GATE** |
| **硬门禁（强制）** | 不安全态 Flash 写次数 | `L4(A)` 与所有 `HW_SHED_N` / `RECOVERY_HOLD` 期间 SPI Flash 写/擦命令 `= 0` | **HARD_GATE** |
| **硬门禁（强制）** | 恢复防呆与防提前释放 | `HW_SHED_N` 释放后 `< 500 ms` 内 RF/音频/光机重使能次数 `= 0`；冷启动 `CE-FW-06` 100% 进 `RECOVERY_HOLD` | **HARD_GATE** |
| **候选门禁（未冻结）** | `min_{i=1..N}(V3V3_min)` 对 `U19` | `>= 3.050 V`（分别记录相对于 `3.050 V` 及 `U19` 实际测得欠压点的裕量） | **UNFROZEN_CANDIDATE** |
| **候选门禁（未冻结）** | 端到端最大时延 `max_{i=1..N}(t5 - t0)` | 必须如实报告 `P50 / P95 / P99 / P99.9 / MAX`；分别对照 `0.5 / 1.0 / 2.0 / 3.5 / 4.0 ms` 标出 `PASS / FAIL`，**严禁剔除任意异常值（Outlier）** | **UNFROZEN_CANDIDATE** |
| **候选门禁（未冻结）** | 限流退出与稳态裕量 | `t5` 之后 `I_shunt` 退出 `72.57 mA`（WC60C）饱和且稳态裕量 `>= 5%` | **UNFROZEN_CANDIDATE** |
| **联合硬件监测** | `TB6` 逐支路反向峰值 | `max(|I_reverse_branch|) < 10.0 mA`（覆盖 `RB/LB/RR/LR` 全部 4 支路，归属 `00_MASTER` 硬件验收） | **HARD_GATE (00_MASTER)** |

---

## 6. 校准与探头去偏斜规程（Calibration & Deskew）

每次更换测试日、探头组合或温箱温度角之前，必须执行以下校准并将结果写入 `run_metadata.json`：
1. **多通道时间去偏斜（Deskew）**：使用上升沿 `<= 5 ns` 的脉冲发生器驱动精密无感测试负载，同步接入 `CH1`（电压）、`CH3`（电流探头/分流差分）、`D0..D4`（逻辑通道）；测量并补偿通道间传播时延差，使校准后残余偏斜 **`<= 50 ns`**；同时标定 `CH4` RF 检波器群时延（通常 `< 100 ns`）。
2. **电流零点与增益校准**：电流探头每次上电预热 `>= 20 min`，执行自动消磁（Degauss）与零漂归零（每隔 `30 min` 复查一次，零点漂移须 `< 1.0 mA`）；使用精度 `<= 0.1%` 恒流源核验 `50 mA / 100 mA / 300 mA` 三点线性误差 `< 2%`。
3. **电压探头与寄生排查**：验证 `CH2`（`VDD3P3`）使用 `<= 15 mm` 短地弹簧；静态直流电压使用 6.5 位万用表比对误差 `<= 5 mV`。
4. **等效老化 ESR 与电缆寄生复核**：使用 LCR 表 / 四线毫欧表实测串联老化电阻（目标 `1.1323 Ω ± 1%`）与 Pogo 模拟电感（`3..10 nH`），记录实测阻值与电感值。
5. **仪器计量核查**：所有示波器、电流探头、电源及温箱须在有效计量校准期内，记录设备型号、序列号及校准到期日。

---

## 7. 原始记录格式与可追溯归档规范

每次台架批次生成独立不可变目录：`bench_run_<YYYYMMDD_HHMMSS>_<dut_sn>_<route>_<corner>_<load_id>/`

```text
bench_run_.../
  run_metadata.json          # 仪器SN、校准日期、deskew偏移、DUT板号、固件Commit/ELF SHA256、温湿度、ESR实测值
  trials.csv                 # 全部 N >= 1000 次触发的逐条原始汇总（禁止删行、禁止隐藏失败）
  summary_stats.json         # P50/P95/P99/P99.9/MAX、min(V3V3_min)、失败与异常计数、各候选对照裁定
  waveforms/                 # 无损原始波形：全部失败/异常样本 + 最坏 Top-20 时延样本 + 最坏 Top-20 低压样本 + 5% 随机正常样本
    trial_0001_raw.csv.gz    # 列：time_us, ch1_hw_shed_V, ch2_v3v3_V, ch3_i_load_mA, ch4_rf_env_V, d0_det, d1_sdmode, d2_opt, d3_isr, d4_task, d5_spi_cs
  uart_console.log           # DUT 全程串口复位原因、WDT/BOD 日志及遥测输出（带主机 UTC 时间戳）
  SHA256SUMS.txt             # 目录内全部原始数据与日志的 SHA-256 校验清单
```

### `trials.csv` 固定字段头
```csv
trial_idx,utc_iso,trig_id,load_id,corner_id,t_ev_us,t0_us,t_hw_plane_a_us,t1_us,t2_us,t3_us,t4_start_us,t4_end_us,t5_us,t_vmin_us,v3v3_min_V,vbus_min_V,i_shunt_peak_mA,i_shunt_ss_mA,rf_off_dbm,bod_reset_cnt,wdt_or_panic_cnt,spi_flash_write_cnt,recovery_hold_ms,pass_hard_3p00V,pass_cand_3p05V,anomaly_flags,raw_waveform_file
```

---

## 8. 安全停机与紧急中止条件（Safe Abort & E-Stop）

1. **分阶段限流上电原则**：所有 `TRG-01..05` 必须先在 **双/四通道可编程电池模拟器**（硬设 `OCP <= 500 mA/通道`、`OVP <= 4.35 V`、反向过流保护）上完成全套验证；仅在模拟器零异常后，经安全复核方允许接入真实锂聚合物电芯（`LP400718` / `GRP220535`）。
2. **真电芯物理防护**：真电芯测试必须在防火防爆测试腔/温箱内进行，配备独立硬件急停总闸、4 路电芯表面 K 型热电偶、红外热像监测及防静电防火垫；**严禁无人值守带电运行**。
3. **强制自动/手动急停红线**（命中任一条，`< 100 ms` 切断全部供电并终止批次，原始数据封存标记 `ABORTED_SAFETY`）：
   - 任意电芯表面温度 **`> 50.0 °C`** 或温升速率 **`> 2.0 °C/min`**；
   - PCB1/PCB2/PCB3 任意器件表面温度 **`> 75.0 °C`**（超常热失控前兆）；
   - 单支路电流持续异常 **`> 1.5 A`** 或反向电流持续异常触发保护；
   - 出现任何冒烟、焦糊气味、电芯鼓包、电解液渗漏或异常声响；
   - 出现连续 `>= 3` 次非预期 BOD / WDT / 硬件过流保护锁死（须先排查根因，禁止盲目重跑）。

---

## 9. 当前设备、工具与授权缺口清单（导致 `PHYSICAL = NOT_RUN`）

| 缺口 ID | 类别 | 当前状态 | 阻塞说明与解锁条件 |
|---|---|---|---|
| `GAP-W2-HW-01` | 实体目标板卡 | **BLOCKED / ABSENT** | 尚无已制板贴片的 EVT `ESP32-S3FH4R2` PCB1/PCB2/PCB3（正式 PCB 仍未冻结，`SNAP-1 BLOCKED`）。 |
| `GAP-W2-SDK-01` | 目标固件 SDK | **BLOCKED / ABSENT** | 本地未安装完整 ESP-IDF v5.x SDK（`idf.py = ABSENT`），无法生成含真实 FreeRTOS/Wi-Fi/BLE/NVS 的完整可烧录 `.bin` 镜像（仅核心 Xtensa `.o`/ELF 可编译）。 |
| `GAP-W2-FW-01` | 固件前置整改 | **OPEN (READ-ONLY IN R1-W)** | `DEC-114` 禁止在 R1-W 修改生产固件；未来进入台架前需获准整改 `W1-CODE-01..04` 及 `QF1/QF2` 准入控制。 |
| `GAP-W2-EQUIP-01` | 台架测试仪表 | **ABSENT / NO_PROCUREMENT** | 缺少 `>= 200 MHz` MSO、`>= 10 MHz` 电流探头、`2.4 GHz` RF 检波器、4 通道电池模拟器、可编程高速弹跳开关及 `0..60 °C` 温箱；本轮**不授权新增采购**。 |
| `GAP-W2-CELL-01` | 真实电池样品 | **ABSENT / NOT_PROCURED** | 缺少经认证及老化标定的 `LP400718`（基础小电芯）与 `GRP220535`（可拆电芯）样品及实测 DCIR/SOA 报告。 |
| `GAP-W2-AUTH-01` | 负责人执行授权 | **NOT_AUTHORIZED** | 尚无负责人针对实体台架采购及带电实测的正式批准；本方案仅交付规范，严禁提前启动下一轮或私自开展实测。 |
