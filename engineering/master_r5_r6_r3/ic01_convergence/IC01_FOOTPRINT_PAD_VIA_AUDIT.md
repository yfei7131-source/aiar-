# ZYD HALO｜IC01 跨窗口输入、36 颗新增器件真实封装/焊盘与过孔取证审计

- **任务编号**：`INT-02-CR01-R5-R6-R3-IC01`｜**中央基线锚点**：`81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **执行窗口**：`00_MASTER`（原生 WSL `KiCad 9.0.9 pcbnew` 实测）
- **治理声明**：`NOT FROZEN / NOT FOR FAB`，`pre_snap/` 只读未改，不替代 `01_QA` 独立签认。

## 1. 七窗口远端 Commit 核验（对比 `AGENT_INDEX.json`）

| 窗口 | 角色 | 分支 | `AGENT_INDEX` Commit | 远端当前 Commit | 超前提交 | PR | 状态 |
|---|---|---|---|---|---:|---:|---|
| `00` | MASTER | `agent/master-r5-r6-r3` | `79af0b68` | `79af0b68` | `0` | `#14` | `ECO_STAGED_NOT_SNAP1` |
| `01` | QA | `agent/qa-02` | `90aae2d8` | `90aae2d8` | `0` | `#11` | `PENDING_CROSS_ACCEPTANCE` |
| `02` | FW | `agent/fw-02` | `92207723` | `92207723` | `0` | `#12` | `HOST_TEST_PASS` |
| `03` | SW | `agent/sw-02` | `25aa20bb` | `25aa20bb` | `0` | `#10` | `CONDITIONAL` |
| `04` | ME | `agent/me-02` | `6b171f40` | `6b171f40` | `0` | `#9` | `WAIT_SNAP1` |
| `05` | SCM | `agent/scm-02` | `b3b7db67` | `b3b7db67` | `0` | `#8` | `RFQ_OPEN` |
| `06` | EDA | `agent/eda-03` | `b7574026` | `b7574026` | `0` | `#13` | `V3_PENDING_ADMISSION` |

> **核验结论**：`01`–`06` 窗口目前仍停留在 `AGENT_INDEX.json` 首批提交（`ahead=0`），尚无新推送的 `QA_ADMISSION.json` 或 IC01-1 更新；但首批提交已包含大量可立即消化整改的真实工程输入（`04_ME` 5 项 Pre-SNAP-1 ECO、`02_FW` I2C/BMI270/I2S/四电池映射、`05_SCM` 过孔/器件勘误、`06_EDA` 阻塞图与白名单建议）。

## 2. 36 颗新增器件与 4 颗比较器真实封装/焊盘/极性核查

