# ZYD HALO｜IC01-R1-O-02｜Route B 80 mW 最低功能功耗预算专项研究报告

- **任务编号**：`IC01-R1-O-02`（负责人批准 `DEC-49`）
- **执行窗口**：`ZYD-HALO-02-FW`（分支 `agent/fw-02`，唯一授权写入目录 `firmware/docs/ic01_r1o/`）
- **治理红线**：`NOT FROZEN / NOT FOR FAB / READ-ONLY RESEARCH ONLY` — 固定生产源码（`0ca5e6a9`）、配置、编译镜像、硬件契约及协议 `v1.1.0` **零修改**；`D08-B` 功耗策略及历史 `35 ms` 保护解除提案 **均未冻结**。

---

## 1. 结论摘要（供负责人电源路线决策参考）

1. **Route B 80 mW（`57 mW 3V3 / 20 mW 1V8 / 3 mW idle`）在“持续运行 / BLE 保活 / Flash 写盘 / 语音音频”语义下【不可实现（INFEASIBLE）】**；在未经修改的固定固件 `0ca5e6a9` 上同样【不可实现】（当前最低模式 `M0_A0_IDLE=220 mW`，默认 `160 MHz` CPU + `1 kHz` tick + `100 ms` 轮询，且 `3050 mV` NVS 写门限会在 `3.12 V` 单电池上触发写 Flash 欠压崩溃）。
2. **Route B 80 mW 仅在【超受限单电池应急休眠保活模式（Deep-sleep 或低占空比 Light-sleep + `40 MHz` 短脉冲安全巡检）】下具备【模型条件可实现性（CONDITIONAL / EVT BLOCKED）】**，且必须同时满足：
   - **射频全关（Wi-Fi 与 BLE 全部关闭）**：即便 BLE 广播/心跳平均功耗 `< 5 mW`，其单次 `1.5 ms` `187 mA` TX（或 `93 mA` RX）瞬时峰值在单电池 `I_CL = 38.1 mA` 与 `264 µF` 母线电容下会造成 **`928 mV`（TX）/ `394 mV`（RX）跌落**，直接触发欠压复位，**绝不能用平均功耗掩盖瞬时超限**。
   - **单电池禁写内部 Flash/NVS**：`45–65 mA / 5–50 ms` 写擦峰值在 `38.1 mA` 单电池上会造成 **`> 800 mV` 跌落**；应急锁存必须仅走 `< 1 µs` `RTC_NOINIT_ATTR` SRAM，将双槽 NVS 落盘推迟至 `VBUS` 或 `>= 2` 颗健康电芯。
   - **音频、双麦克风（门控 `I2S_BCLK`）、摄像头（`CAM_PWDN=1`）、光学（`VSYS_OPT_EN=0`）全关，`BMI270` 置 Suspend（`3.5–5 µA`）**。
3. **对负责人选择 Route A（100 mW）vs Route B（80 mW）的关键工程真相**：
   - **共同物理天花板**：由于 Route A（`I_RB = 35.614 mA`）与 Route B（`I_RB = 32.734 mA`）共享同一单电池 **`I_CL = 38.1 mA` 与 `264 µF` 母线电容**，**无论选 A 还是选 B，单电池下均无法运行 Wi-Fi、BLE TX/RX、Flash 写盘、音频或 `80–240 MHz` 持续 CPU**，两者在单电池下都只能作为“受控应急休眠/安全关机”形态。
   - **真实差异在于 `1V8` 轨硬件实情与 `3V3` 裕量**：在固定 `HARDWARE_INTERFACE.json`（`4fae4ff9`）中，全系统**仅有 `U5.1 (LP5907)` 与 `J_FPC_R1.10`（鼻梁摄像头/光学排线）连接 `1V8`**，无任何常开核心 IC 在 `1V8` 上。若鼻梁模块在 `CAM_PWDN=1` 下实际 `1V8` 漏电 `<= 1 mW`（待 EVT 实测，目前 `UNKNOWN`），Route B 可避免 `14.647 mW` 中的 `~13.9 mW` LDO 损耗并释放约 `32.8 mW` 至 `3V3`；但若未来 `1V8` 确需 `20 mW` 持续负载，Route B 的 `LP5907` 固定浪费 `14.647 mW`（`1.728×` 倍率），将 `3V3` 压死在 `57 mW`（`18.32 mA`），而 Route A（`TPS62A01` 降压）可多出 `+20 mW`（`+6.4 mA`）`3V3` 裕量（代价为 PCB1 增加 4 个封装含 `2016` 电感）。

---

