#!/usr/bin/env python3
"""
ZYD HALO SCM-02 (R5-R6-R3 + IC01) — Incremental BOM, R3 6L Through-Hole/POFV/HDI Process,
36-Part ECO Staging Reconciliation & True QTY=1 Tax-Included Cash Cost Engine.

Inherits SCM-01 (commit 0bb61a0365580cce815f883fd13f7c383b189379) verified catalog & governance
rules while anchoring to BOTH:
  - R6-R2 MASTER BOM (60 lines, SHA-256 896fd37c...) for backward continuity
  - IC01 R6-R3 ECO Staging BOM (63 lines, +36 components, commit 79af0b68..., SHA-256 409970c7...)

Governance Rules:
  - NO free POFV or 0-CNY 3-board panel assumption
  - Historical 266.78 / 263.28 CNY headroom & Master nominal 2,766.62 CNY (U5-29=150) formally invalidated
  - Strict separation of SUPPLIER_QUOTE (0.0%), ACTUAL_PUBLIC, and ENGINEERING_ESTIMATE
  - Strict hard-lock on all UNDER_REWORK power items (15 in R6-R2; 18 in R6-R3) from PO export
  - Strict LF (\n) output on all generated files for 100% byte-identical SHA-256 across Windows/Git/ZIP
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
    formal_quote_pct_note: str = "0.0% formal vendor quotes (5/5 RFQs BLOCKED)"


def _write_lf(path: Path, text: str) -> None:
    """Write UTF-8 text strictly with LF line endings."""
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))


def build_r3_merged_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Upgrade SCM-01 live catalog with verified R6-R2 U5-05H C0G 4.7nF delta (keeping UNDER_REWORK lock)."""
    cat = json.loads(json.dumps(base_catalog))
    cat["metadata"]["catalog_version"] = "2026-12-04-scm02-r3"
    u05h = cat["baseline_items"]["U5-05H"]
    u05h["mpn"] = "GRM0335C1H470J / 4R7C / GRM0335C1E472JE01 (C0G 4.7nF) / R71A103K"
    u05h["public_price_usd"] = 0.0092  # ~¥0.075 tax-incl (100 MOQ -> ¥7.50)
    u05h["notes"] = "R6-R2 PZ3-opt C0G/NP0 4.7nF upgrade (+¥3.50 MOQ cash); remains UNDER_REWORK locked."
    cat["baseline_items"]["U5-05B"]["lifecycle_status"] = "NRND_DIGIKEY_NOT_LCSC"
    return cat