| 器件组 | 原 R6-R3 暂存封装问题 | IC01 真实 IPC-7351 整改 | 关键原厂手册发现 |
|---|---|---|---|
| **Q_OFF_RB/RR/LB/LR (4 pcs, NEW)** | HALO_R6R2:MMDT3906V_SOT563 (pads 0.24x0.32 @ y=+-0.62 -> 1.56mm span, UNDERSIZED) | HALO_R6R3_REAL:SOT563_NST3946DXV6_IPC (pitch 0.50mm, pads 0.30x0.60 @ y=+-0.65 -> 1.90mm span, H_max=0.55mm) | PINOUT POLARITY TRAP CAUGHT: Diodes Inc MMDT3946 (DS30123) has Pin1/2/6=NPN & Pin4/5/3=PNP, whereas onsemi NST3946DXV6T1G (SOT-563, 23.5k+ DigiKey stock) has Pin1/2/6=PNP & Pin4/5/3=NPN (180-deg rotated!). IC01 locks primary MPN = onsemi NST3946DXV6T1G with explicit Pin1=E_PNP(VSYS), 2=B_PNP(N_BP), 3=C_NPN(N_CN), 4=E_NPN(GND), 5=B_NPN(N_BN), 6=C_PNP(N_QPC). Using Diodes/MCC MMDT3946V requires 180-deg rotation in PnP BOM! |
| **D_PD_*, D_BEN_* (8 pcs, NEW)** | HALO_R6R2:DIODE_SOD923_VMN2M (pads 0.40x0.46 @ x=+-0.35 -> 1.10mm span, slightly tight) | HALO_R6R3_REAL:SOD923_VMN2M_ROHM_IPC (pads 0.45x0.60 @ x=+-0.425 -> 1.30mm span, inner gap 0.40mm, H_max=0.40mm) | ROHM RB521CM-30T2R (VMN2M / SOD-923, 1.0x0.6x0.4mm, 30V/100mA Schottky, active & stocked). Pin 1=Anode, Pin 2=Cathode (band). |
| **R_PU/R_BEN/R_CP/R_EBP/R_PCOL/C_BN x4 (24 pcs 0201, NEW)** | HALO_R6R2:PASSIVE_0201 (pads 0.32x0.26 @ y=+-0.25 -> 0.76mm span) | HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC (pads 0.32x0.30 @ y=+-0.28 -> 0.86mm span, inner gap 0.26mm, H_max=0.33mm <= ECO-ME-05) | All 24 passives are 0201 (0603 metric, >=01005 floor, ZERO 008004); C_BN = 100pF C0G/NP0 0201 (H<=0.33mm). |
| **U15/U18/U31/U34 Comparators (4 pcs, REPLACED TLV3201 -> MCP6566T-E/LT)** | HALO_R6R2:TLV3201AIDCKR_SC70_5 (pads 0.22x0.30 @ y=+-0.75 -> 1.80mm span, UNDERSIZED vs 2.10-2.40mm SC70-5 leads!) | Documented for mandatory pre-fab IPC upgrade (0.40x0.65 @ y=+-0.925 -> 2.50mm span, pitch 0.65mm, H_max=1.00mm <= ECO-ME-05); preserved on legacy pads in staging to avoid breaking untouched legacy routes until SNAP-1 footprint freeze | Microchip DS22143 confirmed 100% pin-for-pin drop-in: 1=OUT(OD), 2=VSS, 3=+IN, 4=-IN, 5=VDD. Second-source TI TLV7041DCKR (3us t_PD) audited in ngspice TB6 vs MCP6566 (47ns t_PD). |

## 3. 存量三板过孔与焊盘内过孔（Via-in-Pad）原生字节复核（100% 复现 `05_SCM` 审计）

| 板卡 | 封装数 | SMD 焊盘数 | 总过孔 | 过孔规格与环宽 | 钻孔落入 SMD 焊盘 | 焊环触及 SMD 焊盘 |
|---|---:|---:|---:|---|---:|---:|
| `PCB1` | 97 | 421 | 127 | `pad=0.35mm/drill=0.2mm/annular=0.075mm` | **43 (33.9%)** | 47 |
| `PCB2_A` | 86 | 297 | 113 | `pad=0.35mm/drill=0.2mm/annular=0.075mm` | **39 (34.5%)** | 45 |
| `PCB3` | 7 | 63 | 27 | `pad=0.35mm/drill=0.2mm/annular=0.075mm` | **9 (33.3%)** | 9 |
| **合计** | **190** | **781** | **267** | **100% `0.35/0.20 mm` (AR=`0.075 mm`)** | **91 (34.1%)** | **101** |

## 4. 关键跨窗口工程硬伤与裁定摘要