## 2. OF1｜两平面功耗账本复核（严防电池输入与负载混加、严防 idle 重复计量）

依据固定 `00_MASTER` `N01_INTEGRATED_POWER_LEDGER.json`（`4fae4ff9`，单电池 RB `530–545 ms` 稳态，`V_cell=3.20 V`，`I_CL=38.1 mA`，`C_bus=264 µF`）：

| 计量平面 | 项目 | 电压 (V) | 电流 (mA) | 功率 (mW) | 证据类别 |
| :--- | :--- | ---: | ---: | ---: | :--- |
| **平面 A：有效负载 (`80.000 mW`)** | `3V3` 负载（`B_l3`：MCU/传感/麦克风/IO） | `3.1110` | `18.322` | **`57.000`** | `N01_SPICE_MODEL` |
| | `1V8` 负载（`B_l1`：仅 `J_FPC_R1.10` 鼻梁排线） | `1.8000` | `11.111` | **`20.000`** | `N01_SPICE_MODEL`（实际漏电 `UNKNOWN`） |
| | `VSYS` 静音外设待机（`B_audr 1 + B_audl 1 + B_opt 1`） | `3.1203` | `0.961` | **`3.000`** | `N01_SPICE_MODEL` |
| **平面 B：电源级与静态损耗 (`24.751 mW`)** | `U5 LP5907` 1V8 LDO 压降热损耗 | `3.111->1.800` | `11.111` | **`14.647`** | `N01_SPICE_MODEL` |
| | `N03` 监控链与泄放（`U19/U39/U40/U41/BAT54CW/R_bl`） | `3.1203` | — | **`5.103`** | `N01_SPICE_MODEL` |
| | `N02-C1` 四支路理想二极管 + RB 电芯 ESR + `7 mΩ` 分流 | `3.20->3.12` | — | **`4.651`** | `N01_SPICE_MODEL`（1c 4支路静耗 `2.223 mW`） |
| | `U4 TPS62A01` 3V3 直通导通 + `0.12 Ω` DCR | `3.120->3.111` | — | **`0.350`** | `N01_SPICE_MODEL` |
| **平面 C：单电池输入 (`P_in_cell`)** | **总和校验 `80.000 + 24.751 = 104.751 mW`（残差 `0.000 mW`）** | `3.2000` | **`32.734`** | **`104.751`** | 剩余电流裕量仅 **`5.366 mA`**（`17.17 mW`） |

- **口径澄清**：N01 中的 `3 mW idle` **不是**全系统电源静耗，仅占真实电源级静态/转换损耗（`24.751 mW`）的 `12.1%`；两平面严格独立，不得重复计入或直接叠加 `80 mW + 104.751 mW`。

---

## 3. OF2｜关键瞬态峰值与 `264 µF` 母线跌落核验（独立脚本 `route_b_80mw_power_audit.py` 输出）

| 工况 ID | 子系统与厂商/估算依据 | `3V3` 峰值 (mW) | 单电池总需 (mA) | 突发时长 (ms) | `264 µF` 跌落 (mV) | Route B 80 mW 判定 |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `PK-01` | Wi-Fi 802.11b TX（`350 mA` 厂商典型值） | `1088.85` | `364.41` | `2.0` | `2472.06` | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-02` | Wi-Fi RX（`100 mA` 厂商典型值） | `311.10` | `114.41` | `5.0` | `1445.30` | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-03` | BLE TX 0 dBm（`187 mA` 厂商典型值） | `581.76` | `201.41` | `1.5` | `927.91` | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-04` | BLE RX（`93 mA` 厂商典型值） | `289.32` | `107.41` | `1.5` | `393.82` | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-05` | 内部 Flash NVS 写擦（`45 mA` 工程估算） | `140.00` | `59.41` | `10.0` | `807.27` | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-06` | CPU `240 MHz` Active RF OFF（`90 mA`） | `279.99` | `104.41` | 持续 | 崩溃 | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-07` | CPU `80 MHz` 单核 32b Typ1（`28.4 mA`） | `88.35` | `42.81` | 持续 | 崩溃 | **`IMPOSSIBLE_BUS_COLLAPSE`** |
| `PK-08` | CPU `80 MHz` WAITI Typ1（`22.0 mA`） | `68.44` | `36.41` | 持续 | `0.00` | **`FAIL_EXCEEDS_57MW_3V3_RAIL`** |
| `PK-09` | CPU `40 MHz` 单核 Typ2 外设开（`21.8 mA`） | `67.82` | `36.21` | 持续 | `0.00` | **`FAIL_EXCEEDS_57MW_3V3_RAIL`** |
| `PK-10` | CPU `40 MHz` WAITI Typ1 裸片（`13.2 mA`） | `41.06` | `27.61` | 持续 | `0.00` | **`MARGINAL_TYP1_ONLY_NO_PSRAM_HEADROOM`** |
| `PK-11` | Light-sleep + `40 MHz` `2 ms` 巡检脉冲（`22 mA` 估） | `68.44`（均 `~4.9`） | `36.41` | `2.0` | `0.00` | **`CONDITIONAL_DUTY_CYCLED_EVT_BLOCKED`** |
| `PK-12` | Deep-sleep 应急保活（RTC + EXT1 唤醒，`<=1 mA` 估） | `3.11` | `15.41` | 持续 | `0.00` | **`CONDITIONAL_MODEL_PASS_EVT_BLOCKED`** |

