# ZYD HALO SCM-02 IC01-R1｜统一 BOM 差异与对账报告（R6-R2 → MASTER `284696a2`，63 行 / +36 颗器件）

- **R6-R2 基准** (`366076e0`): 60 行，名义现金 ¥2736.72，质量 40.136 g
- **MASTER IC01 最新 BOM** (`284696a2`, SHA `e2588ed3...`): 63 行（+3 行 / +36 颗器件），名义现金 ¥2766.62（**作废：仍含 U5-29 ¥150**），质量 40.168 g
- **05_SCM IC01-R1 真实审计对账**：`IC01-R1-S1`（付费 6L 通孔 3 款拼板）= **¥3639.66**（低估 **`+¥873.04`**）；推荐可执行路线 `IC01-R1-S2B`（含 0.80 mm 中置 `GCT USB4505-03-0-A`、实价 `onsemi NST3946DXV6T1G` 与无源晶振 `CAND-34`）= **¥2951.27**（PACK-142）/ **¥3026.27**（PACK-149）；双钢网自焊 `IC01-R1-S2C` = **¥2793.57**（PACK-142）/ **¥2868.57**（PACK-149）。

## 1. R6-R2 → MASTER `284696a2` 逐行变更（3 行新增 + 3 行修改）

| BOM行 | 变更类型 | 284696a2 MPN | 数量 | Master 名义(CNY) | SCM S1 实盘含税(CNY) | 审计结论 |
|---|---|---|---:|---:|---:|---|
| `U5-20` | MODIFIED | `OT201640MJBA4SL` | 1 | ¥9.00 | ¥8.19 | P0 阻断: 284696a2 仍为有源 XO OT201640MJBA4SL! S1 按无源 7D040000E01 修正 |
| `U5-29` | MODIFIED | `JLC-CN-6L-TH-STD-PANEL3` | 1 | ¥150.00 | ¥620.00 | P0 失真: BOM CSV 仍为 ¥150; S1 按付费 6L 通孔 ¥620 修正 |
| `U5-05A` | MODIFIED | `MCP6566T-E/LT` | 4 | ¥23.50 | ¥26.22 | UNDER_REWORK 锁死 |
| `U5-05J` | ADDED (+36) | `NST3946DXV6T1G (alt: MMDT3946V-TP 180deg-rot)` | 4 | ¥5.10 | ¥38.50 | 284696a2 锁定 onsemi NST3946DXV6T1G (Pin1=E1 PNP), 实盘 $0.47 -> ¥38.51 (7.5x Master ¥5.10) |
| `U5-05K` | ADDED (+36) | `RB521CM-30T2R` | 8 | ¥11.60 | ¥8.19 | UNDER_REWORK 锁死 |
| `U5-05L` | ADDED (+36) | `RC0201 / GRM0335C1H101JA01D` | 24 | ¥3.00 | ¥6.56 | UNDER_REWORK 锁死 |

## 2. MASTER `284696a2` 名义 ¥2,766.62 → SCM IC01-R1 审计真实含税现金对账桥

| 差额驱动项 | 金额差额 (CNY) |
|---|---:|
| U5-29 Paid 6L Standard TH 3-Design Panel (¥150 invalid -> ¥620 paid) | +470.00 |
| U5-31 IC01 Audited 1-Side SMT + 3 New F.Cu Extended MPNs (¥300 -> ¥490.76) | +190.76 |
| Overseas DigiKey/Mouser Express Freight (MCP6566/NST3946/USB4505/T527I107) | +180.00 |
| 36 Newly Added Parts Live MOQ + 13% VAT incl. real onsemi NST3946DXV6T1G $0.47 (¥19.70 -> ¥53.25) | +33.55 |
| U5-30 5-Piece FPC incl. ME-02 L_QR_FPC_8P (¥120 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15) | +10.00 |
| Existing 56 Component Lines Live Re-Pricing + 13% VAT + Passive XTAL (CAND-34) + GCT USB4505-03-0-A (CAND-42) | -11.27 |
| **合计低估差额 (`¥2,766.62 → ¥3639.66`)** | **+873.04** |
