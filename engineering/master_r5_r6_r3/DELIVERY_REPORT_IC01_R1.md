# ZYD HALO｜IC01-R1 整机主工程定向整改交付报告（`00_MASTER`）

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01-R1`
- **执行窗口**：`00-整机主工程-MASTER`（唯一正式硬件修改者；独立分支 `agent/master-r5-r6-r3`，PR `#14` 保持 OPEN，**绝不自动合并 `main`**）
- **中央管理基线 (`main`)**：`72420069cd2ab8ac27e9b2ac2e45d0053932aa71`
- **输入基线 HEAD**：`284696a2eaba8f5ec571d78a3637cde177cfd4d5`
- **已全量消费 `AGENT_INDEX.json` 最新七窗口版本**：
  - `01_QA`: `agent/qa-02 @ 23f32b1906c1cc6852b3aa209dce26c4e537d36b` (PR `#11`, `V3_ADMISSION_PENDING`)
  - `02_FW`: `agent/fw-02 @ 9a7a83e9d28686cb756dd8e4893bd07287e12479` (PR `#12`, `HOST_PASS_INTERFACE_PENDING`)
  - `03_SW`: `agent/sw-02 @ 6b7d4934c4ec42394aa3d0737991bcefb84baadf` (PR `#10`, `MOCK_PROTOCOL_PASS`)
  - `04_ME`: `agent/me-02 @ 1fc5cd71f022fb81bed2afdc49448f2cc9be657c` (PR `#9`, `ECO_RECONCILIATION_PENDING`)
  - `05_SCM`: `agent/scm-02 @ c06ee9d2799cf8aaa89e17522edb2a3563c84f19` (PR `#8`, `RFQ_OPEN`)
  - `06_EDA`: `agent/eda-03 @ 6f13e44cc94765f04e1b8fa7be0f8ee1ddecb02e` (PR `#13`, `V3_1_ADMISSION_BLOCKED`)