- **`J_USB (PCB3)` (`P0_PRE_SNAP1_RECONCILIATION`)**：CRITICAL MPN vs MECHANICAL MISMATCH: BOM lists GCT USB4110-GF-A, which official GCT datasheet confirms is a TOP-MOUNT SMT receptacle (NOT mid-mount!). ME-02 ECO-ME-02 requires a mid-mount 16-pin receptacle sitting in a 9.10x4.65mm U-slot on 0.80mm PCB3. GCT's real 16-pin mid-mount series are USB4505-GF-A (1.00mm offset) / USB4510-GF-A (1.60mm offset). → **IC01 处置**：Cut exact ECO-ME-02 9.10x4.65mm (R=0.30mm) U-slot into PCB3 Edge.Cuts, replaced synthetic 4-sided placeholder with real rear-row 16-pin mid-mount footprint seated at J_USB (9.35, 5.30) with all 16 SMT pads on solid FR-4 above y=2.75mm, and flagged USB4110 -> USB4505/4510 MPN confirmation to 04_ME & 05_SCM before SNAP-1.
- **`Q_REV_RB/RR/LB/LR (U5-05B)` (`P0_PRE_SNAP1_DECISION`)**：CRITICAL 05_SCM DATASHEET CATCH CONFIRMED: DMP2160UW-7 is NRND; R6-R2 candidate NTS2101PT1G is V(BR)DSS=-8.0V (NOT -20V); DMP2045U-7 is SOT-23 1.10mm (violates ME 0.95mm cap). Active -20V SOT-323 candidate DMP2240UW-7 (200mOhm max @ -2.5V, body 0.90-1.00mm) and NTS2101PT1G (-8V, 120mOhm) both natively simulated in IC01 ngspice suite. → **IC01 处置**：Verified worst-case |V_DS|/|V_GS| and TB5 low-SOC voltage drop in native ngspice 42; require 04_ME height sign-off on SOT-323 1.00-1.10mm max vs 0.95mm nominal OR 00/05 approval of -8V NTS2101PT1G derating.
- **`U1 (ESP32-S3FH4R2), U6/U21 (BQ27427), U3 (BMI270), J_TAIL_1/3 (DF40C-10P)` (`P0_BLOCKER_BEFORE_FAB`)**：Legacy PRE-SNAP footprints use synthetic 4-sided QFN-like placeholder pad numbering/geometry (U1 lacks EPAD Pin 57 & uses logical pad numbers; BQ27427 is perimeter-9 instead of 3x3 DSBGA; DF40C-10P is 4-sided instead of 2x5 0.4mm dual-row; BMI270 uses logical pins 1=VDDIO,2=SDA,3=SCL,7=GND instead of Bosch LGA-14 physical 1=SDO,5=VDDIO,6=GNDIO,7=GND,8=VDD,12=CSB,13=SCx,14=SDx). → **IC01 处置**：Explicitly held as HARD BLOCKER before INT-03 fab release (G01/G31). In IC01 staging, U3 pin 1 (VDDIO) fixed 1V8->3V3 and logical CSB/SDO documented in HARDWARE_INTERFACE.json; full vendor physical footprint swap requires coordinated re-layout with 06_EDA.
- **`PCB1 U1 North Shift Proposal (06_EDA)` (`P1_EDA_WHITELIST_RULING`)**：GEOMETRIC DISPROOF OF U1 Y-SHIFT: Native pcbnew audit proves U1 is ALREADY centered at Y=3.900mm (7.80mm board), with top pads at Y=0.420mm and bottom pads at Y=7.380mm (pad bbox Y=0.175..7.625mm). Shifting U1 north by 0.35mm would move U1 top edge to Y=-0.175mm (OUTSIDE PCB1!). → **IC01 处置**：Rejected U1 Y-shift as geometrically impossible; ENDORSED 06_EDA's 4 localized whitelist groups (WL-PCB1-01 RF_50OHM reroute off Y=7.00mm, WL-PCB1-02 B.Cu 1V8/3V3 shift, WL-PCB1-03 In1.Cu CAM_VSYNC/I2C_SCL, WL-PCB2-01 In2.Cu CSA_IN_LR/V5_POGO_L) as pre-SNAP-1 candidate whitelist pending 01_QA HALO v3 admission + central approval.
- **`PCB1/2/3 Legacy Vias (267 total)` (`P0_PROCESS_DECISION`)**：100% independently confirmed 05_SCM byte audit: 267 legacy vias are ALL 0.35/0.20mm (annular ring 0.075mm < 0.10mm JLC/Huaqiu standard no-waiver floor) and 91/267 (34.1%) have drill holes INSIDE SMD pads (101 touch SMD pads). → **IC01 处置**：Maintained R3 default 6L standard through-hole policy (0.20/0.40mm, no unapproved POFV/HDI); logged mandatory via-in-pad dog-bone fanout vs paid-POFV (¥680 JLC) decision + PCB3 4L split proposal (saves ¥300-350) for central approval before SNAP-1.
