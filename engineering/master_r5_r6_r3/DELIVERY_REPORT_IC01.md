# ZYD HALO｜IC01 续执行交付报告（窗口 `00_MASTER`）

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`
- **执行窗口 / 角色**：`00_MASTER`（整机主工程、唯一正式硬件候选作者）
- **继承分支 / Worktree**：`agent/master-r5-r6-r3`（基于首批提交 `79af0b682544151acf443e313ee51a359d41c285` 增量续演；PR `#14` 维持 OPEN，**绝不自动合并 `main`**）
- **中央管理基线**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`（已完整读取 `STATE.md`、`CENTRAL_REVIEW.md`、`AGENT_INDEX.json`、`IC01_TASK_PLAN.md`）
- **治理红线**：`NOT FROZEN / NOT FOR FAB`｜38 项历史门禁维持 `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`｜`D08` 未批准｜不投板、不采购、不放行 `INT-03`、不改自主光学仓库
- **当前出口状态**：**`WAIT_INPUT`**（`SNAP-1 = BLOCKED`：前置 `IC01-1` 跨窗口输入 `01_QA` `QA_ADMISSION.json` 与 `02/04/05` IC01 签认尚未推送至远端，且原始 `M09` / `D08-B` 及工艺/白名单待中央裁定；本窗口已完成全部不受阻塞的深度硬件整改与原生工具链复证，停止受阻 `SNAP-1` 发布，不降门禁、不无限轮询）

---

## 1. 远端基线与七窗口输入核验（对比 `AGENT_INDEX.json`）

| 窗口 | 角色 | 分支 | `AGENT_INDEX` Commit | 当前远端 Commit | 超前提交 | 本轮消化状态 |
|---|---|---|---|---|---:|---|
| `00` | MASTER | `agent/master-r5-r6-r3` | `79af0b68` | `79af0b68` | `0` | 继承原分支与 worktree 增量续演（无 reset/force） |
| `01` | QA | `agent/qa-02` | `90aae2d8` | `90aae2d8` | `0` | 已消化 A0 真值表/SPICE 审计；**等待 IC01-1 `QA_ADMISSION.json`** |
| `02` | FW | `agent/fw-02` | `92207723` | `92207723` | `0` | 已消化 I2C/BMI270/I2S/四电池映射与协议 v1.1.0；等待 IC01-1 确认 |
| `03` | SW | `agent/sw-02` | `25aa20bb` | `25aa20bb` | `0` | 只读核验；协议端以 `FW-02 v1.1.0` 为准 |
| `04` | ME | `agent/me-02` | `6b171f40` | `6b171f40` | `0` | **已完整消化并落地 5 项 Pre-SNAP-1 ECO (`ECO-ME-01A`–`05`)**；待确认 36 颗新件 & USB-C 中置型号 |
| `05` | SCM | `agent/scm-02` | `b3b7db67` | `b3b7db67` | `0` | **已完整消化 91/267 焊盘内过孔、`NTS2101PT1G (-8V)` 勘误与付费成本口径**；待核价 36 颗新件 |
| `06` | EDA | `agent/eda-03` | `b7574026` | `b7574026` | `0` | 已完成 `U1` 几何核验与 4 组白名单预审；严禁提前基于暂存工程出正式补丁 |

---

## 2. 本轮实际完成任务与关键工程变更

### 2.1 36 颗新增器件真实封装/焊盘升级 + 极性防错 + 跨窗口硬伤捕获（`ic01_convergence/IC01_FOOTPRINT_PAD_VIA_AUDIT.md`）
1. **新建 `HALO_R6R3_REAL.pretty` 真实 IPC-7351 Density-C 封装库（`ECO-10`）**：
   - `SOT563_NST3946DXV6_IPC`（`0.50 mm` 节距、`0.30×0.60 mm` 焊盘 @ `y=±0.65 mm`，`H_max=0.55 mm`）
   - `SOD923_VMN2M_ROHM_IPC`（`0.45×0.60 mm` 焊盘 @ `x=±0.425 mm`，`H_max=0.40 mm`）
   - `PASSIVE_0201_0603M_IPC`（`0.32×0.30 mm` 焊盘 @ `y=±0.28 mm`，`H_max=0.33 mm ≤ ECO-ME-05`，零 `008004`）
   - **关键防错捕获（SOT-563 NPN/PNP 极性反转陷阱）**：核查原厂手册发现 Diodes `MMDT3946` (`Pin1/2/6=NPN, Pin4/5/3=PNP`) 与 onsemi `NST3946DXV6T1G` (`Pin1/2/6=PNP, Pin4/5/3=NPN`) **互差 180°**！IC01 正式锁定高库存现货主料 **`onsemi NST3946DXV6T1G`** 并按其真实引脚（`1=VSYS, 2=N_BP, 3=N_CN, 4=GND, 5=N_BN, 6=N_QPC`）1:1 映射原理图/PCB/BOM；若贴装 `MMDT3946V-TP` 须在贴片坐标旋转 180°。
   - **全部 36 颗新件坐标导出与硬校验**（[`ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv`](ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv)）：`36/36` 全部满足 `0.35 mm` 上下导轨禁布、`MK1/MK2` `Ø2.20 mm` 声学密封圈避让及 `H_max = 0.55 mm ≤ 0.85 mm` 限高。
2. **捕获并落地 `04_ME` 全部 5 项 Pre-SNAP-1 PCB ECO（`ECO-06` / `ECO-11` / `ECO-12` / `ECO-13`）**：
   - **`ECO-ME-01A`（PCB1 `J_TAIL_1`）**：保持 `B.Cu (29.50, 3.90)`，并清理原位于 `MK1` 密封圈内的 `R_GREV_RR`/`R_FB_RR`。
   - **`ECO-ME-02`（PCB3 USB-C 沉板槽 — P0 强制必需）**：在 `PCB3 Edge.Cuts` 实际切割 `9.10×4.65 mm` (`x=[4.80,13.90], y=[2.75,7.40], R=0.30 mm`) U 形沉板槽，替换原四边占位 `J_USB` 为实心 FR-4 后排 16 脚中置封装 `USB_C_MidMount_16P_GCT_USB4505_IPC` @ `(9.35, 5.30)`。**重大原厂手册捕获**：历史 BOM 所写 `GCT USB4110-GF-A` 实为 **Top-Mount（顶贴）** 而非中置沉板，已显式提交 `04_ME`/`05_SCM` 在 `SNAP-1` 前收口为真中置 `GCT USB4505-GF-A`（1.0 mm offset）或 `USB4510-GF-A`（1.6 mm offset）。
   - **`ECO-ME-03`（PCB2 `MK2` 对称迁移）**：实测发现 `MK2` 原位 `(6.20, 1.90)` 其底孔正撞 `B.Cu J_FPC_L1`（`2.149 mm³` 干涉）；已迁移至 `(24.50, 2.00)`（左右麦轴偏 `29.7 → 11.4 mm`），与 `D1 (USBLC6)` 互换并清空对侧 `Ø2.20 mm` 密封圈。
   - **`ECO-ME-04`（基准缺口与显式 NPTH 声孔）**：三板顶边（`y=0`）各切 `1.20×0.45 mm` 基准缺口（`PCB1 x=19.50`、`PCB2 x=15.00`、`PCB3 x=3.80`），新增显式 `Ø0.90 mm` NPTH 声孔 `H_MK1_ACOUSTIC (35.15, 2.10)` 与 `H_MK2_ACOUSTIC (23.75, 2.00)`。
3. **100% 原生复证 `05_SCM` `91/267` 焊盘内过孔与 `06_EDA` `U1` 几何边界**：
   - `PRE-SNAP` 267 颗存量过孔 100% 为 `0.35/0.20 mm`（环宽 `0.075 mm < 0.10 mm` 标准无豁免下限），其中 **`91/267 (34.1%)`** 钻孔落入 SMD 焊盘（`PCB1 43 / PCB2-A 39 / PCB3 9`），`101` 颗触及焊盘。
   - 证伪 `06_EDA` 对 `U1` 北移 `0.35 mm` 提议（`U1` 已居中 `Y=3.900 mm`，顶焊盘在 `Y=0.42 mm`，北移将越出板边！）；**预审认可 `06_EDA` 4 组局部白名单（`WL-PCB1-01..03`, `WL-PCB2-01`）与 `05_SCM` `PCB3 降 4 层` 提议**，留待 `01_QA` 准入与中央批复后在 `SNAP-1` 生效。

### 2.2 原始 M09 欧姆定律原生复证、比较器二供否决与 `Q_REV` 替代应力仿真（`ic01_convergence/power_safety_audit/IC01_POWER_SAFETY_AUDIT.md`）
- **原生 `ngspice 42` 执行 `5/5` 新网表（退出码全 `0`，0 失败测量）**：
  1. **原始 `M09 (TB3-A)` 保持 `FAIL` 不改判据**：实测 `vout_rec = 2.329825 V < 3.90 V` (`I_rec = 58.181 mA`)；欧姆定律证明在 `R_LD0||R_LD1 = 44.96 Ω` 永不断开下达到 `3.90 V` 数学上强制需 `86.74 mA > 62.0 mA (31 mAh 2C 安全上限)`；解除过载后的 `TB3-B` 立即恢复至 `4.198225 V`（候选 PASS，待负责人批准 `D08-B`）。
  2. **否决 `TLV7041DCKR` (`3.0 µs`) 替代 `MCP6566T-E/LT` (`47 ns`)**：5 µs 热插拔反灌仿真中，`MCP6566` 峰值仅 **`-0.019 mA` / 反灌电荷 `0.037 nC`**，而 `TLV7041` 飙升至 **`-331.514 mA` / `3,632.65 nC`（`97,693×` 恶化！）**，正式锁定 `MCP6566T-E/LT`。
  3. **回应 `05_SCM` `U5-05B (Q_REV)` `-8V` 勘误**：对比 `DMP2160UW-7` (NRND `-20V`)、**`DMP2240UW-7`** (Active `-20V`)、`NTS2101PT1G` (Active `-8V`)：
     - `DMP2240UW-7` 在 `TB5` 低 SOC 仅比基线多跌 **`-4.03 mV`**（`2.9710 V` vs `2.9750 V`），`5.5 V` USB 故障耐压裕量 **`3.64×`**（`NTS2101PT1G` 仅 `1.45×`），`TB7` 欠压倒灌峰值 **`-96.3 nA`** / 拔出稳态 **`-0.532 µA`**。推荐 `DMP2240UW-7` 为电气首选，待 `04_ME` 签认 SOT-323 最大高；同时同步确认 `02_FW` `HW-DEP-02`：A0 采用 `TPS62A01` 100% 直通时固件须设 **`3.20 V` 0% SOC 软截止**。
  4. **`NST3946DXV6T1G` 双管全应力 SOA**：`max(|V_CE|) = 5.50 V ≤ 40 V`、`max(|V_EB|) = 0.822 V ≤ 5.0 V`、`max(I_C) = 10.63 mA ≤ 200 mA` → **SOA 100% PASS**。

---

## 3. 原生工具链验证结果总表

### 3.1 原生 KiCad `9.0.9`（`ZONE_FILLER` + `DRC --severity-all --all-track-errors --schematic-parity` + `ERC`）

| 板卡 | 封装数 | 线段 / 过孔 | Pre/Post-Fill SHA-256 (12) | DRC (`err / short / warn`) | 悬空线 / 悬空孔 | 原生 `--schematic-parity` | 原生未连接（网数） | ERC (`err / warn`) |
|---|---:|---:|---|---|---|---|---|---|
| **PCB1** | `116` (`+18` IPC + `1` NPTH) | `831 / 103` | `9c99aa53b3b4` (`383,969 B`) | **`0 / 0 / 59`** *(原 104 → 59)* | **`0 / 0`** | **`0`** | **`191`** (`66` 网) | **`0 / 124`** |
| **PCB2** | `105` (`+18` IPC + `1` NPTH) | `571 / 63` | `693a102f7689` (`303,032 B`) | **`0 / 0 / 57`** *(原 64 → 57)* | **`0 / 0`** | **`0`** | **`172`** (`61` 网) | **`0 / 98`** |
| **PCB3** | `7` (真中置 `J_USB` + U 槽) | `77 / 13` | `573529c25537` (`37,992 B`) | **`0 / 0 / 3`** *(原 4 → 3)* | **`0 / 0`** | **`0`** | **`22`** (`9` 网) | **`0 / 12`** |
| **合计** | **`228`** | **`1479 / 179`** | — | **`0 / 0 / 119`** *(< PRE-SNAP `124`!)* | **`0 / 0`** | **`0`** | **`385`** (`136` 网) | **`0 / 234`** |

> 注：所有剩余 `119` 条警告 100% 为 `PRE-SNAP` 继承存量器件的 `lib_footprint_mismatch`；**新增 36 颗 IPC 器件 + `J_USB` + `H_MK1/2` 引入 `0` 警告、`0` 错误、`0` 悬空铜**。`prune_delta_unconnected` 实测 `-3 / -10 / 0`（零断连退化）。严禁将暂存 `385` 项或旧 `EDA-02` `107` 项当作 `SNAP-1` 正式布线基线。

### 3.2 原生 FreeCAD `1.1.3` B-Rep 干涉验证（`exit_code=0`）
- `90/90` 内部-壳体 = `0` 碰撞；`153/153` 内部-内部 = `0` 碰撞；`4/4` IC01 电源包络 = `0` 突出；导出 `HALO_R6R3_ECO_Staging_Assembly.step` (`5,662` 实体)。
- **`ECO-ME-01A` (`J_TAIL_1`)**：`6.6933 → 0.0000 mm³`（`MK1` 密封圈 `0.0000 mm³`）。
- **`ECO-ME-02` (`PCB3` 9.10×4.65 mm U 槽)**：**`32.5416 → 0.0000 mm³`**。
- **`ECO-ME-03` (`PCB2` `MK2` 迁移)**：**`2.1489`（撞 `J_FPC_L1`）`→ 0.0000 mm³`**。

### 3.3 BOM 成本与质量双口径对账（对齐 `05_SCM` 与 `04_ME`，严禁虚报达标）
- **新增 36 颗电源件净增量**：单套 `+¥12.86` / MOQ `+¥29.90` / 质量 `+0.032 g`（主料 `U5-05J` 同步为 `NST3946DXV6T1G`）。
- **成本双口径诚实披露（`G14 / G15` 维持 `OPEN`）**：
  - 已正式废止历史 `¥150` 免费 6 层板参考基线（`¥2,766.62` 仅作增量对照，**非真实付费现金**）。
  - 对齐 `05_SCM` (`b3b7db67`)：`R3-S1` 真实付费 6L 通孔未优化 = **`¥3,564.32`**（叠加新 36 件约 `¥3,594.22`，**超 ¥3,000**）；`R3-S2C`（`2×6L + 1×4L` + 精选 SMT + ME-01 零模具）= **`¥2,761.79`**（叠加约 `¥2,791.69`，条件可达）；5 组正式 RFQ 仍为 **`0/5 OPEN`**，**不得认定 ≤ ¥3,000 已达标**。
- **质量口径诚实披露（`G13` 维持 `OPEN`）**：`ME-02` 净重 `40.091 g` / 含 8% 裕量 `43.298 g`（叠加 `+0.032 g` = `43.330 g`），待实物称重与 Grepow 电芯正式规格书闭环，**不得默认 ≤ 50 g 已达标**。

---

## 4. 剩余工程缺陷与 `SNAP-1` 阻塞清单（`WAIT_INPUT`）

详见 [`WAIT_INPUTS_AND_HANDOFF.md`](WAIT_INPUTS_AND_HANDOFF.md) 及 [`contracts/BASELINE_LOCK.json`](../../contracts/BASELINE_LOCK.json)：
1. **`WAIT_01_QA_ADMISSION_JSON`**（`01_QA`, `agent/qa-02 @ 90aae2d8`）：等待 `QA_ADMISSION.json`（对 `06_EDA` `HALO v3 @ b7574026` 独立安全准入、对 `00` `PRE-SNAP` / IC01 36 颗 IPC 封装及 KiCad 9 CLI 锁定参数的独立签认）。
2. **`WAIT_02_FW_IC01_INTERFACE_ACK`**（`02_FW`, `agent/fw-02 @ 92207723`）：确认 `contracts/HARDWARE_INTERFACE.json v1.1.0-ic01-rc` 中的四电池 `ADC1` 分压采样范围、2 路皮肤 NTC、`TCA6408A` 位定义（`WET_EN_L/R`、`BQ25170 STAT/CE`）、`TUSB320L` GPIO 独立模式及 Flash 容量（`4MB` vs `8MB`）。
3. **`WAIT_04_ME_IC01_ACK`**（`04_ME`, `agent/me-02 @ 6b171f40`）：确认 [`IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv`](ic01_convergence/IC01_NEW_36_PARTS_PLACEMENT_AND_BOM.csv)、`J_USB` 型号由顶贴 `USB4110-GF-A` 改真中置 `USB4505/4510-GF-A`、以及 `DMP2240UW-7` (SOT-323) 最大高度。
4. **`WAIT_05_SCM_IC01_36PARTS_AND_PROCESS`**（`05_SCM`, `agent/scm-02 @ b3b7db67`）：更新 `SOURCING_CANDIDATES.csv` 核查 36 颗新件（`NST3946DXV6T1G`, `RB521CM-30T2R`, `MCP6566T-E/LT`, 24× `0201`）+ `DMP2240UW-7` + `USB4505/4510-GF-A` + `PCB3 4L` 报价。
5. **`WAIT_OWNER_D08B_AND_PROCESS_APPROVAL`**（中央负责人 / `main @ 81b03afa`）：正式裁定 `D08-B`（M09 激励修订）、`91/267` 焊盘内过孔去盘中孔 vs 付费 6L POFV (`¥680`) + `PCB3 4L`、4 组 `06_EDA` 白名单授权、以及存量占位封装（`U1/U6/U21/U3/DF40C`）全量替换节点（`SNAP-1` 前 vs `INT-03` 投板前）。
