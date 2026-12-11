#!/usr/bin/env python3
"""
Deterministic same-version BOM, cash cost, OS2 datasheet/quote evidence, and OS3 RFQ/cost-down
recomputation engine for IC01-R1-O-05 (ZYD-HALO-05-SCM, DEC-48).

STRICT WRITE SCOPE: Writes ONLY inside sourcing/ic01_r1o/.
All prior sourcing/ files and formal BOM CSV remain 100% read-only.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

R1O_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1O_DIR.parent
REPO_DIR = SOURCING_DIR.parent
DATA_DIR = SOURCING_DIR / "data"
R1L_DIR = SOURCING_DIR / "ic01_r1l"
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1L_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ScenarioConfig,
    evaluate_scenario,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r3_engine import build_r3_mfg_profiles  # noqa: E402
from tools.scm02_r1e_recompute import ALLOWED_STATUSES  # noqa: E402
from tools.scm02_r1g_recompute import R1G_BOM_PATH, R1G_BOM_SHA_EXPECTED  # noqa: E402
from tools.scm02_r1i_recompute import USD_CNY, VAT_RATE, _four_buckets  # noqa: E402
from scm02_r1l_recompute import (  # noqa: E402
    _clone_bom_for_k02b_k03d,
    build_k02b_k03d_catalog,
)

# Fixed R1-O anchors (verified via git rev-parse / git show on 2026-12-09)
CENTRAL_R1O_MAIN = "d249bea402883d39382dcda83d8e1a98a6cddf2e"
CENTRAL_R1N_REVIEW_COMMIT = "26654c3e9e6d29b81b1ca26763f9022ecdbdc8a9"
MASTER_R1N_COMMIT = "4fae4ff93d30f750f60f489edc867d873f464d8c"
PRIOR_SCM_R1L_HEAD = "91e7002316ba14df88d6ef40b8f2a89a1e5cabc6"

FIXED_R1O_INPUT_BLOBS = {
    "central_r1o_task_plan_blob": "e60d9baf01460d9b75a299506ad094b64b219aaa",
    "central_r1n_review_blob": "71d33c49d749fb276d48ed973115a4491e841b3f",
    "master_r1n_signoff_blob": "0e515d200f8d564e4f88502b865de7e1b6419b6a",
    "master_r1n_n04_blob": "97509d209dce9dd293a01cbcb41545bfd4d24b56",
    "prior_scm_r1l_signoff_blob": "c86c3081531d89f7bdbbf215df04103901a36591",
}

FIXED_R1O_INPUT_SHA256 = {
    "central_r1o_task_plan_and_prompts_md": "735932ff2c85941e837ded2170d19c5ed2bce55c6c4a0549e740777b167d121f",
    "central_r1n_review_md": "e8a7bfe8064d8172bced1c862e90582e131ed2b40a391bfe286ae69c943b4c25",
    "master_r1n_signoff_json": "558fddf5530dca92dac849bf13ea9adb9e182b8c12186582d4d4edc9e7f23ad0",
    "master_r1n_n04_json": "f2c7ad043e4c54485ff2d2509d7507cb3ac5f25f9d79a561461ec9b1e743e2ea",
    "prior_scm_r1l_signoff_json": "4fd988c636c605b97bf722222a251e35e7c47bffb7eb70efb67bbaa62ac3f4ef",
    "master_formal_h00a_bom_readonly_csv": R1G_BOM_SHA_EXPECTED,
}

AUDIT_DATE = "2026-12-09"
FX_TAX = USD_CNY * VAT_RATE  # 7.25 * 1.13 = 8.1925


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace("\r\n", "\n"))


def _write_json(path: Path, obj: Any) -> None:
    _write_lf(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _tax_incl_cny(usd_ex_vat: float, qty: int = 1) -> float:
    return round(usd_ex_vat * qty * FX_TAX, 2)


def _four_buckets_r1o(res: Dict[str, Any], bsets: int) -> Dict[str, Any]:
    if bsets == 1:
        return _four_buckets(res)
    t = res["totals"]
    batch_theo = round(t["single_set_theoretical_bom_cny"] * bsets, 2)
    return {
        "single_set_amortized_cny": t["single_set_theoretical_bom_cny"],
        "batch_sets_theoretical_cny": batch_theo,
        "moq_purchase_cash_tax_incl_cny": t["order_lines_tax_incl_cny"],
        "excess_inventory_working_capital_cny": round(t["order_lines_tax_incl_cny"] - batch_theo, 2),
        "overseas_freight_and_pack_adders_cny": round(t["grand_total_cash_cny"] - t["order_lines_tax_incl_cny"], 2),
        "batch_total_cash_outlay_cny": t["grand_total_cash_cny"],
        "per_set_amortized_cash_outlay_cny": t["per_set_cash_cny"],
    }


def _clone_bom_for_route_ab(
    base_69_bom: List[Dict[str, Any]],
    route: str,  # "A" | "B"
    comparator: str = "MCP6566",  # "MCP6566" | "NCS2252" | "TLV3201" | "MAX9140"
    cancel_removed_skus: bool = True,
) -> List[Dict[str, Any]]:
    """
    Construct deterministic in-memory 89-line BOM for fixed R1-N Route A or Route B
    on top of the exact 77-line R1-L BOM (formal BOM CSV remains 100% read-only).
    """
    assert route in ("A", "B")
    assert comparator in ("MCP6566", "NCS2252", "TLV3201", "MAX9140")

    bom = _clone_bom_for_k02b_k03d(base_69_bom, cancel_removed_skus=True)

    comp_meta = {
        "MCP6566": ("Microchip MCP6566T-E/LT (SC70-5 OD, 5-pin, 1.00mm MAX; 80ns max @100mV OD ONLY)", "0.024"),
        "NCS2252": ("onsemi NCS2252SQ2T2G (SC70-5 OD, 5-pin, 1.10mm MAX; 64ns max @100mV OD ONLY)", "0.024"),
        "TLV3201": ("TI TLV3201AIDCKR (SC70-5 PUSH-PULL SENSITIVITY ONLY, 55ns max @20mV OD, 40uA)", "0.024"),
        "MAX9140": ("ADI MAX9140EXK+T (SC70-5 PUSH-PULL SENSITIVITY ONLY, 40ns typ @10mV OD)", "0.024"),
    }[comparator]

    for row in bom:
        bid = row["id"]
        if bid == "U5-09":
            if route == "A":
                # M01-A2 swaps LP5907SNX-1.8 -> second TI TPS62A01DRLR (reused in U5-08)
                row["mpn"] = "REMOVED_IN_ROUTE_A_M01A2_LP5907SNX-1.8/NOPB (replaced by 2nd TI TPS62A01DRLR in U5-08)"
                row["qty_unit"] = "0" if cancel_removed_skus else "1"
                row["moq"] = "0" if cancel_removed_skus else "5"
                row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "1.02"
                row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "5.10"
                row["mass_g"] = "0.000"
        elif bid == "U5-08":
            if route == "A":
                # +1x TI TPS62A01DRLR (1 -> 2 pcs, reused inside existing buy=10 / opt buy=4)
                row["qty_unit"] = "2"
                row["mass_g"] = "0.012"
        elif bid == "U5-23A":
            if route == "A":
                # +1x Murata DFE201610E-2R2M=P2 (1 -> 2 pcs, reused inside existing buy=5)
                row["qty_unit"] = "2"
                row["mass_g"] = "0.036"
        elif bid == "U5-05A":
            # N02-C1 restores/selects 4x fast comparator (replacing R1-L U5-05Y TLV9021IDCKR)
            row["mpn"] = comp_meta[0]
            row["qty_unit"] = "4"
            row["moq"] = "6"
            row["mass_g"] = comp_meta[1]
        elif bid == "U5-05Y":
            # R1-L 4x TI TLV9021IDCKR REMOVED in N02-C1 (pre-PO cancellable -¥112.24 vs R1-L base; MUTUALLY EXCLUSIVE with K-CD-01!)
            row["mpn"] = "REMOVED_IN_N02C1_TLV9021IDCKR (replaced by 4x N02-C1 fast comparator U5-05A)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "10"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "44.89"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "112.24"
            row["mass_g"] = "0.000"
        elif bid == "U5-05Z":
            # R1-L 4x 220pF C0G C_INP_T REPLACED by 4x 150pF C0G C_comp (U5-O03); MUTUALLY EXCLUSIVE with K-CD-04!
            row["mpn"] = "REMOVED_IN_N02C1_220pF_C_INP_T (replaced by 4x 150pF C0G C_comp in U5-O03)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "10"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "3.28"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "8.19"
            row["mass_g"] = "0.000"
        elif bid == "U5-05W":
            # R1-L 1x 51.1k R_VM2 REPLACED by N03 47.5k + 52.3k (U5-O06)
            row["mpn"] = "REMOVED_IN_N03_51k1_R_VM2 (replaced by 47.5k/52.3k 0402 0.1% in U5-O06)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "5"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.82"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "4.10"
            row["mass_g"] = "0.000"
        elif bid == "U5-05F":
            # Upgraded from 16x 0402 0.1% (R1-L) to 32x 0402 0.1% (N02-C1: 16x 20k, 8x 200k, 4x 178k, 4x 189k E192)
            row["mpn"] = "N02-C1 32x 0402 0.1% (16x 20.0k, 8x 200.0k, 4x 178.0k [DK backorder], 4x 189.0k [E192 KOA RN73R]; ZERO 187k/192k/205k!)"
            row["qty_unit"] = "32"
            row["moq"] = "44"
            row["unit_cost_cny"] = "41.59"
            row["moq_cash_cny"] = "57.19"
            row["mass_g"] = "0.019"
        elif bid == "U5-05I":
            # 4x 10M R_HYS replaced by 4x 15M in U5-O04 (53 -> 49 inside MOQ200)
            row["qty_unit"] = "49"
        elif bid == "U5-05Q":
            # R_VM1 49.9k replaced by 47.5k in U5-O06 (3 -> 2 inside U5-05Q)
            row["qty_unit"] = "2"
        elif bid == "U5-05N":
            # N03 adds R_F1(10k) + C_F1(10nF) + R_u41_b(10k) + R_u41_pd(100k) - old C_U40_CT(10nF) = +3 pcs (+3 more in Route A M01-A2 FB/Cff)
            row["qty_unit"] = "69" if route == "A" else "66"

    # Helper to append new N02-C1 / N03 / M01-A2 BOM lines (lines 78..89)
    def _add(bid: str, cat: str, sub: str, mpn: str, desc: str, qty: int, moq: int, u_cny: float, m_cny: float, mass_g: float) -> None:
        per_pc = (m_cny / moq) if moq > 0 else 0.0
        bom.append({
            "id": bid,
            "cat": cat,
            "sub": sub,
            "mpn": mpn,
            "desc": desc,
            "qty_unit": str(qty),
            "moq": str(moq),
            "unit_cny": f"{per_pc:.4f}",
            "mass_g": f"{mass_g:.3f}",
            "quote_status": "VERIFIED_PUBLIC_2026_12_09",
            "source": "IC01-R1-O-05 live 2026-12-09 catalog audit",
            "unit_cost_cny": f"{u_cny:.2f}",
            "moq_cash_cny": f"{m_cny:.2f}",
            "pcb_bom_sync_status": "R1N_ISOLATED_CANDIDATE_UNAPPROVED",
        })

    # Line 78: U5-O01 — 4x TI TLV9001IDCKR (N02-C1 servo op-amp, SC70-5 5-pin 1.10mm MAX)
    _add("U5-O01", "Active_IC", "PCB1+PCB2", "TI TLV9001IDCKR", "N02-C1 Servo Op-Amp (SC70-5, 5-pin: 1=OUT,2=V-,3=IN+,4=IN-,5=V+, 1.10mm MAX, 60uA typ)", 4, 6, 18.02, 27.04, 0.024)
    # Line 79: U5-O02 — 4x 1N4148WS (N02-C1 SOD-323 switching diode)
    _add("U5-O02", "Active_IC", "PCB1+PCB2", "1N4148WS (SOD-323, 2-pin)", "N02-C1 Ideal-Diode Gate Steering Diode (SOD-323, LCSC 2.1M+ stock)", 4, 20, 0.16, 0.82, 0.016)
    # Line 80: U5-O03 — 4x Murata GRM0335C1H151JA01D (150pF C0G 0201 C_comp)
    _add("U5-O03", "Passive_RF", "PCB1+PCB2", "Murata GRM0335C1H151JA01D (150pF 50V C0G 0201)", "N02-C1 C_comp (0201, 0.33mm MAX, DigiKey 164k+ stock; replaces R1-L 220pF U5-05Z)", 4, 10, 3.28, 8.19, 0.001)
    # Line 81: U5-O04 — 4x 15.0M 0201 (R_HYS_F — SUPPLY RISK FLAG!)
    _add("U5-O04", "Passive_RF", "PCB1+PCB2", "15.0M 0201 1%/5% (SUPPLY_RISK: std 0201 caps at 10M!)", "N02-C1 R_HYS_F 15.0M 0201 (non-standard in 0201; verify specialty MPN or 0402)", 4, 10, 4.92, 12.29, 0.001)
    # Line 82: U5-O05 — 4x 3.3k 0201 1% (R_comp)
    _add("U5-O05", "Passive_RF", "PCB1+PCB2", "Yageo RC0201FR-073K3L (3.3k 0201 1%)", "N02-C1 R_comp 3.3k 0201 1% (LCSC MOQ100 standard reel)", 4, 100, 0.08, 2.00, 0.001)
    # Line 83: U5-O06 — R_VM1 47.5k + R_VM2 52.3k (N03 0402 0.1%, replaces U5-05W 51.1k)
    _add("U5-O06", "Passive_RF", "PCB1", "Yageo RT0402BRD0747K5L (47.5k) + RT0402BRD0752K3L (52.3k) [0402 0.1%]", "N03 R_VM1/R_VM2 divider (DigiKey 5.8k+/10k+ in stock; replaces R1-L 51.1k U5-05W)", 2, 10, 2.13, 10.65, 0.001)
    # Line 84: U5-O07 — U40 C_CT 2.2nF C0G 5% (DEFECT: 0201 C0G NON-EXISTENT -> 0402 GRM1555C1H222JA01D!)
    _add("U5-O07", "Passive_RF", "PCB1", "Murata GRM1555C1H222JA01D (0402 2.2nF 50V C0G 5% — 0201 C0G DOES NOT EXIST!)", "N03 U40 C_CT 2.2nF C0G 5% (PACKAGE DEFECT: 0201 C0G maxes at 1nF; priced as real 0402 LCSC 195k+)", 1, 20, 0.10, 2.00, 0.001)
    # Line 85: U5-O08 — 1x BAT54CW (SOT-323 — distinct package from existing U5-05C BAT54CT-7-F SOT-523!)
    _add("U5-O08", "Active_IC", "PCB1", "BAT54CW (SOT-323 3-pin — DISTINCT from existing U5-05C BAT54CT-7-F SOT-523!)", "N03 VSYS+3V3 -> VDD_SUP Dual Schottky OR (LCSC 17k+ stock @ $0.015 MOQ20)", 1, 20, 0.12, 2.46, 0.006)
    # Line 86: U5-O09 — U41 TI TLV333IDCKR (SC70-5 5-pin 1.10mm MAX, 17uA, 15uV max Vos)
    _add("U5-O09", "Active_IC", "PCB1", "TI TLV333IDCKR (SC70-5, 5-pin, 1.10mm MAX)", "N03 U41 Slow-Droop Precision Monitor (17uA, 15uV max Vos; DigiKey 14.8k+ stock @ $1.41)", 1, 3, 11.55, 34.65, 0.006)
    # Line 87: U5-O10 — Q_U41 MMDT3904 (SOT-363 6-pin dual NPN / single NPN)
    _add("U5-O10", "Active_IC", "PCB1", "MMDT3904 (SOT-363, 6-pin dual NPN)", "N03 Q_U41 Clamp Transistor (LCSC 5.4k+ stock @ $0.014 MOQ20)", 1, 20, 0.11, 2.29, 0.006)
    # Line 88: U5-O11 — R_P1 49.3k + R_P2 50.5k (N03 E192 0402 0.1% — SPECIALTY SUPPLY RISK!)
    _add("U5-O11", "Passive_RF", "PCB1", "Vishay TNPW040249K3BEED (49.3k) + Yageo AT0402BRD0750K5L (50.5k) [E192 0402 0.1%]", "N03 R_P1/R_P2 precision divider (E192 specialty non-stocked/lead-time risk @ ~$0.50 CT)", 2, 10, 8.19, 40.96, 0.001)
    # Line 89: U5-O12 — C_1v8 10uF 10V X5R 0402 (Route A M01-A2 ONLY; qty=0 in Route B)
    if route == "A":
        _add("U5-O12", "Passive_RF", "PCB1", "Samsung CL05A106MP5NUNC (10uF 10V X5R 0402, LCSC 196k+)", "M01-A2 Route A ONLY 1.8V Buck Output Cap (LCSC MOQ20 @ ¥0.12)", 1, 20, 0.12, 2.40, 0.002)
    else:
        _add("U5-O12", "Passive_RF", "PCB1", "NOT_USED_IN_ROUTE_B (M01-A2 10uF 0402 omitted under M01-B)", "Route B M01-B keeps LP5907SNX-1.8 (U5-09) unchanged — 0 pcs", 0, 0, 0.00, 0.00, 0.000)

    return bom


def build_route_ab_catalog(
    base_catalog: Dict[str, Any],
    route: str,  # "A" | "B"
    comparator: str = "MCP6566",  # "MCP6566" | "NCS2252" | "TLV3201" | "MAX9140"
    cancel_removed_skus: bool = True,
    apply_compatible_zero_mpn_opt: bool = False,
) -> Dict[str, Any]:
    """
    Build exact live 2026-12-09 catalog for Route A or Route B.
    CRITICAL ANTI-DOUBLE-COUNTING RULE:
      - R1-L K-CD-01 (U5-05Y) & K-CD-04 (U5-05Z) are DROPPED because U5-05Y & U5-05Z are REMOVED!
      - ONLY strictly compatible R1-L zero-MPN levers (K-CD-02 U40 LCSC, K-CD-03 U39 3->2, DEC08-LR-04..09)
        plus new Route A/B zero-MPN MOQ right-sizing are enabled when apply_compatible_zero_mpn_opt=True!
    """
    cat = copy.deepcopy(
        build_k02b_k03d_catalog(
            base_catalog,
            cancel_removed_skus=True,
            tier1_k_opt=apply_compatible_zero_mpn_opt,
            tier2_dec08_level="ZERO_MPN" if apply_compatible_zero_mpn_opt else "NONE",
        )
    )
    cat["metadata"]["catalog_version"] = (
        f"{AUDIT_DATE}-scm02-ic01-r1o-route_{route}-cmp_{comparator}-opt_{apply_compatible_zero_mpn_opt}"
    )

    # Route A M01-A2 removes U5-09 (LP5907SNX-1.8)
    if route == "A":
        if cancel_removed_skus:
            cat["baseline_items"]["U5-09"].update({"moq_verified": 0, "attrition_qty": 0})
        # U5-08 TPS62A01DRLR (qty 1 -> 2): stays inside buy=10 (base) or buy=4 (opt -> 2 spares = 100%)
        cat["baseline_items"]["U5-08"]["attrition_qty"] = max(0, int(cat["baseline_items"]["U5-08"]["moq_verified"]) - 2)
        # U5-23A DFE201610E-2R2M=P2 (qty 1 -> 2): stays inside buy=5 (3 spares = 150%)
        cat["baseline_items"]["U5-23A"]["attrition_qty"] = 3

    # Removed R1-L lines: U5-05Y (TLV9021), U5-05Z (220pF), U5-05W (51.1k)
    if cancel_removed_skus:
        for removed_id in ("U5-05Y", "U5-05Z", "U5-05W"):
            cat["baseline_items"][removed_id].update({"moq_verified": 0, "attrition_qty": 0})
    else:
        # Sunk stress case: retain exact R1-L baseline non-cancellable MOQ costs (¥112.24, ¥8.19, ¥4.10)
        cat["baseline_items"]["U5-05Y"].update({"moq_verified": 10, "attrition_qty": 6, "public_price_usd": 1.37})
        cat["baseline_items"]["U5-05Z"].update({"moq_verified": 10, "attrition_qty": 6, "public_price_usd": 0.10})
        cat["baseline_items"]["U5-05W"].update({"moq_verified": 5, "attrition_qty": 4, "public_price_usd": 0.10})

    # Restored/selected fast comparator U5-05A (4 design pcs; base buy=6 / opt buy=5)
    cmp_buy = 5 if apply_compatible_zero_mpn_opt else 6
    cmp_pricing = {
        "MCP6566": ("Microchip MCP6566T-E/LT", 0.82, 56000, "DIGIKEY_US", "SC70-5 OD (1.00mm MAX)"),
        "NCS2252": ("onsemi NCS2252SQ2T2G", 0.30, 20000, "DIGIKEY_US", "SC70-5 OD (1.10mm MAX)"),
        "TLV3201": ("TI TLV3201AIDCKR", 2.48, 407, "DIGIKEY_US", "SC70-5 Push-Pull (1.10mm MAX)"),
        "MAX9140": ("ADI MAX9140EXK+T", 4.27, 6100, "MOUSER_US", "SC70-5 Push-Pull (1.10mm MAX)"),
    }[comparator]
    cat["baseline_items"]["U5-05A"].update({
        "mpn": cmp_pricing[0],
        "package": cmp_pricing[4],
        "engineering_status": "UNDER_REWORK",
        "price_type": "ACTUAL_PUBLIC",
        "channel": cmp_pricing[3],
        "public_price_usd": cmp_pricing[1],
        "vat_included": False,
        "stock_qty": cmp_pricing[2],
        "moq_verified": cmp_buy,
        "attrition_qty": cmp_buy - 4,
    })

    # Upgraded U5-05F (32x 0402 0.1%: 16x 20k, 8x 200k, 4x 178k, 4x 189k E192)
    if apply_compatible_zero_mpn_opt:
        # 18x20k ($0.10) + 10x200k ($0.12) + 5x178k ($0.14) + 5x189k ($0.45) = 38 pcs = ¥48.74
        f_qty = 38
        f_cash = round((18 * 0.10 + 10 * 0.12 + 5 * 0.14 + 5 * 0.45) * FX_TAX, 2)
    else:
        # 20x20k ($0.10) + 12x200k ($0.12) + 6x178k ($0.14) + 6x189k ($0.45) = 44 pcs = ¥57.19
        f_qty = 44
        f_cash = round((20 * 0.10 + 12 * 0.12 + 6 * 0.14 + 6 * 0.45) * FX_TAX, 2)
    cat["baseline_items"]["U5-05F"].update({
        "moq_verified": f_qty,
        "attrition_qty": f_qty - 32,
        "public_price_usd": f_cash / (f_qty * FX_TAX),
        "engineering_status": "UNDER_REWORK",
        "price_type": "ACTUAL_PUBLIC",
    })

    # Shared reels attrition adjustments
    cat["baseline_items"]["U5-05I"]["attrition_qty"] = max(0, 200 - 49)
    cat["baseline_items"]["U5-05Q"]["attrition_qty"] = max(0, int(cat["baseline_items"]["U5-05Q"]["moq_verified"]) - 2)
    cat["baseline_items"]["U5-05N"]["attrition_qty"] = max(0, 500 - (69 if route == "A" else 66))

    # New lines U5-O01..U5-O12
    o01_buy = 5 if apply_compatible_zero_mpn_opt else 6
    cat["baseline_items"]["U5-O01"] = {
        "mpn": "TI TLV9001IDCKR",
        "package": "SC70-5 DCK (2.00x1.25x1.10mm MAX, 5-pin)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.55,
        "vat_included": False,
        "stock_qty": 47000,
        "moq_verified": o01_buy,
        "attrition_qty": o01_buy - 4,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-O02"] = {
        "mpn": "1N4148WS",
        "package": "SOD-323 (2-pin, 1.10mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.005,
        "vat_included": False,
        "stock_qty": 2100000,
        "moq_verified": 20,
        "attrition_qty": 16,
        "source_url": "https://www.lcsc.com/",
    }
    o03_buy = 6 if apply_compatible_zero_mpn_opt else 10
    cat["baseline_items"]["U5-O03"] = {
        "mpn": "Murata GRM0335C1H151JA01D",
        "package": "0201 (0.60x0.30x0.33mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.10,
        "vat_included": False,
        "stock_qty": 164000,
        "moq_verified": o03_buy,
        "attrition_qty": o03_buy - 4,
        "source_url": "https://www.digikey.com/",
    }
    o04_buy = 6 if apply_compatible_zero_mpn_opt else 10
    cat["baseline_items"]["U5-O04"] = {
        "mpn": "15.0M 0201 (NON_STANDARD_SUPPLY_RISK)",
        "package": "0201 (0.28mm MAX — std 0201 caps at 10M!)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "UNVERIFIED_NON_STANDARD",
        "price_type": "ENGINEERING_ESTIMATE",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.15,
        "vat_included": False,
        "stock_qty": 0,
        "moq_verified": o04_buy,
        "attrition_qty": o04_buy - 4,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-O05"] = {
        "mpn": "Yageo RC0201FR-073K3L",
        "package": "0201 (0.28mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_cny": 0.02,
        "vat_included": True,
        "stock_qty": 500000,
        "moq_verified": 100,
        "attrition_qty": 96,
        "source_url": "https://www.lcsc.com/",
    }
    o06_buy = 6 if apply_compatible_zero_mpn_opt else 10
    cat["baseline_items"]["U5-O06"] = {
        "mpn": "Yageo RT0402BRD0747K5L + RT0402BRD0752K3L",
        "package": "0402 (0.35mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.13,
        "vat_included": False,
        "stock_qty": 5826,
        "moq_verified": o06_buy,
        "attrition_qty": o06_buy - 2,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-O07"] = {
        "mpn": "Murata GRM1555C1H222JA01D (0402 substitute for NON-EXISTENT 0201 2.2nF C0G!)",
        "package": "0402 (1.00x0.50x0.55mm MAX — 0201 C0G maxes at 1nF!)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "PACKAGE_DEFECT_0201_NONEXISTENT",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_cny": 0.10,
        "vat_included": True,
        "stock_qty": 195100,
        "moq_verified": 20,
        "attrition_qty": 19,
        "source_url": "https://www.lcsc.com/",
    }
    cat["baseline_items"]["U5-O08"] = {
        "mpn": "BAT54CW (SOT-323)",
        "package": "SOT-323 (2.00x1.25x0.95mm MAX, 3-pin)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.015,
        "vat_included": False,
        "stock_qty": 17000,
        "moq_verified": 20,
        "attrition_qty": 19,
        "source_url": "https://www.lcsc.com/",
    }
    o09_buy = 2 if apply_compatible_zero_mpn_opt else 3
    cat["baseline_items"]["U5-O09"] = {
        "mpn": "TI TLV333IDCKR",
        "package": "SC70-5 DCK (2.00x1.25x1.10mm MAX, 5-pin)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 1.41,
        "vat_included": False,
        "stock_qty": 14800,
        "moq_verified": o09_buy,
        "attrition_qty": o09_buy - 1,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-O10"] = {
        "mpn": "MMDT3904 (SOT-363)",
        "package": "SOT-363 (2.00x1.25x0.95mm MAX, 6-pin)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.014,
        "vat_included": False,
        "stock_qty": 5400,
        "moq_verified": 20,
        "attrition_qty": 19,
        "source_url": "https://www.lcsc.com/",
    }
    o11_buy = 6 if apply_compatible_zero_mpn_opt else 10
    cat["baseline_items"]["U5-O11"] = {
        "mpn": "Vishay TNPW040249K3BEED + Yageo AT0402BRD0750K5L (E192 0402 0.1%)",
        "package": "0402 (0.35mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "E192_SPECIALTY_LEADTIME_RISK",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.50,
        "vat_included": False,
        "stock_qty": 0,
        "moq_verified": o11_buy,
        "attrition_qty": o11_buy - 2,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-O12"] = {
        "mpn": "Samsung CL05A106MP5NUNC" if route == "A" else "NOT_USED_IN_ROUTE_B",
        "package": "0402 (0.55mm MAX)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE" if route == "A" else "NOT_USED",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_cny": 0.12 if route == "A" else 0.0,
        "vat_included": True,
        "stock_qty": 196180 if route == "A" else 0,
        "moq_verified": 20 if route == "A" else 0,
        "attrition_qty": 19 if route == "A" else 0,
        "source_url": "https://www.lcsc.com/",
    }
    return cat


def build_os2_datasheet_and_quote_evidence() -> Dict[str, Any]:
    """OS2: Manufacturer datasheet versions/pages/limits & live 2026-12-09 distributor quotes."""
    return {
        "schema_version": "ZYD_HALO_SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE_v1.0",
        "task_id": "IC01-R1-O-05",
        "audit_date": AUDIT_DATE,
        "role_boundary_declaration": (
            "05_SCM supplies ONLY factual manufacturer datasheet specifications and dated distributor supply evidence to 00_MASTER and 01_QA. "
            "05_SCM does NOT select circuit architecture, does NOT substitute typical values for manufacturer guaranteed max limits, "
            "and does NOT fabricate stock, quotes, or lead times."
        ),
        "quote_validity_and_fx_basis": {
            "quote_type": "PUBLIC_DISTRIBUTOR_WEB_CATALOG_SNAPSHOT (NOT formal binding supplier RFQ)",
            "snapshot_date": AUDIT_DATE,
            "validity_window": "Spot dynamic catalog pricing valid on 2026-12-09 only; subject to distributor cart checkout verification prior to any Owner-approved PO.",
            "currency_conversion": {"USD_CNY": USD_CNY, "china_vat_rate": VAT_RATE, "effective_multiplier": FX_TAX},
        },
        "comparator_low_overdrive_10_20mV_guaranteed_spec_audit": [
            {
                "mpn": "Microchip MCP6566T-E/LT",
                "package_and_pins": "SC70-5 (2.00x1.25x1.00mm MAX, 5-pin)",
                "output_type": "Open-Drain",
                "iq_typ_max_uA": "100 uA typ / 130 uA max",
                "datasheet_document": "Microchip DS20002143 / DS22143 (MCP6566/6R/6U/7/9), AC Characteristics Table (pp. 4-5) & Typical Curves (p. 11)",
                "tpd_100mV_od": "34-56 ns typ / 80 ns MAX guaranteed (VDD=1.8..5.5V, -40..+125C)",
                "tpd_20mV_od_guaranteed_max": "NONE — BLOCKED (graphical typical curve only on p. 11; NO guaranteed numerical table max!)",
                "tpd_10mV_od_guaranteed_max": "NONE — BLOCKED (graphical typical curve only on p. 11; NO guaranteed numerical table max!)",
                "applicable_conditions": "VDD=1.8..5.5V, CL=25pF, R_PU per AC table, -40..+125C for 100mV OD only",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 0.82, "moq": 1, "stock": "~56,000+ IN_STOCK", "source": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 0.56, "moq": 1, "stock": "5,800-11,700+ IN_STOCK", "source": "https://www.mouser.com/"},
                    "lcsc": {"status": "Non-primary / fluctuating; prefer DigiKey/Mouser"},
                },
            },
            {
                "mpn": "onsemi NCS2252SQ2T2G",
                "package_and_pins": "SC70-5 / SC-88A (2.00x1.25x1.10mm MAX, 5-pin)",
                "output_type": "Open-Drain",
                "iq_typ_max_uA": "150 uA typ",
                "datasheet_document": "onsemi NCS2252/D (Low-Voltage High-Speed Open-Drain Comparator), Electrical Characteristics t_pHL Table",
                "tpd_100mV_od": "50 ns typ / 64 ns MAX guaranteed (-40..+125C, t_pHL; t_pLH is pull-up RC dependent)",
                "tpd_20mV_od_guaranteed_max": "NONE — BLOCKED (90 ns TYPICAL ONLY in table; NO guaranteed max limit!)",
                "tpd_10mV_od_guaranteed_max": "NONE — BLOCKED (not tabulated; curves focus down to 20mV only)",
                "applicable_conditions": "t_pHL only; open-drain t_pLH depends on external R_PU * C_L",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 0.30, "band": "$0.20-$0.35", "moq": 1, "stock": "IN_STOCK", "source": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 0.28, "band": "$0.25-$0.30", "moq": 1, "stock": "IN_STOCK", "source": "https://www.mouser.com/"},
                },
            },
            {
                "mpn": "TI TLV3201AIDCKR (and Automotive TLV3201AQDCKRQ1)",
                "package_and_pins": "SC70-5 DCK (2.00x1.25x1.10mm MAX, 5-pin)",
                "output_type": "PUSH-PULL (NOT Open-Drain — architectural TB7 check owned by 00/01!)",
                "iq_typ_max_uA": "40 uA typ / 50 uA max @ 25C / 65 uA max (-40..+125C)",
                "datasheet_document": "Texas Instruments SBOS561 (TLV3201/TLV3202 40ns Micro-Power Comparator), Switching Characteristics Table (CL=15pF) & Fig. 19",
                "tpd_100mV_od": "38-42 ns typ / 50 ns MAX (25C) / 55 ns MAX (-40..+125C)",
                "tpd_20mV_od_guaranteed_max": "GUARANTEED: 50 ns MAX (25C) / 55 ns MAX (-40..+125C) for BOTH t_PDLH (47ns typ) & t_PDHL (40ns typ), CL=15pF!",
                "tpd_10mV_od_guaranteed_max": "NONE — NOT tabulated as max (20mV is lowest guaranteed table condition)",
                "applicable_conditions": "VCC=2.7V..5.5V, CL=15pF, -40..+125C; Push-Pull output",
                "live_quote_2026_12_09": {
                    "digikey_aidckr": {"currency": "USD", "unit_1plus": 2.48, "moq": 1, "stock": "~407 IN_STOCK (AIDCKT thousands)", "source": "https://www.digikey.com/"},
                    "mouser_aidckr": {"currency": "USD", "unit_1plus": 1.90, "unit_10plus": 1.39, "moq": 1, "stock": "~151 IN_STOCK", "source": "https://www.mouser.com/"},
                    "digikey_aqdckrq1": {"currency": "USD", "moq": 1, "stock": "~26,475 IN_STOCK (automotive grade)", "source": "https://www.digikey.com/"},
                },
            },
            {
                "mpn": "ADI MAX9140EXK+T",
                "package_and_pins": "SC70-5 (2.00x1.25x1.10mm MAX, 5-pin)",
                "output_type": "PUSH-PULL (NOT Open-Drain)",
                "iq_typ_max_uA": "150 uA typ @ 3V",
                "datasheet_document": "Maxim/ADI 19-1748 (MAX9140/MAX9141/MAX9142/MAX9144), Electrical Characteristics Table (VCC=3V/5V, CL=15pF, VOD=10mV)",
                "tpd_100mV_od": "N/A (specified at 10mV OD)",
                "tpd_20mV_od_guaranteed_max": "Not separately tabulated",
                "tpd_10mV_od_guaranteed_max": "AUDIT CORRECTION: 40 ns @ 10mV OD is in the TYP column of 19-1748 (MAX column blank/-- in standard EC table; DO NOT cite 40ns as guaranteed over-temp max without full ADI grade limit verification!)",
                "applicable_conditions": "VCC=3.0V/5.0V, VCM=0V, CL=15pF, VOD=10mV, TA=+25C",
                "live_quote_2026_12_09": {
                    "mouser": {"currency": "USD", "unit_1plus": 4.27, "moq": 1, "stock": "~6,100+ IN_STOCK", "source": "https://www.mouser.com/"},
                    "digikey": {"currency": "USD", "unit_1plus": 3.14, "band": "$3.14-$4.27", "moq": 1, "stock": "Active variants in stock (high unit cost)", "source": "https://www.digikey.com/"},
                },
            },
            {
                "mpn": "TI LMV7219M7X/NOPB (SC70-5) / LMV7219M5/NOPB (SOT-23-5)",
                "package_and_pins": "SC70-5 (M7X) / SOT-23-5 (M5, 1.45mm MAX)",
                "output_type": "PUSH-PULL (NOT Open-Drain)",
                "iq_typ_max_uA": "~1,100 uA typ (HIGH Iq — presented neutrally for 00/01)",
                "datasheet_document": "Texas Instruments SNOS458 (LMV7219 7ns 2.7V-5V Comparator), Electrical Characteristics Table",
                "tpd_100mV_od": "7 ns typ",
                "tpd_20mV_od_guaranteed_max": "GUARANTEED at 15mV OD: 8 ns typ / 20 ns MAX over full temperature range!",
                "tpd_10mV_od_guaranteed_max": "GUARANTEED at 5mV OD (25C): 9 ns MAX!",
                "applicable_conditions": "2.7V..5V, Push-Pull, ~1.1mA/ch Iq",
                "live_quote_2026_12_09": {
                    "digikey_m7x": {"currency": "USD", "unit_1plus": 2.69, "unit_10plus": 2.00, "moq": 1, "stock": "LOW/ZERO immediate SC70-5 stock (M5 SOT-23-5 has ~10,281 IN_STOCK)", "source": "https://www.digikey.com/"},
                },
            },
            {
                "mpn": "TI TLV3501 / TLV7021 / TLV7041 (Reference Exclusion Audit)",
                "package_and_pins": "SC70-5 / SOT-23-5 / X2SON",
                "output_type": "TLV3501=Push-Pull (3.2mA); TLV7021=Open-Drain (260ns @100mV); TLV7041=Open-Drain (3us @100mV)",
                "iq_typ_max_uA": "TLV3501 3.2mA; TLV7021 5uA; TLV7041 315nA",
                "datasheet_document": "TI SBOS321 (TLV3501) / SBOS814 (TLV7021) / SLVSE13 (TLV7041)",
                "tpd_100mV_od": "TLV3501 4.5ns typ; TLV7021 260ns typ; TLV7041 3000ns typ",
                "tpd_20mV_od_guaranteed_max": "NONE (typical curves only for TLV3501; TLV7021/7041 too slow for <80ns TB6)",
                "tpd_10mV_od_guaranteed_max": "NONE",
                "applicable_conditions": "Documented for completeness; no Open-Drain low-Iq guaranteed low-OD comparator found.",
                "live_quote_2026_12_09": {"status": "Reference only — not adopted"},
            },
        ],
        "u40_por_min_max_and_supervisor_alternatives_audit": [
            {
                "role": "U40 Current Candidate",
                "mpn": "TI TPS3897ADRYR",
                "package_and_pins": "6-USON DRY0006A (1.45x1.00x0.60mm MAX, 0.50mm pitch)",
                "datasheet_document": "Texas Instruments SLVSB08 (TPS3895/3896/3897/3898), Pin Table p. 4, Timing Requirements pp. 5-7, Section 8.3.4 CT Pin, Fig. 1",
                "por_delay_min_max_guaranteed": "BLOCKED — NONE SPECIFIED! SLVSB08 gives ONLY typical formula t_pd(r)(s) = [C_CT(uF) * 4] + 40 us (40us open; 190ms typ @ 47nF; 8.84ms typ @ 2.2nF) with ZERO manufacturer min/max tolerance!",
                "applicable_conditions": "-40..+125C, SENSE adjustable 0.500V +/-1.0%, open-drain SENSE_OUT",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 1.21, "unit_10plus": 0.875, "moq": 1, "stock": "~24,850 IN_STOCK", "source": "https://www.digikey.com/"},
                    "lcsc": {"currency": "USD", "unit_1plus": 0.6052, "unit_10plus": 0.4845, "moq": 1, "stock": "IN_STOCK", "source": "https://www.lcsc.com/"},
                },
            },
            {
                "role": "U39 Current Candidate (Reference Guaranteed POR)",
                "mpn": "TI TPS3808G25DRVR",
                "package_and_pins": "6-WSON DRV0006A (2.00x2.00x0.80mm MAX, 0.65mm pitch, EPAD)",
                "datasheet_document": "Texas Instruments SBVS050 (TPS3808 Rev. N), Electrical Characteristics & Timing Requirements pp. 7-9",
                "por_delay_min_max_guaranteed": "GUARANTEED (CT=open): 12 ms MIN / 20 ms TYP / 28 ms MAX (-40..+125C, VDD >= 1.7V); V_POR <= 0.80V",
                "applicable_conditions": "Fixed 2.33V threshold (+/-1.25%), CT floating/open",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 1.84, "unit_10plus": 1.355, "moq": 1, "stock": "~1,530 IN_STOCK", "source": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 1.84, "moq": 1, "stock": "~2,343 IN_STOCK", "source": "https://www.mouser.com/"},
                },
            },
            {
                "role": "U40 Backup Adjustable Supervisor WITH Guaranteed POR Min/Max",
                "mpn": "TI TPS3808G01DRVR (WSON-6) / TPS3808G01DBVR (SOT-23-6)",
                "package_and_pins": "6-WSON DRV0006A (0.80mm MAX) or SOT-23-6 DBV (1.45mm MAX — ME Z-height warning!)",
                "datasheet_document": "Texas Instruments SBVS050 (TPS3808 Rev. N), Electrical Characteristics & Timing Requirements pp. 7-9",
                "por_delay_min_max_guaranteed": "GUARANTEED (CT=open): 12 ms MIN / 20 ms TYP / 28 ms MAX (-40..+125C, VDD >= 1.7V); adjustable SENSE 0.405V!",
                "applicable_conditions": "CT floating/open (0 external timing cap needed — ALSO eliminates non-existent 2.2nF C0G 0201!); VDD >= 1.7V",
                "live_quote_2026_12_09": {
                    "digikey_drvr": {"currency": "USD", "unit_1plus": 1.84, "moq": 1, "stock": "FLUCTUATING / PERIODIC BACKORDER on base WSON DRVR (automotive -Q1 & SOT-23-6 DBVR more widely stocked)", "source": "https://www.digikey.com/"},
                },
            },
            {
                "role": "Alternative Supervisor Evaluated",
                "mpn": "TI TPS3840 Series (e.g. TPS3840DL30DBVR)",
                "package_and_pins": "SOT-23-5 DBV (1.45mm MAX)",
                "datasheet_document": "Texas Instruments SLVSF41 (TPS3840)",
                "por_delay_min_max_guaranteed": "Start-up t_STRT <= 350 us max; cap-programmable delay 50us..6.2s (factory fixed thresholds only; SOT-23-5 1.45mm tall)",
                "applicable_conditions": "Fixed voltage options; check live stock per threshold suffix",
                "live_quote_2026_12_09": {"status": "Reference evaluated — factory fixed thresholds & 1.45mm height"},
            },
        ],
        "new_n02_n03_m01a2_live_quotes_and_supply_defects_2026_12_09": [
            {"bom_id": "U5-O01", "mpn": "TI TLV9001IDCKR", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 0.55, "unit_10plus": 0.39, "moq": 1, "stock": "~47,000+ IN_STOCK (Mouser $0.49)", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O02", "mpn": "1N4148WS (SOD-323)", "channel": "LCSC_CN", "currency": "USD", "unit_price": 0.005, "moq": 20, "stock": "~2,100,000 IN_STOCK (JSCJ)", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O03", "mpn": "Murata GRM0335C1H151JA01D (150pF C0G 0201)", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 0.10, "moq": 1, "stock": "~164,000+ IN_STOCK", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O04", "mpn": "15.0M 0201 (R_HYS_F)", "channel": "UNVERIFIED", "currency": "USD", "unit_est": 0.15, "moq": 10, "stock": "UNKNOWN / NON-STANDARD (std thick-film 0201 tops out at 10M!)", "supply_status": "BLOCKED_NON_STANDARD_0201"},
            {"bom_id": "U5-05F (178k)", "mpn": "Yageo RT0402BRD07178KL (178k 0402 0.1%)", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 0.14, "unit_10plus": 0.121, "moq": 1, "stock": "0 — OUT OF STOCK / BACKORDER on DigiKey 2026-12-09 (needs alt mfr Susumu/Vishay/Panasonic)", "supply_status": "RISK_BACKORDER"},
            {"bom_id": "U5-05F (189k)", "mpn": "KOA RN73R1ETTP1893B25 (189k E192 0402 0.1%)", "channel": "DIGIKEY_US", "currency": "USD", "unit_est": 0.45, "moq": 1, "stock": "E192 NON-STANDARD (Yageo RT0402BRD07189KL NOT stocked; fluctuating/lead-time)", "supply_status": "RISK_E192_NON_STANDARD"},
            {"bom_id": "U5-O06 (47.5k/52.3k)", "mpn": "Yageo RT0402BRD0747K5L / RT0402BRD0752K3L", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 0.13, "moq": 1, "stock": "~5,826+ / tens of thousands IN_STOCK", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O07 (2.2nF C0G)", "mpn": "SPECIFIED: 2.2nF C0G 0201 -> REAL SUB: Murata GRM1555C1H222JA01D (0402)", "channel": "LCSC_CN", "currency": "CNY", "unit_cny": 0.10, "moq": 20, "stock": "0201 C0G 2.2nF DOES NOT EXIST (max 0201 C0G=1nF); 0402 GRM1555C1H222JA01D has 195k+ LCSC / 61k+ DigiKey", "supply_status": "BLOCKED_0201_PHYSICAL_NONEXISTENT"},
            {"bom_id": "U5-O08", "mpn": "BAT54CW (SOT-323)", "channel": "LCSC_CN", "currency": "USD", "unit_price": 0.015, "moq": 20, "stock": "~17,000+ IN_STOCK (NOTE: existing U5-05C is BAT54CT-7-F SOT-523, NOT SOT-323!)", "supply_status": "CONDITIONAL_PACKAGE_MISMATCH"},
            {"bom_id": "U5-O09", "mpn": "TI TLV333IDCKR (SC70-5)", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 1.41, "moq": 1, "stock": "~14,800+ IN_STOCK (Mouser $1.56)", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O10", "mpn": "MMDT3904 (SOT-363)", "channel": "LCSC_CN", "currency": "USD", "unit_price": 0.014, "moq": 20, "stock": "~5,400+ IN_STOCK (DigiKey $0.46)", "supply_status": "PASS_IN_STOCK"},
            {"bom_id": "U5-O11 (49.3k/50.5k)", "mpn": "Vishay TNPW040249K3BEED / Yageo AT0402BRD0750K5L", "channel": "DIGIKEY_US", "currency": "USD", "unit_1plus": 0.50, "band": "$0.30-$0.65", "moq": 1, "stock": "E192 NON-STOCKED / up to 12-wk factory lead time", "supply_status": "RISK_E192_LEADTIME"},
            {"bom_id": "U5-O12 (Route A ONLY)", "mpn": "Samsung CL05A106MP5NUNC (10uF 10V X5R 0402)", "channel": "LCSC_CN", "currency": "CNY", "unit_cny": 0.12, "moq": 20, "stock": "~196,180 IN_STOCK (DigiKey out of stock)", "supply_status": "PASS_LCSC_IN_STOCK"},
        ],
    }


def build_os3_rfq_and_dispatch_pack() -> Dict[str, Any]:
    """OS3: Honest RFQ-01..05 register (BLOCKED / WAIT_SEND, 0 sent, 0 replied, 0 valid quotes) & redacted pack."""
    r1l_rfq = load_json(R1L_DIR / "SCM_R1L_RFQ_REGISTER.json")
    reg = copy.deepcopy(r1l_rfq)
    reg["schema_version"] = "ZYD_HALO_SCM_R1O_RFQ_REGISTER_v1.0"
    reg["task_id"] = "IC01-R1-O-05"
    reg["audit_date"] = AUDIT_DATE
    reg["anchors"] = {
        "central_r1o_main": CENTRAL_R1O_MAIN,
        "central_r1n_review": CENTRAL_R1N_REVIEW_COMMIT,
        "master_r1n_commit": MASTER_R1N_COMMIT,
        "prior_scm_r1l_head": PRIOR_SCM_R1L_HEAD,
    }
    reg["governance_declaration"].update({
        "sent_count": 0,
        "replied_count": 0,
        "valid_quote_count": 0,
        "formal_quotes_closed_count": 0,
        "wait_send_count": 5,
        "blocked_channel_count": 5,
        "formal_quote_coverage_pct": 0.0,
        "rfq_sent_externally": False,
        "procurement_executed": False,
        "private_cad_shared": False,
        "overall_rfq_status": "BLOCKED_NO_AUTHORIZED_OUTBOUND_CHANNEL_OR_VENDOR_CONTACTS",
        "historical_178_cny_rfq_target_counted_as_actual_saving": False,
    })
    reg["outbound_channel_and_identity_audit"].update({
        "audit_date": AUDIT_DATE,
        "plugin_account_check_output": "No installed plugins declare account sign-ins (re-verified via list_plugin_accounts 2026-12-09).",
        "honest_dispatch_status": "BLOCKED / WAIT_SEND",
        "owner_action_required_to_dispatch": (
            "Owner to supply authorized outbound channel & verified supplier contacts "
            "(or send sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md directly)."
        ),
    })
    for g in reg["rfq_groups"]:
        g["status"] = "BLOCKED_WAIT_SEND"
        g["price_date"] = AUDIT_DATE
        g["rfq_sent_externally"] = False
        g["sent_timestamp_utc"] = None
        g["vendor_reply_received"] = False
        g["formal_quote_received"] = False
        g["binding_quote_cny"] = None
        g["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/ic01_r1l/IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g["wait_send_reason"] = (
            "Re-verified 2026-12-09: 0 connected outbound plugin accounts (list_plugin_accounts=0) "
            "and 0 verified supplier email contacts on file; marked BLOCKED/WAIT_SEND with 0 fabricated RFQs."
        )

    r1l_pack = (R1L_DIR / "IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
    r1o_pack = (
        r1l_pack.replace("IC01-R1-L-05", "IC01-R1-O-05")
        + "\n---\n\n### IC01-R1-O-05 Fixed Route A / B Pre-EQ Addendum (`2026-12-09`, `4fae4ff9`)\n"
        + "- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.\n"
        + "- **Selective Core AXI SMT vs Full-SMT Extended-Feeder Check (JLCPCB)**: Confirm whether adding N02-C1 + N03 (~12-14 new extended MPNs if factory-placed) stays on Selective Core F.Cu AXI SMT (`+¥77.70` vs Lab) OR triggers `+¥258..¥301` extended-feeder fees under full factory PCBA.\n"
        + "- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.\n"
    )
    _write_lf(R1O_DIR / "IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md", r1o_pack)
    return reg


def run_r1o_all() -> Dict[str, Any]:
    raw_bytes = R1G_BOM_PATH.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == R1G_BOM_SHA_EXPECTED

    bom_h00a = load_bom_csv(R1G_BOM_PATH)
    base_cat = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    tier_ab_me02 = ["CAND-03", "CAND-05", "CAND-08", "CAND-09", "CAND-11", "CAND-16", "CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_ref_only = tier_ab_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    LAB = "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES"
    AXI = "JLC_SELECTIVE_CORE_SMT"

    def _eval(
        sid: str,
        route: str,
        comp: str,
        cancel: bool,
        opt: bool,
        asm: str,
        cands: List[str],
        bsets: int,
        desc: str,
    ) -> Dict[str, Any]:
        bom_obj = _clone_bom_for_route_ab(bom_h00a, route=route, comparator=comp, cancel_removed_skus=cancel)
        cat_obj = build_route_ab_catalog(base_cat, route=route, comparator=comp, cancel_removed_skus=cancel, apply_compatible_zero_mpn_opt=opt)
        sc = ScenarioConfig(
            scenario_id=sid,
            name=sid,
            description=desc,
            price_mode="catalog_live",
            assembly_profile=asm,
            pcb_fpc_profile="R3_TH_SPLIT_2X6L_1X4L",
            apply_candidates=list(cands),
            allow_post_rework_simulation=False,
            apply_worst_case_rfq=False,
            domestic_freight_consolidated=True,
            build_sets=bsets,
            include_overseas_freight_logic=True,
            pack_variant="PACK-142",
        )
        res = evaluate_scenario(bom_obj, cat_obj, mfg_merged, sc)
        assert res["by_price_type_cny"]["SUPPLIER_QUOTE"] == 0.0, f"{sid} fabricated RFQ!"
        return {
            "scenario_id": sid,
            "route": f"Route_{route}",
            "comparator": comp,
            "build_sets": bsets,
            "description": desc,
            "four_buckets_cny": _four_buckets_r1o(res, bsets),
            "totals": res["totals"],
            "by_price_type_pct": res["by_price_type_pct"],
            "by_price_type_cny": res["by_price_type_cny"],
            "_lines": res["lines"],
            "_bom": bom_obj,
            "_cat": cat_obj,
        }

    raw: Dict[str, Any] = {
        # Route A (MCP6566 primary)
        "RA-MCP-BASE-LAB": _eval("RA-MCP-BASE-LAB", "A", "MCP6566", True, False, LAB, tier_ab_me02, 1, "Route A (M01-A2 + N02-C1 MCP6566 + N03) Same-Version Baseline (Lab, ¥240 intact)"),
        "RA-MCP-BASE-AXI": _eval("RA-MCP-BASE-AXI", "A", "MCP6566", True, False, AXI, tier_ab_me02, 1, "Route A (MCP6566) Same-Version Baseline (Selective Core AXI SMT +¥77.70)"),
        "RA-MCP-OPT-LAB": _eval("RA-MCP-OPT-LAB", "A", "MCP6566", True, True, LAB, tier_ab_me02, 1, "Route A (MCP6566) Compatible Zero-MPN Opt ONLY (NO CD-ECO-02/03, NO ¥178 RFQ; Lab)"),
        "RA-MCP-OPT-AXI": _eval("RA-MCP-OPT-AXI", "A", "MCP6566", True, True, AXI, tier_ab_me02, 1, "Route A (MCP6566) Compatible Zero-MPN Opt ONLY (Selective Core AXI SMT)"),
        "RA-MCP-SUNK-LAB": _eval("RA-MCP-SUNK-LAB", "A", "MCP6566", False, False, LAB, tier_ab_me02, 1, "Route A (MCP6566) Non-Cancellable Stress (¥0 credit on removed R1-L SKUs; Lab)"),
        "RA-MCP-OPT-RFQREF-LAB": _eval("RA-MCP-OPT-RFQREF-LAB", "A", "MCP6566", True, True, LAB, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route A (MCP6566) Opt + Unrealized -¥178 RFQ Target (Lab)"),
        "RA-MCP-OPT-RFQREF-AXI": _eval("RA-MCP-OPT-RFQREF-AXI", "A", "MCP6566", True, True, AXI, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route A (MCP6566) Opt + Unrealized -¥178 RFQ Target (AXI)"),
        "RA-MCP-QTY5": _eval("RA-MCP-QTY5", "A", "MCP6566", True, False, LAB, tier_ab_me02, 5, "Route A (MCP6566) QTY=5 Pilot Amortized Per-Set (STRICTLY SEPARATED FROM QTY=1)"),

        # Route A (NCS2252 open-drain alternative)
        "RA-NCS-BASE-LAB": _eval("RA-NCS-BASE-LAB", "A", "NCS2252", True, False, LAB, tier_ab_me02, 1, "Route A (M01-A2 + N02-C1 NCS2252 + N03) Same-Version Baseline (Lab)"),
        "RA-NCS-BASE-AXI": _eval("RA-NCS-BASE-AXI", "A", "NCS2252", True, False, AXI, tier_ab_me02, 1, "Route A (NCS2252) Same-Version Baseline (Selective Core AXI SMT)"),
        "RA-NCS-OPT-LAB": _eval("RA-NCS-OPT-LAB", "A", "NCS2252", True, True, LAB, tier_ab_me02, 1, "Route A (NCS2252) Compatible Zero-MPN Opt ONLY (Lab)"),
        "RA-NCS-OPT-AXI": _eval("RA-NCS-OPT-AXI", "A", "NCS2252", True, True, AXI, tier_ab_me02, 1, "Route A (NCS2252) Compatible Zero-MPN Opt ONLY (Selective Core AXI SMT)"),
        "RA-NCS-OPT-RFQREF-LAB": _eval("RA-NCS-OPT-RFQREF-LAB", "A", "NCS2252", True, True, LAB, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route A (NCS2252) Opt + Unrealized -¥178 RFQ Target (Lab)"),
        "RA-NCS-OPT-RFQREF-AXI": _eval("RA-NCS-OPT-RFQREF-AXI", "A", "NCS2252", True, True, AXI, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route A (NCS2252) Opt + Unrealized -¥178 RFQ Target (AXI)"),

        # Route B (MCP6566 primary)
        "RB-MCP-BASE-LAB": _eval("RB-MCP-BASE-LAB", "B", "MCP6566", True, False, LAB, tier_ab_me02, 1, "Route B (M01-B + N02-C1 MCP6566 + N03) Same-Version Baseline (Lab, ¥240 intact)"),
        "RB-MCP-BASE-AXI": _eval("RB-MCP-BASE-AXI", "B", "MCP6566", True, False, AXI, tier_ab_me02, 1, "Route B (MCP6566) Same-Version Baseline (Selective Core AXI SMT +¥77.70)"),
        "RB-MCP-OPT-LAB": _eval("RB-MCP-OPT-LAB", "B", "MCP6566", True, True, LAB, tier_ab_me02, 1, "Route B (MCP6566) Compatible Zero-MPN Opt ONLY (NO CD-ECO-02/03, NO ¥178 RFQ; Lab)"),
        "RB-MCP-OPT-AXI": _eval("RB-MCP-OPT-AXI", "B", "MCP6566", True, True, AXI, tier_ab_me02, 1, "Route B (MCP6566) Compatible Zero-MPN Opt ONLY (Selective Core AXI SMT)"),
        "RB-MCP-SUNK-LAB": _eval("RB-MCP-SUNK-LAB", "B", "MCP6566", False, False, LAB, tier_ab_me02, 1, "Route B (MCP6566) Non-Cancellable Stress (¥0 credit on removed R1-L SKUs; Lab)"),
        "RB-MCP-OPT-RFQREF-LAB": _eval("RB-MCP-OPT-RFQREF-LAB", "B", "MCP6566", True, True, LAB, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route B (MCP6566) Opt + Unrealized -¥178 RFQ Target (Lab)"),
        "RB-MCP-OPT-RFQREF-AXI": _eval("RB-MCP-OPT-RFQREF-AXI", "B", "MCP6566", True, True, AXI, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route B (MCP6566) Opt + Unrealized -¥178 RFQ Target (AXI)"),
        "RB-MCP-QTY5": _eval("RB-MCP-QTY5", "B", "MCP6566", True, False, LAB, tier_ab_me02, 5, "Route B (MCP6566) QTY=5 Pilot Amortized Per-Set (STRICTLY SEPARATED FROM QTY=1)"),

        # Route B (NCS2252 open-drain alternative)
        "RB-NCS-BASE-LAB": _eval("RB-NCS-BASE-LAB", "B", "NCS2252", True, False, LAB, tier_ab_me02, 1, "Route B (M01-B + N02-C1 NCS2252 + N03) Same-Version Baseline (Lab)"),
        "RB-NCS-BASE-AXI": _eval("RB-NCS-BASE-AXI", "B", "NCS2252", True, False, AXI, tier_ab_me02, 1, "Route B (NCS2252) Same-Version Baseline (Selective Core AXI SMT)"),
        "RB-NCS-OPT-LAB": _eval("RB-NCS-OPT-LAB", "B", "NCS2252", True, True, LAB, tier_ab_me02, 1, "Route B (NCS2252) Compatible Zero-MPN Opt ONLY (Lab)"),
        "RB-NCS-OPT-AXI": _eval("RB-NCS-OPT-AXI", "B", "NCS2252", True, True, AXI, tier_ab_me02, 1, "Route B (NCS2252) Compatible Zero-MPN Opt ONLY (Selective Core AXI SMT)"),
        "RB-NCS-OPT-RFQREF-LAB": _eval("RB-NCS-OPT-RFQREF-LAB", "B", "NCS2252", True, True, LAB, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route B (NCS2252) Opt + Unrealized -¥178 RFQ Target (Lab)"),
        "RB-NCS-OPT-RFQREF-AXI": _eval("RB-NCS-OPT-RFQREF-AXI", "B", "NCS2252", True, True, AXI, tier_post_rfq_ref_only, 1, "REFERENCE ONLY (NOT EXECUTABLE): Route B (NCS2252) Opt + Unrealized -¥178 RFQ Target (AXI)"),

        # OS2 Push-Pull guaranteed-max comparator cost sensitivities (NOT adopted!)
        "SENS-RA-TLV3201-BASE-LAB": _eval("SENS-RA-TLV3201-BASE-LAB", "A", "TLV3201", True, False, LAB, tier_ab_me02, 1, "OS2 SENSITIVITY ONLY (Push-Pull 55ns max @20mV OD): Route A + TI TLV3201AIDCKR (Lab)"),
        "SENS-RA-MAX9140-BASE-LAB": _eval("SENS-RA-MAX9140-BASE-LAB", "A", "MAX9140", True, False, LAB, tier_ab_me02, 1, "OS2 SENSITIVITY ONLY (Push-Pull 40ns typ @10mV OD): Route A + ADI MAX9140EXK+T (Lab)"),
    }

    # Export line-by-line BOM ledgers for Route A and Route B (89 lines each)
    def _export_route_csv(base_key: str, opt_key: str, out_csv: Path, route_label: str) -> None:
        base_lines = raw[base_key]["_lines"]
        opt_lines = {ln["bom_id"]: ln for ln in raw[opt_key]["_lines"]}
        cat_meta = raw[base_key]["_cat"]["baseline_items"]
        rows = []
        for bl in base_lines:
            bid = bl["bom_id"]
            ol = opt_lines[bid]
            c_info = cat_meta.get(bid, {})
            if bid in ("U5-05Y", "U5-05Z", "U5-05W") or (route_label == "A" and bid == "U5-09"):
                d_type = "REMOVED_PRE_PO_CANCELLABLE"
            elif bid == "U5-05A":
                d_type = "RESTORED_FAST_COMPARATOR"
            elif bid == "U5-05F":
                d_type = "MODIFIED_16_TO_32_0402_0P1PCT"
            elif bid.startswith("U5-O"):
                d_type = "NEW_R1N_LINE" if bl["qty_unit"] > 0 else "OMITTED_IN_ROUTE_B"
            elif route_label == "A" and bid in ("U5-08", "U5-23A"):
                d_type = "REUSED_EXISTING_SKU_QTY_PLUS_1"
            else:
                d_type = "CARRIED_OVER_R1L"
            rows.append({
                "bom_id": bid,
                "route": f"Route_{route_label}",
                "delta_type": d_type,
                "category": bl["category"],
                "subsystem": bl["subsystem"],
                "mpn": bl["active_mpn"],
                "package": c_info.get("package", "See R1-L baseline"),
                "channel_base": bl["channel"],
                "channel_opt": ol["channel"],
                "qty_design": bl["qty_unit"],
                "buy_qty_base": bl["order_qty"],
                "buy_qty_opt": ol["order_qty"],
                "unit_cny_tax_incl_base": bl["unit_cny_tax_incl"],
                "line_cash_base_cny": bl["line_cash_cny"],
                "line_cash_opt_cny": ol["line_cash_cny"],
                "opt_saving_cny": round(ol["line_cash_cny"] - bl["line_cash_cny"], 2),
                "engineering_status": bl["engineering_status"],
                "price_type": bl["price_type"],
                "supply_flag": c_info.get("lifecycle_status", "ACTIVE"),
            })
        _write_csv(out_csv, list(rows[0].keys()), rows)

    _export_route_csv("RA-MCP-BASE-LAB", "RA-MCP-OPT-LAB", R1O_DIR / "ROUTE_A_LINE_BY_LINE_BOM_LEDGER.csv", "A")
    _export_route_csv("RB-MCP-BASE-LAB", "RB-MCP-OPT-LAB", R1O_DIR / "ROUTE_B_LINE_BY_LINE_BOM_LEDGER.csv", "B")

    # Verify strict procurement rework locks on both routes
    po_a = export_procurement_readiness(raw["RA-MCP-BASE-LAB"]["_bom"], raw["RA-MCP-BASE-LAB"]["_cat"], strict_po_export=False)
    po_b = export_procurement_readiness(raw["RB-MCP-BASE-LAB"]["_bom"], raw["RB-MCP-BASE-LAB"]["_cat"], strict_po_export=False)
    rework_locked_a = po_a["summary"]["under_rework_blocked_count"]
    rework_locked_b = po_b["summary"]["under_rework_blocked_count"]
    assert rework_locked_a >= 24 and rework_locked_b >= 24

    # Strip private fields before serializing scenarios
    sc_out = {k: {fk: fv for fk, fv in v.items() if not fk.startswith("_")} for k, v in raw.items()}

    # Shorthand helpers
    def _c(sid: str) -> float:
        return sc_out[sid]["totals"]["per_set_cash_cny"]

    r1l_lab, r1l_axi = 3281.45, 3359.15
    r1l_opt_lab, r1l_opt_axi = 3160.90, 3238.60

    # OUTPUT 1: OS1 Route A/B Cash Cost Ledger
    cash_ledger = {
        "schema_version": "ZYD_HALO_SCM_R1O_ROUTE_AB_CASH_COST_LEDGER_v1.0",
        "task_id": "IC01-R1-O-05",
        "audit_date": AUDIT_DATE,
        "anchors": {
            "central_r1o_main": CENTRAL_R1O_MAIN,
            "central_r1n_review": CENTRAL_R1N_REVIEW_COMMIT,
            "master_r1n_commit": MASTER_R1N_COMMIT,
            "prior_scm_r1l_head": PRIOR_SCM_R1L_HEAD,
        },
        "r1l_verified_77line_baselines_cny": {
            "r1l_baseline_lab_cny": r1l_lab,
            "r1l_baseline_axi_cny": r1l_axi,
            "r1l_zero_mpn_opt_candidate_saving_cny": -120.55,
            "r1l_zero_mpn_opt_candidate_lab_cny": r1l_opt_lab,
            "r1l_zero_mpn_opt_candidate_axi_cny": r1l_opt_axi,
        },
        "os1_anti_double_counting_and_mutual_exclusivity_audit": {
            "r1l_removed_skus_pre_po_cancellable_credits_vs_3281p45_cny": {
                "U5_05Y_TLV9021_buy10_removed": -112.24,
                "U5_05Z_220pF_buy10_replaced_by_150pF": -8.19,
                "U5_05W_51k1_buy5_replaced_by_47k5_52k3": -4.10,
                "common_n02_n03_credit_cny": -124.53,
                "U5_09_LP5907_buy5_removed_Route_A_ONLY": -5.10,
                "route_a_total_credit_cny": -129.63,
                "route_b_total_credit_cny": -124.53,
            },
            "mutually_exclusive_r1l_levers_explicitly_dropped_cny": {
                "K_CD_01_TLV9021_10_to_6": -39.49,
                "K_CD_04_220pF_10_to_6": -3.27,
                "R1L_OptC_U5_05F_28_to_22": -8.53,
                "total_dropped_to_prevent_double_counting_cny": -51.29,
                "explanation": (
                    "R1-L's -¥120.55 zero-MPN saving included -¥39.49 (U5-05Y) and -¥3.27 (U5-05Z) on parts REMOVED by N02-C1, "
                    "plus -¥8.53 on old 16-resistor U5-05F replaced by 32-resistor N02-C1 U5-05F. "
                    "Strictly -¥69.26 of R1-L zero-MPN savings carries over intact, plus new Route A/B zero-MPN MOQ right-sizing (-¥60.04 MCP6566 / -¥55.78 NCS2252)."
                ),
            },
            "route_a_vs_route_b_m01a2_reconciliation_cny": {
                "route_a_minus_route_b_qty1_cash_cny": round(_c("RA-MCP-BASE-LAB") - _c("RB-MCP-BASE-LAB"), 2),
                "route_a_minus_route_b_amortized_bom_cny": round(
                    sc_out["RA-MCP-BASE-LAB"]["totals"]["single_set_theoretical_bom_cny"]
                    - sc_out["RB-MCP-BASE-LAB"]["totals"]["single_set_theoretical_bom_cny"],
                    2,
                ),
                "explanation": (
                    "AUDIT INSIGHT: Because TPS62A01DRLR (U5-08 buy=10/4) and DFE201610E-2R2M=P2 (U5-23A buy=5) ALREADY exist in the BOM with spare MOQ, "
                    "Route A M01-A2 cancels LP5907SNX-1.8 (-¥5.10) and adds only C_1v8 10uF 0402 (+¥2.40 LCSC MOQ20) -> net -¥2.70 in QTY=1 MOQ cash "
                    "(while amortized theoretical unit BOM increases by +¥0.75 and PCB1 takes +4 FPs on an already saturated board!)."
                ),
            },
            "pcba_full_smt_extended_feeder_risk_note": (
                "Selective Core F.Cu AXI SMT remains +¥77.70 over Lab (mounting fine-pitch BGA/WSON/USON/QFN only). "
                "If ALL ~12-14 new Route A/B MPNs were instead placed by JLCPCB full factory PCBA, extended-feeder fees would add +¥258..¥301!"
            ),
        },
        "route_ab_executive_comparison_cny": {
            "Route_A_MCP6566": {
                "baseline_lab_cny": _c("RA-MCP-BASE-LAB"),
                "baseline_axi_cny": _c("RA-MCP-BASE-AXI"),
                "delta_vs_r1l_base_lab_cny": round(_c("RA-MCP-BASE-LAB") - r1l_lab, 2),
                "compatible_zero_mpn_opt_saving_cny": round(_c("RA-MCP-OPT-LAB") - _c("RA-MCP-BASE-LAB"), 2),
                "after_zero_mpn_opt_lab_cny": _c("RA-MCP-OPT-LAB"),
                "after_zero_mpn_opt_axi_cny": _c("RA-MCP-OPT-AXI"),
                "delta_opt_vs_r1l_opt_lab_cny": round(_c("RA-MCP-OPT-LAB") - r1l_opt_lab, 2),
                "gap_to_3000_opt_lab_cny": round(_c("RA-MCP-OPT-LAB") - 3000.0, 2),
                "gap_to_3000_opt_axi_cny": round(_c("RA-MCP-OPT-AXI") - 3000.0, 2),
                "gap_to_2000_opt_lab_cny": round(_c("RA-MCP-OPT-LAB") - 2000.0, 2),
                "non_exec_ref_if_178_rfq_lab_cny": _c("RA-MCP-OPT-RFQREF-LAB"),
                "non_exec_ref_if_178_rfq_axi_cny": _c("RA-MCP-OPT-RFQREF-AXI"),
                "sunk_nocredit_stress_lab_cny": _c("RA-MCP-SUNK-LAB"),
                "qty5_pilot_per_set_cny": _c("RA-MCP-QTY5"),
            },
            "Route_A_NCS2252": {
                "baseline_lab_cny": _c("RA-NCS-BASE-LAB"),
                "baseline_axi_cny": _c("RA-NCS-BASE-AXI"),
                "delta_vs_r1l_base_lab_cny": round(_c("RA-NCS-BASE-LAB") - r1l_lab, 2),
                "compatible_zero_mpn_opt_saving_cny": round(_c("RA-NCS-OPT-LAB") - _c("RA-NCS-BASE-LAB"), 2),
                "after_zero_mpn_opt_lab_cny": _c("RA-NCS-OPT-LAB"),
                "after_zero_mpn_opt_axi_cny": _c("RA-NCS-OPT-AXI"),
                "delta_opt_vs_r1l_opt_lab_cny": round(_c("RA-NCS-OPT-LAB") - r1l_opt_lab, 2),
                "gap_to_3000_opt_lab_cny": round(_c("RA-NCS-OPT-LAB") - 3000.0, 2),
                "gap_to_3000_opt_axi_cny": round(_c("RA-NCS-OPT-AXI") - 3000.0, 2),
                "gap_to_2000_opt_lab_cny": round(_c("RA-NCS-OPT-LAB") - 2000.0, 2),
                "non_exec_ref_if_178_rfq_lab_cny": _c("RA-NCS-OPT-RFQREF-LAB"),
                "non_exec_ref_if_178_rfq_axi_cny": _c("RA-NCS-OPT-RFQREF-AXI"),
            },
            "Route_B_MCP6566": {
                "baseline_lab_cny": _c("RB-MCP-BASE-LAB"),
                "baseline_axi_cny": _c("RB-MCP-BASE-AXI"),
                "delta_vs_r1l_base_lab_cny": round(_c("RB-MCP-BASE-LAB") - r1l_lab, 2),
                "compatible_zero_mpn_opt_saving_cny": round(_c("RB-MCP-OPT-LAB") - _c("RB-MCP-BASE-LAB"), 2),
                "after_zero_mpn_opt_lab_cny": _c("RB-MCP-OPT-LAB"),
                "after_zero_mpn_opt_axi_cny": _c("RB-MCP-OPT-AXI"),
                "delta_opt_vs_r1l_opt_lab_cny": round(_c("RB-MCP-OPT-LAB") - r1l_opt_lab, 2),
                "gap_to_3000_opt_lab_cny": round(_c("RB-MCP-OPT-LAB") - 3000.0, 2),
                "gap_to_3000_opt_axi_cny": round(_c("RB-MCP-OPT-AXI") - 3000.0, 2),
                "gap_to_2000_opt_lab_cny": round(_c("RB-MCP-OPT-LAB") - 2000.0, 2),
                "non_exec_ref_if_178_rfq_lab_cny": _c("RB-MCP-OPT-RFQREF-LAB"),
                "non_exec_ref_if_178_rfq_axi_cny": _c("RB-MCP-OPT-RFQREF-AXI"),
                "sunk_nocredit_stress_lab_cny": _c("RB-MCP-SUNK-LAB"),
                "qty5_pilot_per_set_cny": _c("RB-MCP-QTY5"),
            },
            "Route_B_NCS2252": {
                "baseline_lab_cny": _c("RB-NCS-BASE-LAB"),
                "baseline_axi_cny": _c("RB-NCS-BASE-AXI"),
                "delta_vs_r1l_base_lab_cny": round(_c("RB-NCS-BASE-LAB") - r1l_lab, 2),
                "compatible_zero_mpn_opt_saving_cny": round(_c("RB-NCS-OPT-LAB") - _c("RB-NCS-BASE-LAB"), 2),
                "after_zero_mpn_opt_lab_cny": _c("RB-NCS-OPT-LAB"),
                "after_zero_mpn_opt_axi_cny": _c("RB-NCS-OPT-AXI"),
                "delta_opt_vs_r1l_opt_lab_cny": round(_c("RB-NCS-OPT-LAB") - r1l_opt_lab, 2),
                "gap_to_3000_opt_lab_cny": round(_c("RB-NCS-OPT-LAB") - 3000.0, 2),
                "gap_to_3000_opt_axi_cny": round(_c("RB-NCS-OPT-AXI") - 3000.0, 2),
                "gap_to_2000_opt_lab_cny": round(_c("RB-NCS-OPT-LAB") - 2000.0, 2),
                "non_exec_ref_if_178_rfq_lab_cny": _c("RB-NCS-OPT-RFQREF-LAB"),
                "non_exec_ref_if_178_rfq_axi_cny": _c("RB-NCS-OPT-RFQREF-AXI"),
            },
            "OS2_PushPull_Comparator_Sensitivities_NOT_ADOPTED": {
                "Route_A_TLV3201_base_lab_cny": _c("SENS-RA-TLV3201-BASE-LAB"),
                "delta_vs_RA_MCP6566_cny": round(_c("SENS-RA-TLV3201-BASE-LAB") - _c("RA-MCP-BASE-LAB"), 2),
                "Route_A_MAX9140_base_lab_cny": _c("SENS-RA-MAX9140-BASE-LAB"),
                "delta_vs_RA_MCP6566_cny_max9140": round(_c("SENS-RA-MAX9140-BASE-LAB") - _c("RA-MCP-BASE-LAB"), 2),
            },
        },
        "governance_rules_enforced": {
            "a0_hard_cap_cny": 3000.0,
            "optimization_target_cny": 2000.0,
            "consumables_240_cny_retained_intact": True,
            "consumables_80_cny_deducted": False,
            "unrealized_178_rfq_counted_as_actual_saving": False,
            "cd_eco_02_status": "CANDIDATE_ONLY_UNAPPROVED",
            "cd_eco_03_status": "PROHIBITED_REJECTED",
            "formal_rfq_coverage_pct": 0.0,
            "purchase_authorized": False,
            "formal_bom_frozen": False,
            "budget_pass_claimed": False,
            "route_a_under_rework_locked_lines": rework_locked_a,
            "route_b_under_rework_locked_lines": rework_locked_b,
            "historical_24_rework_locks_preserved": True,
        },
        "engine_verified_scenarios": sc_out,
    }
    _write_json(R1O_DIR / "SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json", cash_ledger)

    # OUTPUT 2: OS2 Datasheet & Live Quote Evidence
    os2_ev = build_os2_datasheet_and_quote_evidence()
    _write_json(R1O_DIR / "SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE.json", os2_ev)

    # OUTPUT 3: OS3 RFQ Register + Cost-Down Feasibility Matrix
    rfq_reg = build_os3_rfq_and_dispatch_pack()
    os3_bundle = {
        "schema_version": "ZYD_HALO_SCM_R1O_OS3_RFQ_AND_COST_DOWN_v1.0",
        "task_id": "IC01-R1-O-05",
        "audit_date": AUDIT_DATE,
        "rfq_register": rfq_reg,
        "compatible_cost_down_candidates_not_stacked_with_conflicts": {
            "already_quantified_zero_mpn_compatible_pool_cny": {
                "inherited_compatible_r1l_levers": -69.26,
                "new_route_ab_moq_rightsizing_mcp6566": round(_c("RA-MCP-OPT-LAB") - _c("RA-MCP-BASE-LAB") - (-69.26), 2),
                "new_route_ab_moq_rightsizing_ncs2252": round(_c("RA-NCS-OPT-LAB") - _c("RA-NCS-BASE-LAB") - (-69.26), 2),
                "total_compatible_zero_mpn_mcp6566": round(_c("RA-MCP-OPT-LAB") - _c("RA-MCP-BASE-LAB"), 2),
                "total_compatible_zero_mpn_ncs2252": round(_c("RA-NCS-OPT-LAB") - _c("RA-NCS-BASE-LAB"), 2),
                "mutually_exclusive_r1l_levers_excluded": ["K-CD-01 (-¥39.49)", "K-CD-04 (-¥3.27)", "R1L Opt-C U5-05F (-¥8.53)"],
            },
            "additional_compatible_candidates_requiring_approval": [
                {
                    "id": "R1O-CD-01-E192-TO-E96-RESISTORS",
                    "requires_approval_from": ["00_MASTER", "01_QA"],
                    "description": "Replace E192 specialty 0402 0.1% resistors (189k, 49.3k, 50.5k) with in-stock E96 values (e.g., 187k/191k, 48.7k/49.9k/51.1k) — eliminates 12-wk lead-time risk AND drops $0.45-$0.50 CT to $0.10-$0.13 CT.",
                    "estimated_saving_cny": -33.2,
                    "compatible_with_route_a_and_b": True,
                    "adopted": False,
                },
                {
                    "id": "R1O-CD-02-REUSE-BAT54CT-SOT523",
                    "requires_approval_from": ["00_MASTER", "04_ME"],
                    "description": "Use existing BOM SKU U5-05C (BAT54CT-7-F SOT-523, buy=10) instead of distinct SOT-323 BAT54CW for N03 VDD_SUP OR.",
                    "estimated_saving_cny": -2.46,
                    "compatible_with_route_a_and_b": True,
                    "adopted": False,
                },
                {
                    "id": "R1O-CD-03-BOM-YAGEO-11K5-49K9",
                    "requires_approval_from": ["00_MASTER"],
                    "description": "Use BOM-listed Yageo RT0402 11.5k/49.9k (3+3) in U5-05Q instead of Susumu RG1005P.",
                    "estimated_saving_cny": -8.11,
                    "compatible_with_route_a_and_b": True,
                    "adopted": False,
                },
                {
                    "id": "R1O-CD-04-PENDING-CD-ECO-02",
                    "requires_approval_from": ["Owner", "00_MASTER"],
                    "description": "Pending candidate CD-ECO-02 (MMDT3946V-TP 180-deg rot vs NST3946DXV6T1G). CANDIDATE ONLY — UNAPPROVED.",
                    "estimated_saving_cny": -26.22,
                    "compatible_with_route_a_and_b": True,
                    "adopted": False,
                },
                {
                    "id": "R1O-CD-05-NCS2252-VS-MCP6566",
                    "requires_approval_from": ["00_MASTER", "01_QA"],
                    "description": "Select onsemi NCS2252SQ2T2G ($0.30) vs live DigiKey MCP6566T-E/LT ($0.82) — note BOTH lack 10-20mV OD max spec!",
                    "estimated_saving_cny": round(_c("RA-NCS-OPT-LAB") - _c("RA-MCP-OPT-LAB"), 2),
                    "compatible_with_route_a_and_b": True,
                    "adopted": False,
                },
            ],
            "prohibited_options": [
                "CD-ECO-03 (FS8205A B.Cu) — STRICTLY PROHIBITED.",
                "Counting unrealized historical -¥178 RFQ target as actual achieved cost reduction — STRICTLY PROHIBITED.",
                "Deducting ¥80 from ¥240 consumables without written Owner ruling — STRICTLY PROHIBITED.",
                "Stacking mutually exclusive R1-L levers (K-CD-01/K-CD-04) on removed N02-C1 parts — STRICTLY PROHIBITED.",
            ],
            "honest_3000_and_2000_verdict": (
                f"WITHOUT formal RFQs (0/5 quotes), BOTH Route A (Opt Lab ¥{_c('RA-MCP-OPT-LAB'):.2f} / AXI ¥{_c('RA-MCP-OPT-AXI'):.2f}) "
                f"and Route B (Opt Lab ¥{_c('RB-MCP-OPT-LAB'):.2f} / AXI ¥{_c('RB-MCP-OPT-AXI'):.2f}) FAIL the <=¥3,000 hard gate by +¥235..+¥316 "
                f"(and +¥214..+¥295 even with NCS2252)! Even IF the unrealized -¥178 RFQ target were achieved in full, Route A/B STILL sit at "
                f"¥{_c('RA-MCP-OPT-RFQREF-LAB'):.2f}..¥{_c('RB-MCP-OPT-RFQREF-AXI'):.2f} (> ¥3,000!) unless additional engineering/commercial levers (e.g. E192->E96 + CD-ECO-02 + NCS2252) are approved. "
                f"QTY=1 cannot reach the ¥2,000 optimization target (gap > +¥1,200); QTY=5 pilot amortization reaches ¥{_c('RA-MCP-QTY5'):.2f}..¥{_c('RB-MCP-QTY5'):.2f}/set (strictly separated)."
            ),
        },
    }
    _write_json(R1O_DIR / "SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json", os3_bundle)

    # OUTPUT 4: Part Diff & Inherited + New Defect Matrix
    defect_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1O_PART_DIFF_AND_DEFECT_MATRIX_v1.0",
        "task_id": "IC01-R1-O-05",
        "audit_date": AUDIT_DATE,
        "footprint_and_bom_delta_summary_vs_r1l": {
            "Route_A_100mW": {
                "master_n04_fp_delta": "+27 PCB1 / +14 PCB2 (+41 total vs R1-L 196-FP PCB1 saturation study)",
                "bom_lines_removed": ["U5-09 (LP5907SNX-1.8, -¥5.10)", "U5-05Y (4x TLV9021, -¥112.24)", "U5-05Z (4x 220pF, -¥8.19)", "U5-05W (1x 51.1k, -¥4.10)"],
                "bom_lines_reused_zero_extra_moq": ["U5-08 (+1x TPS62A01)", "U5-23A (+1x DFE201610E-2R2M)", "U5-05N (+6x 0201 std)"],
                "bom_lines_modified": ["U5-05A (restored 4x fast cmp)", "U5-05F (16 -> 32x 0402 0.1%)"],
                "bom_lines_added": ["U5-O01..U5-O12 (12 new lines: TLV9001, 1N4148WS, 150pF, 15M, 3.3k, 47.5k/52.3k, 2.2nF C0G [0402 sub], BAT54CW, TLV333, MMDT3904, 49.3k/50.5k E192, 10uF 0402)"],
            },
            "Route_B_80mW": {
                "master_n04_fp_delta": "+23 PCB1 / +14 PCB2 (+37 total vs R1-L)",
                "bom_lines_removed": ["U5-05Y (-¥112.24)", "U5-05Z (-¥8.19)", "U5-05W (-¥4.10)"],
                "bom_lines_reused_zero_extra_moq": ["U5-09 kept intact", "U5-05N (+3x 0201 std)"],
                "bom_lines_modified": ["U5-05A (restored 4x fast cmp)", "U5-05F (16 -> 32x 0402 0.1%)"],
                "bom_lines_added": ["U5-O01..U5-O11 (11 active new lines; U5-O12 10uF omitted)"],
            },
        },
        "defect_matrix": [
            {"defect_id": "R1O-SCM-N03-CAP-01", "severity": "P0", "status": "OPEN_BLOCKED", "owner": "00_MASTER / 04_ME", "description": "N03 specifies U40 C_CT = 2.2 nF C0G 5% in 0201 — PHYSICALLY NON-EXISTENT (Murata/TDK max 0201 C0G = 1.0 nF). Requires 0402 (GRM1555C1H222JA01D) or redesign."},
            {"defect_id": "R1O-SCM-N02N03-RES-01", "severity": "P1", "status": "OPEN_CONDITIONAL", "owner": "00_MASTER / 05_SCM", "description": "N02-C1 189k (4x) & N03 49.3k/50.5k (1x ea) are E192 specialty non-stocked/12-wk parts; 178k Yageo is DigiKey backorder; 15M 0201 exceeds standard 10M 0201 thick-film limit."},
            {"defect_id": "R1O-SCM-N03-DIODE-01", "severity": "P2", "status": "OPEN_CONDITIONAL", "owner": "00_MASTER / 04_ME", "description": "N04 calls BAT54CW (SOT-323) an 'existing SKU', but existing BOM U5-05C is BAT54CT-7-F (SOT-523) — distinct footprint/SKU."},
            {"defect_id": "R1O-SCM-OS2-TPD-01", "severity": "P1", "status": "BLOCKED", "owner": "00_MASTER / 01_QA", "description": "OS2 confirmed ZERO Open-Drain low-Iq comparators guarantee 10-20mV OD t_PD max (MCP6566/NCS2252 are 100mV OD max only; MAX9140 40ns is TYP in 19-1748). Only Push-Pull TLV3201 (55ns max @20mV, 40uA) & LMV7219 (20ns max @15mV, 1.1mA) publish table maxes."},
            {"defect_id": "R1O-SCM-OS2-U40-01", "severity": "P1", "status": "BLOCKED", "owner": "00_MASTER / 01_QA", "description": "OS2 confirmed TI SLVSB08 publishes NO min/max POR delay for U40 TPS3897ADRYR (typical formula only). Backup TPS3808G01 guarantees 12..28ms (CT=open) via SBVS050 but DRVR WSON-6 has fluctuating stock and DBVR SOT-23-6 is 1.45mm tall."},
            {"defect_id": "R1O-SCM-BUDGET-01", "severity": "P0", "status": "BLOCKED", "owner": "Owner / 05_SCM / 00_MASTER", "description": f"Both Route A (Opt Lab ¥{_c('RA-MCP-OPT-LAB'):.2f}/AXI ¥{_c('RA-MCP-OPT-AXI'):.2f}) and Route B (Opt Lab ¥{_c('RB-MCP-OPT-LAB'):.2f}/AXI ¥{_c('RB-MCP-OPT-AXI'):.2f}) EXCEED <=¥3,000 hard cap without RFQs (and remain >¥3,000 even with unrealized -¥178 RFQ target!)."},
            {"defect_id": "R1O-SCM-RFQ-01", "severity": "P0", "status": "BLOCKED", "owner": "Owner / 05_SCM", "description": "RFQ-01..05 remain BLOCKED / WAIT_SEND (sent=0, replied=0, valid_quotes=0, 0.0% formal quote coverage) due to 0 connected authorized outbound channels & 0 verified vendor contacts."},
            {"defect_id": "INHERITED-DEC01-50-GATES", "severity": "P0", "status": "INHERITED_BLOCKED", "owner": "Cross-Window", "description": "Inherited unaltered: D08-B UNAPPROVED, M09 FAIL, T02 OPEN, CMRR/DET/SOA BLOCKED, SNAP-1 BLOCKED, FINAL ungenerated, 38 gates 6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED, CD-ECO-03 PROHIBITED."},
        ],
    }
    _write_json(R1O_DIR / "SCM_R1O_PART_DIFF_AND_DEFECT_MATRIX.json", defect_matrix)

    # OUTPUT 5: Unified 11-key SIGNOFF.json (ONLY inside sourcing/ic01_r1o/!)
    signoff = {
        "task_id": "IC01-R1-O-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1o_main": CENTRAL_R1O_MAIN,
            "central_r1n_review": CENTRAL_R1N_REVIEW_COMMIT,
            "master_r1n": MASTER_R1N_COMMIT,
            "prior_scm_r1l_head": PRIOR_SCM_R1L_HEAD,
        },
        "input_sha256": FIXED_R1O_INPUT_SHA256,
        "verified_items": [
            {
                "item_id": "R1O-PREFLIGHT-BLOBS-AND-SCOPE",
                "expected": "Verify fixed commits, exact git blobs (e60d9baf, 71d33c49, 0e515d20, 97509d20, c86c3081), clean HEAD 91e70023, outbound permissions, and exclusive sourcing/ic01_r1o/ write scope",
                "actual": "PASS: All 5 fixed blobs matched 100%, HEAD=origin/agent/scm-02=91e7002316ba14df88d6ef40b8f2a89a1e5cabc6, list_plugin_accounts=0 connected outbound accounts, writes strictly confined to sourcing/ic01_r1o/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1o/VERIFICATION_LOG.json; sourcing/ic01_r1o/README.md",
            },
            {
                "item_id": "OS1-ROUTE-AB-SAME-VERSION-BOM-AND-CASH-LEDGER",
                "expected": "Recompute fixed Route A/B line-by-line BOM from R1-L 77-line baseline (¥3,281.45/¥3,359.15; opt ¥3,160.90/¥3,238.60); Lab/AXI separated; retain ¥240 consumables; eliminate double-counting & unrealized ¥178 RFQ",
                "actual": f"AUDITED 89-LINE LEDGERS: Route A (MCP6566) Base=¥{_c('RA-MCP-BASE-LAB'):.2f} Lab / ¥{_c('RA-MCP-BASE-AXI'):.2f} AXI (Opt=¥{_c('RA-MCP-OPT-LAB'):.2f} / ¥{_c('RA-MCP-OPT-AXI'):.2f}); Route B (MCP6566) Base=¥{_c('RB-MCP-BASE-LAB'):.2f} / ¥{_c('RB-MCP-BASE-AXI'):.2f} (Opt=¥{_c('RB-MCP-OPT-LAB'):.2f} / ¥{_c('RB-MCP-OPT-AXI'):.2f}); NCS2252 saves -¥25.56 base / -¥21.30 opt. Route A is -¥2.70 cheaper in QTY=1 MOQ cash (reuses U5-08/U5-23A spares & cancels U5-09 -¥5.10). Dropped ¥51.29 mutually exclusive R1-L levers (K-CD-01/04/Opt-C); ¥240 consumables intact; 0.0% SUPPLIER_QUOTE; QTY=5 isolated (¥{_c('RA-MCP-QTY5'):.2f}/¥{_c('RB-MCP-QTY5'):.2f}).",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1o/SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json; sourcing/ic01_r1o/ROUTE_A_LINE_BY_LINE_BOM_LEDGER.csv; sourcing/ic01_r1o/ROUTE_B_LINE_BY_LINE_BOM_LEDGER.csv",
            },
            {
                "item_id": "OS2-COMPARATOR-LOW-OD-U40-POR-AND-LIVE-SUPPLY",
                "expected": "Provide traceable manufacturer datasheet versions/pages/max limits for 10/20mV OD comparators & U40 POR min/max plus dated 2026-12-09 quotes; no typ-as-max; do not decide circuit",
                "actual": "VERIFIED 2026-12-09: ZERO Open-Drain low-Iq comparators guarantee 10-20mV OD t_PD max (MCP6566 DS20002143 & NCS2252/D guarantee 100mV OD only; MAX9140 19-1748 40ns is TYP). Only Push-Pull TI TLV3201 (SBOS561: 55ns MAX @20mV OD, 40uA) & LMV7219 (SNOS458: 20ns MAX @15mV OD, 1.1mA) publish table maxes. U40 TPS3897A SLVSB08 has NO guaranteed POR min/max (backup TPS3808G01 SBVS050 guarantees 12..28ms CT=open). CAUGHT 3 SUPPLY DEFECTS: 2.2nF C0G 0201 DOES NOT EXIST (max 0201 C0G=1nF -> needs 0402); E192 189k/49.3k/50.5k + 15M 0201 + 178k backorder; BAT54CW SOT-323 != U5-05C SOT-523.",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1o/SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE.json; sourcing/ic01_r1o/SCM_R1O_PART_DIFF_AND_DEFECT_MATRIX.json",
            },
            {
                "item_id": "OS3-RFQ-HONESTY-AND-COST-DOWN-FEASIBILITY",
                "expected": "Honestly record RFQ sent/replied/valid counts (BLOCKED if no channel); output ¥3,000/¥2,000 gaps & compatible cost-down candidates; CD-ECO-02 candidate, 03 prohibited; no procurement/freeze",
                "actual": f"BLOCKED ON RFQ & <=¥3,000 GATE: RFQ-01..05 sent=0 / replied=0 / valid_quotes=0 (BLOCKED_WAIT_SEND, 0 private CAD shared). Even after compatible zero-MPN optimizations, Route A/B remain +¥{round(_c('RA-MCP-OPT-LAB') - 3000.0, 2):.2f}..+¥{round(_c('RB-MCP-OPT-AXI') - 3000.0, 2):.2f} over ¥3,000 (and STILL >¥3,000 even with unrealized -¥178 RFQ reference!). Itemized compatible approval-required candidates (E192->E96 -¥33.20, BAT54CT reuse -¥2.46, Yageo U5-05Q -¥8.11, pending CD-ECO-02 -¥26.22, NCS2252 -¥21.30); CD-ECO-03 strictly prohibited.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1o/SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json; sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
            {
                "item_id": "OS4-GOVERNANCE-AND-REWORK-LOCKS",
                "expected": "Preserve >=24 rework BOM locks, DEC-01..50, zero purchasing/payment/freeze, zero edits outside sourcing/ic01_r1o/",
                "actual": f"PASS: Route A={rework_locked_a}/89 and Route B={rework_locked_b}/89 UNDER_REWORK lines hard-locked (strict_po_export raises ProcurementGovernanceError); 0 POs/payments; formal BOM & all non-R1O files 100% untouched.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1o/test_scm02_r1o_verify.py; sourcing/ic01_r1o/VERIFICATION_LOG.json",
            },
        ],
        "closed_defects": [
            "R1O-OS1-AUDIT-01: Delivered exact same-version 89-line BOM & cash ledgers for fixed Route A and Route B (MCP6566 & NCS2252, Lab & AXI), eliminating ¥51.29 of mutually exclusive R1-L lever overlap and exposing Route A's -¥2.70 QTY=1 MOQ cash advantage from U5-08/U5-23A spare reuse.",
            "R1O-OS2-EVIDENCE-01: Delivered traceable datasheet revisions/pages & live 2026-12-09 quotes for 10/20mV low-OD comparators (correcting MAX9140 40ns to TYP and identifying Push-Pull TLV3201 55ns MAX @20mV OD) and U40 POR min/max, while catching physical non-existence of 2.2nF C0G 0201 & E192/15M supply risks.",
        ],
        "remaining_defects": [
            f"R1O-SCM-BUDGET-01 (P0 BLOCKED): Route A/B after compatible zero-MPN opts remain ¥{_c('RA-MCP-OPT-LAB'):.2f}..¥{_c('RB-MCP-OPT-AXI'):.2f} (>¥3,000 hard cap; STILL >¥3,000 even with unrealized -¥178 RFQ reference!).",
            "R1O-SCM-RFQ-01 (P0 BLOCKED): RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage) due to missing authorized outbound channel & verified supplier contacts.",
            "R1O-SCM-N03-CAP-01 (P0 BLOCKED): N03 specified 2.2nF C0G 0201 does NOT physically exist (max 0201 C0G = 1nF); requires 0402 GRM1555C1H222JA01D or U40 redesign.",
            "R1O-SCM-N02N03-RES-01 (P1 OPEN): E192 189k/49.3k/50.5k (non-stocked/12-wk), 178k DigiKey backorder, and 15M 0201 (exceeds standard 10M 0201 cap).",
            "R1O-SCM-OS2-TPD-01 & R1O-SCM-OS2-U40-01 (P1 BLOCKED): No Open-Drain low-Iq comparator guarantees 10-20mV OD t_PD max; U40 TPS3897A SLVSB08 lacks guaranteed POR min/max.",
            "R1O-SCM-N03-DIODE-01 (P2 OPEN): BAT54CW (SOT-323) != existing U5-05C BAT54CT-7-F (SOT-523).",
        ],
        "owner_approval_required": [
            "OWNER-RFQ-CHANNEL: Provide authorized outbound channel & verified supplier contacts (or send sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md) to unlock RFQ-01..05.",
            "OWNER-ROUTE-AND-BUDGET-DECISION: Route A/B both exceed ¥3,000 even after compatible zero-MPN optimizations & unrealized -¥178 RFQ targets; Owner/00/01/04 alignment required on E192->E96 (-¥33.20), CD-ECO-02 candidate (-¥26.22), comparator choice, and AXI SMT (+¥77.70) vs Lab.",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, formal BOM freeze, and budget waiver remain strictly prohibited.",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 replied, 0/5 valid formal quotes (0.0% coverage).",
            "2.2nF C0G 0201 capacitor physically non-existent in industry catalogs (max 0201 C0G = 1nF).",
            "Battery signed DCIR & 3-10ms transient SOA curves remain BLOCKED/UNKNOWN; M09 FAIL, T02 OPEN, CMRR/DET/SOA BLOCKED, SNAP-1 BLOCKED.",
            f"UNDER_REWORK BOM hard-locks active (Route A: {rework_locked_a}/89, Route B: {rework_locked_b}/89 lines).",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1o/SCM_R1O_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1o/ROUTE_A_LINE_BY_LINE_BOM_LEDGER.csv",
            "sourcing/ic01_r1o/ROUTE_B_LINE_BY_LINE_BOM_LEDGER.csv",
            "sourcing/ic01_r1o/SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json",
            "sourcing/ic01_r1o/SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE.json",
            "sourcing/ic01_r1o/SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json",
            "sourcing/ic01_r1o/SCM_R1O_PART_DIFF_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1o/VERIFICATION_LOG.json",
            "sourcing/ic01_r1o/README.md",
            "sourcing/ic01_r1o/SIGNOFF.json",
            "sourcing/ic01_r1o/scm02_r1o_recompute.py",
            "sourcing/ic01_r1o/test_scm02_r1o_verify.py",
        ],
        "verdict": "CONDITIONAL",
    }
    assert signoff["verdict"] in ALLOWED_STATUSES
    for item in signoff["verified_items"]:
        assert item["status"] in ALLOWED_STATUSES
    _write_json(R1O_DIR / "SIGNOFF.json", signoff)

    return {
        "cash_ledger": cash_ledger,
        "os2_evidence": os2_ev,
        "os3_bundle": os3_bundle,
        "defect_matrix": defect_matrix,
        "signoff": signoff,
    }


def main() -> int:
    out = run_r1o_all()
    c = out["cash_ledger"]["route_ab_executive_comparison_cny"]
    ra = c["Route_A_MCP6566"]
    rb = c["Route_B_MCP6566"]
    ran = c["Route_A_NCS2252"]
    rbn = c["Route_B_NCS2252"]
    print(
        f"IC01-R1-O-05 RECOMPUTE OK: "
        f"RA(MCP) Base=¥{ra['baseline_lab_cny']:.2f}/¥{ra['baseline_axi_cny']:.2f} Opt=¥{ra['after_zero_mpn_opt_lab_cny']:.2f}/¥{ra['after_zero_mpn_opt_axi_cny']:.2f} (QTY5=¥{ra['qty5_pilot_per_set_cny']:.2f}) | "
        f"RB(MCP) Base=¥{rb['baseline_lab_cny']:.2f}/¥{rb['baseline_axi_cny']:.2f} Opt=¥{rb['after_zero_mpn_opt_lab_cny']:.2f}/¥{rb['after_zero_mpn_opt_axi_cny']:.2f} (QTY5=¥{rb['qty5_pilot_per_set_cny']:.2f}) | "
        f"RA(NCS) Opt=¥{ran['after_zero_mpn_opt_lab_cny']:.2f}/¥{ran['after_zero_mpn_opt_axi_cny']:.2f} | "
        f"RB(NCS) Opt=¥{rbn['after_zero_mpn_opt_lab_cny']:.2f}/¥{rbn['after_zero_mpn_opt_axi_cny']:.2f} | "
        f"verdict={out['signoff']['verdict']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
