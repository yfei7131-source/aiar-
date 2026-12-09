# ZYD HALO｜IC01-R1-S-05 Formal RFQ Dispatch Pack (RFQ-01 ~ RFQ-05 + PCB TH Addendum)

> **GOVERNANCE & NON-BINDING NOTICE (`DEC-04`)**
> - **Status**: **`WAIT_SEND`** (0/5 sent externally; Agent environment has zero connected email/vendor plugin accounts via `list_plugin_accounts` and zero verified supplier email contacts on file — zero sends/quotes fabricated).
> - **Scope**: **FORMAL TECHNICAL & PRICE INQUIRY ONLY** (`rfq_authorized: true`, `purchase_authorized: false`).
> - **STRICT PROHIBITIONS**: This dispatch pack is **NOT** a Purchase Order (PO), does **NOT** authorize ordering, payment, prepayment, tooling start, or acceptance of supplier commercial terms.
> - **Redaction**: All personal names, sender emails, phone numbers, and delivery addresses are redacted as `[OWNER_REDACTED_*]` for Owner insertion upon authorized dispatch.

---

## Common Header for All 5 Inquiries

- **Project Reference**: ZYD HALO A0 Engineering Prototype (QTY=1 evaluation; optional QTY=5 pilot reference)
- **Authorized Sender**: `[OWNER_REDACTED_NAME / COMPANY]` (`[OWNER_REDACTED_EMAIL]`)
- **Required Quote Terms**: Itemized CNY unit price, MOQ, 13% China VAT status (含税/不含税), NRE/tooling fee (`0 CNY` public-mold confirmation where applicable), domestic express/hazmat freight, lead time (working days), and quote validity period.
- **Commercial Disclaimer**: *This inquiry is for engineering DFM verification and formal quotation only; it does not constitute a purchase order, payment commitment, or acceptance of commercial terms.*

---

<a id="rfq-01"></a>
## RFQ-01｜Ultra-Narrow HV LiPo Cells (`GRP220535` Priority / `GRP220550` Backup) — **P0 SAFETY & MASS CRITICAL**

- **Target Supplier**: Grepow (格瑞普电池 — Official Sales / FAE)
- **Public Reference**: `https://www.grepow.com/shaped-battery/ultra-narrow-battery.html`
- **BOM Line / Gates**: `U5-28` (`G30`, `G13`, `G14`, `G16`)
- **Requested Sample Qty**:
  - **Priority (`PACK-142`)**: `4 pcs` `GRP220535` (31 mAh, 4.35 V HV, 2C; 2 design + 2 spares)
  - **Backup (`PACK-149`)**: `+2 pcs` `GRP220550` (47 mAh, 4.35 V HV, 2C; optional quotation line)
- **Mandatory Technical & Safety Data Requested (Required to Close M09/T02 & Mass Gate)**:
  1. Signed manufacturer PDF specification sheet for `GRP220535` (and `GRP220550`), explicitly confirming **4.35 V charge voltage** and **2C continuous/pulse discharge rating**.
  2. **Real DCIR (mΩ) vs SOC (100% / 50% / 20% / 5%) & Temperature (`0°C / 25°C / 45°C`)**.
  3. **Transient Pulse SOA Curve (`3–10 ms` and `50–200 ms` peak discharge current & minimum terminal voltage limits)** to verify hardware fast-shed safety margin.
  4. **Folded-PCM Mechanical Envelope**: confirm `GRP220535 <= 39.2(L) × 5.75(W) × 2.50(T) mm` (38.0 mm nom) and `GRP220550 <= 51.5(L) × 5.75(W) × 2.75(T) mm` (50.0 mm nom), plus **weighed bare + PCM mass (g)**.
  5. Confirm **0 CNY public-mold NRE**, exact MOQ, 13% VAT-incl CNY sample price, lead time, and domestic hazardous-goods shipping fee.

---

<a id="rfq-02"></a>
## RFQ-02｜Base 40 mAh Mini LiPo Cell (`LP400718`) — **P0 SAFETY & MASS CRITICAL**

