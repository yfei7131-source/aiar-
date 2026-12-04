#!/usr/bin/env python3
"""
ZYD HALO SCM-02 (R5-R6-R3) — Incremental BOM, R3 6L Through-Hole/POFV/HDI Process
& True QTY=1 Tax-Included Cash Cost Engine.

Inherits SCM-01 (commit 0bb61a0365580cce815f883fd13f7c383b189379) verified catalog & governance
rules while anchoring strictly to R6-R2 MASTER BOM (896fd37c...) and R3 PCB process reality:
  - NO free POFV or 0-CNY 3-board panel assumption
  - Historical 266.78 / 263.28 CNY headroom formally invalidated
  - Strict separation of SUPPLIER_QUOTE (0.0%), ACTUAL_PUBLIC, and ENGINEERING_ESTIMATE
  - Strict hard-lock on all UNDER_REWORK power items from final procurement export
  - Supports R3 cross-window ECO toggles (FW-01 I2C/level-shifter, ME-01 5th FPC/MECH-05/MECH-11)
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


def build_r3_merged_catalog(base_catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Upgrade SCM-01 live catalog with verified R6-R2 U5-05H C0G 4.7nF delta (keeping UNDER_REWORK lock)."""
    cat = json.loads(json.dumps(base_catalog))
    cat["metadata"]["catalog_version"] = "2026-12-04-scm02-r3"
    # Update U5-05H to R6-R2 C0G 4.7nF pricing (still UNDER_REWORK!)
    u05h = cat["baseline_items"]["U5-05H"]
    u05h["mpn"] = "GRM0335C1H470J / 4R7C / GRM0335C1E472JE01 (C0G 4.7nF) / R71A103K"
    u05h["public_price_usd"] = 0.0092  # ~¥0.075 tax-incl (100 MOQ -> ¥7.50)
    u05h["notes"] = "R6-R2 PZ3-opt C0G/NP0 4.7nF upgrade (+¥3.50 MOQ cash); remains UNDER_REWORK locked."
    # Update U5-05B lifecycle status per R6-R2 audit (NRND!)
    cat["baseline_items"]["U5-05B"]["lifecycle_status"] = "NRND_DIGIKEY_NOT_LCSC"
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
    return merged


