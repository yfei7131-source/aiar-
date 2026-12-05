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


def compute_master_vs_scm_waterfall(
    s0_res: Dict[str, Any], s1_res: Dict[str, Any]
) -> Dict[str, Any]:
    """Build exact itemized reconciliation from 00_MASTER 284696a2 ¥2,766.62 to SCM Audited IC01-S1."""
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}

    pcb_delta = round(s1_map["U5-29"]["line_cash_cny"] - s0_map["U5-29"]["line_cash_cny"], 2)
    fpc_delta = round(s1_map["U5-30"]["line_cash_cny"] - s0_map["U5-30"]["line_cash_cny"], 2)
    dock_pcb_delta = round(s1_map["U5-35"]["line_cash_cny"] - s0_map["U5-35"]["line_cash_cny"], 2)
    smt_delta = round(s1_map["U5-31"]["line_cash_cny"] - s0_map["U5-31"]["line_cash_cny"], 2)
    freight_delta = round(s1_res["totals"]["overseas_digikey_freight_cny"], 2)

    special_ids = {"U5-29", "U5-30", "U5-35", "U5-31"}
    added_36_ids = {"U5-05J", "U5-05K", "U5-05L"}
    added_36_s0 = round(sum(s0_map[i]["line_cash_cny"] for i in added_36_ids), 2)
    added_36_s1 = round(sum(s1_map[i]["line_cash_cny"] for i in added_36_ids), 2)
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
    return {
        "master_nominal_r6r3_cny": s0_res["totals"]["per_set_cash_cny"],
        "scm_audited_ic01_s1_cny": s1_res["totals"]["per_set_cash_cny"],
        "total_understatement_cny": total_delta,
        "waterfall_check_sum_cny": check_sum,
        "items": [
            {"driver": "U5-29 Paid 6L Standard TH 3-Design Panel (¥150 invalid -> ¥620 paid)", "delta_cny": pcb_delta},
            {"driver": "U5-31 IC01 Audited 1-Side SMT + 3 New F.Cu Extended MPNs (¥300 -> ¥490.76)", "delta_cny": smt_delta},
            {"driver": "Overseas DigiKey/Mouser Express Freight (MCP6566/NST3946/USB4505/T527I107)", "delta_cny": freight_delta},
            {"driver": f"36 Newly Added Parts Live MOQ + 13% VAT incl. real onsemi NST3946DXV6T1G $0.47 (¥{added_36_s0:.2f} -> ¥{added_36_s1:.2f})", "delta_cny": added_36_delta},
            {"driver": "U5-30 5-Piece FPC incl. ME-02 L_QR_FPC_8P (¥120 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15)", "delta_cny": round(fpc_delta + dock_pcb_delta, 2)},
            {"driver": "Existing 56 Component Lines Live Re-Pricing + 13% VAT + Passive XTAL (CAND-34) + GCT USB4505-03-0-A (CAND-42)", "delta_cny": other_comp_vat_delta},
        ],
    }