- **Target Supplier**: Shenzhen Domestic Soft-Pack LiPo Factory (e.g., EEMB / DataPower / JHY / verified Shenzhen OEM)
- **Public Reference**: `https://www.li-polymer-battery.com/lp400718-3-7v-40mah-lipo-battery/`
- **BOM Line / Gates**: `U5-27` (`G14`, `G13`, `G16`)
- **Requested Sample Qty**: `5 pcs` (MOQ5 domestic sample lot; 2 design under `PACK-142` / 1 under `PACK-149`)
- **Mandatory Technical & Safety Data Requested**:
  1. Signed manufacturer PDF datasheet for `LP400718` (40 mAh, 3.7 V nom / 4.20 V max, 1C) with folded-PCM mechanical drawing confirming **`L <= 19.5 mm`, `H <= 7.60 mm`, `T <= 4.10 mm`**.
  2. **Real DCIR (mΩ) vs SOC & Temperature (`0°C / 25°C / 45°C`)** AND **`3–10 ms` / `50–200 ms` transient pulse SOA curves** (public catalog only states fresh 1 kHz AC ESR `<200 mΩ`, which is NOT sufficient for transient brownout/safety sign-off).
  3. Internal PCM IC model & OV/UV/OC thresholds (to confirm non-duplication / compatibility with external TI `BQ29700`), plus **actual weighed sample mass (g)** (~0.80 g target).
  4. Shenzhen domestic 13% VAT-incl CNY MOQ5 sample quote & domestic freight (explicitly avoiding overseas `$10/pc + ¥160` hazmat air freight).

---

<a id="rfq-03"></a>
## RFQ-03｜8-Pin Magnetic Quick-Release Pogo Assembly (`MECH-11` Zero-Mold)

- **Target Supplier**: Shenzhen Pogo-Pin OEM (e.g., CFE / Pomagtor / LCSC pogo supplier)
- **BOM Lines / Gates**: `U5-18`, `U5-37` (`G18`, `G09`, `G14`)
- **Requested Sample Qty**: `2 sets` (Glasses L+R + Dual-Slot Dock mating interfaces) + spares
- **Mandatory Technical Specifications**:
  1. Low-profile **`2×4` `1.27 mm` pitch SMT pogo-pin header** + matching **ENIG flat target pad strip** fitting inside `<= 4.80(X) × 5.50(Y) × 6.40(Z) mm` 3DP carrier with `2× N52SH Ø2.0 × 1.5 mm` magnets (zero custom plastic mold NRE).
  2. **Pin 7 (`DET_INT#`) last-mate / first-break recess `0.18 ± 0.05 mm`**, working stroke `0.48 mm`, rated contact resistance **`<= 50 mΩ`**, durability `>= 10,000 cycles`, IPX4 wet-creepage / gold-plating thickness spec.
  3. Exact vendor MPN, STEP 3D model, 13% VAT-incl CNY quote, MOQ, and lead time.

---

<a id="rfq-04"></a>
## RFQ-04｜Zero-Tooling A0 Enclosures (`MECH-05` / `MECH-08`) + **PCB Ordinary TH Capability Addendum**

### Part 4A — 3D Printed Enclosures (`U5-32`, `U5-38`; Gates `G19`, `G34`, `G14`)
- **Target Supplier**: JLC3DP (嘉立创3D打印 — `https://jlc3dp.com/3d-printing-quote`)
- **Requested Qty**: `2 sets` Glasses Shells (`MECH-05` Hybrid: Front Frame JLC Black SLA `±0.15 mm` + Main/Detachable Temples `3201PA-F` PA12 SLS HDT `147°C`) + `1 set` Dual-Slot Dock Shell (`MECH-08` SLA).
- **Mandatory Verification**: Upload frozen SNAP-1-regressed ME-02 STLs for formal DFM clearance (minimum wall `>= 0.90 mm`, main temple inner U1 optical slot `Z = 8.10 ± 0.10 mm`), 13% VAT-incl CNY checkout quote, and lead time.

