#!/usr/bin/env python3
"""
ZYD HALO SCM-01 — Reusable BOM Cost Calculation, Governance & Incremental Diff Engine.

Design Principles:
  1. Single source of deterministic math: zero hand-edited spreadsheet totals.
  2. Strict separation of price provenance: ACTUAL_PUBLIC / SUPPLIER_QUOTE / ENGINEERING_ESTIMATE.
  3. Strict 3-way engineering status governance: CONFIRMED / CANDIDATE / UNDER_REWORK.
     UNDER_REWORK items are hard-blocked from final procurement export.
  4. True QTY=1 cash outlay accounting: MOQ overbuy, prototype attrition, 13% China VAT on
     ex-VAT USD quotes, domestic/overseas courier freight, JLCPCB SMT engineering/stencil/
     extended-feeder fees, and explicit RFQ risk reserve.
  5. Incremental BOM diff: compares any two BOM revisions, reuses cached verified pricing for
     unchanged lines, and flags ONLY newly added/modified MPNs that require re-quoting.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
DEFAULT_SOURCING_DIR = Path(__file__).resolve().parent.parent


class ProcurementGovernanceError(RuntimeError):
    """Raised when an operation violates SCM-01 procurement governance rules."""


@dataclass
class ScenarioConfig:
    scenario_id: str
    name: str
    description: str
    price_mode: str = "catalog_live"  # "reference" | "catalog_live"
    assembly_profile: str = "JLC_ECON_1SIDE_AUDITED"
    pcb_fpc_profile: str = "BASELINE_JLC_PROMO"
    apply_candidates: List[str] = field(default_factory=list)
    allow_post_rework_simulation: bool = False
    apply_worst_case_rfq: bool = False
    domestic_freight_consolidated: bool = False
    fixture_override_cny: Optional[float] = None
    reserve_override_cny: Optional[float] = None
    build_sets: int = 1
    include_overseas_freight_logic: bool = True
    pack_variant: str = "PACK-142"  # "PACK-142" | "PACK-149"


def load_bom_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def compute_assembly_fee(profile: Dict[str, Any], build_sets: int = 1) -> Tuple[float, Dict[str, float]]:
    if profile.get("override_total_cny") is not None and build_sets == 1:
        total = round(float(profile["override_total_cny"]), 2)
        return total, {
            "engineering_fee_cny": round(float(profile["engineering_fee_cny"]), 2),
            "stencil_fee_cny": round(float(profile["stencil_fee_cny"]), 2),
            "extended_feeder_fee_cny": round(
                float(profile["extended_part_fee_per_mpn_cny"]) * int(profile["assumed_extended_mpns"]), 2
            ),
            "solder_joint_fee_cny": round(
                int(profile["solder_joints"]) * float(profile["joint_fee_cny"]) * build_sets, 2
            ),
            "xray_fee_cny": round(float(profile["xray_fee_cny"]) * build_sets, 2),
            "total_cny": total,
        }
    eng = float(profile["engineering_fee_cny"])
    stencil = float(profile["stencil_fee_cny"])
    ext = float(profile["extended_part_fee_per_mpn_cny"]) * int(profile["assumed_extended_mpns"])
    joints = int(profile["solder_joints"]) * float(profile["joint_fee_cny"]) * build_sets
    xray = float(profile["xray_fee_cny"]) * build_sets
    total = round(eng + stencil + ext + joints + xray, 2)
    return total, {
        "engineering_fee_cny": round(eng, 2),
        "stencil_fee_cny": round(stencil, 2),
        "extended_feeder_fee_cny": round(ext, 2),
        "solder_joint_fee_cny": round(joints, 2),
        "xray_fee_cny": round(xray, 2),
        "total_cny": total,
    }


def resolve_unit_price_cny(
    entry: Dict[str, Any], usd_to_cny: float, vat_rate: float
) -> Tuple[float, float, float]:
    """Return (unit_cny_ex_vat, unit_vat_cny, unit_cny_tax_incl)."""
    if "public_price_usd" in entry and entry["public_price_usd"] is not None:
        ex_vat = float(entry["public_price_usd"]) * usd_to_cny
        if entry.get("vat_included", False):
            tax_incl = ex_vat
            ex_vat_calc = tax_incl / (1.0 + vat_rate)
            return round(ex_vat_calc, 4), round(tax_incl - ex_vat_calc, 4), round(tax_incl, 4)
        vat_amt = ex_vat * vat_rate
        return round(ex_vat, 4), round(vat_amt, 4), round(ex_vat + vat_amt, 4)
    cny = float(entry["public_price_cny"])
    if entry.get("vat_included", True):
        return round(cny, 4), 0.0, round(cny, 4)
    vat_amt = cny * vat_rate
    return round(cny, 4), round(vat_amt, 4), round(cny + vat_amt, 4)


def evaluate_reference_baseline(bom_rows: List[Dict[str, str]]) -> Dict[str, Any]:
    """Reproduce exact arithmetic of the unmodified reference BOM CSV."""
    unit_sum = round(sum(float(r["unit_cost_cny"]) for r in bom_rows), 2)
    cash_sum = round(sum(float(r["moq_cash_cny"]) for r in bom_rows), 2)
    mass_sum = round(sum(float(r["mass_g"]) for r in bom_rows), 3)
    return {
        "line_count": len(bom_rows),
        "unit_cost_cny": unit_sum,
        "qty1_moq_cash_cny": cash_sum,
        "mass_g": mass_sum,
        "under_3000_cap": cash_sum <= 3000.0,
        "headroom_vs_3000_cny": round(3000.0 - cash_sum, 2),
        "gap_vs_2000_target_cny": round(cash_sum - 2000.0, 2),
    }


def evaluate_scenario(
    bom_rows: List[Dict[str, str]],
    catalog: Dict[str, Any],
    mfg_profiles: Dict[str, Any],
    cfg: ScenarioConfig,
) -> Dict[str, Any]:
    """Evaluate a complete QTY=1 (or multi-set) cash outlay scenario with full audit breakdown."""
    meta = catalog["metadata"]
    usd_to_cny = float(meta["usd_to_cny"])
    vat_rate = float(meta["china_vat_rate"])
    base_cat = catalog["baseline_items"]
    cand_cat = catalog["candidate_alternatives"]

    # Map candidate replacements by target bom_id
    cand_by_bom: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    includes_deferred_rework = False
    for cid in cfg.apply_candidates:
        if cid not in cand_cat:
            raise ValueError(f"Unknown candidate id: {cid}")
        centry = cand_cat[cid]
        if centry.get("applies_to_under_rework", False):
            if not cfg.allow_post_rework_simulation:
                raise ProcurementGovernanceError(
                    f"Candidate {cid} targets UNDER_REWORK item {centry['replaces_bom_id']}. "
                    "Set allow_post_rework_simulation=True ONLY for post-freeze what-if modeling."
                )
            includes_deferred_rework = True
        cand_by_bom[centry["replaces_bom_id"]] = (cid, centry)

    asm_profile = mfg_profiles["assembly_profiles"][cfg.assembly_profile]
    pcb_profile = mfg_profiles["pcb_fpc_profiles"][cfg.pcb_fpc_profile]
    log_profile = mfg_profiles["logistics_profiles"]
    worst_rfq_map = mfg_profiles["rfq_worst_case_overrides_cny"]

    asm_total_cny, asm_breakdown = compute_assembly_fee(asm_profile, cfg.build_sets)

    line_results: List[Dict[str, Any]] = []
    channels_used = set()

    by_status = {"CONFIRMED": 0.0, "CANDIDATE": 0.0, "UNDER_REWORK": 0.0}
    by_status_count = {"CONFIRMED": 0, "CANDIDATE": 0, "UNDER_REWORK": 0}
    by_price_type = {"ACTUAL_PUBLIC": 0.0, "SUPPLIER_QUOTE": 0.0, "ENGINEERING_ESTIMATE": 0.0}
    by_category: Dict[str, float] = {}

    total_unit_cost_cny = 0.0
    total_order_ex_vat_cny = 0.0
    total_vat_added_cny = 0.0
    total_line_cash_cny = 0.0
    total_mass_g = 0.0

    for row in bom_rows:
        bid = row["id"]
        cat = row["cat"]
        qty_unit = int(row["qty_unit"])
        ref_moq = int(row["moq"])
        ref_unit_cny = float(row["unit_cny"])
        mass_g = float(row["mass_g"])
        total_mass_g += mass_g

        cat_entry = base_cat[bid]
        eng_status = cat_entry["engineering_status"]
        by_status_count[eng_status] += 1

        applied_cand_id = None
        active_mpn = row["mpn"]
        active_channel = cat_entry["channel"]
        active_price_type = cat_entry["price_type"]

        # Handle reference mode vs live catalog mode
        if cfg.price_mode == "reference":
            unit_ex_vat = ref_unit_cny
            unit_vat = 0.0
            unit_tax_incl = ref_unit_cny
            order_qty = max(qty_unit * cfg.build_sets, ref_moq)
            line_unit_cost = round(qty_unit * unit_tax_incl, 2)
            line_cash = round(order_qty * unit_tax_incl, 2)
            line_ex_vat = line_cash
            line_vat = 0.0
        else:
            # Start from catalog baseline or candidate override
            src_entry = cat_entry
            if bid in cand_by_bom:
                applied_cand_id, src_entry = cand_by_bom[bid]
                active_mpn = src_entry["mpn"]
                active_channel = src_entry["channel"]
                active_price_type = src_entry["price_type"]

            unit_ex_vat, unit_vat, unit_tax_incl = resolve_unit_price_cny(
                src_entry, usd_to_cny, vat_rate
            )

            # Apply manufacturing/service/allowance overrides on special non-component lines
            if bid == "U5-29":
                unit_ex_vat = unit_tax_incl = float(pcb_profile["pcb_6l_0p8mm_cny"])
                unit_vat = 0.0
                order_qty = math.ceil(cfg.build_sets / 5)
                line_unit_cost = round(unit_tax_incl / max(cfg.build_sets, 1), 2) if cfg.build_sets > 1 else unit_tax_incl
            elif bid == "U5-30":
                unit_ex_vat = unit_tax_incl = float(pcb_profile["fpc_2l_0p11mm_cny"])
                unit_vat = 0.0
                order_qty = math.ceil(cfg.build_sets / 5)
                line_unit_cost = round(unit_tax_incl / max(cfg.build_sets, 1), 2) if cfg.build_sets > 1 else unit_tax_incl
            elif bid == "U5-35":
                unit_ex_vat = unit_tax_incl = float(pcb_profile["dock_2l_pcb_cny"])
                unit_vat = 0.0
                order_qty = math.ceil(cfg.build_sets / 5)
                line_unit_cost = round(unit_tax_incl / max(cfg.build_sets, 1), 2) if cfg.build_sets > 1 else unit_tax_incl
            elif bid == "U5-31":
                unit_ex_vat = unit_tax_incl = asm_total_cny
                unit_vat = 0.0
                order_qty = 1
                line_unit_cost = round(asm_total_cny / cfg.build_sets, 2)
            elif bid == "U5-39":
                unit_ex_vat = unit_tax_incl = float(src_entry["public_price_cny"])
                unit_vat = 0.0
                order_qty = math.ceil(cfg.build_sets / 3)
                line_unit_cost = round((order_qty * unit_tax_incl) / cfg.build_sets, 2)
            elif bid == "U5-40" and cfg.fixture_override_cny is not None:
                unit_ex_vat = unit_tax_incl = float(cfg.fixture_override_cny)
                unit_vat = 0.0
                order_qty = 1
                line_unit_cost = round(unit_tax_incl / cfg.build_sets, 2)
            elif bid == "U5-41":
                freight = (
                    float(log_profile["domestic_consolidated_cny"])
                    if cfg.domestic_freight_consolidated
                    else float(log_profile["domestic_base_cny"])
                )
                unit_ex_vat = unit_tax_incl = freight
                unit_vat = 0.0
                order_qty = 1
                line_unit_cost = round(unit_tax_incl / cfg.build_sets, 2)
            elif bid == "U5-42" and cfg.reserve_override_cny is not None:
                unit_ex_vat = unit_tax_incl = float(cfg.reserve_override_cny)
                unit_vat = 0.0
                order_qty = 1
                line_unit_cost = round(unit_tax_incl / cfg.build_sets, 2)
            else:
                moq_eff = int(src_entry.get("moq_verified", ref_moq))
                attrition = int(src_entry.get("attrition_qty", 0))
                if cat in ("Mechanical", "Dock_Atom", "Battery", "Sensor_Audio", "Connector") and bid in (
                    "U5-32",
                    "U5-33",
                    "U5-34",
                    "U5-37",
                    "U5-38",
                    "U5-39",
                    "U5-40",
                    "U5-42",
                ):
                    order_qty = max(qty_unit * cfg.build_sets, moq_eff)
                else:
                    # Scale prototype attrition modestly for multi-set builds
                    attr_scaled = attrition if cfg.build_sets == 1 else max(attrition, math.ceil(qty_unit * cfg.build_sets * 0.15))
                    order_qty = max(qty_unit * cfg.build_sets + attr_scaled, moq_eff)
                line_unit_cost = round(qty_unit * unit_tax_incl, 2)

            line_ex_vat = round(order_qty * unit_ex_vat, 2)
            line_vat = round(order_qty * unit_vat, 2)
            line_cash = round(order_qty * unit_tax_incl, 2)

            # Apply worst-case RFQ risk override if requested
            if cfg.apply_worst_case_rfq and bid in worst_rfq_map:
                line_cash = round(float(worst_rfq_map[bid]) * (cfg.build_sets if bid in ("U5-32", "U5-38") else 1), 2)
                line_ex_vat = line_cash
                line_vat = 0.0
                active_price_type = "ENGINEERING_ESTIMATE"

        channels_used.add(active_channel)
        total_unit_cost_cny += line_unit_cost
        total_order_ex_vat_cny += line_ex_vat
        total_vat_added_cny += line_vat
        total_line_cash_cny += line_cash
        by_status[eng_status] += line_cash
        by_price_type[active_price_type] += line_cash
        by_category[cat] = by_category.get(cat, 0.0) + line_cash

        line_results.append(
            {
                "bom_id": bid,
                "category": cat,
                "subsystem": row["sub"],
                "original_mpn": row["mpn"],
                "active_mpn": active_mpn,
                "applied_candidate": applied_cand_id or "",
                "engineering_status": eng_status,
                "lifecycle_status": cat_entry["lifecycle_status"],
                "price_type": active_price_type,
                "channel": active_channel,
                "qty_unit": qty_unit,
                "order_qty": order_qty,
                "unit_cny_ex_vat": round(unit_ex_vat, 4),
                "unit_cny_tax_incl": round(unit_tax_incl, 4),
                "line_unit_cost_cny": line_unit_cost,
                "line_ex_vat_cny": line_ex_vat,
                "line_vat_cny": line_vat,
                "line_cash_cny": line_cash,
                "ref_moq_cash_cny": float(row["moq_cash_cny"]),
                "delta_vs_ref_cash_cny": round(line_cash - float(row["moq_cash_cny"]), 2),
                "procurement_lock": "BLOCKED_UNDER_REWORK" if eng_status == "UNDER_REWORK" else (
                    "HOLD_CANDIDATE_OR_RFQ" if eng_status == "CANDIDATE" else "ELIGIBLE_AFTER_INT03_SIGN_OFF"
                ),
            }
        )

    # Dynamic overseas freight surcharges
    overseas_digikey_freight = 0.0
    overseas_hazmat_freight = 0.0
    if cfg.include_overseas_freight_logic and cfg.price_mode == "catalog_live":
        if "DIGIKEY_US" in channels_used or "MOUSER_US" in channels_used:
            overseas_digikey_freight = float(log_profile["overseas_digikey_express_cny"])
        if cfg.apply_worst_case_rfq:
            overseas_hazmat_freight = float(log_profile["overseas_hazmat_lipo_cny"])

    pack_delta_cny = 75.0 if cfg.pack_variant == "PACK-149" else 0.0
    if pack_delta_cny > 0:
        by_price_type["ENGINEERING_ESTIMATE"] += pack_delta_cny
        by_status["CANDIDATE"] += pack_delta_cny
        by_category["Battery"] = by_category.get("Battery", 0.0) + pack_delta_cny

    extra_freight_total = round(overseas_digikey_freight + overseas_hazmat_freight, 2)
    if extra_freight_total > 0:
        by_price_type["ENGINEERING_ESTIMATE"] += extra_freight_total
        by_status["CANDIDATE"] += extra_freight_total
        by_category["Logistics"] = by_category.get("Logistics", 0.0) + extra_freight_total

    grand_total_cash_cny = round(total_line_cash_cny + extra_freight_total + pack_delta_cny, 2)
    per_set_amortized_cny = round(grand_total_cash_cny / cfg.build_sets, 2)

    return {
        "scenario_id": cfg.scenario_id,
        "name": cfg.name,
        "description": cfg.description,
        "pack_variant": cfg.pack_variant,
        "build_sets": cfg.build_sets,
        "price_mode": cfg.price_mode,
        "assembly_profile": cfg.assembly_profile,
        "assembly_breakdown_cny": asm_breakdown,
        "pcb_fpc_profile": cfg.pcb_fpc_profile,
        "applied_candidates": cfg.apply_candidates,
        "includes_deferred_rework_items": includes_deferred_rework,
        "channels_used": sorted(channels_used),
        "totals": {
            "line_count": len(line_results),
            "single_set_theoretical_bom_cny": round(total_unit_cost_cny, 2),
            "order_lines_ex_vat_cny": round(total_order_ex_vat_cny, 2),
            "added_china_vat_13pct_cny": round(total_vat_added_cny, 2),
            "order_lines_tax_incl_cny": round(total_line_cash_cny, 2),
            "overseas_digikey_freight_cny": overseas_digikey_freight,
            "overseas_hazmat_lipo_freight_cny": overseas_hazmat_freight,
            "pack149_delta_cny": pack_delta_cny,
            "grand_total_cash_cny": grand_total_cash_cny,
            "per_set_cash_cny": per_set_amortized_cny,
            "total_mass_g": round(total_mass_g, 3),
            "under_3000_cap": per_set_amortized_cny <= 3000.0,
            "headroom_vs_3000_cny": round(3000.0 - per_set_amortized_cny, 2),
            "gap_vs_2000_target_cny": round(per_set_amortized_cny - 2000.0, 2),
            "reached_2000_target": per_set_amortized_cny <= 2000.0,
        },
        "by_engineering_status_cny": {k: round(v, 2) for k, v in by_status.items()},
        "by_engineering_status_counts": by_status_count,
        "by_price_type_cny": {k: round(v, 2) for k, v in by_price_type.items()},
        "by_price_type_pct": {
            k: round((v / grand_total_cash_cny) * 100.0, 1) if grand_total_cash_cny else 0.0
            for k, v in by_price_type.items()
        },
        "by_category_cny": {k: round(v, 2) for k, v in sorted(by_category.items(), key=lambda x: -x[1])},
        "lines": line_results,
    }


def export_procurement_readiness(
    bom_rows: List[Dict[str, str]],
    catalog: Dict[str, Any],
    strict_po_export: bool = False,
) -> Dict[str, Any]:
    """
    Partition BOM into procurement readiness buckets and enforce the hard rule:
    UNDER_REWORK power items MUST NEVER enter a final procurement order list.
    """
    base_cat = catalog["baseline_items"]
    ready_after_int03 = []
    hold_candidate_or_rfq = []
    blocked_under_rework = []

    for row in bom_rows:
        bid = row["id"]
        entry = base_cat[bid]
        status = entry["engineering_status"]
        rec = {
            "bom_id": bid,
            "mpn": row["mpn"],
            "category": row["cat"],
            "engineering_status": status,
            "lifecycle_status": entry["lifecycle_status"],
            "price_type": entry["price_type"],
            "channel": entry["channel"],
            "qty_unit": int(row["qty_unit"]),
            "moq_verified": int(entry["moq_verified"]),
        }
        if status == "UNDER_REWORK":
            rec["block_reason"] = "POWER_LOOP_UNDER_REWORK_R5R6_DO_NOT_PROCURE"
            blocked_under_rework.append(rec)
        elif status == "CANDIDATE":
            rec["hold_reason"] = f"CANDIDATE_STATUS ({entry['lifecycle_status']})"
            hold_candidate_or_rfq.append(rec)
        else:
            ready_after_int03.append(rec)

    if strict_po_export and (blocked_under_rework or hold_candidate_or_rfq):
        raise ProcurementGovernanceError(
            f"Final PO export BLOCKED: {len(blocked_under_rework)} UNDER_REWORK power items "
            f"and {len(hold_candidate_or_rfq)} CANDIDATE/RFQ items cannot be released for purchase."
        )

    return {
        "governance_verdict": "NOT_AUTHORIZED_FOR_FINAL_PO",
        "summary": {
            "total_bom_lines": len(bom_rows),
            "confirmed_count": len(ready_after_int03),
            "candidate_hold_count": len(hold_candidate_or_rfq),
            "under_rework_blocked_count": len(blocked_under_rework),
            "under_rework_ids": [x["bom_id"] for x in blocked_under_rework],
        },
        "eligible_after_int03_signoff": ready_after_int03,
        "hold_candidate_or_rfq": hold_candidate_or_rfq,
        "blocked_under_rework_do_not_procure": blocked_under_rework,
    }


def diff_boms(
    old_rows: List[Dict[str, str]],
    new_rows: List[Dict[str, str]],
    catalog: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Incremental BOM diff tool: avoids full re-quoting after minor engineering edits by
    reusing cached catalog prices for unchanged items and isolating ONLY added/changed lines.
    """
    old_map = {r["id"]: r for r in old_rows}
    new_map = {r["id"]: r for r in new_rows}
    all_ids = list(dict.fromkeys(list(old_map.keys()) + list(new_map.keys())))
    base_cat = catalog["baseline_items"]
    usd_to_cny = float(catalog["metadata"]["usd_to_cny"])
    vat_rate = float(catalog["metadata"]["china_vat_rate"])

    changes: List[Dict[str, Any]] = []
    unchanged_ids: List[str] = []
    requote_required_ids: List[str] = []

    unit_delta_total = 0.0
    cash_delta_total = 0.0
    mass_delta_total = 0.0
    live_cash_delta_total = 0.0

    for bid in all_ids:
        o = old_map.get(bid)
        n = new_map.get(bid)

        if o and not n:
            u_d = -float(o["unit_cost_cny"])
            c_d = -float(o["moq_cash_cny"])
            m_d = -float(o["mass_g"])
            unit_delta_total += u_d
            cash_delta_total += c_d
            mass_delta_total += m_d
            live_cash_delta_total += c_d
            changes.append(
                {
                    "bom_id": bid,
                    "change_type": "REMOVED",
                    "old_mpn": o["mpn"],
                    "new_mpn": "",
                    "old_qty": int(o["qty_unit"]),
                    "new_qty": 0,
                    "unit_cost_delta_cny": round(u_d, 2),
                    "ref_cash_delta_cny": round(c_d, 2),
                    "live_tax_incl_cash_delta_cny": round(c_d, 2),
                    "mass_delta_g": round(m_d, 3),
                    "price_cache_hit": True,
                    "requote_required": False,
                    "engineering_status": "REMOVED_SUPERSEDED",
                }
            )
        elif n and not o:
            u_d = float(n["unit_cost_cny"])
            c_d = float(n["moq_cash_cny"])
            m_d = float(n["mass_g"])
            cat_entry = base_cat.get(bid)
            cache_hit = cat_entry is not None
            if cache_hit:
                _, _, tax_u = resolve_unit_price_cny(cat_entry, usd_to_cny, vat_rate)
                ord_q = max(int(n["qty_unit"]) + int(cat_entry.get("attrition_qty", 0)), int(cat_entry["moq_verified"]))
                live_c = round(ord_q * tax_u, 2)
                eng_st = cat_entry["engineering_status"]
                req_q = cat_entry["price_type"] != "ACTUAL_PUBLIC"
            else:
                live_c = c_d
                eng_st = "UNCLASSIFIED_NEW"
                req_q = True
            if req_q:
                requote_required_ids.append(bid)
            unit_delta_total += u_d
            cash_delta_total += c_d
            mass_delta_total += m_d
            live_cash_delta_total += live_c
            changes.append(
                {
                    "bom_id": bid,
                    "change_type": "ADDED",
                    "old_mpn": "",
                    "new_mpn": n["mpn"],
                    "old_qty": 0,
                    "new_qty": int(n["qty_unit"]),
                    "unit_cost_delta_cny": round(u_d, 2),
                    "ref_cash_delta_cny": round(c_d, 2),
                    "live_tax_incl_cash_delta_cny": live_c,
                    "mass_delta_g": round(m_d, 3),
                    "price_cache_hit": cache_hit,
                    "requote_required": req_q,
                    "engineering_status": eng_st,
                }
            )
        else:
            assert o is not None and n is not None
            same_mpn = o["mpn"].strip() == n["mpn"].strip()
            same_qty = int(o["qty_unit"]) == int(n["qty_unit"])
            same_moq = int(o["moq"]) == int(n["moq"])
            same_price = abs(float(o["unit_cny"]) - float(n["unit_cny"])) < 1e-6
            if same_mpn and same_qty and same_moq and same_price:
                unchanged_ids.append(bid)
                continue
            ctype = "MPN_CHANGED" if not same_mpn else ("QTY_CHANGED" if not same_qty else "PRICE_OR_MOQ_CHANGED")
            u_d = float(n["unit_cost_cny"]) - float(o["unit_cost_cny"])
            c_d = float(n["moq_cash_cny"]) - float(o["moq_cash_cny"])
            m_d = float(n["mass_g"]) - float(o["mass_g"])
            unit_delta_total += u_d
            cash_delta_total += c_d
            mass_delta_total += m_d
            live_cash_delta_total += c_d
            cat_entry = base_cat.get(bid)
            req_q = (not same_mpn) and (cat_entry is None or cat_entry["price_type"] != "ACTUAL_PUBLIC")
            if req_q:
                requote_required_ids.append(bid)
            changes.append(
                {
                    "bom_id": bid,
                    "change_type": ctype,
                    "old_mpn": o["mpn"],
                    "new_mpn": n["mpn"],
                    "old_qty": int(o["qty_unit"]),
                    "new_qty": int(n["qty_unit"]),
                    "unit_cost_delta_cny": round(u_d, 2),
                    "ref_cash_delta_cny": round(c_d, 2),
                    "live_tax_incl_cash_delta_cny": round(c_d, 2),
                    "mass_delta_g": round(m_d, 3),
                    "price_cache_hit": cat_entry is not None,
                    "requote_required": req_q,
                    "engineering_status": cat_entry["engineering_status"] if cat_entry else "UNCLASSIFIED",
                }
            )

    return {
        "old_line_count": len(old_rows),
        "new_line_count": len(new_rows),
        "unchanged_lines_reused_from_cache": len(unchanged_ids),
        "changed_or_added_or_removed_count": len(changes),
        "requote_required_count": len(requote_required_ids),
        "requote_required_ids": requote_required_ids,
        "unit_cost_delta_cny": round(unit_delta_total, 2),
        "ref_moq_cash_delta_cny": round(cash_delta_total, 2),
        "live_tax_incl_cash_delta_cny": round(live_cash_delta_total, 2),
        "mass_delta_g": round(mass_delta_total, 3),
        "changes": changes,
    }