def evaluate_r3_scenario(
    r6r2_bom: List[Dict[str, str]],
    catalog: Dict[str, Any],
    mfg_merged: Dict[str, Any],
    r3_mfg: Dict[str, Any],
    eco_data: Dict[str, Any],
    spec: R3ScenarioSpec,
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
    res = evaluate_scenario(r6r2_bom, catalog, mfg_merged, sc)

    # Apply incremental R3 ECO items (FW-01 level shifter / I2C option, etc.) cleanly on top
    eco_map = {e["eco_id"]: e for e in eco_data["eco_items"]}
    eco_cash_delta = 0.0
    eco_mass_delta = 0.0
    applied_ecos: List[Dict[str, Any]] = []
    for eid in spec.apply_eco_ids:
        e = eco_map[eid]
        if e.get("applied_in_r6r2_csv", False):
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

    # Recompute exact price_type percentages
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
    # Executable Tier A+B+C verified LCSC alternates (NO UNDER_REWORK touched, NO unquoted RFQ-01/02/05 markdown!)
    # Includes ME-01 adopted MECH-05 (CAND-15) & MECH-11 (CAND-14) explicitly separated in S2A vs S2A_NO_RFQ!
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
            description="Exact arithmetic reproduction of R6-R2 MASTER BOM (¥2,736.72 PACK-142). Formally INVALIDATED as real margin (omits VAT, overseas freight, SMT extended fees, paid 6L PCB).",
            r3_pcb_profile="HIST_INVALID_150_PROMO",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            price_mode="reference",
        ),
        R3ScenarioSpec(
            scenario_id="R3-S1-AUDITED-TH-DEFAULT",
            name="R3-S1: Audited R6-R2 Baseline — 6L Standard Through-Hole Paid Panel (No Free POFV)",
            description="True QTY=1 tax-included cash baseline under R3 Default 6L 0.8mm Through-Hole paid 3-design panel (¥620) + 5-piece FPC (¥135) + audited SMT (¥430.40) + 13% VAT + DigiKey freight + FW-01 level shifter (PCA9306).",
            r3_pcb_profile="R3_TH_PAID_PANEL3",
            assembly_profile="JLC_ECON_1SIDE_AUDITED",
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2A-EXEC-SPLIT4L-CONSERVATIVE",
            name="R3-S2A: Executable R3 Through-Hole (2x6L+1x4L PCB3) + Selective SMT (5 RFQs Unreduced)",
            description="Immediately executable without relying on unquoted 5-group RFQ markdowns: paid 2x6L+1x4L PCB (¥560), Selective Core SMT (¥237.70), verified LCSC replacements (CAND-01..11,16), FW-01 PCA9306 + dual I2C bus, all 15 UNDER_REWORK locked.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_no_rfq,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2B-EXEC-WITH-ME01-ADOPTED",
            name="R3-S2B: Executable R3 Through-Hole + Selective SMT + ME-01 Adopted Zero-Tooling (MECH-05/11)",
            description="Incorporates ME-01 formally adopted MECH-05 hybrid shell & MECH-11 2x4 pogo carrier (RFQ-01/02/05 still conservatively unreduced) under paid 2x6L+1x4L Through-Hole PCB.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2C-EXEC-LAB-SELF-ASM",
            name="R3-S2C: Executable R3 Through-Hole + Lab Dual-Stencil Assembly + ME-01 Adopted",
            description="Lowest-cash executable QTY=1 path under paid 2x6L+1x4L Through-Hole PCB using lab dual-stencil reflow (requires BQ27427->CW2015 TDFN-8 & CSD85302L->FS8205A approval).",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S2D-PAID-POFV-OPTION",
            name="R3-S2D: Conditional Paid 6L POFV (3-Design Panel ¥680) + Selective SMT + ME-01 Adopted",
            description="Conditional scenario if 06_EDA proves 91 via-in-pad holes cannot be dog-boned under non-POFV Through-Hole; requires central SNAP-1 approval, zero free POFV assumption.",
            r3_pcb_profile="R3_POFV_PAID_PANEL3",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S3-POST-RFQ-ASSUMPTION",
            name="R3-S3: Post-RFQ Domestic Target (ASSUMPTION ONLY — 5 RFQs Unquoted, Paid PCB)",
            description="Target scenario assuming all 5 domestic RFQs close at public market bands + Lab Dual-Stencil + Paid 2x6L+1x4L PCB + all 15 UNDER_REWORK locked + ¥150 reserve intact.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S4-HIGH-RISK-P90",
            name="R3-S4: High-Risk P90 (3 Separate Paid 6L Orders + Full 2-Side SMT + Worst-Case RFQ + Hazmat)",
            description="Upper-bound financial exposure: 3 separate 6L orders (¥1,140), full 2-side SMT (¥710.20), worst-case 5-group RFQ + overseas LiPo hazmat freight (+¥160) + FW-01 ECOs.",
            r3_pcb_profile="R3_TH_3_SEPARATE_ORDERS",
            assembly_profile="JLC_STD_2SIDE_FULL",
            apply_eco_ids=["ECO-FW01-01B", "ECO-FW01-02"],
            apply_worst_case_rfq=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-HDI-1STEP-BACKUP",
            name="R3-HDI: 6L 1-Step Blind/Buried HDI Backup Study (HARD BUDGET VIOLATION vs ¥3,000)",
            description="Proves mathematically why 1+4+1 laser blind/buried HDI (¥4,880 PCB NRE alone) blows the ¥3,000 A0 hard cap and must remain Backup Research only.",
            r3_pcb_profile="R3_HDI_1STEP_BACKUP",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_ab_plus_me01,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
        ),
        R3ScenarioSpec(
            scenario_id="R3-S5-PILOT-QTY5-AMORTIZED",
            name="R3-S5: QTY=5 Pilot Batch Per-Set Amortized Cash (Paid 2x6L+1x4L + Selective SMT + Post-RFQ)",
            description="Clearly separated QTY=5 pilot amortization (NOT QTY=1 cash!) showing how fixed PCB/FPC/SMT/MOQ overhead drops per-set cost below ¥2,000 target.",
            r3_pcb_profile="R3_TH_SPLIT_2X6L_1X4L",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            apply_candidates=tier_post_rfq_all,
            apply_eco_ids=["ECO-FW01-01A", "ECO-FW01-02"],
            domestic_freight_consolidated=True,
            build_sets=5,
        ),
    ]


