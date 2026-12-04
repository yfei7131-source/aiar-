# ZYD HALO SCM-02｜增量 BOM 差异报告（R6-R1 → R6-R2 + R3 待决 ECO）

- **R6-R1 基准**：60 行，单套净物料 ¥2065.37，名义现金 ¥2733.22，质量 40.136 g
- **R6-R2 基准**：60 行，单套净物料 ¥2066.35，名义现金 ¥2736.72，质量 40.136 g
- **R6-R1 → R6-R2 净差额**：单套物料 `+¥0.98`，名义现金 `+¥3.50`，质量 `+0.000 g`

## 1. R6-R1 → R6-R2 逐行变更（共 4 行变化，仅 1 行现金变动）

| BOM行 | 变更类型 | R6-R2 MPN | 现金变动(CNY) | SCM-02 真实供应与规格审计结论 |
|---|---|---|---:|---|
| `U5-05A` | 描述/规格更新 | `TLV3201AIDCKR` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05B` | 描述/规格更新 | `DMP2160UW-7` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05D` | 描述/规格更新 | `MMDT3906V-7` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05H` | 描述/规格更新 | `GRM0335C1H470J / 4R7C / GRM0335C1E472JE01 (C0G 4.7nF) / R71A103K` | +3.50 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |

## 2. R3 跨窗口新增待决 ECO（详见 `INCREMENTAL_BOM_R3_ECO.csv`）

| ECO ID | 来源窗口 | 器件/方案 | QTY=1 现金影响(CNY) | 质量影响(g) | 状态 |
|---|---|---|---:|---:|---|
| `ECO-R6R2-02` | 00_MASTER (R6-R2 D08-F) | MCP6566T-E/LT (alt: TLV7041DCKR) | -24.30 | +0.000 | `UNDER_REWORK_PENDING_SNAP1` |
| `ECO-R6R2-03` | 00_MASTER (R6-R2 D08-E) + 05_SCM AUDIT | NTS2101PT1G (-8V Vds WARNING!) vs DMP2045U-7 (SOT-23 1.10mm HEIGHT WARNING!) | +18.03 | +0.000 | `UNDER_REWORK_DATASHEET_WARNING` |
| `ECO-R6R2-04` | 00_MASTER (R6-R2) + 05_SCM AUDIT | NST3906DXV6T1G (onsemi SOT-563, 23.5k DigiKey; AVOID MMDT3906VC-7 5pcs stock) | +18.85 | +0.000 | `UNDER_REWORK_SECOND_SOURCE` |
| `ECO-FW01-01A` | 02_FW (HW-DEP-04 Option A - Recommended) | Dual ESP32-S3 HW I2C0 (PCB1) + I2C1 (Brow FPC -> PCB2) | +0.00 | +0.000 | `CANDIDATE_PENDING_SNAP1` |
| `ECO-FW01-01B` | 02_FW (HW-DEP-04 Option B - Fallback IC) | TI TCA9543APWR (2-Ch I2C Switch, TSSOP-14 / alt PCA9543A) | +18.02 | +0.050 | `CANDIDATE_PENDING_SNAP1` |
| `ECO-FW01-02` | 02_FW (HW-DEP-09) | TI PCA9306DCUR (Dual Bidir 1.8V<->3.3V I2C Translator, VSSOP-8) | +14.76 | +0.020 | `CANDIDATE_PENDING_SNAP1` |
| `ECO-FW01-03` | 02_FW (HW-DEP-01 Optional MCU Upgrade) | ESP32-S3-PICO-1-N8R2 (DigiKey ~620pcs @ $6.25; N8R8 LCSC 0 STOCK!) | +47.84 | +0.000 | `CANDIDATE_PENDING_SNAP1_STOCK_WARN` |
| `ECO-ME01-01` | 04_ME (ME-01 81c947e3) | L_QR_FPC_8P (57.5x4.20x0.18mm 1oz Static Flex PCB2 J_POGO_L -> Left QR) | +15.00 | +0.250 | `CANDIDATE_PENDING_SNAP1` |
| `ECO-ME01-02` | 04_ME (ME-01 Adopted MECH-05) | MECH-05 Hybrid: JLC Black SLA Front + 3201PA-F SLS Temples + Local U1 Ream | -120.00 | +0.000 | `CANDIDATE_ADOPTED_BY_ME01_PENDING_RFQ04` |
| `ECO-ME01-03` | 04_ME (ME-01 Adopted MECH-11) | MECH-11: Off-the-shelf 2x4 1.27mm SMT Pogo + ENIG Target + 2x N52SH Magnets in 3DP Carrier | -54.00 | -0.400 | `CANDIDATE_ADOPTED_BY_ME01_PENDING_RFQ03` |