### Part 4B — PCB Ordinary TH Capability & Pre-EQ Inquiry Addendum (JLCPCB & HQPCB)
- **Target Suppliers**: JLCPCB (嘉立创) & HQPCB (华秋电路 — Domestic Second Source)
- **Scope**: Pre-EQ capability verification (non-binding until `00_MASTER` freezes SNAP-1 Gerbers after `DEC-01` / `32aa4c89` 12-object (3 via + 9 stub) whitelist approval):
  1. **Priority Ordinary TH Spec**: `PCB1 + PCB2` **6-Layer `0.80 mm` FR-4 ENIG** (stamp-hole panelized) + `PCB3` **4-Layer `0.80 mm` FR-4 ENIG**, minimum mechanical via **`0.40 mm` pad / `0.20 mm` drill (`0.10 mm` annular ring)**, `0` BGA via-in-pad, `0` HDI microvias. Confirm zero-EQ manufacturability, `0.80 mm` 6L warpage tolerance, and 5-pc prototype 13% VAT-incl CNY quote (paid tier, no free coupons).
  2. **Conditional Backup Quote (Reference Only)**: Localized IPC-4761 Type VII **POFV (resin plug + copper cap)** on 6L `PCB1+PCB2` ONLY (keeping `PCB3` 4L ordinary TH) — confirm exact special-process surcharge (`+¥60` JLC vs `+¥600–1,000` HQPCB benchmark) and lead-time delta.

---

<a id="rfq-05"></a>
## RFQ-05｜`0712` Ultra-Slim Open-Ear Micro-Box Speakers (`12.0 × 7.0 × <=2.0 mm`)

- **Target Supplier**: Shenzhen Micro-Acoustic Speaker OEM (verified `0712` rectangular micro-box factory)
- **BOM Line / Gates**: `U5-15` (`G04`, `G13`, `G14`)
- **Requested Sample Qty**: `2–4 pcs` (`2` design + up to `2` spares)
- **Mandatory Technical Specifications**:
  1. Rectangular micro-box strictly **`<= 12.0(Y) × 7.0(Z) × 2.00(X) mm`**, **`8 Ω`**, **`0.5 W`** rated (**DO NOT substitute `Ø12 mm` round speakers**).
  2. Signed manufacturer PDF datasheet (impedance curve, SPL frequency response, THD, thickness tolerance), STEP 3D model, weighed sample mass (g), 13% VAT-incl CNY sample quote, MOQ, and lead time.

---

> **IC01-R1-S-05 Sync Note (`2026-12-07`)**: Anchored to `00_MASTER` commit `32aa4c89694ee1cde41ece02cd264523a6ecfe06` (69-line `UPDATED_BOM.csv`, 338 FPs; `PCB3` byte-identical; `PACK-142` priority / `PACK-149` backup). `RFQ-01..05` remain **`WAIT_SEND`** (`0/5` sent, `0/5` replied, `0/5` quotes) pending Owner-authorized dispatch channel & verified vendor contacts.

---

### IC01-R1-S-05 H00-A / H00-B Pre-EQ Addendum (`2026-12-07`, `cd301564`)
- **H00-A Formal Cleanup (`bbb4ee3d`)**: 12 whitelisted copper objects removed (`0` surviving legacy vias); confirm zero-EQ Ordinary TH `0.40/0.20 mm` pricing on `PCB1+PCB2` 6L `0.80 mm` ENIG + `PCB3` 4L `0.80 mm` ENIG.
- **H00-B Isolated Candidate (`U38 TI REF35250YBHR` 4-DSBGA `0.40 mm` pitch, `0.21 mm` NSMD pads)**: Confirm (1) ordinary TH `F.Cu` perimeter fanout without via-in-pad/HDI & `3.5 mil (0.09 mm)` escape trace/mask-dam clearance, AND (2) JLCPCB Selective Core F.Cu SMT + Automated X-Ray Inspection (AXI) quote & report availability (`U38` + `U5-12 BQ27427YZFR`).
- **Dispatch Status**: **`WAIT_SEND`** (`sent=0`, `replied=0`, `quotes=0`, `purchase_authorized=false`).

---

