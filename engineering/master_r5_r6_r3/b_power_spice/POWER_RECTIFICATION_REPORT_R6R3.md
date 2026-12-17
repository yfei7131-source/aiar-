# ZYD HALO｜INT-02-CR01-R5-R6-R3 Phase B 电源整改与原生 `ngspice 42` 验证报告

> **Governance**: `NOT FROZEN / NOT FOR FAB`  
> **Gate Recommendation (`T02`)**: **`FAIL_HISTORICAL_M09_PENDING_D08B / OPEN_EVT_PHYSICAL_BENCH`**  
> **Redline**: 严禁将 SPICE 宏模型仿真当作实体电池/热插拔/高低温实测通过；`M09_HIST_TB3A`（`2.329903 V FAIL`）完整保留，`D08` 维持未批准状态。

## 1. 执行总览（WSL2 Ubuntu 24.04 · `ngspice-42` 原生实跑）

- **库文件**：`lib/halo_real_devices_r6r3.lib`（100% 真实器件拓扑，无行为级捷径）
- **实跑覆盖**：全部 **14 份原生 `.cir` 网表**（均 `exit_code = 0`）+ **10 工艺角 + 2 步长减半 `PZ3-opt` 严格复算**（修复 R2 缺样默认 `0.0` 缺陷）+ **8 项步长减半数值收敛校验**。
- **自动校验结论**（[`raw_outputs/T02_r6r3_strict_verification_summary.json`](raw_outputs/T02_r6r3_strict_verification_summary.json)）：
  - `overall_status`: **`FAIL_HISTORICAL_M09_PENDING_D08B`**（诚实保留历史 `M09` 失败项，不伪造 `PASS`）
  - 历史通用 15 项指标（`M01..M08, M10..M16`）：**`15/15 PASS`**（仿真层）
  - 历史 16 项（含 `M09_HIST_TB3A`）：**`15/16 PASS`（`M09_HIST_TB3A = 2.329903 V FAIL`）**
  - 拟议 `D08-B` 新工况 16 项（含 `M09_NEW_TB3B`）：**`16/16 PASS`（`M09_NEW_TB3B = 4.198225 V >= 3.90 V`，待 `D08-B` 批准）**
  - R6-R3 扩展 15 项（`EXT1A/1B, EXT2, EXT3, EXT4A/4B, EXT5, EXT6A/6B, EXT7A..7F`）：**`15/15 PASS`**（仿真层）
  - 步长减半收敛 8 项（`CONV1A..CONV4B`）：**`8/8 PASS`**

## 2. 欠压倒灌根因与 R6-R3 真实器件整改（`TB7` 三方案同台对比）

| 方案 | 器件拓扑 | `TB7` 欠压倒灌峰值 (`0.8..3.5ms`) | `TB7` 稳态漏流 | `Q_rev` 最差 $V_{GS}$ | 电池拔除反灌 (`VSYS=4.35V, DRAIN=0V`) | 仿真判据 |
|---|---|---:|---:|---:|---:|---|
| **Case A（历史推挽）** | `TLV3201AIDCKR` 推挽 + `100k` | **`-344.864 mA`** | — | `-1.5304 V` | — | **FAIL_UNSAFE** |
| **Case C（R6-R2 朴素开漏）** | 开漏比较器 + 仅 `R_gsrev=100k` | **`-28.917 mA`** | — | `-0.5222 V` | — | **FAIL_UNSAFE**（`100k*627pF=62.7us` 关断延迟，R2 校验脚本漏检） |
| **Case D（R6-R3 整改版，最差 `Vos=+10mV MAX`）** | **`MCP6566T-E/LT`** (SC70-5 开漏 UVLO High-Z) + **`MMDT3946V-TP`** (互补 NPN+PNP 单次触发主动上拉) + `2x RB521CM-30T2R` + `6x 0201` | **`-0.0405 µA`** (`-40.5 nA`) | **`-0.055 nA`** | **`-0.1177 V`** | **`-0.5167 µA`**（`Q_p V_EB = 0.0001 V`, `Q_n V_CE = 4.35 V <= 40 V`） | **PASS_SIMULATION_ONLY** |

