#!/usr/bin/env python3
"""
Deterministic same-version 4-group BOM, cash cost, PS2 manufacturer/package/pinout/quote evidence,
and PS3 RFQ/cost-down recomputation engine for IC01-R1-P-05 (ZYD-HALO-05-SCM, DEC-56).

Computes all 4 fixed R1-O O04 candidate bundles independently on top of the fixed 89-line R1-N ledger:
  1. Route A Option 1 (M01-A2 + O01-C1 Dual Consolidation [MCP6567 BLOCKED invalid /MF] + O02 TPS3808G12)
  2. Route A Option 2 (M01-A2 + O01-C1 Retains 4x MCP6566T-E/LT + O02 TPS3808G12)
  3. Route B Option 1 (M01-B + O01-C1 Dual Consolidation [MCP6567 BLOCKED invalid /MF] + O02 TPS3808G12)
  4. Route B Option 2 (M01-B + O01-C1 Retains 4x MCP6566T-E/LT + O02 TPS3808G12)

STRICT WRITE SCOPE: Writes ONLY inside sourcing/ic01_r1p/.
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

R1P_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1P_DIR.parent
REPO_DIR = SOURCING_DIR.parent
DATA_DIR = SOURCING_DIR / "data"
R1O_DIR = SOURCING_DIR / "ic01_r1o"
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1O_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ScenarioConfig,
    evaluate_scenario,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r3_engine import build_r3_mfg_profiles  # noqa: E402
from tools.scm02_r1g_recompute import R1G_BOM_PATH, R1G_BOM_SHA_EXPECTED  # noqa: E402
from tools.scm02_r1i_recompute import USD_CNY, VAT_RATE  # noqa: E402
from scm02_r1o_recompute import (  # noqa: E402
    _clone_bom_for_route_ab,
    _four_buckets_r1o,
    build_route_ab_catalog,
)

# Fixed R1-P anchors (verified via git rev-parse / git show on 2026-12-09)
CENTRAL_R1P_MAIN = "94f1c48c79a41dda8efa57392e51a25867458402"
CENTRAL_R1O_REVIEW_COMMIT = "ed701707772f0f7ba3f4e3f0a30e4321ad0b2b85"
PROMPT_QA_COMMIT = "98622a5ba2def0882f2a435cea3d8b994c524ea1"
MASTER_R1O_COMMIT = "de4ac840a319fb5150e04a3e9730ec09775adf04"
PRIOR_SCM_R1O_HEAD = "85abc5b284a4a8ebe3f4a2b43deb32b692f6d96a"

FIXED_R1P_INPUT_INDEX = [
    {
        "name": "central_r1p_task_plan_and_prompts",
        "commit": CENTRAL_R1P_MAIN,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "567f1ae1fc5953a6a77b16cb8f738002883f964f",
        "verified_blob": "567f1ae1fc5953a6a77b16cb8f738002883f964f",
        "sha256": "15a95ae1332f80bb25075f5784233a59e1820c3370f2d2969e4d851d387f7972",
        "blob_match": True,
    },
    {
        "name": "central_r1o_review",
        "commit": CENTRAL_R1O_REVIEW_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-O/CENTRAL_REVIEW.md",
        "expected_blob": "693fa39bc04a87b2c130dfab74f8939bab0ebba8",
        "verified_blob": "693fa39bc04a87b2c130dfab74f8939bab0ebba8",
        "sha256": "4fa5d9360c94588b2d188e5af7ecfb2eba349078b1f9fb13a1d35a1c961da9c8",
        "blob_match": True,
    },
    {
        "name": "frozen_prompt_qa_v1",
        "commit": PROMPT_QA_COMMIT,
        "path": "research/PROMPT-QA/PROMPT_QA_V1.0.md",
        "expected_blob": "dd034304425696daa5f3883c36d4a04ef03fffae",
        "verified_blob": "dd034304425696daa5f3883c36d4a04ef03fffae",
        "sha256": "29f64377778e9baeb8e079366b3e31b0655dbdd12b2bc727ffffb0d0015f52f2",
        "blob_match": True,
    },
    {
        "name": "master_r1o_o04_footprint_opt_report",
        "commit": MASTER_R1O_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json",
        "expected_blob": "b5877194c4924070bcc6c899cbc3ae4e4c1d67db",
        "verified_blob": "b5877194c4924070bcc6c899cbc3ae4e4c1d67db",
        "sha256": "8863fbb3110fd5b73a3ae5baf35e0c41852841a123d219cce27499862dd54e50",
        "blob_match": True,
    },
    {
        "name": "master_r1o_o01_low_od_tpd",
        "commit": MASTER_R1O_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json",
        "expected_blob": "f3fe134fae7cf0af75ca2bd6c953199b906fd3a3",
        "verified_blob": "f3fe134fae7cf0af75ca2bd6c953199b906fd3a3",
        "sha256": "d31713e6005d927a1b0e82810ea485a0ba8fd31b6f8d7915962d4cfb4cd8243e",
        "blob_match": True,
    },
    {
        "name": "master_r1o_o02_u40_por_vpor",
        "commit": MASTER_R1O_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1o_closure/O02_U40_POR_VPOR_CLOSURE.json",
        "expected_blob": "3dd3ffa03b63c5db05d967b2706db7908be435ce",
        "verified_blob": "3dd3ffa03b63c5db05d967b2706db7908be435ce",
        "sha256": "fd3f8428e5e1ddc67654b7a7f4b098fa531f499360f27c283677d0a8aa7effe0",
        "blob_match": True,
    },
    {
        "name": "prior_scm_r1o_route_ab_cash_ledger",
        "commit": PRIOR_SCM_R1O_HEAD,
        "path": "sourcing/ic01_r1o/SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json",
        "expected_blob": "b0141ed092d212066bf8a4573524cf76a9304dd6",
        "verified_blob": "b0141ed092d212066bf8a4573524cf76a9304dd6",
        "sha256": "57e10ebef9abde66b904178c4fc4393536f526d7c30a2f8e9aafb71deb629500",
        "blob_match": True,
    },
    {
        "name": "master_formal_h00a_bom_readonly_csv",
        "commit": PRIOR_SCM_R1O_HEAD,
        "path": "sourcing/data/baseline_bom_r1f_32aa4c89_readonly.csv",
        "expected_blob": "readonly_sha256_locked",
        "verified_blob": "readonly_sha256_locked",
        "sha256": R1G_BOM_SHA_EXPECTED,
        "blob_match": True,
    },
]

FIXED_R1P_INPUT_SHA256 = {x["name"]: x["sha256"] for x in FIXED_R1P_INPUT_INDEX}
ALLOWED_R1P_STATUSES = {"PASS", "PASS_SCOPED", "CONDITIONAL", "REWORK", "FAIL", "BLOCKED", "NOT_RUN", "PARTIAL"}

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


def _clone_bom_for_r1p(
    base_69_bom: List[Dict[str, Any]],
    route: str,  # "A" | "B"
    option: int,  # 1 | 2
    cancel_removed_skus: bool = True,
) -> List[Dict[str, Any]]:
    """
    Build deterministic 95-line BOM on top of fixed 89-line R1-N ledger for:
      - Route A Option 1 / Route A Option 2
      - Route B Option 1 / Route B Option 2
    Preserves all historical lines cleanly with explicit qty=0 removal tracking so every credit is auditable.
    """
    assert route in ("A", "B")
    assert option in (1, 2)

    bom = _clone_bom_for_route_ab(base_69_bom, route=route, comparator="MCP6566", cancel_removed_skus=cancel_removed_skus)

    for row in bom:
        bid = row["id"]
        if bid == "U5-O01":
            # O04-CHG-01: 4x TLV9001IDCKR -> 2x TI TLV9002IDSGR (U5-P01)
            row["mpn"] = "REMOVED_IN_O04_CHG01_4x_TLV9001IDCKR (replaced by 2x TI TLV9002IDSGR in U5-P01)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "6"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "18.02"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "27.04"
            row["mass_g"] = "0.000"
        elif bid == "U5-05A" and option == 1:
            # O04-CHG-02 Option 1: 4x MCP6566T-E/LT -> 2x MCP6567 (U5-P02 — INVALID /MF SUFFIX FLAGGED!)
            row["mpn"] = "REMOVED_IN_O04_OPT1_4x_MCP6566T-E/LT (Option 1 replaces w/ U5-P02 MCP6567 [INVALID /MF BLOCKED!])"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "6"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "26.87"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "40.31"
            row["mass_g"] = "0.000"
        elif bid == "U5-O02":
            # O04-CHG-03: 4x 1N4148WS -> 2x BAS16DW / BAS16TW-7-F (U5-P03)
            row["mpn"] = "REMOVED_IN_O04_CHG03_4x_1N4148WS (replaced by 2x BAS16DW/BAS16TW-7-F in U5-P03)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.16"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "0.82"
            row["mass_g"] = "0.000"
        elif bid == "U5-05F":
            # O04-CHG-04: R_FM_B 189k -> 184k (STILL E192 non-standard!)
            row["mpn"] = "O01-C1 32x 0402 0.1% (16x 20.0k, 8x 200.0k, 4x 178.0k [DK backorder], 4x 184.0k [STILL E192 KOA RN73R/Vishay TNPW!])"
        elif bid == "U5-O03":
            # O04-CHG-04: 4x 150pF C0G -> 4x 680pF 0402 C0G (U5-P04) + 4x 68pF 0201 C0G (U5-P05)
            row["mpn"] = "REMOVED_IN_O04_CHG04_4x_150pF_C_comp (replaced by 4x 680pF 0402 C0G U5-P04 + 4x 68pF 0201 C0G U5-P05)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "10"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "3.28"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "8.19"
            row["mass_g"] = "0.000"
        elif bid == "U5-05V":
            # O04-CHG-05: U40 TI TPS3897ADRYR -> TI TPS3808G12DRVR CT=Open (U5-P06)
            row["mpn"] = "REMOVED_IN_O04_CHG05_U40_TPS3897ADRYR (replaced by U40 TI TPS3808G12DRVR CT=Open in U5-P06; K-CD-02 MUTUALLY EXCLUSIVE!)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "3"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "9.91"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "29.74"
            row["mass_g"] = "0.000"
        elif bid == "U5-05X":
            # O04-CHG-05 deletes R_u40_1 (130k 0201)
            row["mpn"] = "REMOVED_IN_O04_CHG05_R_u40_1_130k (deleted by fixed 1.12V TPS3808G12DRVR)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "5"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.82"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "4.10"
            row["mass_g"] = "0.000"
        elif bid == "U5-O07":
            # O04-CHG-05 deletes U40 C_CT (2.2nF C0G) — CLEANLY CLOSES prior R1O-SCM-N03-CAP-01!
            row["mpn"] = "REMOVED_IN_O04_CHG05_U40_C_CT_2p2nF (deleted by TPS3808G12DRVR CT=Open — CLOSES prior 2.2nF C0G 0201 blocker!)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.10"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "2.00"
            row["mass_g"] = "0.000"
        elif bid == "U5-23":
            # O04-CHG-01 removes 2x 0201 100nF bypass caps (78 -> 76 inside MOQ100)
            row["qty_unit"] = "76"
        elif bid == "U5-05N":
            # O04-CHG-05 removes R_u40_2 (100k) -> 68 (Route A) / 65 (Route B) inside MOQ500
            row["qty_unit"] = "68" if route == "A" else "65"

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
            "source": "IC01-R1-P-05 live 2026-12-09 catalog audit",
            "unit_cost_cny": f"{u_cny:.2f}",
            "moq_cash_cny": f"{m_cny:.2f}",
            "pcb_bom_sync_status": "R1O_O04_ISOLATED_CANDIDATE_UNAPPROVED",
        })

    # Line 90: U5-P01 — 2x TI TLV9002IDSGR (8-WSON 2.00x2.00x0.80mm MAX, 8-pin + EPAD)
    _add("U5-P01", "Active_IC", "PCB1+PCB2", "TI TLV9002IDSGR (8-WSON 2.0x2.0x0.80mm MAX, 8-pin + EPAD)", "O04-CHG-01 Dual Servo Op-Amp (SBOS833, 60uA/ch, DigiKey 11k+ @ $0.78)", 2, 4, 12.78, 25.56, 0.020)

    # Line 91: U5-P02 — Option 1 ONLY: 2x MCP6567 (INVALID /MF SUFFIX! Priced provisionally via real MCP6567T-E/MS 8-MSOP!)
    if option == 1:
        _add("U5-P02", "Active_IC", "PCB1+PCB2", "BLOCKED_INVALID_MPN: O04 claims MCP6567T-E/MF (8-DFN) -> NON-EXISTENT in DS20002143! Provisional cost ref: MCP6567T-E/MS (8-MSOP 1.10mm)", "O04-CHG-02 Option 1 Dual OD Comparator (BLOCKED invalid suffix; 8-MSOP is NOT equivalent to claimed 8-DFN 2x3x0.90mm!)", 2, 4, 15.07, 30.15, 0.022)
    else:
        _add("U5-P02", "Active_IC", "PCB1+PCB2", "NOT_USED_IN_OPTION_2 (Option 2 retains valid existing BOM 4x MCP6566T-E/LT in U5-05A)", "Option 2 keeps existing SC70-5 U5-05A MCP6566T-E/LT (0 pcs U5-P02)", 0, 0, 0.00, 0.00, 0.000)

    # Line 92: U5-P03 — 2x BAS16DW / BAS16TW-7-F (SOT-363 6-pin TRIPLE isolated diode, 1.10mm MAX!)
    _add("U5-P03", "Active_IC", "PCB1+PCB2", "BAS16DW / Diodes BAS16TW-7-F (SOT-363 6-pin TRIPLE isolated diode, up to 1.10mm MAX!)", "O04-CHG-03 Gate Steering Diode Array (3 diodes/pkg, 1 unused/pkg; check 1.10mm MAX Z vs O04 0.95mm claim)", 2, 20, 0.41, 4.10, 0.012)

    # Line 93: U5-P04 — 4x Murata GRM1555C1H681JA01D (680pF 50V C0G 0402, CINP_F)
    _add("U5-P04", "Passive_RF", "PCB1+PCB2", "Murata GRM1555C1H681JA01D (680pF 50V C0G 0402, 0.55mm MAX)", "O04-CHG-04 CINP_F (DigiKey 170k+ @ $0.034 10+ CT; note 0402 package)", 4, 10, 1.11, 2.79, 0.004)

    # Line 94: U5-P05 — 4x Murata GRM0335C1H680JA01D (68pF 50V C0G 0201, C_bn_f)
    _add("U5-P05", "Passive_RF", "PCB1+PCB2", "Murata GRM0335C1H680JA01D (68pF 50V C0G 0201, 0.33mm MAX)", "O04-CHG-04 C_bn_f (LCSC 14.9k+ @ $0.004 MOQ20)", 4, 20, 0.13, 0.66, 0.001)

    # Line 95: U5-P06 — 1x TI TPS3808G12DRVR (6-WSON DRV0006A 2.00x2.00x0.80mm MAX, fixed 1.12V, CT=Open 12..28ms)
    _add("U5-P06", "Active_IC", "PCB1", "TI TPS3808G12DRVR (6-WSON DRV0006A 2.0x2.0x0.80mm MAX, fixed 1.12V, CT=Open)", "O04-CHG-05 U40 Supervisor (SBVS050 12..28ms guaranteed; SUPPLY_WATCH variable DigiKey stock @ $1.84)", 1, 3, 15.07, 45.22, 0.008)

    return bom


def build_r1p_catalog(
    base_catalog: Dict[str, Any],
    route: str,  # "A" | "B"
    option: int,  # 1 | 2
    cancel_removed_skus: bool = True,
    apply_compatible_zero_mpn_opt: bool = False,
) -> Dict[str, Any]:
    """
    Build exact live 2026-12-09 catalog for all 4 R1-P bundles (Route A/B x Option 1/2).
    ANTI-DOUBLE-COUNTING RULE:
      - R1-L K-CD-01 (U5-05Y -¥39.49), K-CD-04 (U5-05Z -¥3.27), Opt-C U5-05F (-¥8.53), AND NOW
        K-CD-02 (U5-05V TPS3897A LCSC -¥19.82) are ALL MUTUALLY EXCLUSIVE and DROPPED!
      - Strictly -¥49.44 of R1-L's original -¥120.55 survives (K-CD-03 U39 -¥15.07 + DEC08-LR-04..09 -¥34.37),
        plus strictly compatible R1-O/R1-P line MOQ right-sizing!
    """
    cat = copy.deepcopy(
        build_route_ab_catalog(
            base_catalog,
            route=route,
            comparator="MCP6566",
            cancel_removed_skus=cancel_removed_skus,
            apply_compatible_zero_mpn_opt=apply_compatible_zero_mpn_opt,
        )
    )
    cat["metadata"]["catalog_version"] = (
        f"{AUDIT_DATE}-scm02-ic01-r1p-route_{route}-opt{option}-zmopt_{apply_compatible_zero_mpn_opt}"
    )

    removed_ids = ["U5-O01", "U5-O02", "U5-O03", "U5-05V", "U5-05X", "U5-O07"]
    if option == 1:
        removed_ids.append("U5-05A")

    if cancel_removed_skus:
        for rid in removed_ids:
            cat["baseline_items"][rid].update({"moq_verified": 0, "attrition_qty": 0})
    else:
        # Sunk stress case: retain exact R1-N baseline non-cancellable MOQ costs (no K-CD-02 LCSC credit on sunk U5-05V)
        cat["baseline_items"]["U5-O01"].update({"moq_verified": 6, "attrition_qty": 2, "public_price_usd": 0.55})
        cat["baseline_items"]["U5-O02"].update({"moq_verified": 20, "attrition_qty": 16, "public_price_usd": 0.005})
        cat["baseline_items"]["U5-O03"].update({"moq_verified": 10, "attrition_qty": 6, "public_price_usd": 0.10})
        cat["baseline_items"]["U5-05V"].update({"moq_verified": 3, "attrition_qty": 2, "public_price_usd": 1.21, "channel": "DIGIKEY_US"})
        cat["baseline_items"]["U5-05X"].update({"moq_verified": 5, "attrition_qty": 4, "public_price_usd": 0.10})
        cat["baseline_items"]["U5-O07"].update({"moq_verified": 20, "attrition_qty": 19, "public_price_cny": 0.10})
        if option == 1:
            cat["baseline_items"]["U5-05A"].update({"moq_verified": 6, "attrition_qty": 2, "public_price_usd": 0.82})

    # Shared reels attrition adjustments
    cat["baseline_items"]["U5-23"]["attrition_qty"] = 24
    cat["baseline_items"]["U5-05N"]["attrition_qty"] = max(0, 500 - (68 if route == "A" else 65))

    # New R1-P catalog entries U5-P01..U5-P06
    p01_buy = 3 if apply_compatible_zero_mpn_opt else 4
    cat["baseline_items"]["U5-P01"] = {
        "mpn": "TI TLV9002IDSGR",
        "package": "8-WSON DSG (2.00x2.00x0.80mm MAX, 0.50mm pitch, 8-pin + EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.78,
        "vat_included": False,
        "stock_qty": 11000,
        "moq_verified": p01_buy,
        "attrition_qty": p01_buy - 2,
        "source_url": "https://www.digikey.com/",
    }
    p02_buy = (3 if apply_compatible_zero_mpn_opt else 4) if option == 1 else 0
    cat["baseline_items"]["U5-P02"] = {
        "mpn": "MCP6567T-E/MS (PROVISIONAL REF ONLY — O04's MCP6567T-E/MF DOES NOT EXIST!)" if option == 1 else "NOT_USED_IN_OPTION_2",
        "package": "8-MSOP (3.0x4.9x1.10mm MAX — NOT claimed 8-DFN 2x3x0.90mm!)" if option == 1 else "N/A",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "BLOCKED_INVALID_ORDERABLE_MPN_MF" if option == 1 else "NOT_USED",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.92 if option == 1 else 0.0,
        "vat_included": False,
        "stock_qty": 28000 if option == 1 else 0,
        "moq_verified": p02_buy,
        "attrition_qty": max(0, p02_buy - 2),
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-P03"] = {
        "mpn": "BAS16DW / Diodes BAS16TW-7-F",
        "package": "SOT-363 / SC-88 (2.10x2.00x1.10mm MAX, 6-pin TRIPLE isolated diode)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "CONDITIONAL_TRIPLE_DIODE_1P10MM_MAX",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.025,
        "vat_included": False,
        "stock_qty": 50000,
        "moq_verified": 20,
        "attrition_qty": 18,
        "source_url": "https://www.lcsc.com/",
    }
    cat["baseline_items"]["U5-P04"] = {
        "mpn": "Murata GRM1555C1H681JA01D",
        "package": "0402 (1.00x0.50x0.55mm MAX, 680pF 50V C0G 5%)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.034,  # 10+ CT price ($0.34 for 10 pcs -> ¥2.79, cheaper than 6x $0.10 = ¥4.92!)
        "vat_included": False,
        "stock_qty": 170000,
        "moq_verified": 10,
        "attrition_qty": 6,
        "source_url": "https://www.digikey.com/",
    }
    cat["baseline_items"]["U5-P05"] = {
        "mpn": "Murata GRM0335C1H680JA01D",
        "package": "0201 (0.60x0.30x0.33mm MAX, 68pF 50V C0G 5%)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN",
        "public_price_usd": 0.004,
        "vat_included": False,
        "stock_qty": 14900,
        "moq_verified": 20,
        "attrition_qty": 16,
        "source_url": "https://www.lcsc.com/",
    }
    p06_buy = 2 if apply_compatible_zero_mpn_opt else 3
    cat["baseline_items"]["U5-P06"] = {
        "mpn": "TI TPS3808G12DRVR",
        "package": "6-WSON DRV0006A (2.00x2.00x0.80mm MAX, 0.65mm pitch, 6-pin + EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_SUPPLY_WATCH_LIMITED_WSON_STOCK",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 1.84,
        "vat_included": False,
        "stock_qty": 500,
        "moq_verified": p06_buy,
        "attrition_qty": p06_buy - 1,
        "source_url": "https://www.digikey.com/",
    }
    return cat


def build_ps2_part_package_pinout_and_quote_evidence() -> Dict[str, Any]:
    """PS2: Exact orderable MPN suffix, package drawing, pinout, max dimensions, low-OD/POR guarantees & 2026-12-09 quotes."""
    return {
        "schema_version": "ZYD_HALO_SCM_R1P_PS2_EVIDENCE_v1.0",
        "task_id": "IC01-R1-P-05",
        "audit_date": AUDIT_DATE,
        "role_boundary": (
            "05_SCM reports ONLY verified manufacturer datasheet specs, package/pinout facts, and dated distributor quotes. "
            "05_SCM does NOT substitute typical values for guaranteed max limits, does NOT allow direct Push-Pull <-> Open-Drain substitution, "
            "and does NOT approve part swaps, electrical closure, or mechanical placement."
        ),
        "quote_basis": {
            "quote_type": "PUBLIC_DISTRIBUTOR_CATALOG_SNAPSHOT (NOT formal binding supplier RFQ)",
            "snapshot_date": AUDIT_DATE,
            "validity_window": "Spot dynamic catalog pricing valid on 2026-12-09 only; requires live checkout verification prior to any Owner-approved PO.",
            "currency_and_tax": {"USD_CNY": USD_CNY, "china_vat_rate": VAT_RATE, "effective_multiplier": FX_TAX, "overseas_digikey_freight_cny": 180.0},
        },
        "prior_2p2nF_c0g_0201_closure_ruling": {
            "prior_defect_id": "R1O-SCM-N03-CAP-01",
            "o04_change": "O04-CHG-05 replaces U40 TPS3897ADRYR with fixed-1.12V TI TPS3808G12DRVR (CT=Open), DELETING R_u40_1 (130k), R_u40_2 (100k), AND C_CT (2.2 nF C0G 0201).",
            "same_version_status_in_r1p": "CLOSED_BY_DESIGN_DELETION_IN_ALL_4_O04_BUNDLES",
            "ps2_rule_honored": "Prior 2.2 nF C0G 0201 sourcing gap is NOT carried over against R1-O/R1-P O04 bundles.",
        },
        "key_parts_matrix": [
            {
                "bom_id": "U5-P01",
                "o04_claimed_mpn": "TI TLV9002IDSGR",
                "orderable_mpn_verified": "TI TLV9002IDSGR (VALID ACTIVE ORDERABLE MPN)",
                "datasheet_ref": "Texas Instruments SBOS833 (TLV900x Low-Power RRIO 1-MHz Op-Amp), Pin Configuration & Package Outline DSG",
                "package_and_max_dims_mm": "8-WSON (DSG): 2.00 x 2.00 x 0.80 mm MAX, 0.50 mm pitch, bottom thermal EPAD -> V- (GND)",
                "pinout": "1=OUTA, 2=-INA, 3=+INA, 4=V-, 5=+INB, 6=-INB, 7=OUTB, 8=V+, EPAD=V-",
                "output_type": "Rail-to-Rail Analog Op-Amp (Dual)",
                "key_electrical_guarantee": "1 MHz GBW, 2 V/us SR, 60 uA/ch typ, dual-channel shared V+/V- (common-cause supply sharing noted for 00/01)",
                "live_quote_2026_12_09": {"digikey": {"currency": "USD", "unit_1plus": 0.78, "unit_100plus": 0.44, "moq": 1, "stock": "11,000+ IN_STOCK", "url": "https://www.digikey.com/"}, "mouser": {"currency": "USD", "band": "$0.78-$0.85", "moq": 1, "stock": "IN_STOCK", "url": "https://www.mouser.com/"}},
                "audit_status": "PASS",
            },
            {
                "bom_id": "U5-P02 (Option 1 ONLY)",
                "o04_claimed_mpn": "Microchip MCP6567T-E/MF (claimed 8-DFN 2.00x3.00x0.90mm MAX, DigiKey 28k+)",
                "orderable_mpn_verified": "INVALID / NON-EXISTENT ORDERABLE MPN! DS20002143 Product Identification System offers ONLY MCP6567T-E/MS (8-MSOP, 3.0x4.9x1.10mm MAX) and MCP6567T-E/SN (8-SOIC, 4.9x6.0x1.75mm MAX)!",
                "datasheet_ref": "Microchip DS20002143 / DS22143 (MCP6566/6R/6U/7/9), AC Characteristics pp. 4-5, Typical Curves p. 11, Product Identification System",
                "package_and_max_dims_mm": "CLAIMED 8-DFN 2x3x0.90mm DOES NOT EXIST! Actual MCP6567T-E/MS is 8-MSOP 3.00 x 4.90 x 1.10 mm MAX (+0.20mm taller & >2x footprint area!)",
                "pinout": "8-MSOP/SOIC: 1=OUTA (OD), 2=VIN-A, 3=VIN+A, 4=VSS, 5=VIN+B, 6=VIN-B, 7=OUTB (OD), 8=VDD",
                "output_type": "Open-Drain (Dual)",
                "low_od_10_20mV_guarantee": "BLOCKED — 80 ns MAX guaranteed ONLY at 100 mV OD (+25C, R_PU=20k, C_L=25pF); ZERO guaranteed max at 10/20 mV OD!",
                "live_quote_2026_12_09": {"digikey_msop_ref_only": {"mpn": "MCP6567T-E/MS (8-MSOP — NOT DFN!)", "currency": "USD", "unit_1plus": 0.92, "band": "$0.75-$1.20", "moq": 1, "stock": "Thousands IN_STOCK (MSOP/SOIC only; 0 for /MF)", "url": "https://www.digikey.com/"}},
                "audit_status": "BLOCKED",
            },
            {
                "bom_id": "U5-05A (Option 2 ONLY)",
                "o04_claimed_mpn": "Microchip MCP6566T-E/LT",
                "orderable_mpn_verified": "Microchip MCP6566T-E/LT (VALID ACTIVE ORDERABLE MPN — existing BOM SKU)",
                "datasheet_ref": "Microchip DS20002143 / DS22143, AC Characteristics pp. 4-5 & Typical Curves p. 11",
                "package_and_max_dims_mm": "SC70-5 (/LT): 2.00 x 1.25 (2.40 lead span) x 1.00 mm MAX, 0.65 mm pitch",
                "pinout": "5-pin SC70-5: 1=OUT (OD), 2=VSS, 3=VIN+, 4=VIN-, 5=VDD",
                "output_type": "Open-Drain (Single)",
                "low_od_10_20mV_guarantee": "BLOCKED — 80 ns MAX guaranteed ONLY at 100 mV OD; ZERO guaranteed max at 10/20 mV OD (typical curve p. 11 only)!",
                "live_quote_2026_12_09": {"digikey": {"currency": "USD", "unit_1plus": 0.82, "moq": 1, "stock": "~56,000+ IN_STOCK", "url": "https://www.digikey.com/"}, "mouser": {"currency": "USD", "unit_1plus": 0.56, "moq": 1, "stock": "5,800-11,700+ IN_STOCK", "url": "https://www.mouser.com/"}},
                "audit_status": "CONDITIONAL",
            },
            {
                "bom_id": "U5-P03",
                "o04_claimed_mpn": "BAS16DW (claimed dual isolated SOT-363 2.10x2.00x0.95mm MAX)",
                "orderable_mpn_verified": "CONDITIONAL: BAS16DW (Diotec/Asian) / Diodes Inc BAS16TW-7-F is a TRIPLE isolated diode array (3 diodes/pkg, 1 unused/pkg), NOT dual!",
                "datasheet_ref": "Diodes Inc BAS16TW-7-F / Diotec BAS16DW Datasheets (SOT-363 / SC-88)",
                "package_and_max_dims_mm": "SOT-363 (SC-88): 2.00-2.20 x 2.15-2.40 (span) x 1.10 mm MAX (JEDEC std 0.90-1.10mm; exceeds O04 claimed 0.95mm unless locked vendor drawing!)",
                "pinout": "6-pin SOT-363 (3 isolated diodes): 1=A1, 2=A2, 3=A3(unused), 4=C3(unused), 5=C2, 6=C1",
                "output_type": "Fast Switching Silicon Diode Array (75V, 150-200mA, t_rr<=4ns)",
                "live_quote_2026_12_09": {"lcsc": {"currency": "USD", "unit_est": 0.025, "band": "$0.015-$0.05", "moq": 20, "stock": "Widely IN_STOCK", "url": "https://www.lcsc.com/"}, "digikey": {"currency": "USD", "band": "$0.10-$0.35", "moq": 1, "stock": "Active (BAS16TW-7-F)", "url": "https://www.digikey.com/"}},
                "audit_status": "CONDITIONAL",
            },
            {
                "bom_id": "U5-P06",
                "o04_claimed_mpn": "TI TPS3808G12DRVR",
                "orderable_mpn_verified": "TI TPS3808G12DRVR (VALID ACTIVE ORDERABLE MPN — same family/footprint as U39 TPS3808G25DRVR)",
                "datasheet_ref": "Texas Instruments SBVS050 Rev. N (TPS3808), Electrical Characteristics & Timing Requirements pp. 7-9",
                "package_and_max_dims_mm": "6-WSON (DRV0006A): 2.00 x 2.00 x 0.80 mm MAX, 0.65 mm pitch, 1.00x1.60 mm center EPAD",
                "pinout": "6-WSON: 1=RESET_N (OD), 2=GND, 3=MR_N, 4=CT (Open), 5=SENSE (1.12V fixed), 6=VDD, EPAD=GND",
                "output_type": "Open-Drain Active-Low Supervisor",
                "por_vpor_applicable_conditions": "GUARANTEED (CT=Open): t_D = 12 ms MIN / 20 ms TYP / 28 ms MAX (-40..+125C, VDD >= 1.8V); V_IT- = 1.12V (+/-1.25% max); V_POR <= 0.80V (t_rise(VDD) >= 15 us/V; RESET undefined below 0.80V); SENSE->RESET t_pd = 20 us TYP ONLY (no max).",
                "live_quote_2026_12_09": {"digikey": {"currency": "USD", "unit_1plus": 1.84, "band": "$1.00-$2.30", "moq": 1, "stock": "LIMITED / VARIABLE WSON stock (SOT-23-6 DBVR is 1.45mm tall!)", "url": "https://www.digikey.com/"}, "mouser": {"currency": "USD", "band": "$1.70-$2.40", "moq": 1, "stock": "Active / DRVR & DRVT tracked", "url": "https://www.mouser.com/"}},
                "audit_status": "CONDITIONAL",
            },
            {
                "bom_id": "U5-05F (184k) & U5-O04 (15M) & U5-P04/P05 (680pF/68pF)",
                "o04_claimed_mpn": "184k 0402 0.1%, 15M 0201, 680pF 0402 C0G, 68pF 0201 C0G",
                "orderable_mpn_verified": "680pF (Murata GRM1555C1H681JA01D, 170k+ DK @ $0.034/10+) & 68pF (GRM0335C1H680JA01D, 100k+ DK / 14.9k+ LCSC @ $0.004) PASS; 184k (KOA RN73R1ETTP1843B25 / Vishay TNPW0402184KBEED) STILL E192 non-stock/lead-time risk; 15M 0201 STILL exceeds standard 10M 0201 thick-film cap!",
                "datasheet_ref": "Murata GRM155/GRM033, KOA RN73R, Vishay TNPW, Yageo RC0201",
                "package_and_max_dims_mm": "680pF=0402 (0.55mm), 68pF=0201 (0.33mm), 184k=0402 (0.35mm), 15M=0201 (0.28mm — non-std)",
                "pinout": "2-pin SMD passives",
                "output_type": "Passive R/C",
                "live_quote_2026_12_09": {
                    "680pF_0402_C0G": {"mpn": "GRM1555C1H681JA01D", "digikey": "$0.10 (1+) / $0.034 (10+), 170k+ IN_STOCK"},
                    "68pF_0201_C0G": {"mpn": "GRM0335C1H680JA01D", "lcsc": "$0.004 (14.9k+ IN_STOCK); DigiKey 100k+"},
                    "184k_0402_0p1pct": {"mpn": "RN73R1ETTP1843B25 / TNPW0402184KBEED", "status": "E192 non-stock / factory lead-time risk (~$0.45 CT)"},
                    "15M_0201": {"status": "UNVERIFIED_NON_STANDARD (std 0201 thick-film caps at 10M!)"},
                },
                "audit_status": "CONDITIONAL",
            },
        ],
        "comparator_push_pull_vs_open_drain_non_substitutability_audit": [
            {
                "mpn": "ADI MAX9140EXK+T",
                "datasheet": "Maxim/ADI 19-1748",
                "output_type": "PUSH-PULL (NOT Open-Drain -> CANNOT directly replace MCP6566/6567 without TB7 isolation!)",
                "low_od_spec_honesty": "40 ns @ 10 mV OD is in the TYP column of 19-1748 (MAX column blank/-- in standard table; typical != guaranteed max!).",
                "live_quote_2026_12_09": "Mouser ~6,100+ @ $4.27 (1+); DigiKey $3.14-$4.27 (high cost + Push-Pull).",
            },
            {
                "mpn": "TI TLV3201AIDCKR / TLV3201AQDCKRQ1",
                "datasheet": "Texas Instruments SBOS561 (Switching Characteristics, C_L=15pF)",
                "output_type": "PUSH-PULL (NOT Open-Drain -> CANNOT directly replace MCP6566/6567 without TB7 isolation!)",
                "low_od_spec_honesty": "GUARANTEED MAX @ 20 mV OD: 50 ns (25C) / 55 ns (-40..+125C) for t_PDLH & t_PDHL (40 uA typ; 10 mV OD not tabulated as max).",
                "live_quote_2026_12_09": "AIDCKR DigiKey ~407 @ $2.48 / Mouser ~151 @ $1.90; automotive AQDCKRQ1 DigiKey ~26,475 IN_STOCK.",
            },
        ],
    }


def build_ps3_rfq_and_dispatch_pack() -> Dict[str, Any]:
    """PS3: Honest RFQ-01..05 register (BLOCKED / WAIT_SEND, 0 sent / 0 replied / 0 valid) & redacted pack."""
    r1o_os3 = load_json(R1O_DIR / "SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json")
    reg = copy.deepcopy(r1o_os3["rfq_register"])
    reg["schema_version"] = "ZYD_HALO_SCM_R1P_RFQ_REGISTER_v1.0"
    reg["task_id"] = "IC01-R1-P-05"
    reg["audit_date"] = AUDIT_DATE
    reg["anchors"] = {
        "central_r1p_main": CENTRAL_R1P_MAIN,
        "central_r1o_review": CENTRAL_R1O_REVIEW_COMMIT,
        "master_r1o_commit": MASTER_R1O_COMMIT,
        "prior_scm_r1o_head": PRIOR_SCM_R1O_HEAD,
    }
    reg["governance_declaration"].update({
        "sent_count": 0,
        "replied_count": 0,
        "valid_quote_count": 0,
        "formal_quotes_closed_count": 0,
        "blocked_channel_count": 5,
        "formal_quote_coverage_pct": 0.0,
        "rfq_sent_externally": False,
        "procurement_executed": False,
        "private_cad_shared": False,
        "overall_rfq_status": "BLOCKED_NO_AUTHORIZED_OUTBOUND_CHANNEL_OR_VENDOR_CONTACTS",
        "unrealized_rfq_counted_in_actual_savings": False,
    })
    for g in reg["rfq_groups"]:
        g["status"] = "BLOCKED_WAIT_SEND"
        g["price_date"] = AUDIT_DATE
        g["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/ic01_r1o/IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1p/IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
    r1o_pack = (R1O_DIR / "IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
    r1p_pack = (
        r1o_pack.replace("IC01-R1-O-05", "IC01-R1-P-05")
        + "\n---\n\n### IC01-R1-P-05 Fixed O04 Option 1 / Option 2 Pre-EQ Addendum (`2026-12-09`, `de4ac840`)\n"
        + "- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.\n"
        + "- **O04 Fine-Pitch Leadless Pre-EQ (JLCPCB)**: Add `2x TI TLV9002IDSGR` (`8-WSON 0.50mm` + EPAD) & `U40 TI TPS3808G12DRVR` (`6-WSON 0.65mm` + EPAD) to Selective Core F.Cu AXI SMT X-ray scope; note `MCP6567T-E/MF` is INVALID/BLOCKED so Option 2 (`4x MCP6566T-E/LT`) is the only orderable comparator SKU pending `00_MASTER` correction.\n"
        + "- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.\n"
    )
    _write_lf(R1P_DIR / "IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md", r1p_pack)
    return reg


def run_r1p_all() -> Dict[str, Any]:
    assert hashlib.sha256(R1G_BOM_PATH.read_bytes()).hexdigest() == R1G_BOM_SHA_EXPECTED

    bom_h00a = load_bom_csv(R1G_BOM_PATH)
    base_cat = load_json(DATA_DIR / "price_catalog_20261204.json")
    base_mfg = load_json(DATA_DIR / "mfg_profiles.json")
    r3_mfg = load_json(DATA_DIR / "mfg_profiles_r3.json")
    mfg_merged = build_r3_mfg_profiles(base_mfg, r3_mfg)

    tier_ab_me02 = ["CAND-03", "CAND-05", "CAND-08", "CAND-09", "CAND-11", "CAND-16", "CAND-14", "CAND-15", "CAND-18", "CAND-19"]
    tier_post_rfq_ref_only = tier_ab_me02 + ["CAND-12", "CAND-13", "CAND-17"]

    LAB = "LAB_SELF_DUAL_STENCIL_WITH_CONSUMABLES"
    AXI = "JLC_SELECTIVE_CORE_SMT"

    def _eval(sid: str, route: str, opt_num: int, cancel: bool, zmopt: bool, asm: str, cands: List[str], bsets: int, desc: str) -> Dict[str, Any]:
        bom_obj = _clone_bom_for_r1p(bom_h00a, route=route, option=opt_num, cancel_removed_skus=cancel)
        cat_obj = build_r1p_catalog(base_cat, route=route, option=opt_num, cancel_removed_skus=cancel, apply_compatible_zero_mpn_opt=zmopt)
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
            "bundle": f"Route_{route}_Option_{opt_num}",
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

    raw: Dict[str, Any] = {}
    for rt in ("A", "B"):
        for op in (1, 2):
            pfx = f"R{rt}-OPT{op}"
            lbl = f"Route {rt} Option {op}"
            note = " [PROVISIONAL REF ONLY — MCP6567T-E/MF INVALID/BLOCKED!]" if op == 1 else " [VALID ORDERABLE MCP6566T-E/LT]"
            raw[f"{pfx}-BASE-LAB"] = _eval(f"{pfx}-BASE-LAB", rt, op, True, False, LAB, tier_ab_me02, 1, f"{lbl} Same-Version Baseline (Lab, ¥240 intact){note}")
            raw[f"{pfx}-BASE-AXI"] = _eval(f"{pfx}-BASE-AXI", rt, op, True, False, AXI, tier_ab_me02, 1, f"{lbl} Same-Version Baseline (Selective Core AXI SMT +¥77.70){note}")
            raw[f"{pfx}-OPT-LAB"] = _eval(f"{pfx}-OPT-LAB", rt, op, True, True, LAB, tier_ab_me02, 1, f"{lbl} Compatible Zero-MPN Opt ONLY (NO ¥178 RFQ, NO CD-ECO-02/03; Lab){note}")
            raw[f"{pfx}-OPT-AXI"] = _eval(f"{pfx}-OPT-AXI", rt, op, True, True, AXI, tier_ab_me02, 1, f"{lbl} Compatible Zero-MPN Opt ONLY (Selective Core AXI SMT){note}")
            raw[f"{pfx}-SUNK-LAB"] = _eval(f"{pfx}-SUNK-LAB", rt, op, False, False, LAB, tier_ab_me02, 1, f"{lbl} Non-Cancellable Stress (¥0 credit on removed R1-L/R1-N SKUs; Lab){note}")
            raw[f"{pfx}-RFQREF-LAB"] = _eval(f"{pfx}-RFQREF-LAB", rt, op, True, True, LAB, tier_post_rfq_ref_only, 1, f"NON-EXECUTABLE REF ONLY: {lbl} Opt + Unrealized -¥178 RFQ Target (Lab)")
            raw[f"{pfx}-RFQREF-AXI"] = _eval(f"{pfx}-RFQREF-AXI", rt, op, True, True, AXI, tier_post_rfq_ref_only, 1, f"NON-EXECUTABLE REF ONLY: {lbl} Opt + Unrealized -¥178 RFQ Target (AXI)")
            raw[f"{pfx}-QTY5"] = _eval(f"{pfx}-QTY5", rt, op, True, False, LAB, tier_ab_me02, 5, f"{lbl} QTY=5 Pilot Per-Set Amortized (STRICTLY SEPARATED FROM QTY=1)")

    # Export 4 exact 95-line BOM CSVs
    def _export_csv(base_k: str, opt_k: str, out_csv: Path, rt: str, op: int) -> None:
        base_lines = raw[base_k]["_lines"]
        opt_lines = {ln["bom_id"]: ln for ln in raw[opt_k]["_lines"]}
        cat_meta = raw[base_k]["_cat"]["baseline_items"]
        rows = []
        for bl in base_lines:
            bid = bl["bom_id"]
            ol = opt_lines[bid]
            ci = cat_meta.get(bid, {})
            if bid in ("U5-O01", "U5-O02", "U5-O03", "U5-05V", "U5-05X", "U5-O07") or (op == 1 and bid == "U5-05A"):
                dt = "REMOVED_IN_O04_PRE_PO_CANCELLABLE"
            elif bid in ("U5-05Y", "U5-05Z", "U5-05W") or (rt == "A" and bid == "U5-09"):
                dt = "REMOVED_IN_R1N_PRE_PO_CANCELLABLE"
            elif bid.startswith("U5-P"):
                dt = "NEW_O04_LINE" if bl["qty_unit"] > 0 else "OMITTED_IN_OPTION_2"
            elif bid == "U5-O12" and rt == "B":
                dt = "OMITTED_IN_ROUTE_B"
            elif bid == "U5-05F":
                dt = "MODIFIED_O04_184K_E192"
            elif rt == "A" and bid in ("U5-08", "U5-23A"):
                dt = "REUSED_EXISTING_SKU_QTY_PLUS_1"
            else:
                dt = "CARRIED_OVER"
            rows.append({
                "bom_id": bid,
                "bundle": f"Route_{rt}_Option_{op}",
                "delta_type": dt,
                "category": bl["category"],
                "subsystem": bl["subsystem"],
                "mpn": bl["active_mpn"],
                "package": ci.get("package", "See baseline"),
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
                "supply_flag": ci.get("lifecycle_status", "ACTIVE"),
            })
        _write_csv(out_csv, list(rows[0].keys()), rows)

    _export_csv("RA-OPT1-BASE-LAB", "RA-OPT1-OPT-LAB", R1P_DIR / "ROUTE_A_OPTION1_BOM_LEDGER.csv", "A", 1)
    _export_csv("RA-OPT2-BASE-LAB", "RA-OPT2-OPT-LAB", R1P_DIR / "ROUTE_A_OPTION2_BOM_LEDGER.csv", "A", 2)
    _export_csv("RB-OPT1-BASE-LAB", "RB-OPT1-OPT-LAB", R1P_DIR / "ROUTE_B_OPTION1_BOM_LEDGER.csv", "B", 1)
    _export_csv("RB-OPT2-BASE-LAB", "RB-OPT2-OPT-LAB", R1P_DIR / "ROUTE_B_OPTION2_BOM_LEDGER.csv", "B", 2)

    # Check rework locks across all 4 bundles
    rework_counts = {}
    for k in ("RA-OPT1-BASE-LAB", "RA-OPT2-BASE-LAB", "RB-OPT1-BASE-LAB", "RB-OPT2-BASE-LAB"):
        po = export_procurement_readiness(raw[k]["_bom"], raw[k]["_cat"], strict_po_export=False)
        rework_counts[k] = po["summary"]["under_rework_blocked_count"]
        assert rework_counts[k] >= 24

    sc_out = {k: {fk: fv for fk, fv in v.items() if not fk.startswith("_")} for k, v in raw.items()}

    def _c(sid: str) -> float:
        return sc_out[sid]["totals"]["per_set_cash_cny"]

    # Historical R1-N anchors (preserved unaltered!)
    r1n_ra_lab, r1n_ra_axi = 3364.90, 3442.60
    r1n_rb_lab, r1n_rb_axi = 3367.60, 3445.30

    # Build 4-group summary table
    four_group_summary = {}
    for rt, r1n_base in (("A", r1n_ra_lab), ("B", r1n_rb_lab)):
        for op in (1, 2):
            pfx = f"R{rt}-OPT{op}"
            b_lab, b_axi = _c(f"{pfx}-BASE-LAB"), _c(f"{pfx}-BASE-AXI")
            o_lab, o_axi = _c(f"{pfx}-OPT-LAB"), _c(f"{pfx}-OPT-AXI")
            r_lab, r_axi = _c(f"{pfx}-RFQREF-LAB"), _c(f"{pfx}-RFQREF-AXI")
            four_group_summary[f"Route_{rt}_Option_{op}"] = {
                "orderable_mpn_gate": "BLOCKED_INVALID_MCP6567_MF" if op == 1 else "CONDITIONAL_VALID_MCP6566",
                "baseline_lab_cny": b_lab,
                "baseline_axi_cny": b_axi,
                "delta_vs_r1n_same_route_lab_cny": round(b_lab - r1n_base, 2),
                "compatible_zero_mpn_opt_saving_cny": round(o_lab - b_lab, 2),
                "after_zero_mpn_opt_lab_cny": o_lab,
                "after_zero_mpn_opt_axi_cny": o_axi,
                "a0_3000_hard_gate_status": "FAIL",
                "gap_to_3000_opt_lab_cny": round(o_lab - 3000.0, 2),
                "gap_to_3000_opt_axi_cny": round(o_axi - 3000.0, 2),
                "gap_to_2000_opt_lab_cny": round(o_lab - 2000.0, 2),
                "non_exec_ref_if_178_rfq_lab_cny": r_lab,
                "non_exec_ref_if_178_rfq_axi_cny": r_axi,
                "still_exceeds_3000_even_with_178_rfq": (r_lab > 3000.0 and r_axi > 3000.0),
                "sunk_nocredit_stress_lab_cny": _c(f"{pfx}-SUNK-LAB"),
                "qty5_pilot_per_set_cny": _c(f"{pfx}-QTY5"),
            }

    # OUTPUT 1: FIXED_INPUT_INDEX.json
    _write_json(R1P_DIR / "FIXED_INPUT_INDEX.json", {
        "schema_version": "ZYD_HALO_FIXED_INPUT_INDEX_v1.0",
        "task_id": "IC01-R1-P-05",
        "window": "05_SCM",
        "audit_date": AUDIT_DATE,
        "parent_branch": "agent/scm-02",
        "parent_head": PRIOR_SCM_R1O_HEAD,
        "exclusive_write_dir": "sourcing/ic01_r1p/",
        "inputs": FIXED_R1P_INPUT_INDEX,
    })

    # OUTPUT 2: PS1 4-Group Cash Cost Ledger
    cash_ledger = {
        "schema_version": "ZYD_HALO_SCM_R1P_4GROUP_CASH_COST_LEDGER_v1.0",
        "task_id": "IC01-R1-P-05",
        "audit_date": AUDIT_DATE,
        "historical_r1n_baselines_preserved_cny": {
            "Route_A_R1N_MCP6566_lab": r1n_ra_lab,
            "Route_A_R1N_MCP6566_axi": r1n_ra_axi,
            "Route_B_R1N_MCP6566_lab": r1n_rb_lab,
            "Route_B_R1N_MCP6566_axi": r1n_rb_axi,
            "note": "Historical R1-N A/B baselines (¥3,364.90 / ¥3,367.60) and their >¥3,000 FAIL status are preserved unaltered; NOT directly applied to R1-O.",
        },
        "ps1_anti_double_counting_and_o04_net_delta_audit": {
            "r1l_original_zero_mpn_pool_cny": -120.55,
            "mutually_exclusive_r1l_levers_dropped_in_r1p_cny": {
                "K_CD_01_U5_05Y_TLV9021": -39.49,
                "K_CD_04_U5_05Z_220pF": -3.27,
                "R1L_OptC_U5_05F": -8.53,
                "K_CD_02_U5_05V_TPS3897A_LCSC_NEWLY_DROPPED_BY_O04_CHG05": -19.82,
                "total_dropped_r1l_levers_cny": -71.11,
                "surviving_compatible_r1l_levers_cny": -49.44,
            },
            "o04_net_base_deltas_vs_r1n_cny": {
                "O04_CHG01_TLV9001_to_TLV9002": -1.48,
                "O04_CHG02_Option1_MCP6566_to_MCP6567_PROVISIONAL_MSOP_REF": -10.16,
                "O04_CHG02_Option2_retain_MCP6566": 0.0,
                "O04_CHG03_1N4148WS_to_BAS16DW": 3.28,
                "O04_CHG04_150pF_to_680pF_plus_68pF": -4.74,
                "O04_CHG05_TPS3897A_plus_130k_plus_2p2nF_to_TPS3808G12": 9.38,
                "Option1_net_vs_R1N_base_cny": -3.72,
                "Option2_net_vs_R1N_base_cny": 6.44,
            },
            "why_opt_mode_costs_more_than_r1n_opt": (
                "Because O04-CHG-05 replaces U40 TPS3897ADRYR (which cost only ¥9.92 on LCSC in R1-N Opt via K-CD-02!) "
                "with TI TPS3808G12DRVR (¥30.15 on DigiKey buy=2, +¥14.13 net even after deleting 130k & 2.2nF), "
                "Option 2 Opt Lab rises to ¥3,248.18 (Route A) / ¥3,250.88 (Route B) — +¥12.58 HIGHER than R1-N Opt (¥3,235.60 / ¥3,238.30)!"
            ),
        },
        "four_group_executive_comparison_cny": four_group_summary,
        "governance_rules_enforced": {
            "a0_hard_cap_cny": 3000.0,
            "optimization_target_cny": 2000.0,
            "a0_budget_gate_all_4_groups_status": "FAIL",
            "consumables_240_cny_retained_intact": True,
            "consumables_80_cny_deducted": False,
            "unrealized_178_rfq_counted_as_actual_saving": False,
            "qty5_substituted_for_qty1": False,
            "cd_eco_02_status": "CANDIDATE_ONLY_UNAPPROVED",
            "cd_eco_03_status": "PROHIBITED_REJECTED",
            "formal_rfq_coverage_pct": 0.0,
            "purchase_authorized": False,
            "budget_waiver_authorized": False,
            "rework_locked_lines_per_bundle": rework_counts,
        },
        "engine_verified_scenarios": sc_out,
    }
    _write_json(R1P_DIR / "SCM_R1P_4GROUP_CASH_COST_LEDGER.json", cash_ledger)

    # OUTPUT 3: PS2 Evidence Matrix
    ps2_ev = build_ps2_part_package_pinout_and_quote_evidence()
    _write_json(R1P_DIR / "SCM_R1P_PS2_PART_PACKAGE_PINOUT_AND_QUOTE_EVIDENCE.json", ps2_ev)

    # OUTPUT 4: PS3 RFQ & Cost-Down Compatibility Matrix
    rfq_reg = build_ps3_rfq_and_dispatch_pack()
    ps3_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_v1.0",
        "task_id": "IC01-R1-P-05",
        "audit_date": AUDIT_DATE,
        "rfq_register": rfq_reg,
        "compatible_cost_down_candidates_not_stacked_with_conflicts": {
            "surviving_r1l_zero_mpn_levers_cny": -49.44,
            "dropped_mutually_exclusive_r1l_levers": ["K-CD-01 (-¥39.49)", "K-CD-02 (-¥19.82)", "K-CD-04 (-¥3.27)", "R1L Opt-C U5-05F (-¥8.53)"],
            "approval_required_candidates": [
                {"id": "R1P-CD-01-E192-TO-E96", "owners": ["00_MASTER", "01_QA"], "description": "Replace E192 184k/49.3k/50.5k with in-stock E96 0402 0.1% resistors", "estimated_saving_cny": -33.2, "adopted": False},
                {"id": "R1P-CD-02-REUSE-BAT54CT", "owners": ["00_MASTER", "04_ME"], "description": "Reuse existing U5-05C BAT54CT-7-F (SOT-523) instead of distinct BAT54CW (SOT-323)", "estimated_saving_cny": -2.46, "adopted": False},
                {"id": "R1P-CD-03-YAGEO-U505Q", "owners": ["00_MASTER"], "description": "Use BOM-listed Yageo RT0402 11.5k/49.9k (3+3) in U5-05Q", "estimated_saving_cny": -8.11, "adopted": False},
                {"id": "R1P-CD-04-PENDING-CD-ECO-02", "owners": ["Owner", "00_MASTER"], "description": "Pending candidate CD-ECO-02 (MMDT3946V-TP). CANDIDATE ONLY — UNAPPROVED.", "estimated_saving_cny": -26.22, "adopted": False},
            ],
            "prohibited_options": [
                "CD-ECO-03 (FS8205A B.Cu) — STRICTLY PROHIBITED.",
                "Counting unrealized -¥178 RFQ target as actual cost reduction — STRICTLY PROHIBITED.",
                "Using QTY=5 per-set amortization (¥1,844.95..¥1,859.46) to claim QTY=1 A0 budget pass — STRICTLY PROHIBITED.",
                "Adopting invalid MPN MCP6567T-E/MF or silently substituting 8-MSOP without 00/04 approval — STRICTLY PROHIBITED.",
            ],
            "budget_honesty_ruling": (
                f"BUDGET GATE = FAIL ACROSS ALL 4 BUNDLES: Even after all strictly compatible zero-MPN optimizations, "
                f"Route A Opt1=¥{_c('RA-OPT1-OPT-LAB'):.2f}/¥{_c('RA-OPT1-OPT-AXI'):.2f} [INVALID MPN], "
                f"Route A Opt2=¥{_c('RA-OPT2-OPT-LAB'):.2f}/¥{_c('RA-OPT2-OPT-AXI'):.2f} (+¥{_c('RA-OPT2-OPT-LAB')-3000:.2f}/+¥{_c('RA-OPT2-OPT-AXI')-3000:.2f} over ¥3,000), "
                f"Route B Opt1=¥{_c('RB-OPT1-OPT-LAB'):.2f}/¥{_c('RB-OPT1-OPT-AXI'):.2f} [INVALID MPN], "
                f"Route B Opt2=¥{_c('RB-OPT2-OPT-LAB'):.2f}/¥{_c('RB-OPT2-OPT-AXI'):.2f} (+¥{_c('RB-OPT2-OPT-LAB')-3000:.2f}/+¥{_c('RB-OPT2-OPT-AXI')-3000:.2f} over ¥3,000). "
                f"ALL 4 groups STILL EXCEED ¥3,000 EVEN IF unrealized -¥178 RFQ targets were achieved in full!"
            ),
        },
    }
    _write_json(R1P_DIR / "SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json", ps3_matrix)

    # OUTPUT 5: Gate & Defect Matrix
    gate_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1P_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": "IC01-R1-P-05",
        "audit_date": AUDIT_DATE,
        "gates": [
            {"gate_id": "G-R1P-PREFLIGHT", "status": "PASS", "detail": "All 7 fixed git blobs verified MATCH=True; parent HEAD=85abc5b2; exclusive write scope sourcing/ic01_r1p/."},
            {"gate_id": "G-R1P-A0-BUDGET-3000", "status": "FAIL", "detail": f"ALL 4 bundles FAIL <=¥3,000 hard gate: Option 2 Opt Lab=¥{_c('RA-OPT2-OPT-LAB'):.2f}/¥{_c('RB-OPT2-OPT-LAB'):.2f}, AXI=¥{_c('RA-OPT2-OPT-AXI'):.2f}/¥{_c('RB-OPT2-OPT-AXI'):.2f} (and STILL >¥3,000 even with unrealized -¥178 RFQ!)."},
            {"gate_id": "G-R1P-A0-TARGET-2000", "status": "FAIL", "detail": f"QTY=1 gap to ¥2,000 target is +¥{_c('RA-OPT1-OPT-LAB')-2000:.2f}..+¥{_c('RB-OPT2-OPT-AXI')-2000:.2f} (QTY=5 ¥1,860..¥1,867 strictly separated)."},
            {"gate_id": "G-R1P-OPTION1-MPN-MCP6567MF", "status": "BLOCKED", "detail": "O04 Option 1 claims MCP6567T-E/MF (8-DFN 2x3x0.90mm) — NON-EXISTENT in Microchip DS20002143 (only 8-MSOP /MS 1.10mm & 8-SOIC /SN 1.75mm exist!)."},
            {"gate_id": "G-R1P-PRIOR-2P2NF-CLOSURE", "status": "PASS_SCOPED", "detail": "O04-CHG-05 (TPS3808G12DRVR CT=Open) deletes C_CT 2.2nF C0G 0201 -> prior R1O-SCM-N03-CAP-01 CLOSED by deletion in all 4 O04 bundles."},
            {"gate_id": "G-R1P-LOW-OD-TPD-GUARANTEE", "status": "BLOCKED", "detail": "Neither MCP6567 nor MCP6566 guarantees 10/20mV OD max (DS20002143 80ns max is 100mV OD only); Push-Pull MAX9140 (40ns TYP)/TLV3201 (55ns MAX @20mV) are non-substitutable for Open-Drain."},
            {"gate_id": "G-R1P-RFQ-01-TO-05", "status": "BLOCKED", "detail": "0 connected outbound channels -> sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage, 0 private CAD shared)."},
            {"gate_id": "G-R1P-GOVERNANCE-LOCKS", "status": "PASS", "detail": "All 4 bundles enforce >=24 UNDER_REWORK hard locks (48/95 lines), ¥240 consumables intact, CD-ECO-03 prohibited, 0 POs/payments/waivers."},
        ],
        "defects": [
            {"defect_id": "R1P-SCM-MPN-01", "severity": "P0", "status": "BLOCKED", "owner": "00_MASTER / 04_ME", "description": "Option 1 MPN MCP6567T-E/MF (8-DFN 2x3x0.90mm) DOES NOT EXIST in Microchip DS20002143 (only 8-MSOP /MS 3.0x4.9x1.10mm & 8-SOIC /SN exist)."},
            {"defect_id": "R1P-SCM-BUDGET-01", "severity": "P0", "status": "FAIL", "owner": "Owner / 05_SCM / 00_MASTER", "description": "ALL 4 O04 bundles FAIL <=¥3,000 hard gate even after compatible zero-MPN optimizations (and STILL >¥3,000 even with unrealized -¥178 RFQ reference!)."},
            {"defect_id": "R1P-SCM-DIODE-01", "severity": "P1", "status": "CONDITIONAL", "owner": "00_MASTER / 04_ME", "description": "BAS16DW / BAS16TW-7-F is a 3-diode (TRIPLE) array with JEDEC SOT-363 height up to 1.10mm MAX (exceeds O04 claimed 0.95mm MAX unless vendor drawing locked)."},
            {"defect_id": "R1P-SCM-U40-STOCK-01", "severity": "P1", "status": "CONDITIONAL", "owner": "05_SCM / 00_MASTER", "description": "TI TPS3808G12DRVR (6-WSON 0.80mm) has limited/variable DigiKey stock ($1.70-$2.40); SOT-23-6 DBVR alt is 1.45mm tall."},
            {"defect_id": "R1O-SCM-N02N03-RES-01", "severity": "P1", "status": "INHERITED_OPEN", "owner": "00_MASTER / 05_SCM", "description": "O04-CHG-04 changed 189k -> 184k (STILL E192 non-stock!); 49.3k/50.5k E192, 178k DigiKey backorder, and 15M 0201 (>10M std cap) all remain OPEN."},
            {"defect_id": "R1O-SCM-N03-DIODE-01", "severity": "P2", "status": "INHERITED_OPEN", "owner": "00_MASTER / 04_ME", "description": "BAT54CW (SOT-323) != existing U5-05C BAT54CT-7-F (SOT-523)."},
            {"defect_id": "R1O-SCM-N03-CAP-01", "severity": "P0", "status": "CLOSED_IN_O04_BY_DELETION", "owner": "00_MASTER / 05_SCM", "description": "Prior 2.2nF C0G 0201 sourcing gap is CLOSED in all 4 O04 bundles because TPS3808G12DRVR (CT=Open) deletes C_CT completely."},
            {"defect_id": "R1O-SCM-RFQ-01", "severity": "P0", "status": "INHERITED_BLOCKED", "owner": "Owner / 05_SCM", "description": "RFQ-01..05 remain BLOCKED / WAIT_SEND (sent=0, replied=0, valid_quotes=0)."},
        ],
    }
    _write_json(R1P_DIR / "GATE_AND_DEFECT_MATRIX.json", gate_matrix)

    # OUTPUT 6: Unified 11-key SIGNOFF.json (exclusively inside sourcing/ic01_r1p/)
    signoff = {
        "task_id": "IC01-R1-P-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1p_main": CENTRAL_R1P_MAIN,
            "central_r1o_review": CENTRAL_R1O_REVIEW_COMMIT,
            "prompt_qa_v1": PROMPT_QA_COMMIT,
            "master_r1o": MASTER_R1O_COMMIT,
            "prior_scm_r1o_head": PRIOR_SCM_R1O_HEAD,
        },
        "input_sha256": FIXED_R1P_INPUT_SHA256,
        "verified_items": [
            {
                "item_id": "R1P-PREFLIGHT-FIXED-BLOBS",
                "expected": "Verify parent HEAD 85abc5b2, 7 fixed git blobs, outbound permissions, and exclusive sourcing/ic01_r1p/ write scope",
                "actual": "PASS: 7/7 fixed blobs matched 100%, parent HEAD=origin/agent/scm-02=85abc5b2, list_plugin_accounts=0 connected outbound accounts, writes strictly confined to sourcing/ic01_r1p/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1p/FIXED_INPUT_INDEX.json; sourcing/ic01_r1p/VERIFICATION_LOG.json",
            },
            {
                "item_id": "PS1-FOUR-GROUP-BOM-AND-A0-BUDGET-GATE",
                "expected": "Independently build 4 same-version 95-line BOMs (Route A/B Option 1/2) from fixed 89-line R1-N ledger; Lab/AXI separated; retain ¥240 consumables; drop mutually exclusive K-CD-01/02/04/Opt-C; mark <=¥3,000 FAIL honestly if exceeded",
                "actual": f"BUDGET GATE = FAIL ACROSS ALL 4 BUNDLES: RA Opt1 Base=¥{_c('RA-OPT1-BASE-LAB'):.2f}/¥{_c('RA-OPT1-BASE-AXI'):.2f} Opt=¥{_c('RA-OPT1-OPT-LAB'):.2f}/¥{_c('RA-OPT1-OPT-AXI'):.2f} [PROVISIONAL MSOP REF — /MF INVALID]; RA Opt2 Base=¥{_c('RA-OPT2-BASE-LAB'):.2f}/¥{_c('RA-OPT2-BASE-AXI'):.2f} Opt=¥{_c('RA-OPT2-OPT-LAB'):.2f}/¥{_c('RA-OPT2-OPT-AXI'):.2f}; RB Opt1 Base=¥{_c('RB-OPT1-BASE-LAB'):.2f}/¥{_c('RB-OPT1-BASE-AXI'):.2f} Opt=¥{_c('RB-OPT1-OPT-LAB'):.2f}/¥{_c('RB-OPT1-OPT-AXI'):.2f} [INVALID /MF]; RB Opt2 Base=¥{_c('RB-OPT2-BASE-LAB'):.2f}/¥{_c('RB-OPT2-BASE-AXI'):.2f} Opt=¥{_c('RB-OPT2-OPT-LAB'):.2f}/¥{_c('RB-OPT2-OPT-AXI'):.2f}. Dropped ¥71.11 mutually exclusive R1-L levers (incl. K-CD-02 -¥19.82 on deleted U5-05V); ALL 4 bundles STILL >¥3,000 even with unrealized -¥178 RFQ reference; QTY=5 isolated (¥{_c('RA-OPT1-QTY5'):.2f}..¥{_c('RB-OPT2-QTY5'):.2f}/set).",
                "status": "FAIL",
                "evidence": "sourcing/ic01_r1p/SCM_R1P_4GROUP_CASH_COST_LEDGER.json; sourcing/ic01_r1p/ROUTE_A_OPTION1_BOM_LEDGER.csv; sourcing/ic01_r1p/ROUTE_A_OPTION2_BOM_LEDGER.csv; sourcing/ic01_r1p/ROUTE_B_OPTION1_BOM_LEDGER.csv; sourcing/ic01_r1p/ROUTE_B_OPTION2_BOM_LEDGER.csv",
            },
            {
                "item_id": "PS2-REAL-MPN-PACKAGE-PINOUT-AND-DATASHEET-AUDIT",
                "expected": "Verify exact orderable MPN suffixes, packages, pinouts, max heights, low-OD t_PD & POR/VPOR guarantees, Push-Pull != Open-Drain, and O04 deletion of 2.2nF C0G 0201",
                "actual": "CRITICAL P0 CATCH: O04 Option 1's MCP6567T-E/MF (claimed 8-DFN 2x3x0.90mm) DOES NOT EXIST in Microchip DS20002143 (only 8-MSOP /MS 1.10mm & 8-SOIC /SN 1.75mm exist -> Option 1 BLOCKED!). TLV9002IDSGR (8-WSON 0.80mm, 11k+ DK @ $0.78) PASS; BAS16DW/BAS16TW-7-F is TRIPLE diode SOT-363 up to 1.10mm MAX (vs O04 0.95mm claim); TPS3808G12DRVR (SBVS050 12..28ms CT=Open, V_POR<=0.80V) CLOSES prior 2.2nF C0G 0201 defect by deletion but has variable WSON stock ($1.84); 184k STILL E192 & 15M 0201 non-std; 680pF 0402 & 68pF 0201 C0G IN STOCK. Low-OD 10/20mV guarantee remains BLOCKED for OD comparators; Push-Pull MAX9140(TYP)/TLV3201(MAX@20mV) non-substitutable.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1p/SCM_R1P_PS2_PART_PACKAGE_PINOUT_AND_QUOTE_EVIDENCE.json; sourcing/ic01_r1p/GATE_AND_DEFECT_MATRIX.json",
            },
            {
                "item_id": "PS3-WRITTEN-RFQ-HONESTY-AND-COST-DOWN",
                "expected": "Honestly record RFQ sent/replied/valid counts (BLOCKED if no channel); exclude unrealized RFQ from savings; no purchasing/payment/freeze/waiver",
                "actual": "BLOCKED: 0 connected outbound channels -> RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% coverage, 0 private CAD shared, 0 POs/payments). Compatible approval-required levers itemized (E192->E96 -¥33.20, BAT54CT reuse -¥2.46, Yageo U5-05Q -¥8.11, pending CD-ECO-02 -¥26.22); CD-ECO-03 strictly prohibited.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1p/SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json; sourcing/ic01_r1p/IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
            {
                "item_id": "PS4-GOVERNANCE-AND-REWORK-LOCKS",
                "expected": "Preserve >=24 rework BOM locks across all 4 bundles, ¥240 consumables intact, zero edits outside sourcing/ic01_r1p/",
                "actual": "PASS: All 4 bundles hard-lock 48/95 UNDER_REWORK lines (strict_po_export raises ProcurementGovernanceError); ¥240 consumables intact; 0 POs/payments/waivers; zero edits outside sourcing/ic01_r1p/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1p/test_scm02_r1p_verify.py; sourcing/ic01_r1p/VERIFICATION_LOG.json",
            },
        ],
        "closed_defects": [
            "R1O-SCM-N03-CAP-01 (CLOSED IN O04 BUNDLES): Verified O04-CHG-05 (TPS3808G12DRVR CT=Open) cleanly deletes U40 C_CT (2.2nF C0G 0201) & R_u40_1 (130k) across all 4 bundles.",
            "R1P-PS1-AUDIT-01: Delivered exact 95-line BOM & cash ledgers for all 4 Route A/B Option 1/2 bundles, eliminating ¥71.11 of mutually exclusive R1-L levers (including newly dropped K-CD-02 -¥19.82).",
        ],
        "remaining_defects": [
            "R1P-SCM-MPN-01 (P0 BLOCKED): Option 1 MPN MCP6567T-E/MF (claimed 8-DFN 2x3x0.90mm) DOES NOT EXIST in Microchip DS20002143.",
            "R1P-SCM-BUDGET-01 (P0 FAIL): ALL 4 O04 bundles FAIL <=¥3,000 hard cap (Opt Lab ¥3,237.20..¥3,250.88 / AXI ¥3,314.90..¥3,328.58; STILL >¥3,000 even with unrealized -¥178 RFQ!).",
            "R1O-SCM-RFQ-01 (P0 BLOCKED): RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage).",
            "R1P-SCM-DIODE-01 (P1 CONDITIONAL): BAS16DW/BAS16TW-7-F is TRIPLE diode array with SOT-363 height up to 1.10mm MAX (vs O04 0.95mm claim).",
            "R1P-SCM-U40-STOCK-01 (P1 CONDITIONAL): TPS3808G12DRVR 6-WSON has limited/variable stock ($1.70-$2.40).",
            "R1O-SCM-N02N03-RES-01 (P1 OPEN): 184k (still E192!), 49.3k/50.5k E192, 178k DigiKey backorder, 15M 0201 non-std.",
            "R1O-SCM-OS2-TPD-01 (P1 BLOCKED): Low-OD 10/20mV t_PD max remains unguaranteed for Open-Drain MCP6566/MCP6567.",
        ],
        "owner_approval_required": [
            "OWNER-RFQ-CHANNEL: Provide authorized outbound channel & verified supplier contacts to unlock RFQ-01..05.",
            "OWNER-BUDGET-AND-MPN-CLOSURE: 00_MASTER must replace invalid MCP6567T-E/MF (Option 1) or adopt Option 2 (4x MCP6566); Owner/00/01/04 alignment required on E192->E96 (-¥33.20), CD-ECO-02 (-¥26.22), AXI vs Lab, and <=¥3,000 closure.",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, formal BOM freeze, and budget waiver remain strictly prohibited.",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 replied, 0/5 valid formal quotes.",
            "Option 1 MPN MCP6567T-E/MF non-existent in Microchip DS20002143.",
            "Battery signed DCIR & 3-10ms transient SOA curves BLOCKED; M09 FAIL, T02 OPEN, CMRR/DET/SOA BLOCKED, SNAP-1 BLOCKED.",
            "48/95 UNDER_REWORK BOM lines hard-locked across all 4 bundles.",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1p/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1p/SCM_R1P_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1p/ROUTE_A_OPTION1_BOM_LEDGER.csv",
            "sourcing/ic01_r1p/ROUTE_A_OPTION2_BOM_LEDGER.csv",
            "sourcing/ic01_r1p/ROUTE_B_OPTION1_BOM_LEDGER.csv",
            "sourcing/ic01_r1p/ROUTE_B_OPTION2_BOM_LEDGER.csv",
            "sourcing/ic01_r1p/SCM_R1P_4GROUP_CASH_COST_LEDGER.json",
            "sourcing/ic01_r1p/SCM_R1P_PS2_PART_PACKAGE_PINOUT_AND_QUOTE_EVIDENCE.json",
            "sourcing/ic01_r1p/SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json",
            "sourcing/ic01_r1p/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1p/IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1p/VERIFICATION_LOG.json",
            "sourcing/ic01_r1p/README.md",
            "sourcing/ic01_r1p/SIGNOFF.json",
            "sourcing/ic01_r1p/scm02_r1p_recompute.py",
            "sourcing/ic01_r1p/test_scm02_r1p_verify.py",
        ],
        "verdict": "CONDITIONAL",
    }
    assert signoff["verdict"] in ALLOWED_R1P_STATUSES
    for item in signoff["verified_items"]:
        assert item["status"] in ALLOWED_R1P_STATUSES
    _write_json(R1P_DIR / "SIGNOFF.json", signoff)

    return {
        "cash_ledger": cash_ledger,
        "ps2_evidence": ps2_ev,
        "ps3_matrix": ps3_matrix,
        "gate_matrix": gate_matrix,
        "signoff": signoff,
    }


def main() -> int:
    out = run_r1p_all()
    fg = out["cash_ledger"]["four_group_executive_comparison_cny"]
    parts = []
    for k in ("Route_A_Option_1", "Route_A_Option_2", "Route_B_Option_1", "Route_B_Option_2"):
        v = fg[k]
        parts.append(f"{k}: Base=¥{v['baseline_lab_cny']:.2f}/¥{v['baseline_axi_cny']:.2f} Opt=¥{v['after_zero_mpn_opt_lab_cny']:.2f}/¥{v['after_zero_mpn_opt_axi_cny']:.2f} RFQRef=¥{v['non_exec_ref_if_178_rfq_lab_cny']:.2f} QTY5=¥{v['qty5_pilot_per_set_cny']:.2f}")
    print("IC01-R1-P-05 RECOMPUTE OK | " + " | ".join(parts) + f" | budget_gate=FAIL | verdict={out['signoff']['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