def build_ic01_r6r3_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Build IC01 live audited catalog for 00_MASTER R6-R3 ECO Staging BOM (63 lines, +36 components)."""
    cat = build_r3_merged_catalog(base_catalog)
    cat["metadata"]["catalog_version"] = "2026-12-04-scm02-ic01-r6r3"

    # ECO-01: U5-05A replaced TLV3201AIDCKR -> MCP6566T-E/LT (DigiKey 56k+, NOT on LCSC; still UNDER_REWORK)
    cat["baseline_items"]["U5-05A"].update({
        "mpn": "MCP6566T-E/LT",
        "package": "SC70-5 (2.0x1.25x1.0mm)",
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
        "notes": "R6-R3 ECO-01 open-drain comparator (pinout verified vs TLV3201; DigiKey 56k+ @ $0.56-$0.64; NOT on LCSC; UNDER_REWORK locked).",
    })

    # ECO-05: U5-20 in Master ECO staging is OT201640MJBA4SL (P0 BLOCKER: ACTIVE CMOS XO, NOT PASSIVE XTAL!)
    cat["baseline_items"]["U5-20"].update({
        "mpn": "OT201640MJBA4SL",
        "package": "SMD2016-4P (2.0x1.6x0.8mm ACTIVE XO!)",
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
        "notes": "P0 HARDWARE DOA BLOCKER: OT201640MJBA4SL (LCSC C669085, YXC YSO110TR) is an ACTIVE CMOS oscillator requiring VDD on Pin 4, NOT a passive crystal! Must swap to CAND-34 (7D040000E01 LCSC C648970) or CAND-35 (Epson FA-128).",
    })

    # ECO-01 NEW LINE 1 (+4 pcs): U5-05J MMDT3946V-TP (SOT-563 complementary NPN/PNP)
    cat["baseline_items"]["U5-05J"] = {
        "mpn": "MMDT3946V-TP",
        "package": "SOT-563 (1.6x1.6x0.55mm)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_MOUSER_NOT_LCSC",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "MOUSER_US",
        "lcsc_code": "NOT_STOCKED",
        "public_price_usd": 0.15,
        "vat_included": False,
        "stock_qty": 3000,
        "moq_verified": 10,
        "attrition_qty": 2,
        "smt_library_tier": "CONSIGNED_OR_DIY",
        "board_side": "B.Cu+F.Cu",
        "source_url": "https://www.mouser.com/",
        "notes": "R6-R3 ECO-01 (+4 pcs, UNDER_REWORK locked). MCC SOT-563 complementary NPN/PNP; not stocked on LCSC; Master alt MMDT3946-7-F (SOT-363 1.10mm) is incompatible.",
    }

    # ECO-01 NEW LINE 2 (+8 pcs): U5-05K RB521CM-30T2R (ROHM VMN2M / SOD-923 1.0x0.6x0.4mm)
    cat["baseline_items"]["U5-05K"] = {
        "mpn": "RB521CM-30T2R",
        "package": "VMN2M / SOD-923 (1.0x0.6x0.4mm)",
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
        "notes": "R6-R3 ECO-01 (+8 pcs, UNDER_REWORK locked). Verified in stock on LCSC C236125 (20k+ @ $0.01-$0.05) & DigiKey ($0.34 1+). Ultra-small SOD-923.",
    }

    # ECO-01 NEW LINE 3 (+24 pcs across 6 values / 4 new unique MPN reels): U5-05L
    cat["baseline_items"]["U5-05L"] = {
        "mpn": "RC0201 / GRM0335C1H101JA01D",
        "package": "0201 (0.6x0.3x0.25-0.33mm)",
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
        "notes": "R6-R3 ECO-01 (+24 pcs across 6 values: 4 new MPN reels 22k, 100pF C0G GRM0335C1H101JA01D, 1.0k, 330R + 2 shared 100k/47k; MOQ 200 covers 4 cut-tapes; UNDER_REWORK locked).",
    }

    # Add IC01 verified PASSIVE 40MHz 2016 crystal candidates replacing broken OT201640MJBA4SL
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
        "notes": "Verified true PASSIVE 40MHz +/-10ppm 2016 crystal on LCSC C648970 replacing broken active oscillator OT201640MJBA4SL; fix XTAL_2016 pads & CCW pin order.",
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
        "notes": "Tier-1 Epson passive 40MHz +/-10ppm 2016 crystal (DigiKey SER3753TR-ND, 30,000+ in stock).",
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
            name="R3-S0: Historical R6-R2 Nominal Reference (INVALIDATED: ¥150 free POFV assumption)",
            description="Exact arithmetic reproduction of R6-R2 MASTER BOM (¥2,736.72 PACK-142). Formally INVALIDATED.",
            r3_pcb_profile="HIST_INVALID_150_PROMO",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="R3-S1-AUDITED-TH-DEFAULT",
            name="R3-S1: Audited R6-R2 Baseline — 6L Standard Through-Hole Paid Panel (No Free POFV)",
            description="True QTY=1 tax-included cash baseline on R6-R2 (60 lines) under paid 6L TH panel (¥620) + 5-pc FPC (¥135) + PCA9306.",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="JLC_ECON_1SIDE_AUDITED",
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            name="R3-S2A: Executable R3 Through-Hole (2x6L+1x4L PCB3) + Selective SMT (5 RFQs Unreduced)",
            description="Paid 2x6L+1x4L PCB (¥560), Selective Core SMT (¥237.70), verified LCSC alts, 5 RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2B-EXEC-WITH-ME01-ADOPTED",
            name="R3-S2B: Executable R3 Through-Hole + Selective SMT + ME-01 Adopted Zero-Tooling (MECH-05/11)",
            description="Incorporates MECH-05/11 zero-tooling (battery & speaker RFQs conservatively unreduced).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2C-EXEC-LAB-SELF-ASM",
            name="R3-S2C: Executable R3 Through-Hole + Lab Dual-Stencil Assembly + ME-01 Adopted",
            description="Lowest-cash executable QTY=1 path under paid 2x6L+1x4L Through-Hole PCB using lab dual-stencil reflow.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2D-PAID-POFV-OPTION",
            name="R3-S2D: Conditional Paid 6L POFV (3-Design Panel ¥680) + Selective SMT + ME-01 Adopted",
            description="Conditional scenario if 06_EDA proves 91 via-in-pad holes cannot be dog-boned under non-POFV Through-Hole.",
            r3_pcb_profile="R3_POFV_PAID_PANEL3",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S3-POST-RFQ-ASSUMPTION",
            name="R3-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 5 RFQs Unquoted, Paid PCB)",
            description="Target scenario assuming all 5 domestic RFQs close at public market bands + Lab Dual-Stencil.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S4-HIGH-RISK-P90",
            name="R3-S4: High-Risk P90 (3 Separate Paid 6L Orders + Full 2-Side SMT + Worst-Case RFQ + Hazmat)",
            description="Upper-bound exposure: 3 separate 6L orders (¥1,140), full 2-side SMT (¥710.20), worst-case RFQs + hazmat.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="JLC_STD_2SIDE_FULL",
            apply_eco_ids=["ECO-FW01-01B", "ECO-FW01-02"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-HDI-1STEP-BACKUP",
            name="R3-HDI: 6L 1-Step Blind/Buried HDI Backup Study (HARD BUDGET VIOLATION vs ¥3,000)",
            description="Proves 1+4+1 laser blind/buried HDI (¥4,880 PCB alone) blows ¥3,000 cap.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S5-PILOT-QTY5-AMORTIZED",
            name="R3-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (Paid 2x6L+1x4L + Selective SMT + Post-RFQ)",
            description="Clearly separated QTY=5 pilot amortization (NOT QTY=1 cash!).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def get_ic01_r6r3_scenarios() -> List[R3ScenarioSpec]:
    """Authoritative IC01 scenario suite on 00_MASTER R6-R3 ECO Staging BOM (63 lines, +36 components).
    - Removes PCA9306 (+¥14.76) since ECO-03 (BMI270 VDDIO=3.3V) is verified valid by Bosch datasheet.
    - Replaces broken active oscillator OT201640MJBA4SL (U5-20) with verified passive 2016 crystal CAND-34 (7D040000E01).
    - Keeps all 18 UNDER_REWORK power lines strictly locked (no unapproved power swaps).
    """
    tier_ab_no_rfq_ic01 = [
        "CAND-01", "CAND-02", "CAND-03", "CAND-05", "CAND-34", "CAND-07",
        "CAND-08", "CAND-09", "CAND-11", "CAND-16",
    ]
    tier_ab_plus_me02 = tier_ab_no_rfq_ic01 + ["CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_ic01 = tier_ab_plus_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    return [
        R3ScenarioSpec(
            scenario_id="IC01-S0-MASTER-NOMINAL",
            name="IC01-S0: 00_MASTER R6-R3 ECO Staging Nominal (INVALIDATED: U5-29=¥150 free POFV!)",
            description="Exact arithmetic reproduction of 00_MASTER BOM_r6r3_master_integrated.csv (63 lines, +36 parts = ¥2,766.62 PACK-142). Formally INVALIDATED: retains ¥150 PCB, omits VAT/overseas freight/new F.Cu extended SMT fees, and contains broken active XO OT201640MJBA4SL.",
            r3_pcb_profile="HIST_INVALID_150_PROMO",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S1-AUDITED-TH-DEFAULT",
            name="IC01-S1: Audited R6-R3 ECO Staging Baseline — Paid 6L TH Panel + 36 New Parts + Passive XTAL Fix",
            description="True QTY=1 tax-included cash for 63-line R6-R3 ECO Staging: paid 6L TH 3-design panel (¥620) + 5-pc FPC (¥135) + IC01 audited 1-side SMT (¥490.76 incl. +3 new PCB2 F.Cu Extended MPNs) + 13% VAT + ¥180 overseas freight + zero-part ECO-02/03 (no PCA9306) + passive 2016 XTAL fix (CAND-34).",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="IC01_JLC_ECON_1SIDE_AUDITED",
            apply_candidates=["CAND-34"],
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            name="IC01-S2A: Executable IC01 Through-Hole (2x6L+1x4L) + Selective Core SMT (5 RFQs Unreduced)",
            description="Paid 2x6L+1x4L PCB (¥560), Selective Core SMT (¥237.70; lab mounts discrete 36 new parts via 0.08mm stencil), verified LCSC alts + passive XTAL (CAND-34), 18 UNDER_REWORK locked, 5 RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq_ic01,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2B-EXEC-WITH-ME02-ADOPTED",
            name="IC01-S2B: IC01 Recommended Executable — Paid 2x6L+1x4L + Selective SMT + ME-02 Zero-Tooling",
            description="Recommended executable path on 63-line R6-R3 (+36 parts): paid 2x6L+1x4L (¥560), Selective Core SMT (¥237.70), passive XTAL CAND-34, ME-02 adopted MECH-05/11, 18 UNDER_REWORK locked, battery/speaker RFQs unreduced.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2C-EXEC-LAB-SELF-ASM",
            name="IC01-S2C: Executable Low-Cash — Paid 2x6L+1x4L + Lab Dual-Stencil (0.08mm) + ME-02",
            description="Lowest-cash executable QTY=1 path on 63-line R6-R3 using 0.08mm dual stainless stencils (requires CW2015 TDFN-8 & FS8205A approval + microscope for SOD-923/0201).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S2D-PAID-POFV-OPTION",
            name="IC01-S2D: Conditional Paid 6L POFV (¥680) + Selective SMT + ME-02 Adopted",
            description="Conditional scenario if 06_EDA proves non-POFV routing cannot converge on SNAP-1; zero free POFV assumption.",
            r3_pcb_profile="R3_POFV_PAID_PANEL3",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S3-POST-RFQ-ASSUMPTION",
            name="IC01-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 5 RFQs Open, 18 UNDER_REWORK Locked)",
            description="Target assumption if 5 domestic RFQs close at market bands + paid 2x6L+1x4L + Lab Dual-Stencil + ¥150 reserve intact.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_ic01,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S4-HIGH-RISK-P90",
            name="IC01-S4: High-Risk P90 (3 Separate 6L Orders + IC01 Full 2-Side SMT + Worst-Case RFQ + Hazmat)",
            description="Upper-bound exposure on 63-line R6-R3: 3 separate 6L orders (¥1,140), IC01 2-side SMT (¥761.28), worst-case RFQs + hazmat + fallback I2C mux.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="IC01_JLC_STD_2SIDE_FULL",
            apply_candidates=["CAND-35"],
            apply_eco_ids=["ECO-FW01-01B"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-HDI-1STEP-BACKUP",
            name="IC01-HDI: 6L 1-Step Blind/Buried HDI Backup Study (HARD BUDGET VIOLATION vs ¥3,000)",
            description="Proves 1+4+1 laser blind/buried HDI (¥4,880 PCB alone) violates ¥3,000 hard cap on IC01 R6-R3.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me02,
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="IC01-S5-PILOT-QTY5-AMORTIZED",
            name="IC01-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (Paid 2x6L+1x4L + Selective SMT + Post-RFQ)",
            description="Clearly separated QTY=5 pilot amortization on 63-line R6-R3 (NOT QTY=1 cash!).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_ic01,
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def compute_master_vs_scm_waterfall(
    s0_res: Dict[str, Any], s1_res: Dict[str, Any]
) -> Dict[str, Any]:
    """Build exact itemized penny-for-penny reconciliation from 00_MASTER ¥2,766.62 to SCM Audited IC01-S1."""
    s0_map = {x["bom_id"]: x for x in s0_res["lines"]}
    s1_map = {x["bom_id"]: x for x in s1_res["lines"]}

    pcb_delta = round(s1_map["U5-29"]["line_cash_cny"] - s0_map["U5-29"]["line_cash_cny"], 2)
    fpc_delta = round(s1_map["U5-30"]["line_cash_cny"] - s0_map["U5-30"]["line_cash_cny"], 2)
    dock_pcb_delta = round(s1_map["U5-35"]["line_cash_cny"] - s0_map["U5-35"]["line_cash_cny"], 2)
    smt_delta = round(s1_map["U5-31"]["line_cash_cny"] - s0_map["U5-31"]["line_cash_cny"], 2)
    freight_delta = round(s1_res["totals"]["overseas_digikey_freight_cny"], 2)

    special_ids = {"U5-29", "U5-30", "U5-35", "U5-31"}
    added_36_ids = {"U5-05J", "U5-05K", "U5-05L"}
    added_36_delta = round(
        sum(s1_map[i]["line_cash_cny"] - s0_map[i]["line_cash_cny"] for i in added_36_ids), 2
    )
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
            {"driver": "U5-31 IC01 Audited 1-Side SMT + 3 New PCB2 F.Cu Extended MPNs (¥300 -> ¥490.76)", "delta_cny": smt_delta},
            {"driver": "Overseas DigiKey/Mouser Express Freight (MCP6566/MMDT3946V/T527I107 not on LCSC)", "delta_cny": freight_delta},
            {"driver": "U5-30 5-Piece FPC incl. ME-02 L_QR_FPC_8P (¥120 -> ¥135) & U5-35 Dock 2L (¥20 -> ¥15)", "delta_cny": round(fpc_delta + dock_pcb_delta, 2)},
            {"driver": "36 Newly Added Power Parts Live MOQ + 13% VAT vs Master Nominal (U5-05J/K/L: ¥19.70 -> ¥27.04)", "delta_cny": added_36_delta},
            {"driver": "Existing 56 Component Lines Live Distributor Re-Pricing + 13% VAT + Passive XTAL Fix", "delta_cny": other_comp_vat_delta},
        ],
    }


def run_all_and_export() -> Dict[str, Any]:
    r6r1_bom = load_bom_csv(DATA_DIR / "baseline_r6r1_bom_readonly.csv")
    r6r2_bom = load_bom_csv(DATA_DIR / "baseline_r6r2_bom_readonly.csv")
    r6r3_bom = load_bom_csv(DATA_DIR / "baseline_r6r3_eco_staging_bom_readonly.csv")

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

    # 2. Authoritative IC01 R6-R3 ECO Staging (63-line, +36 parts) scenarios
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

    # Export line-by-line QTY=1 cash breakdown CSV (63 lines, IC01 authoritative) with strict LF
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
    breakdown_csv = SOURCING_DIR / "QTY1_CASH_BREAKDOWN_R3.csv"
    with breakdown_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([
            "bom_id", "category", "subsystem", "engineering_status", "r6r3_mpn", "mass_g",
            "S0_master_nominal_invalid_cny", "S1_ic01_audited_th_cny", "S2A_exec_no_rfq_cny",
            "S2B_exec_me02_cny", "S2C_lab_self_cny", "S2D_paid_pofv_cny",
            "S3_post_rfq_assump_cny", "S4_high_risk_p90_cny", "procurement_lock",
        ])
        for idx in range(len(r6r3_bom)):
            r0 = ic01_full_map["IC01-S0-MASTER-NOMINAL"]["lines"][idx]
            w.writerow([
                r0["bom_id"], r0["category"], r0["subsystem"], r0["engineering_status"],
                r0["original_mpn"], r6r3_bom[idx]["mass_g"],
                *[ic01_full_map[k]["lines"][idx]["line_cash_cny"] for k in key_ids],
                r0["procurement_lock"],
            ])
        w.writerow([
            "ECO_AND_FREIGHT", "System_Adders", "Cross-Window", "CANDIDATE",
            "Overseas DigiKey/Mouser/Hazmat Freight + Fallback I2C Mux (P90 only; ECO-02/03=0)", "0.000",
            *[
                round(
                    ic01_full_map[k]["totals"]["overseas_digikey_freight_cny"]
                    + ic01_full_map[k]["totals"]["overseas_hazmat_lipo_freight_cny"]
                    + ic01_full_map[k]["totals"]["eco_incremental_cash_cny"],
                    2,
                )
                for k in key_ids
            ],
            "HOLD_CANDIDATE_OR_RFQ",
        ])
        w.writerow([
            "GRAND_TOTAL_PACK142", "TOTAL", "A0_QTY1", "SUMMARY",
            "True QTY=1 Tax-Included Cash Outlay on 63-Line R6-R3 ECO Staging (PACK-142)",
            str(ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"]),
            *[ic01_full_map[k]["totals"]["per_set_cash_cny"] for k in key_ids],
            "NOT_FOR_FAB_NO_PO",
        ])

    # Export Incremental BOM R3/IC01 ECO CSV with strict LF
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
        f"- **R6-R1 → R6-R2 净差额**：单套物料 `+¥{ref_r6r2['unit_cost_cny'] - ref_r6r1['unit_cost_cny']:.2f}`，名义现金 `+¥{ref_r6r2['qty1_moq_cash_cny'] - ref_r6r1['qty1_moq_cash_cny']:.2f}`，质量 `+0.000 g`",
        "",
        "## 1. R6-R1 → R6-R2 逐行变更（共 4 行变化，仅 1 行现金变动）",
        "",
        "| BOM行 | 变更类型 | R6-R2 MPN | 现金变动(CNY) | SCM-02 真实供应与规格审计结论 |",
        "|---|---|---|---:|---|",
    ]
    for r in diffs_12:
        old = m1[r["id"]]
        dc = float(r["moq_cash_cny"]) - float(old["moq_cash_cny"])
        lines_12.append(f"| `{r['id']}` | 描述/规格更新 | `{r['mpn']}` | {dc:+.2f} | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |")
    _write_lf(REPORTS_DIR / "incremental_diff_r6r1_to_r6r2.md", "\n".join(lines_12) + "\n")

    # Export IC01 R6-R2 -> R6-R3 ECO Staging diff report (strict LF)
    m2 = {r["id"]: r for r in r6r2_bom}
    diffs_23 = [r for r in r6r3_bom if m2.get(r["id"]) != r]
    lines_23 = [
        "# ZYD HALO SCM-02 IC01｜增量 BOM 差异与对账报告（R6-R2 → R6-R3 ECO Staging，+36 颗器件）",
        "",
        f"- **R6-R2 基准** (`366076e0`): {ref_r6r2['line_count']} 行，名义现金 ¥{ref_r6r2['qty1_moq_cash_cny']:.2f}，质量 {ref_r6r2['mass_g']:.3f} g",
        f"- **R6-R3 ECO Staging** (`79af0b68`): {ref_r6r3['line_count']} 行（+3 行 / +36 颗器件），00_MASTER 名义现金 ¥{ref_r6r3['qty1_moq_cash_cny']:.2f}（**作废：仍含 U5-29 ¥150**），质量 {ref_r6r3['mass_g']:.3f} g",
        f"- **05_SCM IC01 真实审计对账**：`IC01-S1`（付费 6L 通孔 3 款拼板）= **¥{ic01_full_map['IC01-S1-AUDITED-TH-DEFAULT']['totals']['per_set_cash_cny']:.2f}**（00_MASTER 名义口径低估 **`+¥{waterfall['total_understatement_cny']:.2f}`**）；推荐可执行路线 `IC01-S2B`（付费 `2×6L+1×4L` + 精选核心 SMT + ME-02 零模具）= **¥{ic01_full_map['IC01-S2B-EXEC-WITH-ME02-ADOPTED']['totals']['per_set_cash_cny']:.2f}**（PACK-142）/ **¥{ic01_pack149_checks['IC01-S2B-EXEC-WITH-ME02-ADOPTED']:.2f}**（PACK-149）。",
        "",
        "## 1. R6-R2 → R6-R3 ECO Staging 逐行变更（3 行新增 + 3 行修改）",
        "",
        "| BOM行 | 变更类型 | R6-R3 MPN | 数量 | Master 名义现金(CNY) | SCM IC01 含税实盘现金(CNY) | 审计结论 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    s1_lines_map = {x["bom_id"]: x for x in ic01_full_map["IC01-S1-AUDITED-TH-DEFAULT"]["lines"]}
    for r in diffs_23:
        bid = r["id"]
        ctype = "ADDED (+36)" if bid not in m2 else "MODIFIED"
        s1_cash = s1_lines_map[bid]["line_cash_cny"]
        s1_mpn = s1_lines_map[bid]["active_mpn"]
        note = "UNDER_REWORK 锁死" if s1_lines_map[bid]["engineering_status"] == "UNDER_REWORK" else "审计见正文"
        if bid == "U5-20":
            note = "P0 阻断: OT201640MJBA4SL 为有源晶振! S1 已按无源 7D040000E01 修正"
        elif bid == "U5-29":
            note = "P0 失真: Master 仍按 ¥150 计价; S1 修正为付费 6L 通孔 ¥620"
        lines_23.append(
            f"| `{bid}` | {ctype} | `{r['mpn']}` | {r['qty_unit']} | ¥{float(r['moq_cash_cny']):.2f} | ¥{s1_cash:.2f} (`{s1_mpn[:24]}`) | {note} |"
        )
    lines_23 += [
        "",
        "## 2. 00_MASTER 名义 ¥2,766.62 → 05_SCM 审计真实含税现金对账桥",
        "",
        "| 差额驱动项 | 金额差额 (CNY) |",
        "|---|---:|",
    ]
    for item in waterfall["items"]:
        lines_23.append(f"| {item['driver']} | {item['delta_cny']:+.2f} |")
    lines_23.append(f"| **合计低估差额 (`¥2,766.62 → ¥{waterfall['scm_audited_ic01_s1_cny']:.2f}`)** | **{waterfall['total_understatement_cny']:+.2f}** |")
    _write_lf(REPORTS_DIR / "incremental_diff_r6r2_to_r6r3_ic01.md", "\n".join(lines_23) + "\n")

    # Export JSON summary (strict LF)
    out_summary = {
        "engine_version": "SCM-02-IC01-R3-v2.0",
        "date": "2026-12-04",
        "anchors": {
            "main_management": "81b03afa7c0262f8b7ad2db6edc483978b0614c8",
            "r2_engineering": "366076e02ee057fcca0ee8e22cde7943366c8b95",
            "master_r6r3_eco_staging": "79af0b682544151acf443e313ee51a359d41c285",
            "scm01_inherited": "0bb61a0365580cce815f883fd13f7c383b189379",
            "fw02_ref": "9220772352e0f7f7c3b9caadd58e714fa74ac4a1",
            "me02_ref": "6b171f40ac95c26588f3ae3817e2c8edb859106a",
            "eda03_ref": "b7574026d975a7edf1d95a07ec4011dcab1c63a5",
            "qa02_ref": "90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add",
            "sw02_ref": "25aa20bb151f396937a6b3b458f42ab0142330c1",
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
    print("=== IC01 R6-R3 ECO STAGING SCENARIOS (63 LINES, +36 PARTS, PACK-142 / PACK-149) ===")
    for sid, s in summary["ic01_r6r3_scenarios"].items():
        t = s["totals"]
        p149 = summary["ic01_pack149_per_set_cash_cny"].get(sid)
        p149_str = f" | PACK-149: ¥{p149:.2f}" if p149 is not None else ""
        print(
            f"{sid:38s} | QTY={s['build_sets']} | ¥{t['per_set_cash_cny']:8.2f}/set{p149_str} "
            f"| vs3000: {t['headroom_vs_3000_cny']:+8.2f} | vs2000: {t['gap_vs_2000_target_cny']:+8.2f} "
            f"| FormalQuote: {s['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}% | Public: {s['by_price_type_pct']['ACTUAL_PUBLIC']:.1f}% | Est: {s['by_price_type_pct']['ENGINEERING_ESTIMATE']:.1f}%"
        )
    print("\n=== MASTER ¥2,766.62 -> SCM AUDITED IC01-S1 WATERFALL ===")
    wf = summary["master_vs_scm_waterfall"]
    for item in wf["items"]:
        print(f"  {item['delta_cny']:+8.2f} CNY | {item['driver']}")
    print(f"  TOTAL DELTA: {wf['total_understatement_cny']:+.2f} CNY (check={wf['waterfall_check_sum_cny']:+.2f})")