### IC01-R1-S-05 K02-B / K03-D Assembly Pre-EQ Addendum (`2026-12-08`, `1db37ef3`)
- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached prior to Owner authorization.
- **K02-B / K03-D Leadless Core SMT Pre-EQ (JLCPCB)**: Confirm Selective Core F.Cu SMT + Automated X-Ray Inspection (AXI) quote & X-ray report for `U38` (`0.40 mm` 4-DSBGA), `U40` (`0.50 mm` 6-USON), `U39` (`0.65 mm` 6-WSON w/ EPAD), `U5-12` (`0.40 mm` 9-DSBGA), and `U19` (WSON-8) on Ordinary TH 6L `0.80 mm` ENIG (no POFV/HDI).
- **Dispatch Accounting**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = WAIT_SEND`, `purchase_authorized = false`.

---

### IC01-R1-S-05 Fixed Route A / B Pre-EQ Addendum (`2026-12-09`, `4fae4ff9`)
- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.
- **Selective Core AXI SMT vs Full-SMT Extended-Feeder Check (JLCPCB)**: Confirm whether adding N02-C1 + N03 (~12-14 new extended MPNs if factory-placed) stays on Selective Core F.Cu AXI SMT (`+¥77.70` vs Lab) OR triggers `+¥258..¥301` extended-feeder fees under full factory PCBA.
- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.

---

### IC01-R1-S-05 Fixed O04 Option 1 / Option 2 Pre-EQ Addendum (`2026-12-09`, `de4ac840`)
- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.
- **O04 Fine-Pitch Leadless Pre-EQ (JLCPCB)**: Add `2x TI TLV9002IDSGR` (`8-WSON 0.50mm` + EPAD) & `U40 TI TPS3808G12DRVR` (`6-WSON 0.65mm` + EPAD) to Selective Core F.Cu AXI SMT X-ray scope; note `MCP6567T-E/MF` is INVALID/BLOCKED so Option 2 (`4x MCP6566T-E/LT`) is the only orderable comparator SKU pending `00_MASTER` correction.
- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.

---

### IC01-R1-S-05 Fixed R1-P (`13c8d364`) Pre-EQ Addendum (`2026-12-09`)
- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.
- **R1-P Fine-Pitch Leadless Pre-EQ (JLCPCB)**: Confirm 0.40 mm pitch `10-X2QFN` (`TI TLV9002SIRUGR`), `X1-DFN1006-2/3` (`BAS16LP-7`, `MMBT3904LP-7`), `8-WSON` (`TLV9022DSGR`, `OPA2333PIDSGR`), and `6-WSON` (`TPS3808G12DRVR`) Selective Core AXI SMT stencil & X-ray pricing (+¥77.70 baseline).
- **R1-P Supply Watch Items**: Confirm spot availability & MOQ for `TI TPS3808G12DRVR` (~174 DK stock), `Diodes Inc MMBT3904LP-7` (DK/LCSC non-stock risk), and clarify `0201 0.1%` max resistance limit (`<=75-120k`) with `00_MASTER`.
- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.

---

### IC01-R1-S-05 Delta Addendum (`2026-12-09`, `c0c1923b`)
- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.
- **Primary Datasheet Sync**: `BAS16LP-7` confirmed `DS30505 Rev.14-2` (`Pin 1=K, Pin 2=A`, `0.53 mm MAX`); `MMBT3904LP-7` confirmed `DS31835 Rev.7-2` (`0.53 mm MAX`, `0.35 mm` pitch); `BAT54CT-7-F` confirmed `DS30259 Rev.17-2` (`0.90 mm` WC).
- **Distributor Inquiry Addition**: Request spot stock/MOQ/lead-time on `TI TPS3808G12DRVR`, `Diodes MMBT3904LP-7`, and LCSC consolidated reel check on `GRM0335C1H221JA01D`/`GRM0335C1H151JA01D` (potential `-¥11.47` freight-neutral).
- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.

---

### IC01-R1-S-05 System-Level Cost-Down Pre-Inquiry Addendum (`2026-12-09`, `COST_GATE_V2.0`)
- **Zero Private CAD Attached**: Parameter/text inquiry ONLY — NO proprietary PCB/STEP/STL attached.
- **RFQ-01/02 (4-Cell Batteries)**: Request formal sample MOQ=3+3 (2 design + 1 spare each) pricing + mandatory signed DCIR & 3-10ms transient SOA curves.
- **RFQ-03/04/05 (Pogo/3DP/Acoustics)**: Confirm Shenzhen standard 8P magnetic pogo pair, JLC3DP 1-set `3201PA-F` SLS & SLA dock pricing, and standard `12x7x2mm` open-ear micro speakers.
- **PCB/FPC Panel Pre-EQ (JLC China Domestic)**: Request paid 3-in-1 `<=50x50mm` 0.8mm 6L ENIG+POFV AND 4L ENIG panel quotes + `<=10x10cm` 3-in-1 2L FPC quote.
- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.