**核心电路机理**：
- 替换 `TLV3201AIDCKR` 为 100% 脚位兼容的 Microchip **`MCP6566T-E/LT`**（SC70-5，`1.6–5.5 V`，`t_PD = 47 ns`，最大 `Vos = ±10 mV`，欠压 `< 1.6 V` 保证开漏高阻）。
- 仅在 `VSYS` 侧增加一颗互补双三极管 **`MMDT3946V-TP`**（SOT-563 `0.55 mm`，内含 3904 NPN `Q_n` + 3906 PNP `Q_p`）及电容耦合单次触发网络（`R_pu=22k`, `C_bn=100pF C0G`, `R_ben=100k`, `D_ben/D_pd=RB521CM-30T2R`, `R_cp=1.0k`, `R_ebp=47k`, `R_pcol=330R`）：
  - **正向导通**：`MCP6566` 拉低 `cmp_out` -> `D_pd` 拉低 `gate_rev` 导通 `Q_rev`；`Q_n/Q_p` 关断，不加载 `DRAIN` 节点（避免 `TB1` 直流工作点偏移）。
  - **反向瞬变 (`TB6`) 或欠压释放 (`TB7`)**：`MCP6566` 47 ns 内释放 `cmp_out` 为高阻 -> `R_pu` 通过 `C_bn` 触发 `Q_n` -> `Q_p` 经 `R_pcol=330 Ω` 主动将 `gate_rev` 拉至 `VSYS`（受控 `dV/dt` 抑制 `C_gd` 耦合尖峰），随后 `C_bn` 充电结束使 `Q_n/Q_p` 静态功耗归 `0.0 µA`，由 `R_gsrev=100 kΩ` 维持至 `0 V` 断电。
  - **全四路 + 最差偏置 (`TB6-ALL4`)**：`RB=-16.55 mA`, `LB=-22.79 mA`, `RR/LR=-17.63 mA`, `LB+5mV=-0.0026 mA`, `LB+10mV MAX=-0.0133 mA`，全部 `Q_rev <= 0.0114 µC`（阈值 `<= 0.20 µC`），稳态 `I_rev_ss = 1.868 µA`（`<= 5.0 µA`）。

## 3. `M09` 历史判据保留、`TB5 / EXT1` 真实核查与 `PZ3-opt` 缺样缺陷修复

1. **历史 `M09` 不可替代**：
   - `M09_HIST_TB3A`（原 R5-R5 `44.96 Ω` 永久负载刺激）：实测 **`2.329903 V FAIL`**（欧姆定律物理上限 `58.2 mA × 44.96 Ω = 2.62 V < 3.90 V`），完整保留为 `FAIL`。
   - `M09_NEW_TB3B`（故障解除后恢复工况）：实测 **`4.198225 V >= 3.90 V PASS`**，仅作为 `D08-B` 判据变更提案待负责人批准。
2. **`TB5` 测量窗口与 `EXT1` 实际历史状态核查**：
   - 经逐行审计 R2 原始证据（`T02_spice_16metrics_verification_summary.json`）并在 R6-R3 原生复跑：`TB5` 仿真时长 `0..5.1 ms`，测量窗口 `[0.5 ms, 5.0 ms]` 为严格内部窗口，R2 历史 `EXT1A = 0.000829%`、`EXT1B = 0.000518%`、6 器件分项损耗之和 `280.8391 µJ` vs `e_loss_tot = 280.8390 µJ` 均真实有效；R6-R3 原生复跑 `EXT1A = 0.000713%`、`EXT1B = 0.000476%`（独立梯形积分，**`465` 样本、`99.89%` 窗口覆盖率**），6 器件分项和 `290.5604 µJ` vs `290.5600 µJ`（误差 `0.00043 µJ`）。
   - **明确模型边界**：`TPS62A01_CORE_R6R1` 为连续时间平均状态空间模型（验证直流压降与能量闭合），**不包含 2.4 MHz 逐周期开关电感电流纹波与 EMI**，逐周期开关纹波属于 EVT 实体台架与开关级验证项。