def run_all_and_export() -> Dict[str, Any]:
    r6r2_bom = load_bom_csv(DATA_DIR / "baseline_r6r2_bom_readonly.csv")
    r6r1_bom = load_bom_csv(DATA_DIR / "baseline_r6r1_bom_readonly.csv")
    base_catalog = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    eco_data = load_json(DATA_DIR / "r3_eco_deltas.json")

    catalog = build_r3_merged_catalog(base_catalog)
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    ref_r6r1 = evaluate_reference_baseline(r6r1_bom)
    ref_r6r2 = evaluate_reference_baseline(r6r2_bom)

    scenarios_out: Dict[str, Any] = {}
    pack149_checks: Dict[str, float] = {}
    for spec in get_r3_scenarios():
        res = evaluate_r3_scenario(r6r2_bom, catalog, mfg_merged, r3_mfg, eco_data, spec)
        # Keep summary clean (lines exported to CSV)
        summary_entry = {k: v for k, v in res.items() if k != "lines"}
        scenarios_out[spec.scenario_id] = summary_entry
        if spec.scenario_id in ("R3-S1-AUDITED-TH-DEFAULT", "R3-S2A-EXEC-SPLIT4L-CONSERVATIVE", "R3-S2B-EXEC-WITH-ME01-ADOPTED", "R3-S2C-EXEC-LAB-SELF-ASM", "R3-S2D-PAID-POFV-OPTION", "R3-S3-POST-RFQ-ASSUMPTION"):
            spec149 = R3ScenarioSpec(**{**spec.__dict__, "pack_variant": "PACK-149"})
            res149 = evaluate_r3_scenario(r6r2_bom, catalog, mfg_merged, r3_mfg, eco_data, spec149)
            pack149_checks[spec.scenario_id] = res149["totals"]["per_set_cash_cny"]

    # Export line-by-line QTY=1 cash breakdown CSV comparing S0, S1, S2A, S2B, S2C, S2D, S3, S4
    key_ids = [
        "R3-S0-HIST-INVALID",
        "R3-S1-AUDITED-TH-DEFAULT",
        "R3-S2A-EXEC-SPLIT4L-CONSERVATIVE",
        "R3-S2B-EXEC-WITH-ME01-ADOPTED",
        "R3-S2C-EXEC-LAB-SELF-ASM",
        "R3-S2D-PAID-POFV-OPTION",
        "R3-S3-POST-RFQ-ASSUMPTION",
        "R3-S4-HIGH-RISK-P90",
    ]
    full_map = {
        s.scenario_id: evaluate_r3_scenario(r6r2_bom, catalog, mfg_merged, r3_mfg, eco_data, s)
        for s in get_r3_scenarios()
        if s.scenario_id in key_ids
    }
    breakdown_csv = SOURCING_DIR / "QTY1_CASH_BREAKDOWN_R3.csv"
    with breakdown_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "bom_id", "category", "subsystem", "engineering_status", "r6r2_mpn", "mass_g",
            "S0_hist_invalid_cny", "S1_audited_th_cny", "S2A_exec_no_rfq_cny",
            "S2B_exec_me01_cny", "S2C_lab_self_cny", "S2D_paid_pofv_cny",
            "S3_post_rfq_assump_cny", "S4_high_risk_p90_cny", "procurement_lock",
        ])
        for idx in range(len(r6r2_bom)):
            r0 = full_map["R3-S0-HIST-INVALID"]["lines"][idx]
            w.writerow([
                r0["bom_id"], r0["category"], r0["subsystem"], r0["engineering_status"],
                r0["original_mpn"], r6r2_bom[idx]["mass_g"],
                *[full_map[k]["lines"][idx]["line_cash_cny"] for k in key_ids],
                r0["procurement_lock"],
            ])
        w.writerow([
            "ECO_AND_FREIGHT", "System_Adders", "Cross-Window", "CANDIDATE",
            "FW-01 PCA9306 (+¥14.76) + Overseas DigiKey/Hazmat Freight", "0.020",
            *[
                round(
                    full_map[k]["totals"]["overseas_digikey_freight_cny"]
                    + full_map[k]["totals"]["overseas_hazmat_lipo_freight_cny"]
                    + full_map[k]["totals"]["eco_incremental_cash_cny"],
                    2,
                )
                for k in key_ids
            ],
            "HOLD_CANDIDATE_OR_RFQ",
        ])
        w.writerow([
            "GRAND_TOTAL_PACK142", "TOTAL", "A0_QTY1", "SUMMARY",
            "True QTY=1 Tax-Included Cash Outlay (PACK-142)",
            str(full_map["R3-S1-AUDITED-TH-DEFAULT"]["totals"]["total_mass_g"]),
            *[full_map[k]["totals"]["per_set_cash_cny"] for k in key_ids],
            "NOT_FOR_FAB_NO_PO",
        ])

    # Export Incremental BOM R3 ECO CSV
    inc_csv = SOURCING_DIR / "INCREMENTAL_BOM_R3_ECO.csv"
    with inc_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "eco_id", "source_window", "bom_id", "status", "mpn", "qty_unit", "moq",
            "unit_cny_tax_incl", "qty1_cash_delta_cny", "mass_delta_g", "lead_time_days",
            "price_type", "applied_in_r6r2_csv", "notes",
        ])
        for e in eco_data["eco_items"]:
            w.writerow([
                e["eco_id"], e["source_window"], e["bom_id"], e["status"], e["mpn"],
                e["qty_unit"], e["moq"], e["unit_cny_tax_incl"], e["qty1_cash_delta_cny"],
                e["mass_delta_g"], e["lead_time_days"], e["price_type"],
                e["applied_in_r6r2_csv"], e["notes"],
            ])

    # Export R6-R1 -> R6-R2 diff report
    m1 = {r["id"]: r for r in r6r1_bom}
    diffs = [r for r in r6r2_bom if m1.get(r["id"]) != r]
    diff_md = REPORTS_DIR / "incremental_diff_r6r1_to_r6r2.md"
    lines = [
        "# ZYD HALO SCM-02｜增量 BOM 差异报告（R6-R1 → R6-R2 + R3 待决 ECO）",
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
    for r in diffs:
        old = m1[r["id"]]
        dc = float(r["moq_cash_cny"]) - float(old["moq_cash_cny"])
        lines.append(f"| `{r['id']}` | 描述/规格更新 | `{r['mpn']}` | {dc:+.2f} | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |")
    lines += [
        "",
        "## 2. R3 跨窗口新增待决 ECO（详见 `INCREMENTAL_BOM_R3_ECO.csv`）",
        "",
        "| ECO ID | 来源窗口 | 器件/方案 | QTY=1 现金影响(CNY) | 质量影响(g) | 状态 |",
        "|---|---|---|---:|---:|---|",
    ]
    for e in eco_data["eco_items"]:
        if not e.get("applied_in_r6r2_csv", False):
            lines.append(f"| `{e['eco_id']}` | {e['source_window']} | {e['mpn']} | {float(e['qty1_cash_delta_cny']):+.2f} | {float(e['mass_delta_g']):+.3f} | `{e['status']}` |")
    diff_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Export JSON summary
    out_summary = {
        "engine_version": "SCM-02-R3-v1.0",
        "date": "2026-12-04",
        "anchors": {
            "main_management": "f5246ac7ec02c99c6141a1f518358347410feaa0",
            "r2_engineering": "366076e02ee057fcca0ee8e22cde7943366c8b95",
            "scm01_inherited": "0bb61a0365580cce815f883fd13f7c383b189379",
            "fw01_ref": "d1ba1449fa435f36ee101dd908352f36471622d5",
            "me01_ref": "81c947e339586f6953c557fc6339ed7da70efa46",
            "eda02_ref": "984155eaf8b183c51fb12f6fd04b9b3caec924f0",
        },
        "reference_baseline_r6r1": ref_r6r1,
        "reference_baseline_r6r2": ref_r6r2,
        "historical_266p78_headroom_valid": False,
        "pack149_per_set_cash_cny": pack149_checks,
        "scenarios": scenarios_out,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "scm02_r3_scenarios_summary.json").write_text(
        json.dumps(out_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return out_summary


if __name__ == "__main__":
    summary = run_all_and_export()
    print("=== SCM-02 R3 SCENARIOS (PACK-142 / PACK-149) ===")
    for sid, s in summary["scenarios"].items():
        t = s["totals"]
        p149 = summary["pack149_per_set_cash_cny"].get(sid)
        p149_str = f" | PACK-149: ¥{p149:.2f}" if p149 is not None else ""
        print(
            f"{sid:35s} | QTY={s['build_sets']} | ¥{t['per_set_cash_cny']:8.2f}/set{p149_str} "
            f"| vs3000: {t['headroom_vs_3000_cny']:+8.2f} | vs2000: {t['gap_vs_2000_target_cny']:+8.2f} "
            f"| FormalQuote: {s['by_price_type_pct']['SUPPLIER_QUOTE']:.1f}% | Public: {s['by_price_type_pct']['ACTUAL_PUBLIC']:.1f}% | Est: {s['by_price_type_pct']['ENGINEERING_ESTIMATE']:.1f}%"
        )