def export_bom_reconciliation_csv(
    r6r2_bom: List[Dict[str, str]],
    r6r3_old_bom: List[Dict[str, str]],
    r6r3_new_bom: List[Dict[str, str]],
    catalog_ic01: Dict[str, Any],
    s0_res: Dict[str, Any],
    s1_res: Dict[str, Any],
    out_path: Path,
) -> None:
    """Export deterministic 63-line BOM_RECONCILIATION.csv anchoring to 00_MASTER @ 284696a2."""
    m_r2 = {r["id"]: r for r in r6r2_bom}
    m_79 = {r["id"]: r for r in r6r3_old_bom}
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}
    base_cat = catalog_ic01["baseline_items"]

    verdict_overrides = {
        "U5-20": ("P0_FAIL_ACTIVE_XO_DOA", "00_MASTER", "P0 BLOCKER STILL IN 284696a2: OT201640MJBA4SL (LCSC C669085) is ACTIVE CMOS XO! Swap to passive 7D040000E01 (CAND-34) or Epson FA-128 (CAND-35) + fix XTAL_2016 IPC CCW footprint."),
        "U5-16": ("P0_MISMATCH_TOP_VS_MIDMOUNT", "00_MASTER + 04_ME", "BOM lists TOP-MOUNT USB4110-GF-A while PCB3 U-slot needs 0.80mm MID-MOUNT! Lock GCT USB4505-03-0-A (CAND-42, DigiKey 27k+ @ $0.72) AND add TH shell retention stakes to KiCad footprint!"),
        "U5-29": ("P0_COST_AND_DRU_MISMATCH", "00_MASTER + 06_EDA", "BOM CSV still holds invalidated ¥150 free-POFV price (real paid 6L TH panel ¥620 or 2x6L+1x4L split ¥560); update .kicad_dru from 0.35/0.20mm to 0.20/0.40mm TH or get central paid POFV approval."),
        "U5-05J": ("P1_PRICE_AND_STOCK_RECONCILED", "00_MASTER + 04_ME", "284696a2 updated MPN to onsemi NST3946DXV6T1G (pinout Pin1=E1 PNP verified, IPC SOT-563 footprint PASS), BUT real DigiKey/Mouser cut-tape is ~$0.47 (MOQ10 ¥38.51 vs Master ¥5.10) & stock fluctuates (Master confused 23.5k stock w/ dual-PNP NST3906DXV6T1G; ME-02 also made same typo!). Remove invalid SOT-363 alt from desc."),
        "U5-05B": ("P1_NRND_HEIGHT_DECISION", "00_MASTER + 04_ME", "DMP2160UW-7 NRND; 284696a2 SPICE verified DMP2240UW-7 (-20V, LCSC+DigiKey, 0.90-1.10mm max needs ME sign-off); SCM CAND-36 NTS4101PT1G (-20V, 83mOhm, 0.90mm <= 0.95mm) avoids height waiver. Reject -8V NTS2101PT1G & 1.10mm SOT-23 DMP2045U-7."),
        "U5-05A": ("P1_VERIFIED_PAD_UPGRADE_REQ", "00_MASTER", "MCP6566T-E/LT locked by 284696a2 ngspice TB6 (TLV7041 rejected 97,693x Qrev); DigiKey 56k+ @ $0.64 (NOT on LCSC). Legacy TLV3201AIDCKR_SC70_5 pads (0.22x0.30) must upgrade to IPC 0.40x0.65 before SNAP-1."),
        "U5-05K": ("PASS_IPC_UNDER_REWORK", "00_MASTER", "284696a2 upgraded to ROHM IPC SOD-923 (0.45x0.60, 0.40mm gap). LCSC C236125 20k+ stock ($0.05 -> MOQ20 ¥8.19). Needs 0.08mm stencil on B.Cu. UNDER_REWORK locked."),
        "U5-05L": ("PASS_IPC_UNDER_REWORK", "00_MASTER", "284696a2 upgraded to IPC 0201 & cleared all 0.35mm rail keepout violations (36/36 safe). 4 new unique MPN reels (22k/100pF C0G/1.0k/330R) -> ¥6.56 MOQ; +¥20/MPN if JLC Extended SMT. UNDER_REWORK locked."),
        "U5-07B": ("P0_ZERO_STOCK_MANDATORY_ALT", "00_MASTER + 04_ME", "TI CSD85302L (4-PicoSTAR 0.35mm) is 0 stock on DigiKey & LCSC! Swap to FS8205A (CAND-02, SOT-23-6 1.10mm B.Cu only) or ultra-thin CSD85301Q2 (CAND-43, WSON-6 2.0x2.0x0.55mm)."),
        "U5-14": ("P0_EOL_MANDATORY_ALT", "00_MASTER + 04_ME", "Both ICS-43434 and INMP441 are officially EOL! Swap to CAND-01 MSM261S4030H0R (LCSC ~5k+ @ ¥5.00, LGA-6 4.0x3.0x1.00mm) and sync NPTH acoustic port before SNAP-1."),
        "U5-02": ("P1_LCSC_OOS_ALT_READY", "00_MASTER", "TCA6408ARSVR OOS on LCSC; drop-in silicon alt TCA6408ARGTR (CAND-03, LCSC C181499 12k+, QFN-16 3x3x0.75mm) ready."),
        "U5-21": ("P1_LCSC_OOS_ALT_READY", "00_MASTER", "2450AT18A100E frequent LCSC OOS; alt RFANT3216120A5T (CAND-05, LCSC 4.5k+) requires VNA S11 tuning."),
        "U5-27": ("RFQ_OPEN_PACK_DIVERGENCE", "OWNER + 00_MASTER", "RFQ-02 OPEN (0% formal quote). Master BOM models PACK-142 (2x LP400718); ME-02 models PACK-149 (1x LP400718 + 1x GRP220550). Lock pack config in SNAP-1."),
        "U5-28": ("RFQ_OPEN_PACK_DIVERGENCE", "OWNER + 00_MASTER", "RFQ-01 OPEN (0% formal quote). PACK-149 adds 3rd cell MPN GRP220550 (+¥75.00 MOQ cash). Missing Grepow PCM length/DCIR/quote."),
        "U5-15": ("RFQ_OPEN", "OWNER + 04_ME", "RFQ-05 OPEN (0% formal quote); 0712 12x7x2.0mm speaker datasheet, STEP, weighed mass & sample quote pending."),
        "U5-18": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN (0% formal quote); ME-02 adopted zero-mold MECH-11 2x4 1.27mm pogo + N52 carrier (eliminates >¥1,500 mold NRE)."),
        "U5-32": ("RFQ_OPEN_MECH05_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN (0% formal quote); ME-02 exported zero-tooling STLs for MECH-05 hybrid SLA+SLS (~¥120/2 sets vs ¥240 MJF)."),
        "U5-37": ("RFQ_OPEN_MECH11_ALIGNED", "OWNER + 04_ME", "RFQ-03 OPEN; USB4105-GF-A 0 stock on LCSC -> CAND-14 HRO TYPE-C-31-M-12 (C165948 290k+) + MECH-11 dock pogo."),
        "U5-38": ("RFQ_OPEN_MECH08_ALIGNED", "OWNER + 04_ME", "RFQ-04 OPEN; MECH-08 JLC Black SLA dock shell (~¥40-45 vs ¥65 PA12)."),
        "U5-30": ("P1_5TH_FPC_DELTA", "00_MASTER + 04_ME", "Master BOM ¥120 omits 5th FPC L_QR_FPC_8P; SCM audited 5-pc FPC = ¥135 (¥95 panelized in S2B)."),
        "U5-31": ("P0_EXTENDED_SMT_UNDERSTATED", "05_SCM + 00_MASTER", "Master BOM ¥300 omits real ¥20/MPN JLC Econ Extended feeder fees (+¥190.76 in S1 = ¥490.76); Selective Core SMT (¥237.70) or Lab Dual-Stencil (¥80) required to stay <=¥3,000."),
        "U5-12": ("P1_PLACEHOLDER_BGA_FOOTPRINT", "00_MASTER", "BQ27427YZFR DSBGA-9 (1.62x1.58x0.625mm, 0.5mm pitch) uses synthetic perimeter-9 footprint in 284696a2; alt CAND-08 CW2015CHBD (TDFN-8) eliminates BGA."),
        "U5-01": ("P1_PLACEHOLDER_QFN_NO_EPAD", "00_MASTER", "ESP32-S3FH4R2 LCSC C3013940 5k+ stock ($3.33). 284696a2 footprint lacks EPAD Pin 57 & uses logical pins (G01/G31 pre-fab blocker)."),
        "U5-11": ("P1_PLACEHOLDER_LGA14_PINS", "00_MASTER", "BMI270 ECO-03 VDDIO=3.3V verified valid by Bosch datasheet (saves PCA9306). 284696a2 footprint uses logical pins vs physical LGA-14 (G01/G31 blocker)."),
        "U5-19B": ("P1_PLACEHOLDER_4SIDED_DF40C", "00_MASTER", "DF40C-10DP/10DS (1.50mm mated) cleared SPK_R at (29.50,3.90), but 284696a2 footprint is synthetic 4-sided instead of Hirose 2x5 0.40mm dual-row."),
    }

    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "bom_id", "category", "subsystem", "change_vs_r6r2", "change_vs_79af0b68",
            "is_new_36_part", "qty_unit", "r6r2_mpn", "master_284696a2_mpn", "scm_s1_audited_mpn",
            "package_verified", "moq_master", "moq_scm_verified", "master_moq_cash_cny",
            "scm_s1_tax_incl_cash_cny", "cash_delta_s1_vs_master_cny", "mass_g",
            "channel_s1", "lifecycle_and_stock", "engineering_status",
            "reconciliation_verdict", "action_owner", "audit_notes",
        ])
        for row in r6r3_new_bom:
            bid = row["id"]
            r2 = m_r2.get(bid)
            r79 = m_79.get(bid)
            s0 = s0_map[bid]
            s1 = s1_map[bid]
            ce = base_cat[bid]

            if r2 is None:
                chg_r2 = "ADDED_NEW_36_PART"
            elif r2 != row:
                chg_r2 = "MODIFIED_VS_R6R2"
            else:
                chg_r2 = "UNCHANGED"

            if r79 is None:
                chg_79 = "ADDED"
            elif r79 != row:
                chg_79 = "MODIFIED_IN_284696a2"
            else:
                chg_79 = "UNCHANGED"

            is_36 = "YES" if bid in ("U5-05J", "U5-05K", "U5-05L") else "NO"
            verdict, owner, notes = verdict_overrides.get(
                bid,
                (
                    "PASS_UNDER_REWORK_LOCKED" if ce["engineering_status"] == "UNDER_REWORK" else "PASS_RECONCILED",
                    "05_SCM",
                    ce.get("notes", ""),
                ),
            )
            w.writerow([
                bid, row["cat"], row["sub"], chg_r2, chg_79, is_36, row["qty_unit"],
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


def run_all_and_export() -> Dict[str, Any]:
    r6r1_bom = load_bom_csv(DATA_DIR / "baseline_r6r1_bom_readonly.csv")
    r6r2_bom = load_bom_csv(DATA_DIR / "baseline_r6r2_bom_readonly.csv")
    r6r3_79_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_eco_staging_bom_readonly.csv")
    r6r3_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_ic01_284696a2_bom_readonly.csv")

    base_catalog = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    eco_data = load_json(DATA_DIR / "r3_eco_deltas.json")

    catalog_r6r2 = build_r3_merged_catalog(base_catalog)
    catalog_ic01 = build_ic01_r6r3_catalog(base_catalog)
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    ref_r6r1 = evaluate_reference_baseline(r6r1_bom)
    ref_r6r2 = evaluate_reference_baseline(r6r2_bom)
    ref_r6r3 = evaluate_reference_baseline(r6r3_bom)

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

    # 2. Authoritative IC01-R1 scenarios anchored to exact 00_MASTER @ 284696a2 (63 lines, +36 parts)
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

    waterfall = compute_master_vs_scm_waterfall(
        ic01_full_map["IC01-S0-MASTER-NOMINAL"],
        ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"],
    )

    # Export BOM_RECONCILIATION.csv (63 lines on 284696a2)
    export_bom_reconciliation_csv(
        r6r2_bom, r6r3_79_bom, r6r3_bom, catalog_ic01,
        ic01_full_map["IC01-S0-MASTER-NOMINAL"],
        ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"],
        SOURCING_DIR / "BOM_RECONCILIATION.csv",
    )

    # Export authoritative QTY1_CASH_COST.csv AND synced QTY1_CASH_BREAKDOWN_R3.csv (63 lines on 284696a2)
    key_ids = [
        "IC01-S0-MASTER-NOMINAL",
        "IC01-S1-AUDITED-TH-DEFAULT",
        "IC01-S2A-EXEC-SPLIT4L-CONSERVATIVE",
        "IC01-S2B-EXEC-WITH-ME02-ADOPTED",
        "IC01-S2C-EXEC-LAB-SELF-ASM",
        "IC01-S2D-PAID-POFV-OPTION",
        "IC01-S3-POST-RFQ-ASSUMPTION",
        "IC01-S4-HIGH-RISK-P90",
    ]
    rows_cash = []
    rows_cash.append([
        "bom_id", "category", "subsystem", "engineering_status", "master_284696a2_mpn", "mass_g",
        "S0_master_nominal_invalid_cny", "S1_ic01r1_audited_th_cny", "S2A_exec_no_rfq_cny",
        "S2B_exec_me02_cny", "S2C_lab_self_cny", "S2D_paid_pofv_cny",
        "S3_post_rfq_assump_cny", "S4_high_risk_p90_cny", "procurement_lock",
    ])
    for idx in range(len(r6r3_bom)):
        r0 = ic01_full_map["IC01-S0-MASTER-NOMINAL"]["lines"][idx]
        rows_cash.append([
            r0["bom_id"], r0["category"], r0["subsystem"], r0["engineering_status"],
            r0["original_mpn"], r6r3_bom[idx]["mass_g"],
            *[f"{ic01_full_map[k]['lines'][idx]['line_cash_cny']:.2f}" for k in key_ids],
            r0["procurement_lock"],
        ])
    rows_cash.append([
        "ECO_AND_FREIGHT", "System_Adders", "Cross-Window", "CANDIDATE",
        "Overseas DigiKey/Mouser/Hazmat Freight + Fallback I2C Mux (P90 only; ECO-02/03=0)", "0.000",
        *[
            f"{round(ic01_full_map[k]['totals']['overseas_digikey_freight_cny'] + ic01_full_map[k]['totals']['overseas_hazmat_lipo_freight_cny'] + ic01_full_map[k]['totals']['eco_incremental_cash_cny'], 2):.2f}"
            for k in key_ids
        ],
        "HOLD_CANDIDATE_OR_RFQ",
    ])
    rows_cash.append([
        "GRAND_TOTAL_PACK142", "TOTAL", "A0_QTY1", "SUMMARY",
        "True QTY=1 Tax-Included Cash Outlay on 284696a2 63-Line BOM (PACK-142)",
        str(ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"]),
        *[f"{ic01_full_map[k]['totals']['per_set_cash_cny']:.2f}" for k in key_ids],
        "NOT_FOR_FAB_NO_PO",
    ])
    rows_cash.append([
        "GRAND_TOTAL_PACK149", "TOTAL", "A0_QTY1", "SUMMARY",
        "True QTY=1 Tax-Included Cash Outlay on 284696a2 63-Line BOM (PACK-149 +¥75 3rd cell MOQ)",
        str(ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"]),
        *[
            f"{ic01_pack149_checks[k]:.2f}" if k in ic01_pack149_checks else f"{round(ic01_full_map[k]['totals']['per_set_cash_cny'] + 75.0, 2):.2f}"
            for k in key_ids
        ],
        "NOT_FOR_FAB_NO_PO",
    ])
    rows_cash.append([
        "FORMAL_RFQ_QUOTE_PCT", "GOVERNANCE", "RFQ_5GROUPS", "AUDIT",
        "Verified Formal Signed Supplier Quote Coverage (0/5 RFQs CLOSED)", "0.000",
        *[f"{ic01_full_map[k]['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}%" for k in key_ids],
        "5_RFQS_OPEN",
    ])

    for target_csv in (SOURCING_DIR / "QTY1_CASH_COST.csv", SOURCING_DIR / "QTY1_CASH_BREAKDOWN_R3.csv"):
        with target_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerows(rows_cash)

    # Export Incremental BOM R3/IC01-R1 ECO CSV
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

    # Export IC01-R1 R6-R2 -> 284696a2 diff report (strict LF)
    m2 = {r["id"]: r for r in r6r2_bom}
    diffs_23 = [r for r in r6r3_bom if m2.get(r["id"]) != r]
    lines_23 = [
        "# ZYD HALO SCM-02 IC01-R1｜统一 BOM 差异与对账报告（R6-R2 → MASTER `284696a2`，63 行 / +36 颗器件）",
        "",
        f"- **R6-R2 基准** (`366076e0`): {ref_r6r2['line_count']} 行，名义现金 ¥{ref_r6r2['qty1_moq_cash_cny']:.2f}，质量 {ref_r6r2['mass_g']:.3f} g",
        f"- **MASTER IC01 最新 BOM** (`284696a2`, SHA `e2588ed3...`): {ref_r6r3['line_count']} 行（+3 行 / +36 颗器件），名义现金 ¥{ref_r6r3['qty1_moq_cash_cny']:.2f}（**作废：仍含 U5-29 ¥150**），质量 {ref_r6r3['mass_g']:.3f} g",
        f"- **05_SCM IC01-R1 真实审计对账**：`IC01-R1-S1`（付费 6L 通孔 3 款拼板）= **¥{ic01_full_map['IC01-S1-AUDITED-TH-DEFAULT']['totals']['per_set_cash_cny']:.2f}**（低估 **`+¥{waterfall['total_understatement_cny']:.2f}`**）；推荐可执行路线 `IC01-R1-S2B`（含 0.80 mm 中置 `GCT USB4505-03-0-A`、实价 `onsemi NST3946DXV6T1G` 与无源晶振 `CAND-34`）= **¥{ic01_full_map['IC01-S2B-EXEC-WITH-ME02-ADOPTED']['totals']['per_set_cash_cny']:.2f}**（PACK-142）/ **¥{ic01_pack149_checks['IC01-S2B-EXEC-WITH-ME02-ADOPTED']:.2f}**（PACK-149）；双钢网自焊 `IC01-R1-S2C` = **¥{ic01_full_map['IC01-S2C-EXEC-LAB-SELF-ASM']['totals']['per_set_cash_cny']:.2f}**（PACK-142）/ **¥{ic01_pack149_checks['IC01-S2C-EXEC-LAB-SELF-ASM']:.2f}**（PACK-149）。",
        "",
        "## 1. R6-R2 → MASTER `284696a2` 逐行变更（3 行新增 + 3 行修改）",
        "",
        "| BOM行 | 变更类型 | 284696a2 MPN | 数量 | Master 名义(CNY) | SCM S1 实盘含税(CNY) | 审计结论 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    s1_lines_map = {x["bom_id"]: x for x in ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"]["lines"]}
    for r in diffs_23:
        bid = r["id"]
        ctype = "ADDED (+36)" if bid not in m2 else "MODIFIED"
        s1_cash = s1_lines_map[bid]["line_cash_cny"]
        note = "UNDER_REWORK 锁死"
        if bid == "U5-20":
            note = "P0 阻断: 284696a2 仍为有源 XO OT201640MJBA4SL! S1 按无源 7D040000E01 修正"
        elif bid == "U5-29":
            note = "P0 失真: BOM CSV 仍为 ¥150; S1 按付费 6L 通孔 ¥620 修正"
        elif bid == "U5-05J":
            note = "284696a2 锁定 onsemi NST3946DXV6T1G (Pin1=E1 PNP), 实盘 $0.47 -> ¥38.51 (7.5x Master ¥5.10)"
        lines_23.append(
            f"| `{bid}` | {ctype} | `{r['mpn']}` | {r['qty_unit']} | ¥{float(r['moq_cash_cny']):.2f} | ¥{s1_cash:.2f} | {note} |"
        )
    lines_23 += [
        "",
        "## 2. MASTER `284696a2` 名义 ¥2,766.62 → SCM IC01-R1 审计真实含税现金对账桥",
        "",
        "| 差额驱动项 | 金额差额 (CNY) |",
        "|---|---:|",
    ]
    for item in waterfall["items"]:
        lines_23.append(f"| {item['driver']} | {item['delta_cny']:+.2f} |")
    lines_23.append(f"| **合计低估差额 (`¥2,766.62 → ¥{waterfall['scm_audited_ic01_s1_cny']:.2f}`)** | **{waterfall['total_understatement_cny']:+.2f}** |")
    _write_lf(REPORTS_DIR / "incremental_diff_r6r2_to_r6r3_ic01.md", "\n".join(lines_23) + "\n")

    # Export JSON summary
    out_summary = {
        "engine_version": "SCM-02-IC01-R1-v2.2",
        "date": "2026-12-05",
        "anchors": {
            "main_management": "72420069cd2ab8ac27e9b2ac2e45d0053932aa71",
            "prior_scm02_head": "c06ee9d2799cf8aaa89e17522edb2a3563c84f19",
            "r2_engineering": "366076e02ee057fcca0ee8e22cde7943366c8b95",
            "master_ic01_284696a2": "284696a2eaba8f5ec571d78a3637cde177cfd4d5",
            "master_ic01_bom_sha256": "e2588ed31d0c9a20bab079ab255cf91d2f98f11afcf87b0f54346c28e91ba29d",
            "scm01_inherited": "0bb61a0365580cce815f883fd13f7c383b189379",
            "qa02_ref": "23f32b1906c1cc6852b3aa209dce26c4e537d36b",
            "fw02_ref": "9a7a83e9d28686cb756dd8e4893bd07287e12479",
            "sw02_ref": "6b7d4934c4ec42394aa3d0737991bcefb84baadf",
            "me02_ref": "1fc5cd71f022fb81bed2afdc49448f2cc9be657c",
            "eda03_ref": "6f13e44cc94765f04e1b8fa7be0f8ee1ddecb02e",
        },
        "reference_baseline_r6r1": ref_r6r1,
        "reference_baseline_r6r2": ref_r6r2,
        "reference_baseline_r6r3_eco_staging": ref_r6r3,
        "historical_266p78_headroom_valid": False,
        "master_r6r3_2766p62_valid_as_real_cash": False,
        "master_vs_scm_waterfall": waterfall,
        "pack149_per_set_cash_cny": pack149_checks,
        "ic01_pack149_per_set_cash_cny": ic01_pack149_checks,
        "scenarios": scenarios_out,
        "ic01_r6r3_scenarios": ic01_scenarios_out,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    _write_lf(
        REPORTS_DIR / "scm02_r3_scenarios_summary.json",
        json.dumps(out_summary, indent=2, ensure_ascii=False) + "\n",
    )
    return out_summary


if __name__ == "__main__":
    summary = run_all_and_export()
    print("=== IC01-R1 SCENARIOS ON MASTER 284696a2 BOM (63 LINES, +36 PARTS, PACK-142 / PACK-149) ===")
    for sid, s in summary["ic01_r6r3_scenarios"].items():
        t = s["totals"]
        p149 = summary["ic01_pack149_per_set_cash_cny"].get(sid)
        p149_str = f" | PACK-149: ¥{p149:.2f}" if p149 is not None else ""
        print(
            f"{sid:38s} | QTY={s['build_sets']} | ¥{t['per_set_cash_cny']:8.2f}/set{p149_str} "
            f"| vs3000: {t['headroom_vs_3000_cny']:+8.2f} | vs2000: {t['gap_vs_2000_target_cny']:+8.2f} "
            f"| FormalQuote: {s['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}% | Public: {s['by_price_type_pct']['ACTUAL_PUBLIC']:.1f}% | Est: {s['by_price_type_pct']['ENGINEERING_ESTIMATE']:.1f}%"
        )
    print("\n=== MASTER 284696a2 ¥2,766.62 -> SCM AUDITED IC01-R1-S1 WATERFALL ===")
    wf = summary["master_vs_scm_waterfall"]
    for item in wf["items"]:
        print(f"  {item['delta_cny']:+8.2f} CNY | {item['driver']}")
    print(f"  TOTAL DELTA: {wf['total_understatement_cny']:+.2f} CNY (check={wf['waterfall_check_sum_cny']:+.2f})")