3. **`PZ3-opt` 缺样默认 `0` 缺陷根治**（[`raw_outputs/r6r3_pz3_opt_corners_solved.json`](raw_outputs/r6r3_pz3_opt_corners_solved.json)）：
   - 根因定位：R2 `solve_pz3_opt_corners.py:100` 使用带双引号的 `wrdata "{wave_path}"` 导致 `ngspice` 写盘路径不匹配，且第 154 行 `tail_std = 0.0` 在 `len(tail_vals) < 10` 时静默判 `0.0 mA PASS`！
   - R6-R3 修复：移除引号改用工作目录相对路径 `wrdata wave.txt`，强制校验窗口 `[5.5 ms, 7.8 ms]` 至少 `>= 50` 样本且覆盖率 `>= 95%`，缺样直接判 `FAIL_INSUFFICIENT_SAMPLES`。
   - 原生实测结果：**10/10 工艺角全部 PASS**，每角均采集 **`460` 有效样本（`99.78%` 窗口覆盖率）**，真实 `tail_std_mA = 0.002892 .. 0.008344 mA`（`<= 1.0 mA`），且 `SH01 / SH04` 步长减半（`TMAX 5µs -> 2.5µs`，`920` 样本）最大峰值漂移 `<= 0.0009 mA`。

## 4. 步长减半数值收敛汇总（`CONV1A..CONV4B`，`8/8 PASS`）

| 校验项 | 测试台 | `TMAX` 细化 | 粗步长值 | 细步长值 | 绝对偏差 | 相对偏差 | 判据 |
|---|---|---|---:|---:|---:|---:|---|
| `CONV1A` | `TB3-B` `i_pk_step` | `5.0 µs -> 2.5 µs` | `98.4660 mA` | `98.4791 mA` | `0.0130 mA` | `0.0132%` | PASS |
| `CONV1B` | `TB3-B` `vout_rec` | `5.0 µs -> 2.5 µs` | `4.198225 V` | `4.198065 V` | `0.000160 V` | `0.0038%` | PASS |
| `CONV2A` | `TB5` `vbus_min` | `10.0 µs -> 2.5 µs` | `3.144636 V` | `3.144636 V` | `0.000000 V` | `0.0000%` | PASS |
| `CONV2B` | `TB5` `e_in_tot` | `10.0 µs -> 2.5 µs` | `2665.26 µJ` | `2665.25 µJ` | `0.01 µJ` | `0.0004%` | PASS |
| `CONV3A` | `TB6` `i_rev_pk` | `0.20 µs -> 0.10 µs` | `-16.0579 mA` | `-15.9362 mA` | `0.1217 mA` | `0.7637%` | PASS |
| `CONV3B` | `TB6` `q_rev_coulomb` | `0.20 µs -> 0.10 µs` | `0.007800 µC` | `0.007610 µC` | `0.000191 µC` | `2.5062%` | PASS |
| `CONV4A` | `TB7` `r6r3_uvlo_pk` | `0.50 µs -> 0.25 µs` | `-0.040457 µA` | `-0.041841 µA` | `0.001384 µA` | `3.3085%` | PASS |
| `CONV4B` | `TB7` `r6r3_unplug_ss` | `0.50 µs -> 0.25 µs` | `-0.516670 µA` | `-0.516670 µA` | `0.000000 µA` | `0.0000%` | PASS |

## 5. 器件应力与模型边界声明（仿真 ≠ 实体通过）

1. **器件应力**：`MCP6566` 最高供电 `3.487 V <= 5.5 V`；`MMDT3946` 拔电池稳态 `V_CE(Q_n) = 4.350 V <= 40 V`、`V_EB(Q_p) = 0.0001 V <= 5.0 V`；`DMG2301L` 过载功耗 `208.82 mW <= 250 mW`。
2. **模型边界**：
   - `TPS62A01` 为平均状态空间模型，不含 2.4 MHz 开关纹波与电感饱和瞬态。
   - 4 颗电芯为理想 OCV + 固定内阻（`0.67 / 0.44 / 0.62 / 0.62 Ω`），不含电化学极化、低温（`-10°C`）内阻骤增、实体保护板（`BQ2970x`）迟滞与弹片接触弹跳电感。
   - 因此 `T02` 门禁维持 `FAIL_HISTORICAL_M09_PENDING_D08B / OPEN_EVT_PHYSICAL_BENCH`，须在 EVT 实体样机上用示波器完成四路热插拔、欠压掉电、拔电池瞬态与高低温充放电实测。