def render_diff_markdown(diff_result: Dict[str, Any], old_label: str, new_label: str) -> str:
    lines = [
        f"# Incremental BOM Cost Diff: `{old_label}` -> `{new_label}`",
        "",
        "Generated automatically by `sourcing/tools/bom_cost_engine.py` (zero full re-quoting required for unchanged lines).",
        "",
        "## Summary",
        f"- Old BOM lines: **{diff_result['old_line_count']}** -> New BOM lines: **{diff_result['new_line_count']}**",
        f"- Unchanged lines reused directly from verified price catalog: **{diff_result['unchanged_lines_reused_from_cache']}**",
        f"- Changed / Added / Removed lines analyzed incrementally: **{diff_result['changed_or_added_or_removed_count']}**",
        f"- Lines requiring brand-new external quoting: **{diff_result['requote_required_count']}** (`{', '.join(diff_result['requote_required_ids']) or 'NONE'}`)",
        f"- Single-set BOM cost delta (ref): **`{diff_result['unit_cost_delta_cny']:+.2f} CNY`**",
        f"- Reference MOQ cash delta: **`{diff_result['ref_moq_cash_delta_cny']:+.2f} CNY`**",
        f"- Live 2026-12-04 VAT-inclusive cash delta: **`{diff_result['live_tax_incl_cash_delta_cny']:+.2f} CNY`**",
        f"- Net mass delta: **`{diff_result['mass_delta_g']:+.3f} g`**",
        "",
        "## Line-Level Delta Table",
        "| BOM ID | Change | Old MPN | New MPN | Qty | Ref Cash Delta (CNY) | Live Tax-Incl Delta (CNY) | Mass Delta (g) | Cache Hit | Re-Quote? | Status |",
        "|---|---|---|---|---|---:|---:|---:|---|---|---|",
    ]
    for c in diff_result["changes"]:
        lines.append(
            f"| `{c['bom_id']}` | `{c['change_type']}` | `{c['old_mpn']}` | `{c['new_mpn']}` | "
            f"{c['old_qty']} -> {c['new_qty']} | {c['ref_cash_delta_cny']:+.2f} | "
            f"{c['live_tax_incl_cash_delta_cny']:+.2f} | {c['mass_delta_g']:+.3f} | "
            f"{'YES' if c['price_cache_hit'] else 'NO'} | {'YES' if c['requote_required'] else 'NO'} | `{c['engineering_status']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def build_standard_scenarios() -> List[ScenarioConfig]:
    """Define the 7 transparent, auditable SCM-01 scenarios."""
    tier_b_active_cands = [
        "CAND-01",  # MSM261S4030H0R replacing EOL ICS-43434/INMP441
        "CAND-02",  # FS8205A replacing 0-stock CSD85302L
        "CAND-03",  # TCA6408ARGTR replacing OOS TCA6408ARSVR
        "CAND-05",  # Walsin RFANT3216120A5T replacing OOS 2450AT18A100E
        "CAND-06",  # OT201640MJBA4SL fixing 3225/2016 XTAL bug
        "CAND-07",  # HRO TYPE-C-31-M-14 replacing low-stock USB4110
        "CAND-08",  # CW2015CHBD replacing DSBGA-9 BQ27427 (enables non-BGA self-reflow)
        "CAND-09",  # XB5353A (4.20V main) + HV protector (4.35V mini) domestic split
    ]
    post_rfq_domestic_cands = tier_b_active_cands + [
        "CAND-11",  # OV5640 FF Shenzhen direct (keeps 5MP)
        "CAND-12",  # RFQ-02 domestic 400718 cell
        "CAND-13",  # RFQ-03 mold-free 2x4 1.27mm pogo + N52 glasses
        "CAND-14",  # RFQ-03 mold-free dock USB-C + pogo
        "CAND-15",  # RFQ-04 JLC3DP 3201PA-F SLS black nylon (2 sets)
        "CAND-16",  # RFQ-04 JLC Black SLA dock shell
        "CAND-17",  # RFQ-05 domestic 0712 open-ear speakers
        "CAND-18",  # Domestic Ti hinges + 0.1mm graphite + liner
        "CAND-19",  # Domestic 1.5mm plano PC lenses
    ]
    post_rework_cands = post_rfq_domestic_cands + [
        "CAND-20",  # TLV9001IDCKR (deferred until R5-R6 freeze)
        "CAND-21",  # REF3012AIDBZR (deferred until R5-R6 freeze)
        "CAND-22",  # Domestic 0201 0.1% thin-film resistors (deferred)
    ]

    return [
        ScenarioConfig(
            scenario_id="S0_REF_BASELINE",
            name="S0: Reference R6-R1 Baseline (As-Inherited CSV)",
            description="Unmodified 60-line R6-R1 reference BOM arithmetic (¥2733.22; omits overseas freight, 13% VAT on USD quotes, and real JLC ¥20/MPN extended SMT fees).",
            price_mode="reference",
            assembly_profile="JLC_ECON_1SIDE_NOMINAL",
            pcb_fpc_profile="BASELINE_JLC_PROMO",
            include_overseas_freight_logic=False,
        ),
        ScenarioConfig(
            scenario_id="S1_AUDITED_TRUE_CASH",
            name="S1: Audited True Cash Baseline (Live Prices + 13% VAT + Real Freight + Real SMT Fees)",
            description="Ordering exact current BOM as-written with 2026-12-04 live distributor prices, 13% VAT on USD parts, DigiKey express freight (¥180), and audited JLC Econ SMT extended feeder fees (¥430.40). Exposes hidden >¥3,000 overrun risk!",
            price_mode="catalog_live",
            assembly_profile="JLC_ECON_1SIDE_AUDITED",
            pcb_fpc_profile="BASELINE_JLC_PROMO",
        ),
        ScenarioConfig(
            scenario_id="S2A_VERIFIED_SELECTIVE_SMT",
            name="S2A: Verified Actionable Optimization — Selective Core SMT (All 5 RFQs Held Conservative, UNDER_REWORK Untouched)",
            description="Applies live LCSC pricing + mandatory EOL/OOS domestic swaps (CAND-01..09) + JLC Selective Core SMT (¥240) + FPC/Dock coupon + fixture optimization (¥60), while keeping ALL 5 RFQs at conservative baseline budgets (¥834), full ¥150 reserve, and ALL 15 UNDER_REWORK power items untouched.",
            price_mode="catalog_live",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            pcb_fpc_profile="OPTIMIZED_JLC_COUPON",
            apply_candidates=tier_b_active_cands,
            domestic_freight_consolidated=True,
            fixture_override_cny=60.0,
            reserve_override_cny=150.0,
        ),
        ScenarioConfig(
            scenario_id="S2B_VERIFIED_SELF_ASSEMBLY",
            name="S2B: Verified Actionable Optimization — Dual-Stencil Lab Self-Assembly (All 5 RFQs Held Conservative, UNDER_REWORK Untouched)",
            description="Same strict conservative RFQ budgets (¥834) + full ¥150 reserve + UNDER_REWORK untouched, switching PCBA to 100% lab dual-stencil self-assembly (¥80; DSBGA-9 swapped to TDFN-8 CW2015CHBD via CAND-08).",
            price_mode="catalog_live",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            pcb_fpc_profile="OPTIMIZED_JLC_COUPON",
            apply_candidates=tier_b_active_cands,
            domestic_freight_consolidated=True,
            fixture_override_cny=60.0,
            reserve_override_cny=150.0,
        ),
        ScenarioConfig(
            scenario_id="S3_POST_RFQ_TARGET_ROADMAP",
            name="S3: Post-RFQ-Closure Target Roadmap (Domestic RFQs + Mold-Free Pogo + PA12 SLS + Self-Assembly, UNDER_REWORK Untouched)",
            description="Roadmap assuming RFQ-02/03/04/05 close at verified Shenzhen domestic market levels (RFQ-01 Grepow kept conservatively at ¥180!), keeping full ¥150 reserve and ALL UNDER_REWORK power items untouched.",
            price_mode="catalog_live",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            pcb_fpc_profile="OPTIMIZED_JLC_COUPON",
            apply_candidates=post_rfq_domestic_cands,
            domestic_freight_consolidated=True,
            fixture_override_cny=60.0,
            reserve_override_cny=150.0,
        ),
        ScenarioConfig(
            scenario_id="S3B_POST_REWORK_WHATIF",
            name="S3B: Post-R5R6-Freeze + Post-RFQ What-If (Incl. Deferred Power LCSC Alts + ¥110 Reserve; Retains ¥180 DigiKey Freight for T527I107/DMP2160UW/MMDT3906V)",
            description="WHAT-IF SIMULATION ONLY (NOT AUTHORIZED UNTIL R5-R6 FREEZES): Adds deferred LCSC power alternatives (CAND-20..22) and scales reserve to ¥110 (~15% of post-closure RFQ base), while honestly retaining ¥180 DigiKey express freight because U5-24A/U5-05B/U5-05D remain DigiKey-sourced. Remaining +¥11.77 gap closes below ¥2,000 only if those 3 parts also consolidate to domestic/LCSC channels (-¥145 freight).",
            price_mode="catalog_live",
            assembly_profile="LAB_SELF_DUAL_STENCIL",
            pcb_fpc_profile="OPTIMIZED_JLC_COUPON",
            apply_candidates=post_rework_cands,
            allow_post_rework_simulation=True,
            domestic_freight_consolidated=True,
            fixture_override_cny=60.0,
            reserve_override_cny=110.0,
        ),
        ScenarioConfig(
            scenario_id="S4_WORST_CASE_RISK",
            name="S4: Worst-Case Unmitigated Risk (RFQs Upper Bound + Overseas LP400718 + Non-Promo 6L 0.8mm + JLC 2-Side Standard SMT)",
            description="Stress test if all 5 RFQs hit upper bounds, PolyBattery overseas hazmat fallback is forced, JLC 6L 0.8mm loses promo coupon (¥400), and full 2-side JLC Standard SMT (¥712) is required.",
            price_mode="catalog_live",
            assembly_profile="JLC_STD_2SIDE_FULL",
            pcb_fpc_profile="WORST_CASE_NO_COUPON",
            apply_worst_case_rfq=True,
        ),
        ScenarioConfig(
            scenario_id="S5_PILOT_QTY5_AMORTIZED",
            name="S5: QTY=5 Pilot Batch Per-Set Amortized Cash (Selective Core SMT + Post-RFQ Domestic)",
            description="Amortizes fixed PCB/FPC/SMT/fixture/MOQ cash over 5 functional A0 prototypes using factory Selective Core SMT (no hand-assembly bottleneck).",
            price_mode="catalog_live",
            assembly_profile="JLC_SELECTIVE_CORE_SMT",
            pcb_fpc_profile="OPTIMIZED_JLC_COUPON",
            apply_candidates=post_rfq_domestic_cands,
            domestic_freight_consolidated=True,
            fixture_override_cny=60.0,
            reserve_override_cny=150.0,
            build_sets=5,
        ),
    ]


def write_breakdown_csv(scenarios: Dict[str, Dict[str, Any]], out_csv: Path) -> None:
    """Write line-by-line QTY=1 cash comparison CSV across core scenarios."""
    s0 = {x["bom_id"]: x for x in scenarios["S0_REF_BASELINE"]["lines"]}
    s1 = {x["bom_id"]: x for x in scenarios["S1_AUDITED_TRUE_CASH"]["lines"]}
    s2a = {x["bom_id"]: x for x in scenarios["S2A_VERIFIED_SELECTIVE_SMT"]["lines"]}
    s2b = {x["bom_id"]: x for x in scenarios["S2B_VERIFIED_SELF_ASSEMBLY"]["lines"]}
    s3 = {x["bom_id"]: x for x in scenarios["S3_POST_RFQ_TARGET_ROADMAP"]["lines"]}
    s3b = {x["bom_id"]: x for x in scenarios["S3B_POST_REWORK_WHATIF"]["lines"]}
    s4 = {x["bom_id"]: x for x in scenarios["S4_WORST_CASE_RISK"]["lines"]}

    fieldnames = [
        "bom_id",
        "category",
        "engineering_status",
        "procurement_lock",
        "original_mpn",
        "s0_ref_cash_cny",
        "s1_audited_true_cash_cny",
        "s2a_verified_selective_smt_cny",
        "s2b_verified_self_asm_cny",
        "s3_post_rfq_roadmap_cny",
        "s3b_post_rework_whatif_cny",
        "s4_worst_case_cny",
        "s2b_applied_candidate",
        "s3_applied_candidate",
        "s3b_applied_candidate",
        "price_type_s2b",
    ]
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for bid in s0:
            w.writerow(
                {
                    "bom_id": bid,
                    "category": s0[bid]["category"],
                    "engineering_status": s1[bid]["engineering_status"],
                    "procurement_lock": s1[bid]["procurement_lock"],
                    "original_mpn": s0[bid]["original_mpn"],
                    "s0_ref_cash_cny": f"{s0[bid]['line_cash_cny']:.2f}",
                    "s1_audited_true_cash_cny": f"{s1[bid]['line_cash_cny']:.2f}",
                    "s2a_verified_selective_smt_cny": f"{s2a[bid]['line_cash_cny']:.2f}",
                    "s2b_verified_self_asm_cny": f"{s2b[bid]['line_cash_cny']:.2f}",
                    "s3_post_rfq_roadmap_cny": f"{s3[bid]['line_cash_cny']:.2f}",
                    "s3b_post_rework_whatif_cny": f"{s3b[bid]['line_cash_cny']:.2f}",
                    "s4_worst_case_cny": f"{s4[bid]['line_cash_cny']:.2f}",
                    "s2b_applied_candidate": s2b[bid]["applied_candidate"],
                    "s3_applied_candidate": s3[bid]["applied_candidate"],
                    "s3b_applied_candidate": s3b[bid]["applied_candidate"],
                    "price_type_s2b": s2b[bid]["price_type"],
                }
            )
        # Add explicit freight & grand total summary rows
        w.writerow(
            {
                "bom_id": "ADD-FREIGHT-OVS",
                "category": "Logistics_Overseas",
                "engineering_status": "CANDIDATE",
                "procurement_lock": "CONDITIONAL_ON_CHANNEL",
                "original_mpn": "Dynamic DigiKey Express (¥180) + Hazmat LiPo (¥160 worst-case)",
                "s0_ref_cash_cny": "0.00",
                "s1_audited_true_cash_cny": f"{scenarios['S1_AUDITED_TRUE_CASH']['totals']['overseas_digikey_freight_cny']:.2f}",
                "s2a_verified_selective_smt_cny": f"{scenarios['S2A_VERIFIED_SELECTIVE_SMT']['totals']['overseas_digikey_freight_cny']:.2f}",
                "s2b_verified_self_asm_cny": f"{scenarios['S2B_VERIFIED_SELF_ASSEMBLY']['totals']['overseas_digikey_freight_cny']:.2f}",
                "s3_post_rfq_roadmap_cny": f"{scenarios['S3_POST_RFQ_TARGET_ROADMAP']['totals']['overseas_digikey_freight_cny']:.2f}",
                "s3b_post_rework_whatif_cny": f"{scenarios['S3B_POST_REWORK_WHATIF']['totals']['overseas_digikey_freight_cny']:.2f}",
                "s4_worst_case_cny": f"{scenarios['S4_WORST_CASE_RISK']['totals']['overseas_digikey_freight_cny'] + scenarios['S4_WORST_CASE_RISK']['totals']['overseas_hazmat_lipo_freight_cny']:.2f}",
                "s2b_applied_candidate": "DIGIKEY_RETAINED_FOR_T527_AND_REWORK",
                "s3_applied_candidate": "DIGIKEY_RETAINED_FOR_T527_AND_REWORK",
                "s3b_applied_candidate": "T527_DOMESTIC_BROKER_OR_REWORK_CONSOLIDATED",
                "price_type_s2b": "ENGINEERING_ESTIMATE",
            }
        )
        w.writerow(
            {
                "bom_id": "TOTAL-QTY1-CASH",
                "category": "SUMMARY",
                "engineering_status": "ALL_60_LINES",
                "procurement_lock": "NOT_FOR_FINAL_PO",
                "original_mpn": "GRAND TOTAL QTY=1 CASH OUTLAY (PACK-142)",
                "s0_ref_cash_cny": f"{scenarios['S0_REF_BASELINE']['totals']['grand_total_cash_cny']:.2f}",
                "s1_audited_true_cash_cny": f"{scenarios['S1_AUDITED_TRUE_CASH']['totals']['grand_total_cash_cny']:.2f}",
                "s2a_verified_selective_smt_cny": f"{scenarios['S2A_VERIFIED_SELECTIVE_SMT']['totals']['grand_total_cash_cny']:.2f}",
                "s2b_verified_self_asm_cny": f"{scenarios['S2B_VERIFIED_SELF_ASSEMBLY']['totals']['grand_total_cash_cny']:.2f}",
                "s3_post_rfq_roadmap_cny": f"{scenarios['S3_POST_RFQ_TARGET_ROADMAP']['totals']['grand_total_cash_cny']:.2f}",
                "s3b_post_rework_whatif_cny": f"{scenarios['S3B_POST_REWORK_WHATIF']['totals']['grand_total_cash_cny']:.2f}",
                "s4_worst_case_cny": f"{scenarios['S4_WORST_CASE_RISK']['totals']['grand_total_cash_cny']:.2f}",
                "s2b_applied_candidate": f"Gap vs ¥2000: {scenarios['S2B_VERIFIED_SELF_ASSEMBLY']['totals']['gap_vs_2000_target_cny']:+.2f}",
                "s3_applied_candidate": f"Gap vs ¥2000: {scenarios['S3_POST_RFQ_TARGET_ROADMAP']['totals']['gap_vs_2000_target_cny']:+.2f}",
                "s3b_applied_candidate": f"Gap vs ¥2000: {scenarios['S3B_POST_REWORK_WHATIF']['totals']['gap_vs_2000_target_cny']:+.2f}",
                "price_type_s2b": "MIXED_SEE_SUMMARY_JSON",
            }
        )


def run_all(data_dir: Path, reports_dir: Path, sourcing_dir: Path) -> Dict[str, Any]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    bom_r6 = load_bom_csv(data_dir / "baseline_r6r1_bom_readonly.csv")
    bom_r4 = load_bom_csv(data_dir / "baseline_r5r4_bom_readonly.csv")
    catalog = load_json(data_dir / "price_catalog_20261204.json")
    mfg = load_json(data_dir / "mfg_profiles.json")

    ref_check = evaluate_reference_baseline(bom_r6)
    po_check = export_procurement_readiness(bom_r6, catalog, strict_po_export=False)
    diff_res = diff_boms(bom_r4, bom_r6, catalog)

    scenarios_out: Dict[str, Dict[str, Any]] = {}
    for sc in build_standard_scenarios():
        scenarios_out[sc.scenario_id] = evaluate_scenario(bom_r6, catalog, mfg, sc)

    # Write outputs
    summary_payload = {
        "generated_by": "sourcing/tools/bom_cost_engine.py",
        "catalog_version": catalog["metadata"]["catalog_version"],
        "query_date": catalog["metadata"]["query_date"],
        "usd_to_cny": catalog["metadata"]["usd_to_cny"],
        "china_vat_rate": catalog["metadata"]["china_vat_rate"],
        "reference_baseline_verification": ref_check,
        "scenarios": {
            sid: {k: v for k, v in sdata.items() if k != "lines"}
            for sid, sdata in scenarios_out.items()
        },
    }
    (reports_dir / "cost_scenarios_summary.json").write_text(
        json.dumps(summary_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (reports_dir / "procurement_export_check.json").write_text(
        json.dumps(po_check, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (reports_dir / "incremental_diff_r5r4_to_r6r1.md").write_text(
        render_diff_markdown(diff_res, "R5-R4 (51 lines)", "R6-R1 (60 lines)"),
        encoding="utf-8",
    )
    write_breakdown_csv(scenarios_out, sourcing_dir / "QTY1_CASH_BREAKDOWN.csv")
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ZYD HALO SCM-01 Reusable BOM Costing & Incremental Diff Engine"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_all = sub.add_parser("run-all", help="Run all standard cost scenarios, PO check, and R5-R4->R6-R1 diff")
    p_all.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    p_all.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    p_all.add_argument("--sourcing-dir", type=Path, default=DEFAULT_SOURCING_DIR)

    p_diff = sub.add_parser("diff", help="Compute incremental cost delta between two BOM CSV files")
    p_diff.add_argument("--old", type=Path, required=True)
    p_diff.add_argument("--new", type=Path, required=True)
    p_diff.add_argument("--catalog", type=Path, default=DEFAULT_DATA_DIR / "price_catalog_20261204.json")
    p_diff.add_argument("--out-md", type=Path, default=None)

    p_po = sub.add_parser("check-po", help="Validate procurement governance lock (blocks UNDER_REWORK)")
    p_po.add_argument("--bom", type=Path, default=DEFAULT_DATA_DIR / "baseline_r6r1_bom_readonly.csv")
    p_po.add_argument("--catalog", type=Path, default=DEFAULT_DATA_DIR / "price_catalog_20261204.json")
    p_po.add_argument("--strict", action="store_true")

    args = parser.parse_args()
    if args.cmd == "run-all":
        res = run_all(args.data_dir, args.reports_dir, args.sourcing_dir)
        for sid, sdata in res["scenarios"].items():
            t = sdata["totals"]
            print(
                f"{sid:28s} | Total={t['grand_total_cash_cny']:8.2f} | PerSet={t['per_set_cash_cny']:7.2f} | "
                f"vs3000={t['headroom_vs_3000_cny']:+7.2f} | vs2000={t['gap_vs_2000_target_cny']:+7.2f} | "
                f"Pub={sdata['by_price_type_pct']['ACTUAL_PUBLIC']:4.1f}% Est={sdata['by_price_type_pct']['ENGINEERING_ESTIMATE']:4.1f}%"
            )
    elif args.cmd == "diff":
        cat = load_json(args.catalog)
        d = diff_boms(load_bom_csv(args.old), load_bom_csv(args.new), cat)
        md = render_diff_markdown(d, args.old.name, args.new.name)
        if args.out_md:
            args.out_md.write_text(md, encoding="utf-8")
        print(md)
    elif args.cmd == "check-po":
        cat = load_json(args.catalog)
        out = export_procurement_readiness(load_bom_csv(args.bom), cat, strict_po_export=args.strict)
        print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
