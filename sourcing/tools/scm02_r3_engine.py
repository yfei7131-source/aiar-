#!/usr/bin/env python3
"""
ZYD HALO SCM-02 (R5-R6-R3 + IC01-R1) — Unified BOM Reconciliation, 6L Through-Hole/POFV/HDI
Process Evaluation & True QTY=1 Tax-Included Cash Cost Engine.

Anchors strictly to:
  - Central main: 72420069cd2ab8ac27e9b2ac2e45d0053932aa71
  - 00_MASTER IC01-R1 BOM: 284696a2eaba8f5ec571d78a3637cde177cfd4d5 (63 lines, SHA e2588ed3...)
  - Prior R6-R2 BOM (60 lines, SHA 896fd37c...) & 79af0b68 BOM (63 lines, SHA 409970c7...)
  - Inherited SCM-01 verified catalog & governance (0bb61a03...)

Exports deterministically (strict LF):
  - sourcing/QTY1_CASH_COST.csv           (IC01-R1 authoritative 63-line cash breakdown on 284696a2)
  - sourcing/QTY1_CASH_BREAKDOWN_R3.csv   (synced mirror for backward tool continuity)
  - sourcing/BOM_RECONCILIATION.csv       (63-line item-by-item R6-R2 / 79af0b68 / 284696a2 audit)
  - sourcing/INCREMENTAL_BOM_R3_ECO.csv   (incremental ECO register)
  - sourcing/reports/scm02_r3_scenarios_summary.json
  - sourcing/reports/incremental_diff_r6r1_to_r6r2.md
  - sourcing/reports/incremental_diff_r6r2_to_r6r3_ic01.md
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

SOURCING_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SOURCING_DIR / "data"
REPORTS_DIR = SOURCING_DIR / "reports"

sys.path.insert(0, str(SOURCING_DIR))
from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    ScenarioConfig,
    evaluate_reference_baseline,
    evaluate_scenario,
    load_bom_csv,
    load_json,
)


@dataclass
class R3ScenarioSpec:
    scenario_id: str
    name: str
    description: str
    r3_pcb_profile: str
    assembly_profile: str
    price_mode: str = "catalog_live"
    apply_candidates: List[str] = field(default_factory=list)
    apply_eco_ids: List[str] = field(default_factory=list)
    apply_worst_case_rfq: bool = False
    domestic_freight_consolidated: bool = False
    reserve_override_cny: Optional[float] = None
    build_sets: int = 1
    pack_variant: str = "PACK-142"
    formal_quote_pct_note: str = "0.0% formal vendor quotes (5/5 RFQs OPEN)"


def _write_lf(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))


def build_r3_merged_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Upgrade SCM-01 live catalog with verified R6-R2 U5-05H C0G 4.7nF delta (keeping UNDER_REWORK lock)."""
    cat = json.loads(json.dumps(base_catalog))
    cat["metadata"]["catalog_version"] = "2026-12-04-scm02-r3"
    u05h = cat["baseline_items"]["U5-05H"]
    u05h["mpn"] = "GRM0335C1H470J / 4R7C / GRM0335C1E472JE01 (C0G 4.7nF) / R71A103K"
    u05h["public_price_usd"] = 0.0092
    u05h["notes"] = "R6-R2 PZ3-opt C0G/NP0 4.7nF upgrade (+¥3.50 MOQ cash); remains UNDER_REWORK locked."
    cat["baseline_items"]["U5-05B"]["lifecycle_status"] = "NRND_DIGIKEY_NOT_LCSC"
    return cat


def build_ic01_r6r3_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Build IC01-R1 audited catalog anchored to 00_MASTER @ 284696a2 (63 lines, +36 components)."""
    cat = build_r3_merged_catalog(base_catalog)
    cat["metadata"]["catalog_version"] = "2026-12-05-scm02-ic01-r1-284696a2"

    # ECO-01: U5-05A MCP6566T-E/LT (47ns open-drain SC70-5 locked by Master ngspice TB6)
    cat["baseline_items"]["U5-05A"].update({
        "mpn": "MCP6566T-E/LT",
        "package": "SC70-5 (2.0x1.25x1.00mm)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_DIGIKEY_NOT_LCSC",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "NOT_STOCKED",
        "public_price_usd": 0.64,
        "vat_included": False,
        "stock_qty": 56400,
        "moq_verified": 5,
        "attrition_qty": 1,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "B.Cu",
        "notes": "R6-R3 ECO-01 locked open-drain comparator (TLV7041 rejected by Master TB6); DigiKey 56k+ @ $0.56-$0.64; NOT on LCSC; UNDER_REWORK locked.",
    })

    # ECO-05: U5-20 still OT201640MJBA4SL in 284696a2 (P0 BLOCKER: ACTIVE CMOS XO, NOT PASSIVE XTAL!)
    cat["baseline_items"]["U5-20"].update({
        "mpn": "OT201640MJBA4SL",
        "package": "SMD2016-4P (2.0x1.6x0.80mm ACTIVE XO!)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "DEFECT_ACTIVE_XO_NOT_PASSIVE_XTAL",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "C669085",
        "public_price_usd": 0.32,
        "vat_included": False,
        "stock_qty": 2500,
        "moq_verified": 5,
        "attrition_qty": 1,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu",
        "notes": "P0 DOA BLOCKER STILL PRESENT IN 284696a2: OT201640MJBA4SL (LCSC C669085, YXC YSO110TR) is an ACTIVE CMOS oscillator requiring VDD on Pin 4! Must replace with CAND-34 (7D040000E01) or CAND-35 (Epson FA-128).",
    })

    # ECO-01 NEW LINE 1 (+4 pcs): U5-05J updated in 284696a2 to onsemi NST3946DXV6T1G!
    cat["baseline_items"]["U5-05J"] = {
        "mpn": "NST3946DXV6T1G",
        "package": "SOT-563 (1.60x1.60x0.55mm)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_DIGIKEY_MOUSER_STOCK_FLUCTUATES",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "NOT_STOCKED",
        "public_price_usd": 0.47,
        "vat_included": False,
        "stock_qty": 500,
        "moq_verified": 10,
        "attrition_qty": 2,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "B.Cu+F.Cu",
        "source_url": "https://www.digikey.com/",
        "notes": "284696a2 primary MPN: onsemi NST3946DXV6T1G (Pin1=E1 PNP,2=B1,3=C2 NPN,4=E2,5=B2,6=C1; real DigiKey/Mouser cut-tape ~$0.47 ex-VAT -> ¥38.51 MOQ10 vs Master ¥5.10!). Master confused 23.5k stock w/ dual-PNP NST3906DXV6T1G; alt MMDT3946V-TP requires 180-deg PnP rotation. UNDER_REWORK locked.",
    }

    # ECO-01 NEW LINE 2 (+8 pcs): U5-05K RB521CM-30T2R (ROHM VMN2M / SOD-923)
    cat["baseline_items"]["U5-05K"] = {
        "mpn": "RB521CM-30T2R",
        "package": "VMN2M / SOD-923 (1.00x0.60x0.40mm)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "C236125",
        "public_price_usd": 0.05,
        "vat_included": False,
        "stock_qty": 20000,
        "moq_verified": 20,
        "attrition_qty": 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "B.Cu+F.Cu",
        "source_url": "https://www.lcsc.com/product-detail/C236125.html",
        "notes": "284696a2 IPC footprint verified (0.45x0.60 @ +/-0.425mm, 0.40mm gap). LCSC C236125 20k+ stock ($0.01-$0.05) & DigiKey ($0.34 1+). UNDER_REWORK locked.",
    }

    # ECO-01 NEW LINE 3 (+24 pcs across 6 values / 4 new MPN reels): U5-05L
    cat["baseline_items"]["U5-05L"] = {
        "mpn": "RC0201 / GRM0335C1H101JA01D",
        "package": "0201 (0.60x0.30x0.33mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "LCSC_STOCKED",
        "public_price_usd": 0.004,
        "vat_included": False,
        "stock_qty": 448000,
        "moq_verified": 200,
        "attrition_qty": 24,
        "smt_library_tier": "EXTENDED",
        "board_side": "B.Cu+F.Cu",
        "source_url": "https://www.lcsc.com/",
        "notes": "284696a2 IPC footprint & 0.35mm rail clearance verified (36/36 rail_0p35mm_safe=True). 4 new unique MPN reels (22k, 100pF C0G, 1.0k, 330R). UNDER_REWORK locked.",
    }

    # IC01 / IC01-R1 verified candidate alternatives
    cat["candidate_alternatives"]["CAND-34"] = {
        "replaces_bom_id": "U5-20",
        "mpn": "7D040000E01 (LCSC C648970, Passive 40MHz +/-10ppm 7.5pF 2016 XTAL)",
        "package": "SMD2016-4P (2.0x1.6x0.55mm)",
        "applies_to_under_rework": False,
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.20,
        "vat_included": False,
        "moq_verified": 5,
        "attrition_qty": 1,
        "notes": "Verified true PASSIVE 40MHz +/-10ppm 2016 crystal on LCSC C648970 fixing active XO OT201640MJBA4SL.",
    }
    cat["candidate_alternatives"]["CAND-35"] = {
        "replaces_bom_id": "U5-20",
        "mpn": "FA-128 40.0000MF10Z-K3 (Epson Passive 40MHz +/-10ppm 10pF 2016 XTAL)",
        "package": "SMD2016-4P (2.0x1.6x0.50mm)",
        "applies_to_under_rework": False,
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.45,
        "vat_included": False,
        "moq_verified": 5,
        "attrition_qty": 1,
        "notes": "Tier-1 Epson passive 40MHz +/-10ppm 2016 crystal (DigiKey SER3753TR-ND, 30,000+ stock).",
    }
    cat["candidate_alternatives"]["CAND-41"] = {
        "replaces_bom_id": "U5-05B",
        "mpn": "DMP2240UW-7 (Diodes Active -20V/-1.5A SOT-323 0.90-1.10mm)",
        "package": "SOT-323 (2.0x2.1x1.10mm MAX)",
        "applies_to_under_rework": True,
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.79,
        "vat_included": False,
        "moq_verified": 10,
        "attrition_qty": 2,
        "notes": "Master 284696a2 SPICE-verified active -20V SOT-323 (DigiKey 10k+ & LCSC stocked); requires 04_ME height sign-off for 1.00-1.10mm max vs 0.95mm Z2 cap.",
    }
    cat["candidate_alternatives"]["CAND-42"] = {
        "replaces_bom_id": "U5-16",
        "mpn": "GCT USB4505-03-0-A (True 0.80mm PCB Mid-Mount 1.0mm Offset 16P USB-C)",
        "package": "Mid-Mount 16P SMT + TH Shell Stakes (0.80mm PCB, 1.0mm offset)",
        "applies_to_under_rework": False,
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.72,
        "vat_included": False,
        "moq_verified": 5,
        "attrition_qty": 1,
        "notes": "Exact GCT ordering MPN for 0.80mm PCB3 mid-mount U-slot (DigiKey 27k+ @ $0.72, LCSC alt); replaces top-mount USB4110-GF-A; REQUIRES TH shell retention stakes in KiCad footprint!",
    }
    cat["candidate_alternatives"]["CAND-43"] = {
        "replaces_bom_id": "U5-07B",
        "mpn": "TI CSD85301Q2 (Dual N-MOSFET WSON-6 2.0x2.0x0.55mm)",
        "package": "WSON-6 (2.0x2.0x0.55mm MAX)",
        "applies_to_under_rework": False,
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.65,
        "vat_included": False,
        "moq_verified": 5,
        "attrition_qty": 1,
        "notes": "Ultra-thin 0.55mm alternative to 0-stock CSD85302L when SOT-23-6 FS8205A (1.10mm) exceeds PCB1 F.Cu 1.05mm cap.",
    }
    return cat


def build_ic01_r1b_ab28e60c_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Build authoritative IC01-R1-B catalog anchored strictly to 00_MASTER @ ab28e60c (64 lines, 263 FPs)."""
    cat = build_ic01_r6r3_catalog(base_catalog)
    cat["metadata"]["catalog_version"] = "2026-12-05-scm02-ic01-r1b-ab28e60c"

    # ECO-R1-06 FIXED in ab28e60c: U5-20 replaced active XO with true passive 7D040000E01 (LCSC C648970)
    cat["baseline_items"]["U5-20"].update({
        "mpn": "7D040000E01",
        "package": "SMD2016-4P CCW IPC (2.0x1.6x0.55mm)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "C648970",
        "public_price_usd": 0.20,
        "vat_included": False,
        "stock_qty": 45000,
        "moq_verified": 5,
        "attrition_qty": 1,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu",
        "notes": "RESOLVED in ab28e60c ECO-R1-06: true passive 40MHz +/-10ppm 7.5pF 2016 crystal (LCSC C648970, MOQ5 ¥8.19) with IPC CCW 0.75x0.65mm pads.",
    })

    # ECO-R1-07 FIXED in ab28e60c: U5-05B upgraded NRND DMP2160UW-7 -> active -20V/83mOhm/0.90mm onsemi NTS4101PT1G
    cat["baseline_items"]["U5-05B"].update({
        "mpn": "NTS4101PT1G",
        "package": "SC70-3 / SOT-323 (2.0x1.25x0.90mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_DIGIKEY_NOT_LCSC",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "NOT_STOCKED",
        "public_price_usd": 0.26,
        "vat_included": False,
        "stock_qty": 32000,
        "moq_verified": 10,
        "attrition_qty": 2,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "F.Cu+B.Cu",
        "notes": "RESOLVED in ab28e60c ECO-R1-07: active -20V/-1.37A 83mOhm 0.90mm <= 0.95mm (ngspice TB5 +1.06mV better; DigiKey $0.26 MOQ10 = ¥21.30); IPC SOT-323 pads verified; UNDER_REWORK locked.",
    })

    # ECO-R1-03 updated U5-05K qty 8 -> 10 (+2x D_WET_L/R); still fits inside MOQ20 (¥8.19)
    cat["baseline_items"]["U5-05K"]["notes"] = (
        "ab28e60c qty 8->10 (+2x D_WET_L/R on PCB1/PCB3 B.Cu); fits inside existing MOQ20 (¥8.19, LCSC C236125 20k+); IPC SOD-923 pads verified; UNDER_REWORK locked."
    )

    # ECO-R1-02..05 NEW 64th BOM LINE: U5-05M (+31x 0201 FW-02 passives across 7 values, 4 new reels)
    cat["baseline_items"]["U5-05M"] = {
        "mpn": "RC0201 (2.2k/4.7k/10k/100k/1M) + GRM033R61A104KE15D (100nF) + GRM033R60J105ME01D (1uF)",
        "package": "0201 IPC (0.60x0.30x0.33mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "LCSC_STOCKED",
        "public_price_usd": 0.0042,
        "vat_included": False,
        "stock_qty": 500000,
        "moq_verified": 300,
        "attrition_qty": 30,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu+B.Cu",
        "source_url": "https://www.lcsc.com/",
        "notes": "NEW in ab28e60c (+31x 0201 for FW02-F2..F5, 4-cell ADC1, Skin NTC PU, EN_RST RC; 31/31 rail_0p35mm_safe=True). Adds 4 new F.Cu 0201 MPNs (2.2k/10k/1M/1uF -> triggers Standard PCBA / +¥80 JLC feeder fees unless moved to manual B.Cu stencil). UNDER_REWORK locked pending 02_FW sign-off.",
    }
    return cat


