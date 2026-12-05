# ZYD HALO SCM-02 IC01-R1-B｜统一 BOM 差异与对账报告（`284696a2` → MASTER `ab28e60c`，64 行 / 263 封装）

- **上一轮基准 (`284696a2`)**: 63 行，名义现金 ¥2766.62（含作废 ¥150 PCB），质量 40.168 g
- **本轮唯一 MASTER 输入 (`ab28e60c`, SHA `8139cf34...`)**: 64 行（+1 行 `U5-05M` / +31 颗 0201 / +2 颗 `RB521CM`），名义现金 ¥3197.70（已改付费 `¥560` 拆板，仍缺海外运费/真实 0201 SMT/实价 `NST3946`/第 5 片 FPC），质量 40.181 g
- **05_SCM IC01-R1-B 真实审计对账**：`R1B-S1`（付费 6L 通孔 3 款拼板 + 23 料号 0201 F.Cu SMT）= **¥3740.41**；推荐可执行通孔路线 `R1B-S2B`（`2×6L+1×4L` 拆板 + 选择性核心贴片 + ME-02 采纳）= **¥2971.42**（PACK-142）/ **¥3046.42**（PACK-149）；双钢网自焊 `R1B-S2C` = **¥2813.72**（PACK-142）/ **¥2888.72**（PACK-149）；最小条件 POFV（仅 PCB1+2 6L POFV + PCB3 4L TH = ¥620）+ 双钢网自焊 `R1B-S2E` = **¥2873.72**（PACK-142）/ **¥2948.72**（PACK-149）。

## 1. `284696a2` → MASTER `ab28e60c` 逐行变更（1 行新增 + 6 行修改）

| BOM行 | 变更类型 | ab28e60c MPN | 数量 | Master 名义(CNY) | SCM S1 实盘含税(CNY) | 审计结论 |
|---|---|---|---:|---:|---:|---|
| `U5-20` | MODIFIED | `7D040000E01 (LCSC C648970; alt: Epson FA-128 40.0000MF10Z-K3)` | 1 | ¥8.19 | ¥8.19 | P0 闭环: 撤回有源 XO，锁定无源 7D040000E01 (C648970) + IPC CCW 焊盘 |
| `U5-26` | MODIFIED | `NCP15XH103F03RC` | 6 | ¥5.00 | ¥1.64 | 已同步 |
| `U5-29` | MODIFIED | `JLC-CN-2X6L-TH-PLUS-1X4L-PCB3` | 1 | ¥560.00 | ¥620.00 | 采纳付费 ¥560 2x6L+1x4L 拆板；需将 PCB3 .kicad_pcb 由 6L 改为 4L |
| `U5-05B` | MODIFIED | `NTS4101PT1G (alt: DMP2240UW-7; REJECTED: -8V NTS2101PT1G & 1.10mm DMP2045U-7)` | 4 | ¥21.30 | ¥21.30 | P0 闭环: 替换为在产 -20V/0.90mm onsemi NTS4101PT1G (MOQ10 ¥21.30), UNDER_REWORK 锁死 |
| `U5-05J` | MODIFIED | `NST3946DXV6T1G (alt: MMDT3946V-TP 180deg-rot)` | 4 | ¥5.10 | ¥38.50 | 清理描述但仍留 $0.07 (¥5.10) 旧预算，实盘 $0.47 -> ¥38.51 (+¥33.41 低估) |
| `U5-05K` | MODIFIED | `RB521CM-30T2R` | 10 | ¥8.19 | ¥8.19 | 数量 8->10 (+2 颗湿检二极管)，仍在 MOQ20 (¥8.19) 内，UNDER_REWORK 锁死 |
| `U5-05M` | ADDED (+31) | `RC0201 (2.2k/4.7k/10k/100k/1M) + GRM033R61A104KE15D (100nF) + GRM033R60J105ME01D (1uF)` | 31 | ¥10.50 | ¥10.32 | 新增 31 颗 0201 (MOQ ¥10.32)；新增 4 个 F.Cu 0201 料号会触发 JLC 标准贴片/+¥80 换料费 |

## 2. MASTER `ab28e60c` 名义 ¥3,197.70 → SCM `R1B-S1` 审计真实含税现金对账桥

| 差额驱动项 | 金额差额 (CNY) |
|---|---:|
| U5-29 Paid 6L Standard TH 3-Design Panel (ab28e60c ¥560 -> ¥620 paid 3-panel) | +60.00 |
| U5-31 Audited 1-Side F.Cu SMT incl. 0201 Extended MPNs (¥300 -> ¥571.36) | +271.36 |
| Overseas DigiKey/Mouser Express Freight (MCP6566/NTS4101/NST3946/USB4505/T527I107) | +180.00 |
| Newly Added ECO Parts Live MOQ + 13% VAT incl. real onsemi NST3946DXV6T1G $0.47 (¥26.80 -> ¥63.57) | +36.77 |
| U5-30 5-Piece FPC incl. ME-02 L_QR_FPC_8P (¥120 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15) | +10.00 |
| Remaining Component Lines Live Re-Pricing + 13% VAT + GCT USB4505-03-0-A (CAND-42) | -15.44 |
| **合计低估差额 (`¥3,197.70 → ¥3740.41`)** | **+542.69** |
