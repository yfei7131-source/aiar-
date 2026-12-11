# ZYD HALO SCM-02 IC01-R1-C｜66 行统一 BOM 差异与独立现金对账报告（`ab28e60c` → MASTER `8e0a2cee`）

- **上一轮基准 (`ab28e60c`)**: 64 行，名义现金 ¥3197.70，质量 40.181 g
- **本轮固定 MASTER 输入 (`8e0a2cee`, SHA `668c7639...`)**: 66 行（+2 行 `U5-22B`/`U5-05N` + 10 项核心器件/FPC/价格同步），名义现金 ¥3307.45，质量 40.201 g
- **05_SCM 独立复算结论**：撤销不兼容顶孔 `CAND-01 (MSM261)` 与 F.Cu 超高 `CAND-02 (FS8205A)`、代入 DigiKey 实盘 1+ 单价及嘉立创 0201 强制标准贴片规则后：`R1C-S1` = **¥4083.92**；`R1C-S2B` = **¥3115.90**；`R1C-S2C`（实验室双钢网自装）= **¥2958.20**（PACK-142）/ **¥3033.20**（PACK-149）；`R1C-S2E`（局部 POFV 自装）= **¥3018.20**（PACK-142）/ **¥3093.20**（PACK-149）。

## 1. `ab28e60c` → MASTER `8e0a2cee` 逐行变更（2 行新增 + 10 行修改）

| BOM行 | 变更类型 | 8e0a2cee MPN | 数量 | Master 名义(CNY) | SCM S1 实盘含税(CNY) | 审计结论 |
|---|---|---|---:|---:|---:|---|
| `U5-07B` | MODIFIED | `TI CSD85301Q2` | 4 | ¥29.00 | ¥34.82 | 在产 TI CSD85301Q2；实盘 DigiKey 1+ $0.85 -> ¥34.82 (+¥5.82)；核查底部热焊盘 |
| `U5-14` | MODIFIED | `PUI Audio DMM-4026-B-I2S-R` | 2 | ¥85.20 | ¥107.49 | 在产底孔 DMM-4026-B-I2S-R；实盘 DigiKey 1+ $3.28 -> ¥107.49 (+¥22.29)；核查密封环闭环 |
| `U5-16` | MODIFIED | `GCT USB4505-03-0-A` | 1 | ¥29.49 | ¥29.49 | 已闭环 GCT USB4505-03-0-A + 4xTH 外壳固定脚 + 9.24mm 槽宽 + 3.16mm 高 |
| `U5-22` | MODIFIED | `USBLC6-2SC6` | 2 | ¥14.00 | ¥4.92 | 已同步 |
| `U5-26` | MODIFIED | `NCP15XH103F03RC` | 6 | ¥5.00 | ¥1.64 | 已同步 |
| `U5-27` | MODIFIED | `LP400718 (Public Mold)` | 2 | ¥175.00 | ¥175.00 | 已同步 |
| `U5-29` | MODIFIED | `JLC-CN-2X6L-TH-PLUS-1X4L-PCB3` | 1 | ¥560.00 | ¥560.00 | 已同步 |
| `U5-30` | MODIFIED | `JLC-CN-2L-FPC-0.11MM-RA` | 1 | ¥135.00 | ¥135.00 | 已补齐第 5 片 L_QR_FPC_8P (¥120 -> ¥135) |
| `U5-05B` | MODIFIED | `NTS4101PT1G (alt: DMP2240UW-7; REJECTED: -8V NTS` | 4 | ¥21.30 | ¥21.30 | 已同步 |
| `U5-05J` | MODIFIED | `NST3946DXV6T1G (alt: MMDT3946V-TP 180deg-rot)` | 4 | ¥38.51 | ¥38.50 | 已同步实价 ¥38.51 (备选 180° MMDT3946V-TP 可省 ¥26.22)，UNDER_REWORK 锁死 |
| `U5-05K` | MODIFIED | `RB521CM-30T2R` | 10 | ¥8.19 | ¥8.19 | 已同步 |
| `U5-22B` | ADDED | `TI TPD1E10B06DPYR` | 2 | ¥5.50 | ¥7.85 | 新增 2x TPD1E10B06DPYR 0402 ESD，LCSC 290k+ MOQ20 ¥7.85 |
| `U5-05N` | ADDED | `RC0201FR-07 (1%: 330R/2.2k/10k/15k/19.1k/24k/27k` | 49 | ¥14.50 | ¥17.60 | 新增 49x 0201 (10 个新料盘 MOQ ¥17.60)；F.Cu 0201 达 37 种触发 JLC 标准贴片 |

## 2. MASTER `8e0a2cee` 名义 ¥3,307.45 → SCM `R1C-S1` 独立审计对账桥

| 差额驱动项 | 金额差额 (CNY) |
|---|---:|
| U5-29 Paid Standard TH PCB (8e0a2cee ¥560 -> ¥560) | +0.00 |
| U5-31 Audited 1-Side F.Cu SMT incl. 0201 Extended MPNs (¥300 -> ¥882.80) | +582.80 |
| Overseas DigiKey/Mouser Express Freight (MCP6566/NTS4101/NST3946/USB4505/DMM-4026/CSD85301Q2/T527I107) | +180.00 |
| Newly Added ECO Parts Live MOQ + 13% VAT (¥80.10 -> ¥89.02) | +8.92 |
| U5-30 5-Piece FPC (¥135 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15) | -5.00 |
| Remaining Component Lines Live Re-Pricing + 13% VAT (incl. DMM-4026 ¥107.49 & CSD85301Q2 ¥34.82) | +9.83 |
| **合计低估差额 (`¥3307.37 → ¥4083.92`)** | **+776.55** |