def build_ic01_r1c_8e0a2cee_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Build authoritative IC01-R1-C catalog anchored strictly to 00_MASTER @ 8e0a2cee (66 lines, 314 FPs)."""
    cat = build_ic01_r1b_ab28e60c_catalog(base_catalog)
    cat["metadata"]["catalog_version"] = "2026-12-05-scm02-ic01-r1c-8e0a2cee"

    # U5-07B RESOLVED: 0-stock CSD85302L -> Active TI CSD85301Q2 (DigiKey 50k+ @ $0.85 cut-tape -> MOQ5 ¥34.82 vs Master ¥29.00)
    cat["baseline_items"]["U5-07B"].update({
        "mpn": "CSD85301Q2",
        "package": "WSON-6 DLV (2.00x2.00x0.55mm)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "ACTIVE_DIGIKEY_MOUSER",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "FLUCTUATING",
        "public_price_usd": 0.85,
        "vat_included": False,
        "stock_qty": 50000,
        "moq_verified": 5,
        "attrition_qty": 1,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "F.Cu",
        "notes": "RESOLVED in 8e0a2cee replacing 0-stock CSD85302L; DigiKey 50k+ @ $0.85 (MOQ5 ¥34.82 vs Master ¥29.00). Dual independent 20V/5A N-MOS wired common-drain externally; verify TI DLV0006A exposed drain thermal pad before SNAP-1. CAND-02 FS8205A (1.10mm) CANNOT fit PCB1 F.Cu (1.05mm cap).",
    })

    # U5-14 RESOLVED EOL: ICS-43434 -> Active Bottom-Port PUI Audio DMM-4026-B-I2S-R (DigiKey 25k+ @ $3.28 1+ -> MOQ4 ¥107.49 vs Master ¥85.20!)
    cat["baseline_items"]["U5-14"].update({
        "mpn": "DMM-4026-B-I2S-R",
        "package": "LGA-7 Bottom-Port (4.00x3.00x1.00mm <=1.05mm)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "ACTIVE_DIGIKEY_MOUSER",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "NOT_STOCKED",
        "public_price_usd": 3.28,
        "vat_included": False,
        "stock_qty": 25000,
        "moq_verified": 4,
        "attrition_qty": 2,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "F.Cu",
        "notes": "RESOLVED EOL ICS-43434 & REJECTED top-port 1.25mm MSM261S4030H0R (CAND-01 WITHDRAWN!). DigiKey 25k+ active @ $3.28 (1-9 cut-tape -> MOQ4 ¥107.49 vs Master $2.60 ¥85.20; $2.50 requires 10+ = ¥204.81). Verify closed annular acoustic seal ring & PUI Audio PDF pinout before SNAP-1.",
    })

    # U5-16 RESOLVED P0: GCT USB4505-03-0-A locked in BOM & 4x TH shell stakes + 9.24mm U-slot + 3.16mm height verified!
    cat["baseline_items"]["U5-16"].update({
        "mpn": "USB4505-03-0-A",
        "package": "Mid-Mount 16P USB-C + 4x Oval TH Stakes (0.80mm PCB, 1.0mm offset, H=3.16mm)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "ACTIVE_DIGIKEY_LCSC",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "lcsc_code": "ALT_STOCKED",
        "public_price_usd": 0.72,
        "vat_included": False,
        "stock_qty": 27000,
        "moq_verified": 5,
        "attrition_qty": 1,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "F.Cu+TH",
        "notes": "RESOLVED in 8e0a2cee: BOM updated to GCT USB4505-03-0-A (DigiKey 27k+ @ $0.72 MOQ5 = ¥29.49); 4x oval TH shell stakes (S1..S4, 0.40x0.95mm drill) + 9.24mm cutout + 3.16mm shell height verified.",
    })

    # U5-22B NEW 65th BOM LINE: 2x TI TPD1E10B06DPYR (0402/X1SON-2 ESD on PCB3 DET_R_REM & WET_PAD_R)
    cat["baseline_items"]["U5-22B"] = {
        "mpn": "TPD1E10B06DPYR",
        "package": "X1SON-2 / 0402 DPY (1.00x0.60x0.50mm)",
        "engineering_status": "CANDIDATE",
        "lifecycle_status": "ACTIVE_LCSC_DIGIKEY",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "LCSC_290K",
        "public_price_usd": 0.0479,
        "vat_included": False,
        "stock_qty": 290000,
        "moq_verified": 20,
        "attrition_qty": 4,
        "smt_library_tier": "EXTENDED",
        "board_side": "B.Cu",
        "source_url": "https://www.lcsc.com/",
        "notes": "NEW 65th line in 8e0a2cee (PCB3 B.Cu D3_DET & D3_WET): LCSC 290k+ stock @ $0.0479 MOQ20 = ¥7.85 tax-incl (Master ¥5.50; DigiKey 1+ $0.40).",
    }

    # U5-05N NEW 66th BOM LINE: +49x 0201 mandatory real-pinout peripherals (10 new 1%/C0G/MLCC reels)
    cat["baseline_items"]["U5-05N"] = {
        "mpn": "RC0201FR-07 (1%: 12 vals) + GRM0335C1H100J (10pF C0G) + GRM033R6 (10nF/100nF/0.47uF/1uF)",
        "package": "0201 IPC (0.60x0.30x0.33mm MAX; 0x 01005, 0x 008004 on boards)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "lcsc_code": "LCSC_STOCKED",
        "public_price_usd": 0.00537,
        "vat_included": False,
        "stock_qty": 500000,
        "moq_verified": 400,
        "attrition_qty": 49,
        "smt_library_tier": "EXTENDED",
        "board_side": "F.Cu+B.Cu",
        "source_url": "https://www.lcsc.com/",
        "notes": "NEW 66th line in 8e0a2cee (+49x 0201 mandatory real-pinout peripherals; 10 brand-new precision 1%/C0G/MLCC reels -> live LCSC MOQ ¥17.60 vs Master ¥14.50). Pushes F.Cu 0201 to 91 pcs / 37 unique values -> forces JLCPCB Standard PCBA (¥882.80) in S1! UNDER_REWORK locked.",
    }
    return cat


def build_r3_mfg_profiles(base_mfg: Dict[str, Any], r3_mfg: Dict[str, Any]) -> Dict[str, Any]:
    merged = json.loads(json.dumps(base_mfg))
    for k, v in r3_mfg["pcb_fpc_profiles_r3"].items():
        merged["pcb_fpc_profiles"][k] = {
            "pcb_6l_0p8mm_cny": float(v["pcb_rigid_cny"]),
            "fpc_2l_0p11mm_cny": float(v["fpc_flex_cny"]),
            "dock_2l_pcb_cny": float(v["dock_2l_pcb_cny"]),
            "note": v["label"],
        }
    for k, v in r3_mfg.get("assembly_profiles_ic01", {}).items():
        merged["assembly_profiles"][k] = v
    return merged


def evaluate_r3_scenario(
    bom_rows: List[Dict[str, str]],
    catalog: Dict[str, Any],
    mfg_merged: Dict[str, Any],
    r3_mfg: Dict[str, Any],
    eco_data: Dict[str, Any],
    spec: R3ScenarioSpec,
    is_r6r3_bom: bool = False,
) -> Dict[str, Any]:
    sc = ScenarioConfig(
        scenario_id=spec.scenario_id,
        name=spec.name,
        description=spec.description,
        price_mode=spec.price_mode,
        assembly_profile=spec.assembly_profile,
        pcb_fpc_profile=spec.r3_pcb_profile,
        apply_candidates=list(spec.apply_candidates),
        allow_post_rework_simulation=False,
        apply_worst_case_rfq=spec.apply_worst_case_rfq,
        domestic_freight_consolidated=spec.domestic_freight_consolidated,
        reserve_override_cny=spec.reserve_override_cny,
        build_sets=spec.build_sets,
        include_overseas_freight_logic=(spec.price_mode != "reference"),
        pack_variant=spec.pack_variant,
    )
    res = evaluate_scenario(bom_rows, catalog, mfg_merged, sc)

    eco_map = {e["eco_id"]: e for e in eco_data["eco_items"]}
    eco_cash_delta = 0.0
    eco_mass_delta = 0.0
    applied_ecos: List[Dict[str, Any]] = []
    applied_flag_key = "applied_in_r6r3_csv" if is_r6r3_bom else "applied_in_r6r2_csv"
    for eid in spec.apply_eco_ids:
        e = eco_map[eid]
        if e.get(applied_flag_key, False):
            continue
        dc = float(e["qty1_cash_delta_cny"])
        dm = float(e["mass_delta_g"])
        eco_cash_delta += dc
        eco_mass_delta += dm
        applied_ecos.append({
            "eco_id": eid,
            "mpn": e["mpn"],
            "cash_delta_cny": dc,
            "mass_delta_g": dm,
            "price_type": e["price_type"],
        })
        pt = e["price_type"]
        if pt in res["by_price_type_cny"]:
            res["by_price_type_cny"][pt] = round(res["by_price_type_cny"][pt] + dc, 2)

    tot = res["totals"]
    grand = round(tot["grand_total_cash_cny"] + eco_cash_delta, 2)
    per_set = round(grand / spec.build_sets, 2)
    mass_g = round(tot["total_mass_g"] + eco_mass_delta, 3)

    tot["eco_incremental_cash_cny"] = round(eco_cash_delta, 2)
    tot["eco_incremental_mass_g"] = round(eco_mass_delta, 3)
    tot["grand_total_cash_cny"] = grand
    tot["per_set_cash_cny"] = per_set
    tot["total_mass_g"] = mass_g
    tot["under_3000_cap"] = per_set <= 3000.0
    tot["headroom_vs_3000_cny"] = round(3000.0 - per_set, 2)
    tot["gap_vs_2000_target_cny"] = round(per_set - 2000.0, 2)
    tot["reached_2000_target"] = per_set <= 2000.0

    pt_sum = sum(res["by_price_type_cny"].values())
    if pt_sum > 0:
        for k in list(res["by_price_type_pct"].keys()):
            res["by_price_type_pct"][k] = round(100.0 * res["by_price_type_cny"][k] / pt_sum, 1)

    pcb_prof = r3_mfg["pcb_fpc_profiles_r3"][spec.r3_pcb_profile]
    res["r3_process_meta"] = {
        "pcb_profile_id": spec.r3_pcb_profile,
        "process_tier": pcb_prof["process_tier"],
        "pcb_rigid_cny": pcb_prof["pcb_rigid_cny"],
        "fpc_flex_cny": pcb_prof["fpc_flex_cny"],
        "dock_2l_pcb_cny": pcb_prof["dock_2l_pcb_cny"],
        "lead_time_days": pcb_prof["lead_time_days"],
        "valid_for_r3_baseline": pcb_prof["valid_for_r3_baseline"],
        "applied_ecos": applied_ecos,
        "formal_quote_status": spec.formal_quote_pct_note,
    }
    return res


def get_r3_scenarios() -> List[R3ScenarioSpec]:
    """Legacy R6-R2 (60-line) scenario suite preserved for deterministic continuity."""
    tier_ab_no_rfq = [
        "CAND-01", "CAND-02", "CAND-03", "CAND-05", "CAND-06", "CAND-07",
        "CAND-08", "CAND-09", "CAND-11", "CAND-16",
    ]
    tier_ab_plus_me01 = tier_ab_no_rfq + ["CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_all = tier_ab_plus_me01 + ["CAND-12", "CAND-13", "CAND-17"]

    return [
        R3ScenarioSpec(
            scenario_id="R3-S0-HIST-INVALID",
            name="R3-S0: Historical R6-R2 Nominal Reference (INVALIDATED)",
            description="Exact reproduction of R6-R2 BOM (¥2,736.72 PACK-142). Formally INVALIDATED.",
            r3_pcb_profile="HIST_INVALID_150_PROMO",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="R3-S1-AUDITED-TH-DEFAULT",
            name="R3-S1: Audited R6-R2 Baseline — 6L Standard TH Paid Panel",
            description="True QTY=1 tax-included cash baseline on R6-R2 (60 lines).",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="JLC_ECON_1SIDE_AUDITED",
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            name="R3-S2A: Executable R3 Through-Hole (2x6L+1x4L) + Selective SMT",
            description="Paid 2x6L+1x4L PCB (¥560), Selective Core SMT, 5 RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2B-EXEC-WITH-ME01-ADOPTED",
            name="R3-S2B: Executable R3 TH + Selective SMT + ME-01 Zero-Tooling",
            description="Incorporates MECH-05/11 zero-tooling (battery & speaker RFQs unreduced).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2C-EXEC-LAB-SELF-ASM",
            name="R3-S2C: Executable R3 TH + Lab Dual-Stencil + ME-01 Adopted",
            description="Lowest-cash executable QTY=1 path on R6-R2.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2D-PAID-POFV-OPTION",
            name="R3-S2D: Conditional Paid 6L POFV (¥680) + Selective SMT",
            description="Conditional paid POFV option on R6-R2.",
            r3_pcb_profile="R3_POFV_PAID_PANEL3",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S3-POST-RFQ-ASSUMPTION",
            name="R3-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY)",
            description="Post-RFQ domestic target on R6-R2 (0/5 formal quotes).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S4-HIGH-RISK-P90",
            name="R3-S4: High-Risk P90 Exposure",
            description="Upper-bound P90 exposure on R6-R2.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="JLC_STD_2SIDE_FULL",
            apply_eco_ids=["ECO-FW01-01B", "ECO-FW01-02"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-HDI-1STEP-BACKUP",
            name="R3-HDI: 6L 1-Step Blind/Buried HDI Backup Study",
            description="Proves 1+4+1 HDI blows ¥3,000 cap on R6-R2.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S5-PILOT-QTY5-AMORTIZED",
            name="R3-S5: QTY=5 Pilot Batch Amortized (NOT QTY=1!)",
            description="QTY=5 pilot amortization on R6-R2.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def get_ic01_r6r3_scenarios() -> List[R3ScenarioSpec]:
    """Authoritative IC01-R1 scenario suite anchored strictly to 00_MASTER @ 284696a2 (63 lines, +36 parts).
    - Uses real onsemi NST3946DXV6T1G live DigiKey/Mouser price ($0.47 -> ¥38.51 MOQ10 vs Master ¥5.10).
    - Applies CAND-34 (passive 2016 crystal 7D040000E01) replacing broken active XO OT201640MJBA4SL.
    - Applies CAND-42 (true 0.80mm mid-mount GCT USB4505-03-0-A, ¥29.50) replacing top-mount USB4110-GF-A
      (replacing incompatible 1.6mm C223907!).
    - Keeps all 18 UNDER_REWORK power lines strictly hard-locked (no unapproved power swaps).
    """
    tier_ab_no_rfq_ic01_r1 = [
        "CAND-01", "CAND-02", "CAND-03", "CAND-05", "CAND-34", "CAND-42",
        "CAND-08", "CAND-09", "CAND-11", "CAND-16",
    ]
    tier_ab_plus_me02 = tier_ab_no_rfq_ic01_r1 + ["CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_ic01_r1 = tier_ab_plus_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    return [
        R3ScenarioSpec(
            scenario_id="IC01-S0-MASTER-NOMINAL",
            name="IC01-R1-S0: 00_MASTER 284696a2 Nominal Reference (INVALIDATED: U5-29=¥150 free POFV!)",
            description="Exact arithmetic reproduction of 00_MASTER 284696a2 BOM_r6r3_master_integrated.csv (63 lines, +36 parts = ¥2,766.62 PACK-142). Formally INVALIDATED as real QTY=1 cash.",
            r3_pcb_profile="HIST_INVALID_150_PROMO",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S1-AUDITED-TH-DEFAULT",
            name="IC01-R1-S1: Audited 284696a2 Baseline — Paid 6L TH Panel + Real NST3946 + USB4505 + Passive XTAL",
            description="True QTY=1 tax-included cash on 284696a2 BOM: paid 6L TH 3-design panel (¥620) + 5-pc FPC (¥135) + IC01 audited 1-side SMT (¥490.76) + 13% VAT + ¥180 overseas freight + real NST3946DXV6T1G (¥38.51) + GCT USB4505-03-0-A (¥29.50) + passive XTAL CAND-34.",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="IC01_JLC_ECON_1SIDE_AUDITED",
            apply_candidates=["CAND-34", "CAND-42"],
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            name="IC01-R1-S2A: Executable 284696a2 Through-Hole (2x6L+1x4L) + Selective Core SMT (5 RFQs Unreduced)",
            description="Paid 2x6L+1x4L PCB (¥560), Selective Core SMT (¥237.70), verified LCSC alts + passive XTAL + 0.80mm GCT USB4505-03-0-A, 18 UNDER_REWORK locked, 5 RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq_ic01_r1,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2B-EXEC-WITH-ME02-ADOPTED",
            name="IC01-R1-S2B: IC01-R1 Recommended Executable — Paid 2x6L+1x4L + Selective SMT + ME-02 Zero-Tooling",
            description="Recommended executable path on exact 284696a2 BOM: paid 2x6L+1x4L (¥560), Selective Core SMT (¥237.70), passive XTAL CAND-34, 0.80mm mid-mount GCT USB4505-03-0-A, real NST3946DXV6T1G (¥38.51), ME-02 adopted MECH-05/11, 18 UNDER_REWORK locked, battery/speaker RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2C-EXEC-LAB-SELF-ASM",
            name="IC01-R1-S2C: Executable Low-Cash — Paid 2x6L+1x4L + Lab Dual-Stencil (0.08mm) + ME-02",
            description="Lowest-cash executable QTY=1 path on exact 284696a2 BOM using 0.08mm dual stainless stencils (passes <=¥3,000 for BOTH PACK-142 and PACK-149!).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2D-PAID-POFV-OPTION",
            name="IC01-R1-S2D: Conditional Paid 6L POFV (¥680) + Selective SMT + ME-02 Adopted",
            description="Conditional paid 6L POFV option if 06_EDA proves non-POFV routing cannot converge on SNAP-1.",
            r3_pcb_profile="R3_POFV_PAID_PANEL3",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S3-POST-RFQ-ASSUMPTION",
            name="IC01-R1-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 5 RFQs Open, 18 UNDER_REWORK Locked)",
            description="Target assumption if 5 domestic RFQs close at public bands + paid 2x6L+1x4L + Lab Dual-Stencil + ¥150 reserve intact.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_ic01_r1,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S4-HIGH-RISK-P90",
            name="IC01-R1-S4: High-Risk P90 (3 Separate 6L Orders + Full 2-Side SMT + Worst-Case RFQ + Hazmat)",
            description="Upper-bound exposure on 284696a2 BOM: 3 separate 6L orders (¥1,140), IC01 2-side SMT (¥761.28), worst-case RFQs + hazmat + fallback I2C mux.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="IC01_JLC_STD_2SIDE_FULL",
            apply_candidates=["CAND-35", "CAND-42"],
            apply_eco_ids=["ECO-FW01-01B"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-HDI-1STEP-BACKUP",
            name="IC01-R1-HDI: 6L 1-Step Blind/Buried HDI Backup Study (HARD BUDGET VIOLATION vs ¥3,000)",
            description="Proves 1+4+1 laser blind/buried HDI (¥4,880 PCB alone) violates ¥3,000 hard cap on 284696a2.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S5-PILOT-QTY5-AMORTIZED",
            name="IC01-R1-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (NOT QTY=1!)",
            description="Clearly separated QTY=5 pilot amortization on 284696a2 BOM.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_ic01_r1,
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def get_ic01_r1b_ab28e60c_scenarios() -> List[R3ScenarioSpec]:
    """Authoritative IC01-R1-B scenario suite anchored strictly to 00_MASTER @ ab28e60c (64 lines, 263 FPs).
    - Reflects ab28e60c adopted fixes: U5-20 passive 7D040000E01, U5-05B active NTS4101PT1G, U5-05K qty 10, U5-05M +31x 0201, U5-29 ¥560 split.
    - Audits remaining ab28e60c gaps: real onsemi NST3946DXV6T1G ($0.47 -> ¥38.51 vs Master ¥5.10), GCT USB4505-03-0-A (CAND-42),
      real 0201 F.Cu SMT fees (23 MPNs = ¥571.36), ¥180 overseas freight, 5th FPC, and 19/64 UNDER_REWORK hard-locked lines.
    - Includes Minimum Necessary Conditional POFV scope (PCB1+PCB2 6L POFV + PCB3 4L TH = ¥620, +¥60 delta) while prohibiting whole-board HDI.
    """
    tier_ab_no_rfq_r1b = [
        "CAND-01", "CAND-02", "CAND-03", "CAND-05", "CAND-42",
        "CAND-08", "CAND-09", "CAND-11", "CAND-16",
    ]
    tier_ab_plus_me02_r1b = tier_ab_no_rfq_r1b + ["CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_r1b = tier_ab_plus_me02_r1b + ["CAND-12", "CAND-13", "CAND-17"]

    return [
        R3ScenarioSpec(
            scenario_id="R1B-S0-MASTER-NOMINAL",
            name="R1B-S0: 00_MASTER ab28e60c BOM Nominal Sum (¥3,197.70 — Incomplete Non-PCB Adders)",
            description="Exact arithmetic reproduction of ab28e60c 64-line BOM (¥3,197.70 PACK-142). Incorporates U5-29 ¥560 paid split, NTS4101PT1G, 7D040000E01, and U5-05M, but still omits ¥180 overseas freight, real 0201 F.Cu SMT fees (+¥271), real NST3946DXV6T1G $0.47 (+¥33.41), and 5th FPC.",
            r3_pcb_profile="R3_MASTER_AB28_NOMINAL",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S1-AUDITED-TH-DEFAULT",
            name="R1B-S1: Audited ab28e60c Default — Paid 6L TH 3-Design Panel + 23-MPN 0201 F.Cu SMT + Freight",
            description="True QTY=1 tax-included cash on ab28e60c 64-line BOM: paid 6L TH panel (¥620) + 5-pc FPC (¥135) + audited 23-MPN F.Cu SMT (¥571.36) + 13% VAT + ¥180 overseas freight + real NST3946DXV6T1G (¥38.51) + GCT USB4505-03-0-A (¥29.49).",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="IC01R1B_JLC_1SIDE_0201_AUDITED",
            apply_candidates=["CAND-42"],
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S2A-EXEC-SPLIT4L-NO-ME02",
            name="R1B-S2A: Executable ab28e60c Split TH (2x6L+1x4L ¥560) + Selective Core SMT (No ME-02 Savings)",
            description="Paid 2x6L+1x4L TH (¥560), Selective Core SMT (¥237.70, off-loading non-core 0201s to manual B.Cu), verified LCSC alts + USB4505-03-0-A, 19 UNDER_REWORK locked, 5 RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S2B-EXEC-TH-SELECTIVE-ME02",
            name="R1B-S2B: Recommended Executable TH — Paid 2x6L+1x4L + Selective Core SMT + ME-02 Adopted",
            description="Recommended executable ordinary TH path on ab28e60c: paid 2x6L+1x4L (¥560), Selective Core SMT (¥237.70), ME-02 MECH-05/11 (-¥174), real NST3946 (¥38.51) + NTS4101P (¥21.30) + U5-05M (¥10.32) + USB4505-03-0-A, 19 UNDER_REWORK locked, 0/5 formal RFQs.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S2C-EXEC-TH-LAB-SELF-ASM",
            name="R1B-S2C: Low-Cash Executable TH — Paid 2x6L+1x4L + Lab Dual-Stencil (0.08mm) + ME-02",
            description="Lowest-cash executable QTY=1 path on ab28e60c using 0.08mm dual stainless stencils (passes <=¥3,000 for BOTH PACK-142 and PACK-149!).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S2D-MIN-POFV-PCB12-SEL-SMT",
            name="R1B-S2D: Minimum Necessary Conditional POFV (PCB1+2 6L POFV + PCB3 4L TH = ¥620) + Selective SMT",
            description="Minimum necessary conditional process upgrade ONLY if 06_EDA SNAP-1 routing proves non-POFV dog-boning fails on PCB1/PCB2 (+¥60 vs split TH; PCB3 remains 4L TH).",
            r3_pcb_profile="R3_MIN_POFV_PCB12_SPLIT4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S2E-MIN-POFV-PCB12-LAB",
            name="R1B-S2E: Minimum Conditional POFV (PCB1+2 6L POFV + PCB3 4L TH = ¥620) + Lab Dual-Stencil",
            description="Proves even Minimum Conditional POFV on PCB1+PCB2 stays <=¥3,000 for BOTH PACK-142 and PACK-149 when paired with Lab Dual-Stencil self-assembly.",
            r3_pcb_profile="R3_MIN_POFV_PCB12_SPLIT4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S3-POST-RFQ-ASSUMPTION",
            name="R1B-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 0/5 Formal Quotes, Honest Gap vs ¥2,000)",
            description="Target assumption if 5 domestic RFQs close at public bands + paid 2x6L+1x4L + Lab Dual-Stencil + ¥150 reserve intact.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S4-HIGH-RISK-P90",
            name="R1B-S4: High-Risk P90 (3 Separate 6L Orders + Full 2-Side Std PCBA + Worst-Case RFQ + Hazmat)",
            description="Upper-bound exposure on ab28e60c: 3 separate 6L orders (¥1,140), 2-side Std PCBA 33-MPN (¥802.27), worst-case RFQs + hazmat + fallback I2C mux.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="IC01R1B_JLC_STD_2SIDE_FULL",
            apply_candidates=["CAND-35", "CAND-42"],
            apply_eco_ids=["ECO-FW01-01B"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-HDI-1STEP-BACKUP",
            name="R1B-HDI: 6L 1-Step HDI (PCB1+2 HDI + PCB3 4L = ¥4,880) — HARD BUDGET VIOLATION, PROHIBITED FOR A0",
            description="Proves even partial 1-step HDI blows ¥3,000 hard cap by >¥4,300 with 0 irreducible BGA-escape justification on ab28e60c.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1b,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1B-S5-PILOT-QTY5-AMORTIZED",
            name="R1B-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (SEPARATED FROM QTY=1!)",
            description="Clearly separated QTY=5 pilot amortization on ab28e60c 64-line BOM.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_r1b,
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def get_ic01_r1c_8e0a2cee_scenarios() -> List[R3ScenarioSpec]:
    """Authoritative IC01-R1-C independent recomputation on unified 66-line 8e0a2cee BOM (314 FPs).
    CRITICAL HONESTY CORRECTIONS vs Master 8e0a2cee linear +¥58.51 projection:
    1. CAND-01 (MSM261S4030H0R, ¥20) is WITHDRAWN (top-port 1.25mm DOA) -> real active bottom-port
       PUI Audio DMM-4026-B-I2S-R live DigiKey 1+ $3.28 MOQ4 = ¥107.49 (+¥22.29 over Master ¥85.20,
       +¥87.49 vs withdrawn CAND-01!).
    2. CAND-02 (FS8205A SOT-23-6 1.10mm) CANNOT be applied on PCB1 F.Cu (1.05mm cap) -> real active
       TI CSD85301Q2 (0.55mm WSON-6) live DigiKey 1+ $0.85 MOQ5 = ¥34.82 (+¥5.82 over Master ¥29.00,
       +¥28.27 vs disqualified F.Cu CAND-02!).
    3. 8e0a2cee F.Cu now has 91x 0201 (37 unique values) -> JLCPCB Economic PCBA BANS 0201, forcing
       Standard PCBA (¥882.80 in S1 vs Master ¥300)!
    4. All 20/66 UNDER_REWORK lines stay hard-locked; all 5/5 RFQs remain OPEN (0.0% formal quotes).
    """
    # Note: CAND-01 (withdrawn top-port mic) & CAND-02 (1.10mm F.Cu clash) EXCLUDED from valid A0 candidates!
    # CAND-42 (USB4505) already in baseline U5-16.
    tier_ab_no_rfq_r1c = [
        "CAND-03", "CAND-05", "CAND-08", "CAND-09", "CAND-11", "CAND-16",
    ]
    tier_ab_plus_me02_r1c = tier_ab_no_rfq_r1c + ["CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_r1c = tier_ab_plus_me02_r1c + ["CAND-12", "CAND-13", "CAND-17"]

    return [
        R3ScenarioSpec(
            scenario_id="R1C-S0-MASTER-NOMINAL",
            name="R1C-S0: 00_MASTER 8e0a2cee 66-Line BOM Nominal Sum (¥3,307.45 — Omits Freight & 0201 Std PCBA)",
            description="Exact arithmetic reproduction of 8e0a2cee 66-line BOM (¥3,307.45 PACK-142). Still omits ¥180 overseas freight, forced JLC 0201 Standard PCBA (+¥582.80), and live 1+ DigiKey cut-tape prices on DMM-4026/CSD85301Q2.",
            r3_pcb_profile="R3_MASTER_8E0A_NOMINAL",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S1-AUDITED-TH-DEFAULT",
            name="R1C-S1: Independently Audited 8e0a2cee Default — Paid 2x6L+1x4L TH (¥560) + Forced 0201 Std PCBA + Live DigiKey",
            description="True QTY=1 tax-included cash on 66-line 8e0a2cee BOM: actual paid 2x6L+1x4L TH (¥560) + 5-pc FPC (¥135) + forced JLC 1-Side 0201 Standard PCBA (¥882.80) + 13% VAT + ¥180 freight + live DMM-4026 (¥107.49) + CSD85301Q2 (¥34.82) + U5-22B (¥7.85) + U5-05N (¥17.60).",
            r3_pcb_profile="R3_TH_PAID_8E0A_DEFAULT",
            assembly_profile="IC01R1C_JLC_1SIDE_0201_STD_AUDITED",
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S2A-EXEC-SPLIT4L-NO-ME02",
            name="R1C-S2A: Split TH (2x6L+1x4L ¥560) + Selective Core SMT (No ME-02 Savings, 5 RFQs Open)",
            description="Paid 2x6L+1x4L TH (¥560), Selective Core SMT (¥237.70, all 0201s off-loaded to manual stencil), real DMM-4026 & CSD85301Q2 retained, 20 UNDER_REWORK locked.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S2B-EXEC-TH-SELECTIVE-ME02",
            name="R1C-S2B: Split TH (2x6L+1x4L ¥560) + Selective Core SMT + ME-02 Adopted (Independent Re-Audit)",
            description="Independent re-audit of historical ¥3,029.93 conditional projection: withdrawing top-port CAND-01 & F.Cu-clashing CAND-02 + live DigiKey 1+ DMM-4026/CSD85301Q2 raises true cash above ¥3,000!",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S2C-EXEC-TH-LAB-SELF-ASM",
            name="R1C-S2C: Lowest-Cash Executable TH — Split 2x6L+1x4L (¥560) + Lab Dual-Stencil (0.08mm) + ME-02",
            description="Independent re-audit of historical ¥2,872.23 (PACK-142) / ¥2,947.23 (PACK-149) projection: PACK-142 STILL stays <=¥3,000 (+¥41.80 headroom); PACK-149 slightly exceeds ¥3,000 (-¥33.20)!",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S2D-MIN-POFV-PCB12-SEL-SMT",
            name="R1C-S2D: Conditional Min POFV (PCB1+2 6L POFV + PCB3 4L TH = ¥620) + Selective Core SMT",
            description="Conditional localized POFV (+¥60 JLC) + Selective Core SMT — exceeds ¥3,000 cap.",
            r3_pcb_profile="R3_MIN_POFV_PCB12_SPLIT4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S2E-MIN-POFV-PCB12-LAB",
            name="R1C-S2E: Conditional Min POFV (PCB1+2 6L POFV + PCB3 4L TH = ¥620) + Lab Dual-Stencil",
            description="Independent re-audit of historical ¥2,932.23 (PACK-142) / ¥3,007.23 (PACK-149) projection: PACK-142 crosses ¥3,000 by ¥18.20 unless paired with 180deg MMDT3946V-TP (-¥26.22 -> ¥2,991.98)!",
            r3_pcb_profile="R3_MIN_POFV_PCB12_SPLIT4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S3-POST-RFQ-ASSUMPTION",
            name="R1C-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 0/5 Formal Quotes, Honest Gap vs ¥2,000)",
            description="Target assumption if 5 domestic RFQs close at public bands + Split 2x6L+1x4L + Lab Dual-Stencil + ¥150 reserve intact (20 UNDER_REWORK locked).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S4-HIGH-RISK-P90",
            name="R1C-S4: High-Risk P90 (3 Separate 6L Orders + Full 2-Side 56-MPN Std PCBA + Worst-Case RFQ + Hazmat)",
            description="Upper-bound P90 exposure on 66-line 8e0a2cee BOM: 3 separate 6L orders (¥1,140), 2-side Std PCBA 56-MPN (¥1,034.10), worst-case RFQs + hazmat + fallback I2C mux.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="IC01R1C_JLC_STD_2SIDE_FULL",
            apply_candidates=["CAND-35"],
            apply_eco_ids=["ECO-FW01-01B"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-HDI-1STEP-BACKUP",
            name="R1C-HDI: 6L 1-Step HDI (PCB1+2 HDI + PCB3 4L = ¥4,880) — HARD BUDGET VIOLATION, PROHIBITED FOR A0",
            description="Proves 1-step HDI blows ¥3,000 hard cap by >¥4,400 with 0 irreducible microvia blockers on 8e0a2cee.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02_r1c,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R1C-S5-PILOT-QTY5-AMORTIZED",
            name="R1C-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (SEPARATED FROM QTY=1!)",
            description="Clearly separated QTY=5 pilot amortization on 66-line 8e0a2cee BOM.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_r1c,
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def compute_master_vs_scm_waterfall(
    s0_res: Dict[str, Any], s1_res: Dict[str, Any], added_ids: Optional[set] = None, label_prefix: str = "284696a2"
) -> Dict[str, Any]:
    """Build exact itemized reconciliation from Master BOM Nominal to SCM Audited S1."""
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}

    pcb_delta = round(s1_map["U5-29"]["line_cash_cny"] - s0_map["U5-29"]["line_cash_cny"], 2)
    fpc_delta = round(s1_map["U5-30"]["line_cash_cny"] - s0_map["U5-30"]["line_cash_cny"], 2)
    dock_pcb_delta = round(s1_map["U5-35"]["line_cash_cny"] - s0_map["U5-35"]["line_cash_cny"], 2)
    smt_delta = round(s1_map["U5-31"]["line_cash_cny"] - s0_map["U5-31"]["line_cash_cny"], 2)
    freight_delta = round(s1_res["totals"]["overseas_digikey_freight_cny"], 2)

    special_ids = {"U5-29", "U5-30", "U5-35", "U5-31"}
    added_36_ids = added_ids if added_ids is not None else {"U5-05J", "U5-05K", "U5-05L"}
    added_36_s0 = round(sum(s0_map[i]["line_cash_cny"] for i in added_36_ids if i in s0_map), 2)
    added_36_s1 = round(sum(s1_map[i]["line_cash_cny"] for i in added_36_ids if i in s1_map), 2)
    added_36_delta = round(added_36_s1 - added_36_s0, 2)
    other_comp_vat_delta = round(
        sum(
            s1_map[i]["line_cash_cny"] - s0_map[i]["line_cash_cny"]
            for i in s1_map
            if i not in special_ids and i not in added_36_ids
        ),
        2,
    )
    total_delta = round(
        s1_res["totals"]["per_set_cash_cny"] - s0_res["totals"]["per_set_cash_cny"], 2
    )
    check_sum = round(
        pcb_delta + fpc_delta + dock_pcb_delta + smt_delta + freight_delta + added_36_delta + other_comp_vat_delta,
        2,
    )
    pcb_s0 = s0_map["U5-29"]["line_cash_cny"]
    pcb_s1 = s1_map["U5-29"]["line_cash_cny"]
    smt_s0 = s0_map["U5-31"]["line_cash_cny"]
    smt_s1 = s1_map["U5-31"]["line_cash_cny"]
    fpc_s0 = s0_map["U5-30"]["line_cash_cny"]
    fpc_s1 = s1_map["U5-30"]["line_cash_cny"]
    dock_s0 = s0_map["U5-35"]["line_cash_cny"]
    dock_s1 = s1_map["U5-35"]["line_cash_cny"]
    return {
        "master_nominal_r6r3_cny": s0_res["totals"]["per_set_cash_cny"],
        "scm_audited_ic01_s1_cny": s1_res["totals"]["per_set_cash_cny"],
        "total_understatement_cny": total_delta,
        "waterfall_check_sum_cny": check_sum,
        "items": [
            {"driver": f"U5-29 Paid Standard TH PCB ({label_prefix} ¥{pcb_s0:.0f} -> ¥{pcb_s1:.0f})", "delta_cny": pcb_delta},
            {"driver": f"U5-31 Audited 1-Side F.Cu SMT incl. 0201 Extended MPNs (¥{smt_s0:.0f} -> ¥{smt_s1:.2f})", "delta_cny": smt_delta},
            {"driver": "Overseas DigiKey/Mouser Express Freight (MCP6566/NTS4101/NST3946/USB4505/DMM-4026/CSD85301Q2/T527I107)", "delta_cny": freight_delta},
            {"driver": f"Newly Added ECO Parts Live MOQ + 13% VAT (¥{added_36_s0:.2f} -> ¥{added_36_s1:.2f})", "delta_cny": added_36_delta},
            {"driver": f"U5-30 5-Piece FPC (¥{fpc_s0:.0f} -> ¥{fpc_s1:.0f}) & U5-35 Dock 2L (¥{dock_s0:.0f} -> ¥{dock_s1:.0f})", "delta_cny": round(fpc_delta + dock_pcb_delta, 2)},
            {"driver": "Remaining Component Lines Live Re-Pricing + 13% VAT (incl. DMM-4026 ¥107.49 & CSD85301Q2 ¥34.82)", "delta_cny": other_comp_vat_delta},
        ],
    }


def export_bom_reconciliation_csv(
    r6r2_bom: List[Dict[str, str]],
    r6r3_28_bom: List[Dict[str, str]],
    ab28_bom: List[Dict[str, str]],
    catalog_r1b: Dict[str, Any],
    s0_res: Dict[str, Any],
    s1_res: Dict[str, Any],
    out_path: Path,
) -> None:
    """Export deterministic 64-line BOM_RECONCILIATION.csv anchoring strictly to 00_MASTER @ ab28e60c."""
    m_r2 = {r["id"]: r for r in r6r2_bom}
    m_28 = {r["id"]: r for r in r6r3_28_bom}
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}
    base_cat = catalog_r1b["baseline_items"]

    verdict_overrides = {
        "U5-20": ("PASS_FIXED_IN_AB28E60C", "00_MASTER + 05_SCM", "RESOLVED in ab28e60c ECO-R1-06: retracted active CMOS XO OT201640MJBA4SL; adopted passive 7D040000E01 (LCSC C648970, MOQ5 ¥8.19) + IPC CCW XTAL_2016_4P_CCW_IPC (0.75x0.65mm)."),
        "U5-16": ("P0_MISMATCH_TOP_VS_MIDMOUNT", "00_MASTER + 04_ME", "P0 BLOCKER STILL IN ab28e60c: BOM CSV still lists top-mount GCT USB4110-GF-A (¥31), PCB3 uses GCT_USB4505_MIDMOUNT_CAND (2.56mm wrong height vs real 3.16mm) AND USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod has 0 TH shell stakes! Lock GCT USB4505-03-0-A (CAND-42, DigiKey 27k+ @ $0.72 -> ¥29.49) + add 4x TH shell stakes + 9.24mm U-slot."),
        "U5-29": ("PASS_PAID_PRICE_PENDING_PCB3_4L", "00_MASTER + 06_EDA", "RESOLVED in ab28e60c BOM: adopted paid ¥560 2x6L TH + 1x4L split & updated .kicad_dru to 0.20/0.40mm TH audit. ACTION: convert PCB3 .kicad_pcb stackup from 6L to 4L before SNAP-1; default TH preferred, min conditional POFV = PCB1+PCB2 ONLY (+¥60)."),
        "U5-05J": ("P1_PRICE_UNDERSTATED_7P5X", "00_MASTER + 04_ME", "ab28e60c cleaned SOT-363 alt & IPC SOT-563 footprint PASS, BUT BOM still leaves stale $0.07 (¥5.10) vs live DigiKey/Mouser $0.47 (MOQ10 ¥38.51, +¥33.41 understated!). Alt 180deg-rotated MMDT3946V-TP saves ¥26.22. UNDER_REWORK locked."),
        "U5-05B": ("PASS_FIXED_IN_AB28E60C_UNDER_REWORK", "00_MASTER + 04_ME", "RESOLVED in ab28e60c ECO-R1-07: upgraded NRND DMP2160UW-7 to active -20V/83mOhm/0.90mm onsemi NTS4101PT1G (DigiKey $0.26 MOQ10 = ¥21.30, ngspice TB5 +1.06mV better, FreeCAD 0.0000mm3 clash) + IPC SOT-323 pads. UNDER_REWORK locked."),
        "U5-05A": ("PASS_FIXED_IN_AB28E60C_UNDER_REWORK", "00_MASTER", "RESOLVED in ab28e60c ECO-R1-09: MCP6566T-E/LT upgraded to IPC SC70_5_MCP6566_IPC (0.38x0.70mm pads). DigiKey 56k+ @ $0.64 (NOT on LCSC). UNDER_REWORK locked."),
        "U5-05K": ("PASS_IPC_UNDER_REWORK", "00_MASTER", "ab28e60c qty 8->10 (+2x D_WET_L/R on PCB1/PCB3 B.Cu); fits inside existing MOQ20 ¥8.19 (LCSC C236125 20k+); IPC SOD-923 pads & 0.35mm rail safe. Needs 0.08mm stencil. UNDER_REWORK locked."),
        "U5-05L": ("PASS_IPC_UNDER_REWORK", "00_MASTER", "IPC 0201 & 0.35mm rail safe verified. 4 new unique MPN reels (22k/100pF C0G/1.0k/330R -> ¥6.56 MOQ). UNDER_REWORK locked."),
        "U5-05M": ("P1_NEW_0201_SMT_FEE_AND_FW_LOCK", "00_MASTER + 02_FW", "NEW 64th line in ab28e60c (+31x 0201 for FW02-F2..F5, 4-cell ADC1, Skin NTC PU, EN_RST RC; 31/31 rail_0p35mm_safe=True; LCSC MOQ cash ¥10.32 vs Master ¥10.50). WARNING: adds 4 new F.Cu 0201 MPNs (2.2k/10k/1M/1uF) triggering JLC Standard PCBA / +¥80 feeder fee unless off-loaded to B.Cu/manual stencil! UNDER_REWORK locked pending 02_FW sign-off."),
        "U5-07B": ("P0_ZERO_STOCK_MANDATORY_ALT", "00_MASTER + 04_ME", "P0 BLOCKER STILL IN ab28e60c: TI CSD85302L (4-PicoSTAR) has 0 stock globally AND uses synthetic 0.22x0.30mm HALO_R6R2 pads! Swap to FS8205A (CAND-02, SOT-23-6 1.10mm B.Cu only) or ultra-thin CSD85301Q2 (CAND-43, WSON-6 2.0x2.0x0.55mm)."),
        "U5-14": ("P0_EOL_AND_SYNTH_PAD_ALT_REQ", "00_MASTER + 04_ME", "P0 BLOCKER STILL IN ab28e60c: ICS-43434 & INMP441 are EOL AND MK1/MK2 still use synthetic 0.22x0.30mm HALO_R6R2 pads without acoustic ring! Swap to CAND-01 MSM261S4030H0R (LCSC ~5k+ @ ¥5.00, LGA-6 4.0x3.0x1.00mm) + real LGA acoustic ring."),
        "U5-19A": ("P0_SYNTHETIC_4SIDED_FH35C_FP", "00_MASTER", "P0 FOOTPRINT BLOCKER IN ab28e60c: HALO_R6R2:FH35C_25S is a synthetic 4-sided QFN placeholder (0.156x0.360mm @ 0.30mm straight pitch) — NOT solderable to real Hirose FH35C-25S-0.3SHW(50)! Real Hirose staggered 0.60mm same-row pitch (0.30mm pad / 0.30mm gap) ALSO eliminates 44 false MFG_BLOCKED items on ordinary 6L TH!"),
        "U5-19B": ("P0_SYNTHETIC_4SIDED_DF40C_FP", "00_MASTER", "P0 FOOTPRINT BLOCKER IN ab28e60c: HALO_R6R2:DF40C_10P is a synthetic 4-sided placeholder (0.200x0.360mm) — MUST replace with real Hirose 2x5 0.40mm dual-row B2B land pattern (0.22mm pad / 0.18mm gap) before SNAP-1!"),
        "U5-12": ("P1_DSBGA9_PAD_SHRINK_0P25_TO_0P215", "00_MASTER", "ab28e60c upgraded U6/U21 to DSBGA9_BQ27427YZFR_IPC, BUT 0.250mm pad leaves only 0.250mm gap (3.15mil < 3.5mil JLC 6L TH)! Shrink to TI SNVA009 official 0.215-0.220mm NSMD pad -> 0.285mm gap (3.84mil > 3.5mil) + center ball B2=VSS ties diagonally to C1=VSS -> eliminates 15 false MFG_BLOCKED items with ZERO POFV/HDI!"),
        "U5-01": ("PASS_FIXED_EPAD_IN_AB28E60C", "00_MASTER + 06_EDA", "RESOLVED in ab28e60c ECO-R1-09: QFN56_ESP32S3_EPAD_IPC adds real 3.40x3.40mm GND EPAD (Pad 57). Tented 0.20/0.40mm thermal vias + segmented paste works on 6L TH; Paid 6L POFV optional."),
        "U5-13": ("PASS_FIXED_EPAD_IN_AB28E60C", "00_MASTER + 06_EDA", "RESOLVED in ab28e60c ECO-R1-09: MAX98357A upgraded to TQFN16_MAX98357A_EPAD_IPC with real 1.65x1.65mm EPAD (Pad 17)."),
        "U5-11": ("P1_PLACEHOLDER_LGA14_PINS", "00_MASTER", "BMI270 ECO-03 VDDIO=3.3V verified valid by Bosch datasheet (saves PCA9306); HALO_R6R2:BMI270 still uses placeholder pads (replace with Bosch LGA-14 2.5x3.0mm before SNAP-1)."),
        "U5-02": ("P1_LCSC_OOS_AND_PLACEHOLDER_FP", "00_MASTER", "TCA6408ARSVR OOS on LCSC & HALO_R6R2:TCA6408A placeholder pads; drop-in silicon alt TCA6408ARGTR (CAND-03, LCSC C181499 12k+, QFN-16 3x3x0.75mm) ready."),
        "U5-21": ("P1_LCSC_OOS_AND_SYNTH_2PAD_FP", "00_MASTER", "2450AT18A100E LCSC OOS & HALO_R6R2:ANT_2450AT18 has synthetic 0.22x0.30mm pads; alt RFANT3216120A5T (CAND-05, LCSC 4.5k+) + real Johanson/Walsin 3216 RF pads required."),
        "U5-27": ("RFQ_OPEN_PACK_DIVERGENCE", "OWNER + 00_MASTER + 04_ME", "RFQ-02 OPEN (0% formal quote). Master ab28e60c recommends PACK-142 (2x LP400718); ME-02 724d08e1 models PACK-149 (1x LP400718 + 1x GRP220550). SCM recommends PACK-142 for A0 (saves ¥75 & 0.55g, keeps bilateral BQ29700/703 symmetry)."),
        "U5-28": ("RFQ_OPEN_PACK_DIVERGENCE", "OWNER + 00_MASTER + 04_ME", "RFQ-01 OPEN (0% formal quote). PACK-149 adds 3rd cell SKU GRP220550 (+¥75.00 MOQ cash & 4.35V LB charger/BQ29703 asymmetry). Missing Grepow PCM drawing/DCIR/quote/mass."),
        "U5-15": ("RFQ_OPEN", "OWNER + 04_ME", "RFQ-05 OPEN (0% formal quote); 0712 12x7x2.0mm speaker datasheet, STEP, weighed mass & sample quote pending."),
        "U5-18": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN (0% formal quote); ME-02 adopted zero-mold MECH-11 2x4 1.27mm pogo + N52 carrier (eliminates >¥1,500 mold NRE)."),
        "U5-32": ("RFQ_OPEN_MECH05_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN (0% formal quote); ME-02 exported zero-tooling STLs for MECH-05 hybrid SLA+SLS (~¥120/2 sets vs ¥240 MJF)."),
        "U5-37": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN; USB4105-GF-A 0 stock on LCSC -> CAND-14 HRO TYPE-C-31-M-12 (C165948 290k+) + MECH-11 dock pogo."),
        "U5-38": ("RFQ_OPEN_MECH08_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN; MECH-08 JLC Black SLA dock shell (~¥40-45 vs ¥65 PA12)."),
        "U5-30": ("P1_5TH_FPC_DELTA", "00_MASTER + 04_ME", "Master ab28e60c BOM ¥120 still omits 5th FPC L_QR_FPC_8P; SCM audited 5-pc FPC = ¥135 (¥95 panelized in S2B/S2C)."),
        "U5-31": ("P0_0201_STD_PCBA_UNDERSTATED", "05_SCM + 00_MASTER", "Master BOM ¥300 omits JLC 0201 Standard PCBA / 23-MPN feeder fees (¥571.36 in S1 = +¥271.36 understated!). Selective Core SMT (off-loading non-core 0201s to B.Cu, ¥237.70) or Lab Dual-Stencil (¥80) required for <=¥3,000."),
    }

    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "bom_id", "category", "subsystem", "change_vs_r6r2", "change_vs_284696a2",
            "eco_wave", "qty_unit", "r6r2_mpn", "master_ab28e60c_mpn", "scm_s1_audited_mpn",
            "package_verified", "moq_master", "moq_scm_verified", "master_moq_cash_cny",
            "scm_s1_tax_incl_cash_cny", "cash_delta_s1_vs_master_cny", "mass_g",
            "channel_s1", "lifecycle_and_stock", "engineering_status",
            "reconciliation_verdict", "action_owner", "audit_notes",
        ])
        for row in ab28_bom:
            bid = row["id"]
            r2 = m_r2.get(bid)
            r28 = m_28.get(bid)
            s0 = s0_map[bid]
            s1 = s1_map[bid]
            ce = base_cat[bid]

            if r2 is None:
                chg_r2 = "ADDED_IN_AB28E60C" if r28 is None else "ADDED_NEW_36_PART"
            elif r2 != row:
                chg_r2 = "MODIFIED_VS_R6R2"
            else:
                chg_r2 = "UNCHANGED"

            if r28 is None:
                chg_28 = "ADDED_IN_AB28E60C"
            elif r28 != row:
                chg_28 = "MODIFIED_IN_AB28E60C"
            else:
                chg_28 = "UNCHANGED"

            if bid == "U5-05M":
                wave = "IC01_R1_FW02_NEW_31P"
            elif bid in ("U5-05J", "U5-05K", "U5-05L"):
                wave = "ECO01_36P_PLUS_2WET" if bid == "U5-05K" else "ECO01_36P"
            elif chg_28 == "MODIFIED_IN_AB28E60C":
                wave = "IC01_R1_MODIFIED"
            else:
                wave = "BASELINE"

            verdict, owner, notes = verdict_overrides.get(
                bid,
                (
                    "PASS_UNDER_REWORK_LOCKED" if ce["engineering_status"] == "UNDER_REWORK" else "PASS_RECONCILED",
                    "05_SCM",
                    ce.get("notes", ""),
                ),
            )
            w.writerow([
                bid, row["cat"], row["sub"], chg_r2, chg_28, wave, row["qty_unit"],
                r2["mpn"] if r2 else "NONE",
                row["mpn"],
                s1["active_mpn"],
                ce["package"],
                row["moq"],
                s1["order_qty"],
                f"{s0['line_cash_cny']:.2f}",
                f"{s1['line_cash_cny']:.2f}",
                f"{round(s1['line_cash_cny'] - s0['line_cash_cny'], 2):+.2f}",
                row["mass_g"],
                s1["channel"],
                f"{ce['lifecycle_status']} (stock={ce['stock_qty']})",
                ce["engineering_status"],
                verdict,
                owner,
                notes,
            ])


def export_bom_reconciliation_r1c_csv(
    r6r2_bom: List[Dict[str, str]],
    ab28_bom: List[Dict[str, str]],
    r1c_bom: List[Dict[str, str]],
    catalog_r1c: Dict[str, Any],
    s0_res: Dict[str, Any],
    s1_res: Dict[str, Any],
    out_path: Path,
) -> None:
    """Export authoritative 66-line BOM_RECONCILIATION.csv anchored strictly to 00_MASTER @ 8e0a2cee."""
    m_r2 = {r["id"]: r for r in r6r2_bom}
    m_ab = {r["id"]: r for r in ab28_bom}
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}
    base_cat = catalog_r1c["baseline_items"]

    verdict_overrides = {
        "U5-14": ("CONDITIONAL_LIVE_PRICE_AND_RING_CHECK", "00_MASTER + 05_SCM", "RESOLVED EOL ICS-43434 (and withdrew top-port 1.25mm CAND-01 MSM261S4030H0R): Active bottom-port PUI Audio DMM-4026-B-I2S-R (DigiKey 25k+, Mouser 1k+). AUDIT CATCH: (1) Live DigiKey 1-9 cut-tape is $3.28 -> MOQ4 ¥107.49 (+¥22.29 vs Master $2.60 ¥85.20; $2.50 needs MOQ10 ¥204.81); (2) Verify closed annular acoustic ground seal ring & exact PUI Audio PDF pinout (8e0a2cee drew 4 bar pads w/ corner gaps)."),
        "U5-07B": ("CONDITIONAL_LIVE_PRICE_AND_THERMAL_PAD", "00_MASTER + 05_SCM", "RESOLVED 0-stock CSD85302L: Active TI CSD85301Q2 (WSON-6 2.0x2.0x0.55mm, DigiKey 50k+, Mouser active). AUDIT CATCH: (1) Live DigiKey/Mouser 1+ cut-tape is $0.84-$0.85 -> MOQ5 ¥34.82 (+¥5.82 vs Master ¥29.00); (2) Verify TI SLPS489 DLV0006A exposed drain thermal pad on underside of WSON6_CSD85301Q2_IPC (currently 6 perimeter pads only) to avoid shorting traces underneath. CAND-02 FS8205A (1.10mm) CANNOT fit PCB1 F.Cu (1.05mm cap)."),
        "U5-16": ("PASS_VERIFIED_IN_8E0A2CEE", "00_MASTER + 04_ME + 05_SCM", "CLOSED SCM-P0-01: BOM locked to GCT USB4505-03-0-A (DigiKey 27k+ @ $0.72 -> MOQ5 ¥29.49 exact match); footprint now includes 16 rear SMD pads + 4 plated oval TH shell stakes (S1..S4, 0.40x0.95mm drill), 9.24mm GCT cutout & 3.16mm shell height."),
        "U5-19A": ("PASS_VERIFIED_IN_8E0A2CEE", "00_MASTER + 05_SCM", "CLOSED SCM-P0-02A: Upgraded to real Hirose FH35C_25S_0P3SHW_HIROSE_IPC staggered dual-row 0.60mm same-row pitch (0.30x0.65 / 0.30x0.80mm, 0.30mm gap -> 6L TH routable!). LCSC 46.9k+ & DigiKey 5.6k+ stock verified."),
        "U5-19B": ("PASS_VERIFIED_IN_8E0A2CEE", "00_MASTER + 05_SCM", "CLOSED SCM-P0-02B: Upgraded to real Hirose DF40C_10P_0P4V_HIROSE_IPC 2x5 dual-row 0.40mm pitch (0.22x0.70mm pads, 0.18mm gap). DigiKey/LCSC active stock."),
        "U5-12": ("PASS_VERIFIED_IN_8E0A2CEE", "00_MASTER + 05_SCM", "CLOSED SCM-P1-DSBGA: DSBGA9_BQ27427YZFR_IPC shrunk 0.250->0.215mm NSMD per TI SNVA009 (0.285mm gap = 3.84mil > 3.5mil JLC 6L TH!), A1..C3 ball naming verified & B2(VSS) ties diagonally to C1(VSS) — 0 POFV/HDI needed."),
        "U5-05J": ("PASS_PRICE_FIXED_UNDER_REWORK", "00_MASTER + 05_SCM", "CLOSED SCM-P1-PRICE: BOM updated from stale ¥5.10 to live DigiKey/Mouser $0.47 MOQ10 = ¥38.51 (exact match). Optional cost-down ECO: 180deg-rotated MMDT3946V-TP saves -¥26.22. UNDER_REWORK locked."),
        "U5-30": ("PASS_5TH_FPC_ALIGNED", "00_MASTER + 04_ME + 05_SCM", "CLOSED SCM-P1-FPC: BOM updated from ¥120 (4 pcs) to ¥135.00 (5 pcs incl. L_QR_FPC_8P); panelized ¥95 in S2B/S2C/S2E."),
        "U5-29": ("PASS_STACKUP_6L6L4L_PENDING_17VIAS", "00_MASTER + 06_EDA + OWNER", "CLOSED PCB3 6L->4L conversion (verified 4 copper layers in PCB3 .kicad_pcb, 0 vias/0 VIPs!). Paid ¥560 2x6L+1x4L split aligned. 17 legacy 0.35/0.20mm vias (11 VIPs: 9 on 0201 pads!) on PCB1+PCB2 require Owner whitelist to resize/dog-bone at ¥0; localized 6L POFV (PCB1+2 only, +¥60) remains conditional backup."),
        "U5-22B": ("PASS_NEW_65TH_LINE", "00_MASTER + 05_SCM", "NEW 65th line in 8e0a2cee: 2x TI TPD1E10B06DPYR (0402 X1SON-2 +/-30kV ESD on PCB3 B.Cu). Active LCSC 290k+ @ $0.0479 MOQ20 = ¥7.85 tax-incl (Master ¥5.50)."),
        "U5-05N": ("P1_NEW_0201_STD_PCBA_IMPACT_LOCKED", "00_MASTER + 05_SCM", "NEW 66th line in 8e0a2cee (+49x 0201 mandatory real-pinout peripherals; 10 new 1%/C0G/MLCC reels -> live LCSC MOQ ¥17.60 vs Master ¥14.50). Pushes F.Cu 0201 to 91 pcs / 37 unique values -> forces JLCPCB Standard PCBA (¥882.80) in S1! UNDER_REWORK locked."),
        "U5-31": ("P0_0201_FORCES_STD_PCBA_IN_S1", "05_SCM + 00_MASTER", "Master BOM ¥300 omits JLCPCB rule that 0201 packages (91 pcs / 37 unique values on F.Cu) BAN Economic PCBA and force Standard PCBA (¥882.80 in S1 = +¥582.80 understated!). Lab Dual-Stencil (0.08mm) or off-loading 0201s to B.Cu mandatory for <=¥3,000."),
        "U5-23": ("P1_REMOVE_STALE_01005_TEXT", "00_MASTER", "Actual 8e0a2cee PCBs contain 0x 008004 (PASS!) and 0x 01005 (all 201 small passives are 0201). Clean stale '01005/0201' text in BOM desc to prevent accidental 01005 procurement."),
        "U5-06C": ("P1_LEGACY_STUB_PADS_DMG2301L", "00_MASTER", "HALO_R6R2:DMG2301L (4x SOT-23-3) still uses 0.22x0.30mm legacy stub pads; upgrade to IPC SOT-23-3 before fab. Active LCSC/DigiKey stock."),
        "U5-06D": ("P1_LEGACY_STUB_PADS_REF3312", "00_MASTER", "HALO_R6R2:REF3312 (2x SC70-3) still uses 0.22x0.30mm legacy stub pads; upgrade to IPC SC70-3 before fab. UNDER_REWORK locked."),
        "U5-20": ("PASS_VERIFIED_IN_8E0A2CEE", "00_MASTER + 05_SCM", "Passive 7D040000E01 (LCSC C648970 45k+, MOQ5 ¥8.19) + XTAL_2016_4P_CCW_IPC verified. Note Y1.3 currently has 1 of the 11 legacy 0.35/0.20mm VIPs (dog-bone in Phase-C)."),
        "U5-05B": ("PASS_VERIFIED_UNDER_REWORK", "00_MASTER + 04_ME", "Active -20V/83mOhm onsemi NTS4101PT1G (0.90mm typ / 1.00mm max Case 419, DigiKey 32k+ MOQ10 ¥21.30) + IPC SOT-323 verified. UNDER_REWORK locked."),
        "U5-05A": ("PASS_VERIFIED_UNDER_REWORK", "00_MASTER", "MCP6566T-E/LT (DigiKey 56k+ @ $0.64) + IPC SC70-5 verified. UNDER_REWORK locked."),
        "U5-05K": ("PASS_POLARITY_FIXED_UNDER_REWORK", "00_MASTER", "10x ROHM RB521CM-30T2R (LCSC C236125 20k+, MOQ20 ¥8.19) Pin 1=K/Pin 2=A polarity fixed in 8e0a2cee. Needs 0.08mm stencil. UNDER_REWORK locked."),
        "U5-05L": ("PASS_IPC_UNDER_REWORK", "00_MASTER", "24x 0201 IPC verified; UNDER_REWORK locked."),
        "U5-05M": ("PASS_IPC_UNDER_REWORK", "00_MASTER + 02_FW", "31x 0201 IPC verified (MOQ ¥10.32); UNDER_REWORK locked."),
        "U5-01": ("PASS_EPAD_VERIFIED", "00_MASTER + 06_EDA", "ESP32-S3FH4R2 (LCSC C3013940 5k+) + QFN56_ESP32S3_EPAD_IPC (3.40x3.40mm EPAD) verified."),
        "U5-02": ("P1_LCSC_OOS_ALT_READY", "00_MASTER", "TCA6408ARSVR UQFN-16 IPC verified (Pin 1=RESET# fixed); LCSC OOS -> drop-in alt CAND-03 TCA6408ARGTR (LCSC C181499 12k+, QFN-16) ready."),
        "U5-11": ("PASS_LGA14_VERIFIED", "00_MASTER", "BMI270 upgraded to real LGA14_BMI270_BOSCH_IPC (3-4-3-4 layout, VDD=VDDIO=3.3V). Active LCSC stock."),
        "U5-21": ("P1_LCSC_OOS_ALT_READY", "00_MASTER", "2450AT18A100E upgraded to real ANT_2450AT18A100E_3216_IPC; LCSC OOS -> alt CAND-05 RFANT3216120A5T (LCSC 4.5k+) requires VNA tuning."),
        "U5-27": ("RFQ_OPEN_PACK142_PRIORITY", "OWNER + 00_MASTER + 04_ME", "RFQ-02 OPEN (0% formal quote). PACK-142 priority (2x LP400718 = 1.60g, ¥175 MOQ, 400mW low-SOC cap) vs PACK-149 backup (+¥75, +0.55g, 545mW @ 3.20V)."),
        "U5-28": ("RFQ_OPEN_PACK142_PRIORITY", "OWNER + 00_MASTER + 04_ME", "RFQ-01 OPEN (0% formal quote). PACK-149 adds 3rd SKU GRP220550 (+¥75 MOQ & PCB2 U24 BQ29703 asymmetry). Missing Grepow formal quote/PCM drawing/weighed mass."),
        "U5-15": ("RFQ_OPEN", "OWNER + 04_ME", "RFQ-05 OPEN (0% formal quote); 0712 12x7x2.0mm speaker datasheet, STEP, weighed mass & quote pending."),
        "U5-18": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN (0% formal quote); ME-02 adopted zero-mold MECH-11 2x4 1.27mm pogo + N52 carrier."),
        "U5-32": ("RFQ_OPEN_MECH05_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN (0% formal quote); ME-02 MECH-05 hybrid SLA+SLS (~¥120/2 sets vs ¥240 MJF)."),
        "U5-37": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN; CAND-14 HRO TYPE-C-31-M-12 (C165948 290k+) replaces 0-stock USB4105-GF-A on Dock."),
        "U5-38": ("RFQ_OPEN_MECH08_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN; MECH-08 JLC Black SLA dock shell (~¥40-45 vs ¥65 PA12)."),
    }

    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "bom_id", "category", "subsystem", "change_vs_r6r2", "change_vs_ab28e60c",
            "eco_wave", "qty_unit", "ab28e60c_mpn", "master_8e0a2cee_mpn", "scm_s1_audited_mpn",
            "package_verified", "moq_master", "moq_scm_verified", "master_moq_cash_cny",
            "scm_s1_tax_incl_cash_cny", "cash_delta_s1_vs_master_cny", "mass_g",
            "channel_s1", "lifecycle_and_stock", "engineering_status",
            "reconciliation_verdict", "action_owner", "audit_notes",
        ])
        for row in r1c_bom:
            bid = row["id"]
            r2 = m_r2.get(bid)
            rab = m_ab.get(bid)
            s0 = s0_map[bid]
            s1 = s1_map[bid]
            ce = base_cat[bid]

            if r2 is None:
                chg_r2 = "ADDED_IN_8E0A2CEE" if rab is None else "ADDED_VS_R6R2"
            elif r2 != row:
                chg_r2 = "MODIFIED_VS_R6R2"
            else:
                chg_r2 = "UNCHANGED"

            if rab is None:
                chg_ab = "ADDED_IN_8E0A2CEE"
            elif rab != row:
                chg_ab = "MODIFIED_IN_8E0A2CEE"
            else:
                chg_ab = "UNCHANGED"

            if bid in ("U5-22B", "U5-05N"):
                wave = "IC01_R1C_NEW_LINE"
            elif chg_ab == "MODIFIED_IN_8E0A2CEE":
                wave = "IC01_R1C_MODIFIED"
            elif bid in ("U5-05J", "U5-05K", "U5-05L", "U5-05M"):
                wave = "IC01_PRIOR_ECO"
            else:
                wave = "BASELINE"

            verdict, owner, notes = verdict_overrides.get(
                bid,
                (
                    "PASS_UNDER_REWORK_LOCKED" if ce["engineering_status"] == "UNDER_REWORK" else "PASS_RECONCILED",
                    "05_SCM",
                    ce.get("notes", ""),
                ),
            )
            w.writerow([
                bid, row["cat"], row["sub"], chg_r2, chg_ab, wave, row["qty_unit"],
                rab["mpn"] if rab else "NONE",
                row["mpn"],
                s1["active_mpn"],
                ce["package"],
                row["moq"],
                s1["order_qty"],
                f"{s0['line_cash_cny']:.2f}",
                f"{s1['line_cash_cny']:.2f}",
                f"{round(s1['line_cash_cny'] - s0['line_cash_cny'], 2):+.2f}",
                row["mass_g"],
                s1["channel"],
                f"{ce['lifecycle_status']} (stock={ce['stock_qty']})",
                ce["engineering_status"],
                verdict,
                owner,
                notes,
            ])


def run_all_and_export() -> Dict[str, Any]:
    r6r1_bom = load_bom_csv(DATA_DIR / "baseline_r6r1_bom_readonly.csv")
    r6r2_bom = load_bom_csv(DATA_DIR / "baseline_r6r2_bom_readonly.csv")
    r6r3_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_ic01_284696a2_bom_readonly.csv")
    ab28_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_ic01r1b_ab28e60c_bom_readonly.csv")
    r1c_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_ic01r1c_8e0a2cee_bom_readonly.csv")

    base_catalog = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    eco_data = load_json(DATA_DIR / "r3_eco_deltas.json")

    catalog_r6r2 = build_r3_merged_catalog(base_catalog)
    catalog_ic01 = build_ic01_r6r3_catalog(base_catalog)
    catalog_r1b = build_ic01_r1b_ab28e60c_catalog(base_catalog)
    catalog_r1c = build_ic01_r1c_8e0a2cee_catalog(base_catalog)
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    ref_r6r1 = evaluate_reference_baseline(r6r1_bom)
    ref_r6r2 = evaluate_reference_baseline(r6r2_bom)
    ref_r6r3 = evaluate_reference_baseline(r6r3_bom)
    ref_ab28 = evaluate_reference_baseline(ab28_bom)
    ref_r1c = evaluate_reference_baseline(r1c_bom)

    # 1. Legacy R6-R2 (60-line) scenarios preserved for continuity
    scenarios_out: Dict[str, Any] = {}
    pack149_checks: Dict[str, float] = {}
    for spec in get_r3_scenarios():
        res = evaluate_r3_scenario(r6r2_bom, catalog_r6r2, mfg_merged, r3_mfg, eco_data, spec, is_r6r3_bom=False)
        scenarios_out[spec.scenario_id] = {k: v for k, v in res.items() if k != "lines"}
        if spec.scenario_id in (
            "R3-S1-AUDITED-TH-DEFAULT", "R3-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            "R3-S2B-EXEC-WITH-ME01-ADOPTED", "R3-S2C-EXEC-LAB-SELF-ASM",
            "R3-S2D-PAID-POFV-OPTION", "R3-S3-POST-RFQ-ASSUMPTION",
        ):
            spec149 = R3ScenarioSpec(**{**spec.__dict__, "pack_variant": "PACK-149"})
            res149 = evaluate_r3_scenario(r6r2_bom, catalog_r6r2, mfg_merged, r3_mfg, eco_data, spec149, is_r6r3_bom=False)
            pack149_checks[spec.scenario_id] = res149["totals"]["per_set_cash_cny"]

    # 2. Prior IC01-R1 (63-line 284696a2) scenarios preserved for deterministic continuity (test_08/test_09)
    ic01_scenarios_out: Dict[str, Any] = {}
    ic01_pack149_checks: Dict[str, float] = {}
    ic01_full_map: Dict[str, Dict[str, Any]] = {}
    for spec in get_ic01_r6r3_scenarios():
        res = evaluate_r3_scenario(r6r3_bom, catalog_ic01, mfg_merged, r3_mfg, eco_data, spec, is_r6r3_bom=True)
        ic01_full_map[spec.scenario_id] = res
        ic01_scenarios_out[spec.scenario_id] = {k: v for k, v in res.items() if k != "lines"}
        if spec.scenario_id in (
            "IC01-S0-MASTER-NOMINAL", "IC01-S1-AUDITED-TH-DEFAULT",
            "IC01-S2A-EXEC-SPLIT4L-CONSERVATIVE", "IC01-S2B-EXEC-WITH-ME02-ADOPTED",
            "IC01-S2C-EXEC-LAB-SELF-ASM", "IC01-S2D-PAID-POFV-OPTION",
            "IC01-S3-POST-RFQ-ASSUMPTION",
        ):
            spec149 = R3ScenarioSpec(**{**spec.__dict__, "pack_variant": "PACK-149"})
            res149 = evaluate_r3_scenario(r6r3_bom, catalog_ic01, mfg_merged, r3_mfg, eco_data, spec149, is_r6r3_bom=True)
            ic01_pack149_checks[spec.scenario_id] = res149["totals"]["per_set_cash_cny"]

    waterfall_28 = compute_master_vs_scm_waterfall(
        ic01_full_map["IC01-S0-MASTER-NOMINAL"],
        ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"],
        added_ids={"U5-05J", "U5-05K", "U5-05L"},
        label_prefix="284696a2",
    )

    # 3. Prior IC01-R1-B (64-line ab28e60c) scenarios preserved for deterministic continuity (test_12)
    r1b_scenarios_out: Dict[str, Any] = {}
    r1b_pack149_checks: Dict[str, float] = {}
    r1b_full_map: Dict[str, Dict[str, Any]] = {}
    for spec in get_ic01_r1b_ab28e60c_scenarios():
        res = evaluate_r3_scenario(ab28_bom, catalog_r1b, mfg_merged, r3_mfg, eco_data, spec, is_r6r3_bom=True)
        r1b_full_map[spec.scenario_id] = res
        r1b_scenarios_out[spec.scenario_id] = {k: v for k, v in res.items() if k != "lines"}
        if spec.scenario_id in (
            "R1B-S0-MASTER-NOMINAL", "R1B-S1-AUDITED-TH-DEFAULT",
            "R1B-S2A-EXEC-SPLIT4L-NO-ME02", "R1B-S2B-EXEC-TH-SELECTIVE-ME02",
            "R1B-S2C-EXEC-TH-LAB-SELF-ASM", "R1B-S2D-MIN-POFV-PCB12-SEL-SMT",
            "R1B-S2E-MIN-POFV-PCB12-LAB", "R1B-S3-POST-RFQ-ASSUMPTION",
        ):
            spec149 = R3ScenarioSpec(**{**spec.__dict__, "pack_variant": "PACK-149"})
            res149 = evaluate_r3_scenario(ab28_bom, catalog_r1b, mfg_merged, r3_mfg, eco_data, spec149, is_r6r3_bom=True)
            r1b_pack149_checks[spec.scenario_id] = res149["totals"]["per_set_cash_cny"]

    waterfall_ab28 = compute_master_vs_scm_waterfall(
        r1b_full_map["R1B-S0-MASTER-NOMINAL"],
        r1b_full_map["R1B-S1-AUDITED-TH-DEFAULT"],
        added_ids={"U5-05J", "U5-05K", "U5-05L", "U5-05M"},
        label_prefix="ab28e60c",
    )

    # 4. Authoritative IC01-R1-C scenarios anchored strictly to 00_MASTER @ 8e0a2cee (66 lines, 314 FPs)
    r1c_scenarios_out: Dict[str, Any] = {}
    r1c_pack149_checks: Dict[str, float] = {}
    r1c_full_map: Dict[str, Dict[str, Any]] = {}
    for spec in get_ic01_r1c_8e0a2cee_scenarios():
        res = evaluate_r3_scenario(r1c_bom, catalog_r1c, mfg_merged, r3_mfg, eco_data, spec, is_r6r3_bom=True)
        r1c_full_map[spec.scenario_id] = res
        r1c_scenarios_out[spec.scenario_id] = {k: v for k, v in res.items() if k != "lines"}
        if spec.scenario_id in (
            "R1C-S0-MASTER-NOMINAL", "R1C-S1-AUDITED-TH-DEFAULT",
            "R1C-S2A-EXEC-SPLIT4L-NO-ME02", "R1C-S2B-EXEC-TH-SELECTIVE-ME02",
            "R1C-S2C-EXEC-TH-LAB-SELF-ASM", "R1C-S2D-MIN-POFV-PCB12-SEL-SMT",
            "R1C-S2E-MIN-POFV-PCB12-LAB", "R1C-S3-POST-RFQ-ASSUMPTION",
        ):
            spec149 = R3ScenarioSpec(**{**spec.__dict__, "pack_variant": "PACK-149"})
            res149 = evaluate_r3_scenario(r1c_bom, catalog_r1c, mfg_merged, r3_mfg, eco_data, spec149, is_r6r3_bom=True)
            r1c_pack149_checks[spec.scenario_id] = res149["totals"]["per_set_cash_cny"]

    waterfall_8e0a = compute_master_vs_scm_waterfall(
        r1c_full_map["R1C-S0-MASTER-NOMINAL"],
        r1c_full_map["R1C-S1-AUDITED-TH-DEFAULT"],
        added_ids={"U5-05J", "U5-05K", "U5-05L", "U5-05M", "U5-22B", "U5-05N"},
        label_prefix="8e0a2cee",
    )

    # Export authoritative 66-line BOM_RECONCILIATION.csv on 8e0a2cee
    export_bom_reconciliation_r1c_csv(
        r6r2_bom, ab28_bom, r1c_bom, catalog_r1c,
        r1c_full_map["R1C-S0-MASTER-NOMINAL"],
        r1c_full_map["R1C-S1-AUDITED-TH-DEFAULT"],
        SOURCING_DIR / "BOM_RECONCILIATION.csv",
    )

    # Export authoritative 66-line QTY1_CASH_COST.csv AND synced QTY1_CASH_BREAKDOWN_R3.csv on 8e0a2cee
    key_ids = [
        "R1C-S0-MASTER-NOMINAL",
        "R1C-S1-AUDITED-TH-DEFAULT",
        "R1C-S2A-EXEC-SPLIT4L-NO-ME02",
        "R1C-S2B-EXEC-TH-SELECTIVE-ME02",
        "R1C-S2C-EXEC-TH-LAB-SELF-ASM",
        "R1C-S2D-MIN-POFV-PCB12-SEL-SMT",
        "R1C-S2E-MIN-POFV-PCB12-LAB",
        "R1C-S3-POST-RFQ-ASSUMPTION",
        "R1C-S4-HIGH-RISK-P90",
    ]
    rows_cash = []
    rows_cash.append([
        "bom_id", "category", "subsystem", "engineering_status", "master_8e0a2cee_mpn", "mass_g",
        "S0_master_8e0a_nominal_cny", "S1_r1c_audited_th_cny", "S2A_exec_no_me02_cny",
        "S2B_exec_th_me02_cny", "S2C_th_lab_self_cny", "S2D_min_pofv_sel_cny",
        "S2E_min_pofv_lab_cny", "S3_post_rfq_assump_cny", "S4_high_risk_p90_cny", "procurement_lock",
    ])
    for idx in range(len(r1c_bom)):
        r0 = r1c_full_map["R1C-S0-MASTER-NOMINAL"]["lines"][idx]
        rows_cash.append([
            r0["bom_id"], r0["category"], r0["subsystem"], r0["engineering_status"],
            r0["original_mpn"], r1c_bom[idx]["mass_g"],
            *[f"{r1c_full_map[k]['lines'][idx]['line_cash_cny']:.2f}" for k in key_ids],
            r0["procurement_lock"],
        ])
    rows_cash.append([
        "ECO_AND_FREIGHT", "System_Adders", "Cross-Window", "CANDIDATE",
        "Overseas DigiKey/Mouser/Hazmat Freight + Fallback I2C Mux (P90 only; ECO-02/03=0)", "0.000",
        *[
            f"{round(r1c_full_map[k]['totals']['overseas_digikey_freight_cny'] + r1c_full_map[k]['totals']['overseas_hazmat_lipo_freight_cny'] + r1c_full_map[k]['totals']['eco_incremental_cash_cny'], 2):.2f}"
            for k in key_ids
        ],
        "HOLD_CANDIDATE_OR_RFQ",
    ])
    rows_cash.append([
        "GRAND_TOTAL_PACK142", "TOTAL", "A0_QTY1", "SUMMARY",
        "True QTY=1 Tax-Included Cash Outlay on 8e0a2cee 66-Line BOM (PACK-142)",
        str(r1c_full_map["R1C-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"]),
        *[f"{r1c_full_map[k]['totals']['per_set_cash_cny']:.2f}" for k in key_ids],
        "NOT_FOR_FAB_NO_PO",
    ])
    rows_cash.append([
        "GRAND_TOTAL_PACK149", "TOTAL", "A0_QTY1", "SUMMARY",
        "True QTY=1 Tax-Included Cash Outlay on 8e0a2cee 66-Line BOM (PACK-149 +¥75 3rd cell MOQ)",
        str(round(r1c_full_map["R1C-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"] + 0.55, 3)),
        *[
            f"{r1c_pack149_checks[k]:.2f}" if k in r1c_pack149_checks else f"{round(r1c_full_map[k]['totals']['per_set_cash_cny'] + 75.0, 2):.2f}"
            for k in key_ids
        ],
        "NOT_FOR_FAB_NO_PO",
    ])
    rows_cash.append([
        "FORMAL_RFQ_QUOTE_PCT", "GOVERNANCE", "RFQ_5GROUPS", "AUDIT",
        "Verified Formal Signed Supplier Quote Coverage (0/5 RFQs CLOSED)", "0.000",
        *[f"{r1c_full_map[k]['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}%" for k in key_ids],
        "5_RFQS_OPEN",
    ])

    for target_csv in (SOURCING_DIR / "QTY1_CASH_COST.csv", SOURCING_DIR / "QTY1_CASH_BREAKDOWN_R3.csv"):
        with target_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerows(rows_cash)

    # Export Incremental BOM R3/IC01-R1-C ECO CSV
    inc_csv = SOURCING_DIR / "INCREMENTAL_BOM_R3_ECO.csv"
    with inc_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "eco_id", "source_window", "bom_id", "status", "mpn", "qty_unit", "moq",
            "unit_cny_tax_incl", "qty1_cash_delta_cny", "mass_delta_g", "lead_time_days",
            "price_type", "applied_in_r6r3_csv", "notes",
        ])
        for e in eco_data["eco_items"]:
            w.writerow([
                e["eco_id"], e["source_window"], e["bom_id"], e["status"], e["mpn"],
                e["qty_unit"], e["moq"], e["unit_cny_tax_incl"], e["qty1_cash_delta_cny"],
                e["mass_delta_g"], e["lead_time_days"], e["price_type"],
                e.get("applied_in_r6r3_csv", False), e["notes"],
            ])

    # Export R6-R1 -> R6-R2 diff report (strict LF)
    m1 = {r["id"]: r for r in r6r1_bom}
    diffs_12 = [r for r in r6r2_bom if m1.get(r["id"]) != r]
    lines_12 = [
        "# ZYD HALO SCM-02｜增量 BOM 差异报告（R6-R1 → R6-R2）",
        "",
        f"- **R6-R1 基准**：{ref_r6r1['line_count']} 行，单套净物料 ¥{ref_r6r1['unit_cost_cny']:.2f}，名义现金 ¥{ref_r6r1['qty1_moq_cash_cny']:.2f}，质量 {ref_r6r1['mass_g']:.3f} g",
        f"- **R6-R2 基准**：{ref_r6r2['line_count']} 行，单套净物料 ¥{ref_r6r2['unit_cost_cny']:.2f}，名义现金 ¥{ref_r6r2['qty1_moq_cash_cny']:.2f}，质量 {ref_r6r2['mass_g']:.3f} g",
        "",
        "| BOM行 | 变更类型 | R6-R2 MPN | 现金变动(CNY) | SCM-02 审计结论 |",
        "|---|---|---|---:|---|",
    ]
    for r in diffs_12:
        old = m1[r["id"]]
        dc = float(r["moq_cash_cny"]) - float(old["moq_cash_cny"])
        lines_12.append(f"| `{r['id']}` | 描述/规格更新 | `{r['mpn']}` | {dc:+.2f} | 保留 `UNDER_REWORK` 硬锁定 |")
    _write_lf(REPORTS_DIR / "incremental_diff_r6r1_to_r6r2.md", "\n".join(lines_12) + "\n")

    # Export IC01-R1-C ab28e60c -> 8e0a2cee diff report (strict LF)
    mab = {r["id"]: r for r in ab28_bom}
    diffs_ab_r1c = [r for r in r1c_bom if mab.get(r["id"]) != r]
    lines_23 = [
        "# ZYD HALO SCM-02 IC01-R1-C｜66 行统一 BOM 差异与独立现金对账报告（`ab28e60c` → MASTER `8e0a2cee`）",
        "",
        f"- **上一轮基准 (`ab28e60c`)**: {ref_ab28['line_count']} 行，名义现金 ¥{ref_ab28['qty1_moq_cash_cny']:.2f}，质量 {ref_ab28['mass_g']:.3f} g",
        f"- **本轮固定 MASTER 输入 (`8e0a2cee`, SHA `668c7639...`)**: {ref_r1c['line_count']} 行（+2 行 `U5-22B`/`U5-05N` + 10 项核心器件/FPC/价格同步），名义现金 ¥{ref_r1c['qty1_moq_cash_cny']:.2f}，质量 {ref_r1c['mass_g']:.3f} g",
        f"- **05_SCM 独立复算结论**：撤销不兼容顶孔 `CAND-01 (MSM261)` 与 F.Cu 超高 `CAND-02 (FS8205A)`、代入 DigiKey 实盘 1+ 单价及嘉立创 0201 强制标准贴片规则后：`R1C-S1` = **¥{r1c_full_map['R1C-S1-AUDITED-TH-DEFAULT']['totals']['per_set_cash_cny']:.2f}**；`R1C-S2B` = **¥{r1c_full_map['R1C-S2B-EXEC-TH-SELECTIVE-ME02']['totals']['per_set_cash_cny']:.2f}**；`R1C-S2C`（实验室双钢网自装）= **¥{r1c_full_map['R1C-S2C-EXEC-TH-LAB-SELF-ASM']['totals']['per_set_cash_cny']:.2f}**（PACK-142）/ **¥{r1c_pack149_checks['R1C-S2C-EXEC-TH-LAB-SELF-ASM']:.2f}**（PACK-149）；`R1C-S2E`（局部 POFV 自装）= **¥{r1c_full_map['R1C-S2E-MIN-POFV-PCB12-LAB']['totals']['per_set_cash_cny']:.2f}**（PACK-142）/ **¥{r1c_pack149_checks['R1C-S2E-MIN-POFV-PCB12-LAB']:.2f}**（PACK-149）。",
        "",
        "## 1. `ab28e60c` → MASTER `8e0a2cee` 逐行变更（2 行新增 + 10 行修改）",
        "",
        "| BOM行 | 变更类型 | 8e0a2cee MPN | 数量 | Master 名义(CNY) | SCM S1 实盘含税(CNY) | 审计结论 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    s1_r1c_map = {x["bom_id"]: x for x in r1c_full_map["R1C-S1-AUDITED-TH-DEFAULT"]["lines"]}
    for r in diffs_ab_r1c:
        bid = r["id"]
        ctype = "ADDED" if bid not in mab else "MODIFIED"
        s1_cash = s1_r1c_map[bid]["line_cash_cny"]
        note = "已同步"
        if bid == "U5-14":
            note = "在产底孔 DMM-4026-B-I2S-R；实盘 DigiKey 1+ $3.28 -> ¥107.49 (+¥22.29)；核查密封环闭环"
        elif bid == "U5-07B":
            note = "在产 TI CSD85301Q2；实盘 DigiKey 1+ $0.85 -> ¥34.82 (+¥5.82)；核查底部热焊盘"
        elif bid == "U5-16":
            note = "已闭环 GCT USB4505-03-0-A + 4xTH 外壳固定脚 + 9.24mm 槽宽 + 3.16mm 高"
        elif bid == "U5-05J":
            note = "已同步实价 ¥38.51 (备选 180° MMDT3946V-TP 可省 ¥26.22)，UNDER_REWORK 锁死"
        elif bid == "U5-30":
            note = "已补齐第 5 片 L_QR_FPC_8P (¥120 -> ¥135)"
        elif bid == "U5-22B":
            note = "新增 2x TPD1E10B06DPYR 0402 ESD，LCSC 290k+ MOQ20 ¥7.85"
        elif bid == "U5-05N":
            note = "新增 49x 0201 (10 个新料盘 MOQ ¥17.60)；F.Cu 0201 达 37 种触发 JLC 标准贴片"
        lines_23.append(
            f"| `{bid}` | {ctype} | `{r['mpn'][:48]}` | {r['qty_unit']} | ¥{float(r['moq_cash_cny']):.2f} | ¥{s1_cash:.2f} | {note} |"
        )
    lines_23 += [
        "",
        "## 2. MASTER `8e0a2cee` 名义 ¥3,307.45 → SCM `R1C-S1` 独立审计对账桥",
        "",
        "| 差额驱动项 | 金额差额 (CNY) |",
        "|---|---:|",
    ]
    for item in waterfall_8e0a["items"]:
        lines_23.append(f"| {item['driver']} | {item['delta_cny']:+.2f} |")
    lines_23.append(f"| **合计低估差额 (`¥{waterfall_8e0a['master_nominal_r6r3_cny']:.2f} → ¥{waterfall_8e0a['scm_audited_ic01_s1_cny']:.2f}`)** | **{waterfall_8e0a['total_understatement_cny']:+.2f}** |")
    _write_lf(REPORTS_DIR / "incremental_diff_r6r2_to_r6r3_ic01.md", "\n".join(lines_23) + "\n")

    # Export JSON summary
    out_summary = {
        "engine_version": "SCM-02-IC01-R1-C-v2.4",
        "date": "2026-12-05",
        "anchors": {
            "main_management": "c07bf949cba802f962a12e9d8d50810e81f4612f",
            "prior_scm02_head": "bc3fefc8921a8a499305162baeab492f13c9b62e",
            "r2_engineering": "366076e02ee057fcca0ee8e22cde7943366c8b95",
            "master_ic01_284696a2": "284696a2eaba8f5ec571d78a3637cde177cfd4d5",
            "master_ic01_bom_sha256": "e2588ed31d0c9a20bab079ab255cf91d2f98f11afcf87b0f54346c28e91ba29d",
            "master_ic01_r1b_ab28e60c": "ab28e60cec9fb773c69b2308f06a00530b010cae",
            "master_ic01_r1b_bom_sha256": "8139cf34afe6986a4807a1d284c5150b51d0df44282fc8a48779b6a16aea6f1c",
            "master_ic01_r1c_8e0a2cee": "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d",
            "master_ic01_r1c_bom_sha256": "668c76393a0b6d8e41cc6ef3df6a306aaea4c930028c5ef3ce3ded43e5d0053d",
            "scm01_inherited": "0bb61a0365580cce815f883fd13f7c383b189379",
            "qa02_ref": "4bd8abcdc814e5bc62783452b7a6b22d495df809",
            "fw02_ref": "77ff499434d67cc8094db820ef6042b7a71ef368",
            "sw02_ref": "6b7d4934c4ec42394aa3d0737991bcefb84baadf",
            "me02_ref": "b00fd78019b48ca0e567f432983d09c4c64a6fa0",
            "eda03_ref": "31a86f31a53f2a55c82ee5f02b943a0acd9f0c0a",
        },
        "reference_baseline_r6r1": ref_r6r1,
        "reference_baseline_r6r2": ref_r6r2,
        "reference_baseline_r6r3_eco_staging": ref_r6r3,
        "reference_baseline_ic01_r1b_ab28e60c": ref_ab28,
        "reference_baseline_ic01_r1c_8e0a2cee": ref_r1c,
        "historical_266p78_headroom_valid": False,
        "master_r6r3_2766p62_valid_as_real_cash": False,
        "master_ab28e60c_3197p70_valid_as_real_cash": False,
        "master_8e0a2cee_3307p45_valid_as_real_cash": False,
        "master_vs_scm_waterfall": waterfall_28,
        "master_ab28_vs_scm_waterfall": waterfall_ab28,
        "master_8e0a_vs_scm_waterfall": waterfall_8e0a,
        "pack149_per_set_cash_cny": pack149_checks,
        "ic01_pack149_per_set_cash_cny": ic01_pack149_checks,
        "ic01_r1b_pack149_per_set_cash_cny": r1b_pack149_checks,
        "ic01_r1c_pack149_per_set_cash_cny": r1c_pack149_checks,
        "scenarios": scenarios_out,
        "ic01_r6r3_scenarios": ic01_scenarios_out,
        "ic01_r1b_ab28e60c_scenarios": r1b_scenarios_out,
        "ic01_r1c_8e0a2cee_scenarios": r1c_scenarios_out,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    _write_lf(
        REPORTS_DIR / "scm02_r3_scenarios_summary.json",
        json.dumps(out_summary, indent=2, ensure_ascii=False) + "\n",
    )
    return out_summary


if __name__ == "__main__":
    summary = run_all_and_export()
    print("=== IC01-R1-C INDEPENDENT AUDIT ON MASTER 8e0a2cee 66-LINE BOM (314 FPs, PACK-142 / PACK-149) ===")
    for sid, s in summary["ic01_r1c_8e0a2cee_scenarios"].items():
        t = s["totals"]
        p149 = summary["ic01_r1c_pack149_per_set_cash_cny"].get(sid)
        p149_str = f" | PACK-149: ¥{p149:.2f}" if p149 is not None else ""
        print(
            f"{sid:38s} | QTY={s['build_sets']} | ¥{t['per_set_cash_cny']:8.2f}/set{p149_str} "
            f"| vs3000: {t['headroom_vs_3000_cny']:+8.2f} | vs2000: {t['gap_vs_2000_target_cny']:+8.2f} "
            f"| FormalQuote: {s['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}% | Public: {s['by_price_type_pct']['ACTUAL_PUBLIC']:.1f}% | Est: {s['by_price_type_pct']['ENGINEERING_ESTIMATE']:.1f}%"
        )
    print("\n=== MASTER 8e0a2cee ¥3,307.45 -> SCM AUDITED R1C-S1 WATERFALL ===")
    wf = summary["master_8e0a_vs_scm_waterfall"]
    for item in wf["items"]:
        print(f"  {item['delta_cny']:+8.2f} CNY | {item['driver']}")
    print(f"  TOTAL DELTA: {wf['total_understatement_cny']:+.2f} CNY (check={wf['waterfall_check_sum_cny']:+.2f})")