- **当前出口状态**：**`WAIT_INPUT`**（Window `00` 全部定向硬件整改与原生验证 **`PASS`**；**`SNAP-1 = BLOCKED / NOT PUBLISHED`**，等待 `01_QA` 独立准入 `06_EDA v3.x`、`02/04/05` 签认 IC01-R1 候选及中央批复 `D08-B`/工艺/白名单）
- **治理红线**：`NOT FROZEN / NOT FOR FAB`｜历史 38 项门禁维持 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`｜不修改 `pre_snap/`、不自批 `D08-B`、不关闭 `T02`、不放行 `INT-03`、不触碰独立光学仓

---

## 1. 本轮核心定向整改清单（`ECO-R1-01` .. `ECO-R1-10`）

完整机读差分与坐标/哈希绑定见 [`ic01_r1_convergence/MASTER_ECO_DELTA.json`](ic01_r1_convergence/MASTER_ECO_DELTA.json)。

| ECO 编号 | 消费跨窗缺陷 | 目标板 | 真实工程修改内容 | 原生验证闭环 |
|---|---|---|---|---|
| **`ECO-R1-01`** | `02_FW @ 9a7a83e9` `FW02-AUDIT-F1` (CRITICAL) | `PCB3` | 将 `U36.5`（`TLV7031`，耐压 `1.6–5.5 V`）由单引脚悬空 `3V3` 改接至 **`VSYS`**（`J_TAIL_3.2`，零新增连接器引脚） | KiCad 9 DRC/ERC + `ngspice 42` PASS |
| **`ECO-R1-02`** | `02_FW @ 9a7a83e9` `FW02-AUDIT-F2` (CRITICAL) | `PCB2`, `PCB3` | 落地 `VTH_1V65` 阈值分压+滤波电容+湿检上拉：`PCB2` (`R_VTH_L1/L2 100k/100k`, `C_VTH_L 100nF`, `R_WET_SNS_L 100k` 接 `3V3`)；`PCB3` (`R_VTH_R1/R2 100k/100k` 比例跟踪 `0.5*VSYS`, `C_VTH_R 100nF`, `R_WET_SNS_R 100k`) | KiCad 9 DRC/ERC + `ngspice 42` PASS |
| **`ECO-R1-03`** | `02_FW @ 9a7a83e9` `FW02-AUDIT-F3` (HIGH) | `PCB1/2/3` | `PCB3` 新增肖特基 `D_WET_R (RB521CM-30T2R)` 将 `WET_EN_R` 线与接入 `J_TAIL_3.9 (WET_INT)`（防 `4.35 V VSYS` 反灌 `3.3 V` MCU！）；`PCB2` `WET_EN_L` 经 `J_FPC_L1.16 -> J_FPC_R1.16` 接入 `U2.10`（实现左右故障隔离）并经 `D_WET_L` 线与至共享 `WET_INT` + `R_WET_INT_PU (100k -> 3V3)` | `ngspice 42`: 干态 `WET_INT=3.311 V` 零反灌；任一侧湿水 `WET_INT=0.140 V` 中断且对侧独立隔离 |
| **`ECO-R1-04`** | `02_FW @ 9a7a83e9` `FW02-AUDIT-F4` (HIGH) | `PCB1`, `PCB2` | 落地 `I2C0` 上拉（`PCB1` `R_I2C0_SDA/SCL = 2.2k`）与 `I2C1` 上拉（`PCB2` `R_I2C1_SDA/SCL = 4.7k`，紧邻 `U21`） | KiCad 9 DRC/ERC/Netlist PASS |
| **`ECO-R1-05`** | `02_FW @ 9a7a83e9` `FW02-AUDIT-F5` + 4 芯 `ADC1` + 2×皮肤 NTC + `EN_RST` | `PCB1`, `PCB2` | 实例化 **4 路高阻 `1M/1M+100nF` 电芯分压**（`≤2.2 µA`，`RB/RR/LB/LR -> U1.33/34/35/37`）、**2 路皮肤 NTC**（`TH_SKIN_R/L + 10k -> U1.38/39`）、`VBUS_DET` 分压（`-> U2.11`）、`U2 P2..P6` (`PRIVACY_LED_SENSE/OPT_DET/VSYS_OPT_EN/WET_EN_L/VBUS_DET`)、`BTN_MAIN (U1.41)`、`IMU_INT1 (U1.42 <-> U3.4)` 及 `EN_RST` RC (`R_EN_PU 10k + C_EN_RST 1uF`)；同步 `HARDWARE_INTERFACE.json` 移出 `SPI_OPT` 避开 `GPIO35/36/37` 八线 PSRAM 冲突并将 `I2C0` 移至 `GPIO9/10` 保留 `GPIO1..8` 连续 `ADC1` | KiCad 9 `0/0/0` DRC 错/短路/一致性（硅片标定保持 `OPEN` 至 EVT） |
| **`ECO-R1-06`** | `05_SCM @ c06ee9d2` `IC01-CRIT-01` (**P0 硬件 DOA**) | `PCB1` | **撤回有源 CMOS 钟振 `OT201640MJBA4SL`（必致 ESP32-S3 无法启动！）**；`Y1` 替换为真无源 40 MHz 晶振 **`7D040000E01`**（LCSC `C648970`，备选 Epson `FA-128`）并换装 IPC-7351 逆时针 4 焊盘封装 `XTAL_2016_4P_CCW_IPC`（`0.75×0.65 mm` 焊盘） | KiCad 9 DRC/ERC/BOM/契约 1:1 同步 |
| **`ECO-R1-07`** | `04_ME @ 1fc5cd71` `IC01-ECO-01` (**P0 碰撞**) + `05_SCM` `IC01-CRIT-04` | `PCB1`, `PCB2` | 将 `Q_REV_RR` 彻底迁出 `PCB1_Z3 B.Cu`（互换超薄 `0.55 mm` `Q_HP_RB` 至 `B.Cu`，将 `Q_REV_RR` 置于 `PCB1_Z2 F.Cu (18.635, 5.575)`，`≤1.05 mm` 限高区，`TAIL_FPC` 干涉 `0.2812 -> 0.0000 mm³`）；全部 4 颗 `Q_REV_*` 由 NRND `DMP2160UW-7` 升级为在产 `-20 V / 83 mΩ / 0.90 mm` **`onsemi NTS4101PT1G`**（正式撤回 `-8 V NTS2101PT1G`） | FreeCAD 1.1.3 `0.0000 mm³`；`ngspice 42` `TB5 +1.061 mV` 优于原 NRND 器件，`TB7` `-0.651 µA @ 5.5 V` |
| **`ECO-R1-08`** | `04_ME @ 1fc5cd71` `IC01-ECO-03` & 基准缺口对齐 | `PCB1/2/3` | 三板顶边 `1.20×0.45 mm` 基准缺口对齐 `ME-02 v2.1` 精确无件槽（`PCB1=25.50 / PCB2=12.00 / PCB3=3.50 mm`）；微移 `U15` 南移 `0.25 mm` 避让 `DN_PCB1_1`；旋转 `Q_REV_LB/LR` `90°` 避让 `J_BAT_LB`；全部 71 颗新增件 100% 满足 `≥0.35 mm` 导轨焊盘边距与声学密封圈净空 | KiCad 9 `0` 违例；FreeCAD 1.1.3 `0.0000 mm³` |
| **`ECO-R1-09`** | `01_QA @ 23f32b19` `M0-BLK-01` + `05_SCM` `IC01-CRIT-03` | `PCB1`, `PCB2` | 为 `U1`（Pad `57`, `3.40×3.40 mm`）与 `U11/U20`（Pad `17`, `1.65×1.65 mm`）补齐中心 `GND` 散热 EPAD；`U6/U21` 升级真 `3×3 0.50 mm` `DSBGA-9`（`DSBGA9_BQ27427YZFR_IPC`）；`U15/18/31/34` 升级真 `SC70_5_MCP6566_IPC`（消除引线悬空与旧 `TLV3201` 命名） | KiCad 9 `HALO_R6R3_REAL.pretty` 12 份 IPC 封装全量验证 |
| **`ECO-R1-10`** | `01_QA @ 23f32b19` `M0-BLK-02/03` + `05_SCM` `IC01-CRIT-02` | `PCB1/2/3` | 生成 `symbols/HALO_IC01.kicad_sym` + `sym-lib-table`（**ERC 警告由 `234 → 14`，`206` 项 `lib_symbol_issues` 清零！**）；导出 3 份原生 `.net` 网表；按板重写 `.kicad_dru`（清除死规则 `VBUS_5V_MAIN/VSYS_TRUNK`，增设 `R3_DEFAULT_6L_TH_STD` `0.40/0.20 mm` 与真实电源网宽告警）；契约彻底清除残留 `BAT54S` | KiCad 9 `0/0/0` DRC 错、`0/0/0` ERC 错、`3× .net` 导出 `rc=0` |

---

## 2. 原生工具实测结果（KiCad 9.0.9 / ngspice-42 / FreeCAD 1.1.3）

### 2.1 KiCad 9.0.9 三板 DRC / ERC / 一致性 / 原生网表
| 板卡 | 封装数 | 线段 / 过孔 | DRC 错误 / 短路 / 悬空 | DRC 告警 *(含 0.40mm 过孔 & 0.18mm 电源审校)* | 一致性冲突 (`--schematic-parity`) | ERC 错误 / 告警 (`lib_symbol_issues`) | 未连接项 (网数) | 原生 `.net` 网表 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`PCB1`** | 132 | 491 / 61 | **0 / 0 / 0** | 235 *(61 过孔直径 + 61 环宽 + 57 电源宽 + 56 旧库)* | **0** | **0 / 11** *(0 缺符号)* | 274 (91) | `193,618 B` (`rc=0`) |
| **`PCB2`** | 119 | 408 / 43 | **0 / 0 / 0** | 206 *(43 过孔直径 + 43 环宽 + 67 电源宽 + 53 旧库)* | **0** | **0 / 2** *(0 缺符号)* | 218 (68) | `164,184 B` (`rc=0`) |
| **`PCB3`** | 12 | 77 / 13 | **0 / 0 / 0** | 37 *(13 过孔直径 + 13 环宽 + 8 电源宽 + 3 旧库)* | **0** | **0 / 1** *(0 缺符号)* | 33 (14) | `22,759 B` (`rc=0`) |
| **合计** | **263** | **976 / 117** | **0 / 0 / 0** | 478 | **0** | **0 / 14** *(vs 原 234!)* | **525 (173)** | **3/3 PASS** |

*(注：同步在 Windows `KiCad 10.0.7` 只读核查确认其 `net_conflict` 100% 源于 KiCad 10 对 `no_connect` 引脚合成 `unconnected-(Ref-P#-Pad#)` 与 PCB `<no net>` 命名差异，非真实网络错误；权威验收工具链锁定 WSL2 `KiCad 9.0.9`。)*

### 2.2 385 项历史未连接 & IC01-R1 525 项实际未连接分类（不提前自动布线）
详见 [`ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json`](ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json) 与 [`.csv`](ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.csv)：

| 数据集 | 总计 | 电源 (`POWER`) | 地 (`GROUND`) | 高速/射频/音频/相机 (`HIGH_SPEED`) | 普通信号/电源控制 (`GENERAL_SIGNAL`) | 制造/工艺阻塞交叉标注 (`MFG_BLOCKED`) | 普通 6L 通孔直接可布 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **历史基线 (`284696a2`)** | **385** | 90 | 111 | 27 | 157 | 207 | 178 |
| **IC01-R1 当前候选** | **525** | 130 | 133 | 34 | 228 | 267 | 258 |

### 2.3 原始 M09 复核、四路并联证明、`NTS4101PT1G` 与 `F1/F2/F3` 湿检验证（`ngspice-42`）
详见 [`ic01_r1_convergence/power_topology_audit/IC01_R1_POWER_TOPOLOGY_AUDIT.json`](ic01_r1_convergence/power_topology_audit/IC01_R1_POWER_TOPOLOGY_AUDIT.json)（3 组高密度波形 `wf_sampling_status = PASS`，0 NaN）：
1. **原始单路 `M09 TB3-A` 判据（严格保留不改判）**：`Vout_rec = 2.330011 V < 3.90 V` → **`FAIL`**（欧姆定律硬上限 `58.5 mA × 44.96 Ω = 2.63 V`；若强提限流至 `86.74 mA` 将严重违背 31 mAh `RR` 电芯 2C `62 mA` 安全限值；**不批准 `D08-B`，不关闭 `T02`**）。
2. **四路并联整机拓扑在完全相同 `TB3-A 44.96 Ω` 永久负载下实测**：`VSYS_rec = 4.327598 V ≥ 3.90 V`，总载流 `98.045 mA` 均衡分摊至四芯（`RB=22.76 / RR=21.55 / LB=32.20 / LR=21.55 mA`），证明整机真实并联供电无跌落（诚实单列为拓扑分析，不替代原始 `M09` 门禁）。
3. **在产 `-20 V / 0.90 mm` `onsemi NTS4101PT1G` (`U5-05B`)**：`TB5` 低电量 `3V3_min = 2.976108 V`（比原 NRND `DMP2160UW-7 2.975047 V` 提升 **`+1.061 mV`**，比 `DMP2240UW-7 2.971020 V` 提升 `+5.088 mV`）；`TB7` 反灌峰值 `-20.87 µA @ 4.35 V`、稳态 `-0.651 µA @ 5.50 V`（`3.64×` 耐压裕量）。
4. **`FW02-F1/F2/F3` 湿检关断与 `WET_INT` 线与中断**：干态 `WET_INT = 3.3106 V`（零反灌过压）；右/左任一侧湿水（`10 kΩ`）对应 `WET_EN_* = 0.0025 V`（立即关断 `TPS22919`）、`WET_INT = 0.1404 V`（有效低电平中断）且对侧维持满幅隔离（`3.30 V / 4.35 V`）。

### 2.4 `FreeCAD 1.1.3` 全量 B-Rep 干涉复核
`PASS_FULL90_AND_IC01_ME01A_ME02_ME03_ZERO_COLLISION`（90/90 内件-外壳、153/153 内件-内件、4/4 电源包络、`J_TAIL_1 6.693 -> 0.0000 mm³`、`Q_REV_RR Z3->Z2 F.Cu -> 0.0000 mm³`、`PCB3 USB-C U 槽 32.542 -> 0.0000 mm³`、`PCB2 MK2 气密环 2.149 -> 0.0000 mm³`）。

---

## 3. D09 技术目标差距与 `SNAP-1` 准入诚实判定

- **`D09_GAP_REGISTER.csv`**（[`ic01_r1_convergence/D09_GAP_REGISTER.csv`](ic01_r1_convergence/D09_GAP_REGISTER.csv)）：完整登记 10 项系统差距，明确 **A0（`43.346 g` 含裕量）距 `<40 g` 目标差 `-3.346 g`**、**A1（`48.46 g` 暂估）差 `-8.46 g`**，维持 **`≤50 g` 现行硬门禁不变**、不推翻架构、不阻断 IC01。
- **`SNAP1_READINESS.json`**（[`ic01_r1_convergence/SNAP1_READINESS.json`](ic01_r1_convergence/SNAP1_READINESS.json)）：**`snap1_ready = false`（`BLOCKED / WAIT_INPUT`）**，**未签发 `SNAP-1` 冻结锁**，明确受阻于：
  1. `WAIT_01_QA_V3_1_INDEPENDENT_ADMISSION`（`01_QA` 独立准入修复版 `06_EDA v3.x` 与 IC01-R1 复验）
  2. `WAIT_02_FW_IC01_R1_INTERFACE_SIGNOFF`（`02_FW` 签认 `HARDWARE_INTERFACE.json v1.2.0-ic01-r1`）
  3. `WAIT_04_ME_IC01_R1_BREP_AND_USBC_ACK`（`04_ME` 复验 IC01-R1 三板坐标并锁定 `GCT USB4505/4510` 中置料号与 `R=0.30/0.40 mm` 槽角）
  4. `WAIT_05_SCM_IC01_R1_BOM_AND_RFQS`（`05_SCM` 复核 `+¥10.50` 增量及 `5/5` 外部 RFQ 正式报价）
  5. `WAIT_OWNER_D08B_PROCESS_AND_WHITELIST_RULING`（中央负责人裁定 `D08-B`、`91/267` 过孔工艺 vs 付费 6L POFV `¥680`、`PACK-142` 锁定及 `06_EDA` 白名单授权）
