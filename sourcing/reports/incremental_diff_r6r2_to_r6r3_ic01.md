# ZYD HALO SCM-02 IC01｜增量 BOM 差异与对账报告（R6-R2 → R6-R3 ECO Staging，+36 颗器件）

- **R6-R2 基准** (`366076e0`): 60 行，名义现金 ¥2736.72，质量 40.136 g
- **R6-R3 ECO Staging** (`79af0b68`): 63 行（+3 行 / +36 颗器件），00_MASTER 名义现金 ¥2766.62（**作废：仍含 U5-29 ¥150**），质量 40.168 g
- **05_SCM IC01 真实审计对账**：`IC01-S1`（付费 6L 通孔 3 款拼板）= **¥3617.96**（00_MASTER 名义口径低估 **`+¥851.34`**）；推荐可执行路线 `IC01-S2B`（付费 `2×6L+1×4L` + 精选核心 SMT + ME-02 零模具）= **¥2902.53**（PACK-142）/ **¥2977.53**（PACK-149）。

## 1. R6-R2 → R6-R3 ECO Staging 逐行变更（3 行新增 + 3 行修改）

| BOM行 | 变更类型 | R6-R3 MPN | 数量 | Master 名义现金(CNY) | SCM IC01 含税实盘现金(CNY) | 审计结论 |
|---|---|---|---:|---:|---:|---|
| `U5-20` | MODIFIED | `OT201640MJBA4SL` | 1 | ¥9.00 | ¥8.19 (`7D040000E01 (LCSC C64897`) | P0 阻断: OT201640MJBA4SL 为有源晶振! S1 已按无源 7D040000E01 修正 |
| `U5-29` | MODIFIED | `JLC-CN-6L-TH-STD-PANEL3` | 1 | ¥150.00 | ¥620.00 (`JLC-CN-6L-TH-STD-PANEL3`) | P0 失真: Master 仍按 ¥150 计价; S1 修正为付费 6L 通孔 ¥620 |
| `U5-05A` | MODIFIED | `MCP6566T-E/LT` | 4 | ¥23.50 | ¥26.22 (`MCP6566T-E/LT`) | UNDER_REWORK 锁死 |
| `U5-05J` | ADDED (+36) | `MMDT3946V-TP` | 4 | ¥5.10 | ¥12.29 (`MMDT3946V-TP`) | UNDER_REWORK 锁死 |
| `U5-05K` | ADDED (+36) | `RB521CM-30T2R` | 8 | ¥11.60 | ¥8.19 (`RB521CM-30T2R`) | UNDER_REWORK 锁死 |
| `U5-05L` | ADDED (+36) | `RC0201 / GRM0335C1H101JA01D` | 24 | ¥3.00 | ¥6.56 (`RC0201 / GRM0335C1H101JA`) | UNDER_REWORK 锁死 |

## 2. 00_MASTER 名义 ¥2,766.62 → 05_SCM 审计真实含税现金对账桥

| 差额驱动项 | 金额差额 (CNY) |
|---|---:|
| U5-29 Paid 6L Standard TH 3-Design Panel (¥150 invalid -> ¥620 paid) | +470.00 |
| U5-31 IC01 Audited 1-Side SMT + 3 New PCB2 F.Cu Extended MPNs (¥300 -> ¥490.76) | +190.76 |
| Overseas DigiKey/Mouser Express Freight (MCP6566/MMDT3946V/T527I107 not on LCSC) | +180.00 |
| U5-30 5-Piece FPC incl. ME-02 L_QR_FPC_8P (¥120 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15) | +10.00 |
| 36 Newly Added Power Parts Live MOQ + 13% VAT vs Master Nominal (U5-05J/K/L: ¥19.70 -> ¥27.04) | +7.34 |
| Existing 56 Component Lines Live Distributor Re-Pricing + 13% VAT + Passive XTAL Fix | -6.76 |
| **合计低估差额 (`¥2,766.62 → ¥3617.96`)** | **+851.34** |