---

## 4. OF3｜受控模式提案、固定固件缺口与未冻结边界

- **拟议受控模式（仅提案，未写入生产代码）**：`HALO_PMODE_M0S_EMERG_80MW_SLEEP`
  - **进入**：`<= 1` 颗健康电芯且无 `VBUS`，或触发 `HW_SHED_N` / 湿水 / 硬件保护 / WDT 紧急锁存。
  - **执行**：`< 6 µs` 硬件先降载 -> `< 1 µs` ISR 写入 `RTC_NOINIT_ATTR`（禁写 Flash）-> 关闭 Wi-Fi/BLE/音频/`I2S_BCLK`/摄像头/光学并挂起 `BMI270` -> CPU 降 `40 MHz` XTAL 后进 Light-sleep（`500–1000 ms` `< 2 ms` 短巡检）或 Deep-sleep（`VBUS_DET / DET_L/R / BTN_MAIN` 唤醒）。
  - **退出与恢复**：仅当 `VBUS` 接入或 `>= 3` 颗健康电芯且 `VSYS >= 3.45 V` 稳定驻留 `>= 500 ms`、`HW_SHED_N == HIGH`、无湿水/硬件保护故障后退出，并在确认 `>= 2` 颗电芯或 `VBUS` 后再落盘双槽 NVS `REC_CLEARED`。
- **历史 `35 ms` 固件解除保护提案**：明确保留为**未冻结历史提案**（`U40 TPS3897A SLVSB08` 缺乏原厂 min/max 保证，且 `35 ms` 仅涉冷启动 POR 屏蔽，不得削弱运行时 `< 6 µs` `HW_SHED_N` 保护与 `500 ms` 恢复驻留）。
- **固定 `0ca5e6a9` 固件缺口登记（只读，未修改）**：详见 `OF3_MODE_AND_INTERFACE_PROPOSAL.json` 中 `GAP-R1O-01..05`（其中 **`GAP-R1O-02`：单电池 `3.12 V >= 3050 mV` 误触发 NVS 写 Flash 导致 `38.1 mA` `I_CL` 欠压崩溃** 为高优先级后续整改项，须待负责人决定 Route A/B 并授权下一轮生产修改后实施）。

---

## 5. 证据分层与剩余实物阻塞

| 证据层 | 状态 | 说明 |
| :--- | :--- | :--- |
| 本轮独立分析脚本与口径自检 | **`PASS`** | `route_b_80mw_power_audit.py`（exit code `0`，3/3 固定 Blob 校验通过，两平面残差 `0.000 mW`） |
| 固定固件继承证据（`0ca5e6a9` 只读） | **`PASS`（主机）/ `CONDITIONAL`（目标核心 ELF）** | `6/6` R1-H + `0/6` QA 反例 + `19/19` 核心 + `47/47` 错误码 + `18/18` 向量 + Xtensa 核心 ELF `649c4e61...`（原封未动）；完整 ESP-IDF `.bin` 仍 **`BLOCKED`** |
| 厂商手册与 N01 SPICE 模型 | **`CONDITIONAL`** | 引用 Espressif/TI/Bosch/PUI/Maxim 公开典型/最大参数与 N01 模型；`ESP32-S3FH4R2` 封装内 PSRAM 增量、唤醒电流尖峰、鼻梁 `1V8` 实际漏电无板级保证值（标 **`UNKNOWN`**） |
| 实物 EVT 板级测量 | **`BLOCKED` / `NOT_RUN`** | 实际 `t0..t5`、RF 停止、负载下降、USB-C、`3V3/1V8/VSYS` 分轨实测、Light/Deep-sleep 唤醒尖峰、RTC/NVS 物理掉电与电芯 SOA 均未在实物板上执行 |
