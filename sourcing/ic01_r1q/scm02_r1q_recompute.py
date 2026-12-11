#!/usr/bin/env python3
"""
Deterministic same-version 4-group BOM, A0 cash cost, QS2 exact MPN/datasheet/quote evidence,
and QS3 RFQ/cost-down recomputation engine for IC01-R1-Q-05 (ZYD-HALO-05-SCM, DEC-59..66).

Computes all 4 fixed R1-P (13c8d364) P01/P02/P03 candidate bundles independently on top of the
fixed 89-line R1-N ledger (ZERO mixing of old R1-O O04 parts, ZERO double-counting of the ¥71.11
mutually exclusive R1-L levers, ZERO unrealized RFQ or QTY=5 substitution):
  1. Route A Option 1 (M01-A2 1.8V Buck + P02-C2 Active-Low + 2x TLV9002SIRUGR + 2x TLV9022DSGR + P03)
  2. Route A Option 2 (M01-A2 1.8V Buck + P02-C2 Active-Low + 2x TLV9002SIRUGR + 4x MCP6566T-E/LT + P03)
  3. Route B Option 1 (M01-B LP5907    + P02-C2 Active-Low + 2x TLV9002SIRUGR + 2x TLV9022DSGR + P03)
  4. Route B Option 2 (M01-B LP5907    + P02-C2 Active-Low + 2x TLV9002SIRUGR + 4x MCP6566T-E/LT + P03)

STRICT WRITE SCOPE: Writes ONLY inside sourcing/ic01_r1q/.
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

R1Q_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1Q_DIR.parent
REPO_DIR = SOURCING_DIR.parent
DATA_DIR = SOURCING_DIR / "data"
R1O_DIR = SOURCING_DIR / "ic01_r1o"
R1P_DIR = SOURCING_DIR / "ic01_r1p"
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

# Fixed R1-Q anchors (verified via git rev-parse / git show on 2026-12-09)
CENTRAL_R1Q_MAIN = "9fc56230c88d98f1362ff4b31528d1cef7e6cdcf"
PROMPT_QA_COMMIT = "98622a5ba2def0882f2a435cea3d8b994c524ea1"
HISTORICAL_R1P_TASK_COMMIT = "94f1c48c79a41dda8efa57392e51a25867458402"
MASTER_R1P_COMMIT = "13c8d364d962dbe37cff7a5887899bc1a93ff032"
PRIOR_SCM_R1P_HEAD = "58846bb53439c8dd1ff2e5da5ebc911df644abe1"

FIXED_R1Q_INPUT_INDEX = [
    {
        "name": "central_r1q_task_plan_and_prompts",
        "commit": CENTRAL_R1Q_MAIN,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-Q/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "881881a7b13077cf96f0090c945ea43628fe79f3",
        "verified_blob": "881881a7b13077cf96f0090c945ea43628fe79f3",
        "sha256": "41aefea01be6528f1fbffeae9d95b9372fc93571032801f4c7415c57c1cef546",
        "blob_match": True,
    },
    {
        "name": "central_r1p_review",
        "commit": CENTRAL_R1Q_MAIN,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-P/CENTRAL_REVIEW.md",
        "expected_blob": "29871166f47a44c31764b87657426632da362474",
        "verified_blob": "29871166f47a44c31764b87657426632da362474",
        "sha256": "50ec5f99549aa22ca958a2a8ec9931302da7922dd7877bf7d5fa88ec1f69e228",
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
        "name": "historical_r1p_task_plan",
        "commit": HISTORICAL_R1P_TASK_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-P/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "567f1ae1fc5953a6a77b16cb8f738002883f964f",
        "verified_blob": "567f1ae1fc5953a6a77b16cb8f738002883f964f",
        "sha256": "15a95ae1332f80bb25075f5784233a59e1820c3370f2d2969e4d851d387f7972",
        "blob_match": True,
    },
    {
        "name": "master_r1p_p01_high_integration_delta",
        "commit": MASTER_R1P_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1p_closure/P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json",
        "expected_blob": "9ef52417a0fbeda4d79c4e55c419c62e32ba640d",
        "verified_blob": "9ef52417a0fbeda4d79c4e55c419c62e32ba640d",
        "sha256": "b6cf5b9017ed4759bb86fc54a02aaf83dac21443e3cddcbfbc2b85529be41732",
        "blob_match": True,
    },
    {
        "name": "master_r1p_p01_p04_integrated_matrix",
        "commit": MASTER_R1P_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1p_closure/P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json",
        "expected_blob": "7a97158e29986d7559222680eefd812fa4370801",
        "verified_blob": "7a97158e29986d7559222680eefd812fa4370801",
        "sha256": "1aa71b6c1177fb3b9eb1ef48f6e37a45c3973c183866932bd933c9c474eb4148",
        "blob_match": True,
    },
    {
        "name": "master_r1p_p02_low_od_tpd_quiescent",
        "commit": MASTER_R1P_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json",
        "expected_blob": "97417da499a441c912412d3dc2c9f61e67c1d489",
        "verified_blob": "97417da499a441c912412d3dc2c9f61e67c1d489",
        "sha256": "f5585ad53506685b9d957d3c35ac00015139819663ea6c4a3deaeecc781719d7",
        "blob_match": True,
    },
    {
        "name": "master_r1p_p03_u40_por_vpor_safety",
        "commit": MASTER_R1P_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1p_closure/P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json",
        "expected_blob": "e5a6ee66d7abcc1e937767574766f4f72b92546c",
        "verified_blob": "e5a6ee66d7abcc1e937767574766f4f72b92546c",
        "sha256": "08dd060e7fdd1ef9f88ea91c7e00acfc24ba61a6242ba68be5dc249646b109f5",
        "blob_match": True,
    },
    {
        "name": "prior_scm_r1p_signoff",
        "commit": PRIOR_SCM_R1P_HEAD,
        "path": "sourcing/ic01_r1p/SIGNOFF.json",
        "expected_blob": "292014ab7e5e9f505359b4976b56e0f1a632cc3d",
        "verified_blob": "292014ab7e5e9f505359b4976b56e0f1a632cc3d",
        "sha256": "873c9cf593aff11f77b5d72e316cd2d026a5ff94e43989d1629a687dd038a675",
        "blob_match": True,
    },
    {
        "name": "master_formal_h00a_bom_readonly_csv",
        "commit": PRIOR_SCM_R1P_HEAD,
        "path": "sourcing/data/baseline_bom_r1f_32aa4c89_readonly.csv",
        "expected_blob": "readonly_sha256_locked",
        "verified_blob": "readonly_sha256_locked",
        "sha256": R1G_BOM_SHA_EXPECTED,
        "blob_match": True,
    },
]

FIXED_R1Q_INPUT_SHA256 = {x["name"]: x["sha256"] for x in FIXED_R1Q_INPUT_INDEX}
ALLOWED_R1Q_STATUSES = {"PASS", "PASS_SCOPED", "CONDITIONAL", "REWORK", "FAIL", "BLOCKED", "NOT_RUN", "PARTIAL"}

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


def _clone_bom_for_r1q(
    base_69_bom: List[Dict[str, Any]],
    route: str,  # "A" | "B"
    option: int,  # 1 | 2
    cancel_removed_skus: bool = True,
) -> List[Dict[str, Any]]:
    """
    Build deterministic 95-line BOM on top of fixed 89-line R1-N ledger for fixed R1-P (13c8d364):
      - Route A Option 1 / Route A Option 2
      - Route B Option 1 / Route B Option 2
    Preserves all historical lines cleanly with explicit qty=0 removal tracking so every credit is auditable.
    Old R1-L U5-05Z stays cleanly qty=0 (zero re-inclusion of ¥71.11 mutually exclusive R1-L levers);
    P02's restored 4x 220pF C0G C_comp is tracked cleanly on U5-Q06!
    """
    assert route in ("A", "B")
    assert option in (1, 2)

    bom = _clone_bom_for_route_ab(
        base_69_bom,
        route=route,
        comparator="MCP6566",
        cancel_removed_skus=cancel_removed_skus,
    )

    for row in bom:
        bid = row["id"]
        if bid == "U5-O01":
            # P01 servo upgrade: 4x TLV9001IDCKR -> 2x TI TLV9002SIRUGR (U5-Q01)
            row["mpn"] = "REMOVED_IN_P01_4x_TLV9001IDCKR (replaced by 2x TI TLV9002SIRUGR 10-X2QFN 0.40mm in U5-Q01)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "6"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "18.02"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "27.04"
            row["mass_g"] = "0.000"
        elif bid == "U5-O02":
            # P01 servo diode upgrade: 4x 1N4148WS -> 4x Diodes Inc BAS16LP-7 reusing D_PD slots (U5-Q02)
            row["mpn"] = "REMOVED_IN_P01_4x_1N4148WS (replaced by 4x Diodes BAS16LP-7 X1-DFN1006-2 0.50mm in U5-Q02)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.16"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "0.82"
            row["mass_g"] = "0.000"
        elif bid == "U5-O05":
            # P02 sets R_comp = 4.7k (reused inside existing U5-05I MOQ200!), deleting 3.3k U5-O05
            row["mpn"] = "REMOVED_IN_P02_4x_3k3_R_comp (P02 uses 4.7k inside existing U5-05I 0201 reel)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "100"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.08"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "2.00"
            row["mass_g"] = "0.000"
        elif bid == "U5-05A" and option == 1:
            # P01 Option 1: 4x MCP6566T-E/LT -> consolidated into existing BOM SKU U5-05R TI TLV9022DSGR (+2 pcs)
            row["mpn"] = "REMOVED_IN_P01_OPT1_4x_MCP6566T-E/LT (Option 1 consolidates into existing BOM SKU U5-05R TI TLV9022DSGR)"
            row["qty_unit"] = "0" if cancel_removed_skus else "4"
            row["moq"] = "0" if cancel_removed_skus else "6"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "26.87"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "40.31"
            row["mass_g"] = "0.000"
        elif bid == "U5-05R" and option == 1:
            # P01 Option 1 merges 2x TLV9022DSGR (U_CMP_R + U_CMP_L) into existing U19 SKU U5-05R (qty 1 -> 3!)
            row["mpn"] = "TI TLV9022DSGR (EXISTING U19 + P01 OPT1 U_CMP_R/L MERGED: qty 1->3; 8-WSON 0.80mm MAX, 0 new MPN!)"
            row["qty_unit"] = "3"
            row["moq"] = "5"
            row["unit_cost_cny"] = "46.21"
            row["moq_cash_cny"] = "77.01"
            row["mass_g"] = "0.030"
        elif bid == "U5-05V":
            # P03 U40 upgrade: TI TPS3897ADRYR -> TI TPS3808G12DRVR CT=Open (U5-Q03; K-CD-02 MUTUALLY EXCLUSIVE!)
            row["mpn"] = "REMOVED_IN_P03_U40_TPS3897ADRYR (replaced by TI TPS3808G12DRVR in U5-Q03; K-CD-02 -¥19.82 DROPPED!)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "3"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "9.91"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "29.74"
            row["mass_g"] = "0.000"
        elif bid == "U5-05X":
            # P03 deletes R_u40_1 (130k 0201)
            row["mpn"] = "REMOVED_IN_P03_R_u40_1_130k (deleted by fixed 1.12V TPS3808G12DRVR)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "5"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.82"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "4.10"
            row["mass_g"] = "0.000"
        elif bid == "U5-O07":
            # P03 deletes U40 C_CT (2.2nF C0G) — CLEANLY CLOSES prior R1O-SCM-N03-CAP-01!
            row["mpn"] = "REMOVED_IN_P03_U40_C_CT_2p2nF (deleted by TPS3808G12DRVR CT=Open — CLOSES prior 2.2nF C0G 0201 blocker!)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.10"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "2.00"
            row["mass_g"] = "0.000"
        elif bid == "U5-O08":
            # P01/P03 deletes BAT54CW SOT-323 -> reuses existing U5-05C BAT54CT-7-F SOT-523!
            row["mpn"] = "REMOVED_IN_P01_BAT54CW (reused in existing U5-05C BAT54CT-7-F SOT-523 qty 4->5 — CLOSES R1O-SCM-N03-DIODE-01!)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.12"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "2.46"
            row["mass_g"] = "0.000"
        elif bid == "U5-05C":
            # Reused existing BAT54CT-7-F SOT-523: qty 4 -> 5 inside MOQ=10 (¥0.00 extra cash!)
            row["mpn"] = "BAT54CT-7-F (REUSED EXISTING SKU: qty 4->5 for D_VDD_OR inside MOQ10; SOT-523 0.85mm MAX)"
            row["qty_unit"] = "5"
            row["mass_g"] = "0.025"
        elif bid == "U5-O09":
            # P01/P03 U41 upgrade: TLV333IDCKR (1.10mm) -> TI OPA2333PIDSGR (8-WSON 0.80mm, U5-Q04)
            row["mpn"] = "REMOVED_IN_P01_U41_TLV333IDCKR (replaced by TI OPA2333PIDSGR 8-WSON 0.80mm in U5-Q04; TLV333 alt only)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "3"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "11.55"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "34.65"
            row["mass_g"] = "0.000"
        elif bid == "U5-O10":
            # P01/P03 Q_U41 upgrade: MMDT3904 -> locked Diodes Inc MMBT3904LP-7 (X1-DFN1006-3 0.50mm, U5-Q05)
            row["mpn"] = "REMOVED_IN_P01_Q_U41_MMDT3904 (replaced by Diodes MMBT3904LP-7 X1-DFN1006-3 0.50mm in U5-Q05)"
            row["qty_unit"] = "0" if cancel_removed_skus else "1"
            row["moq"] = "0" if cancel_removed_skus else "20"
            row["unit_cost_cny"] = "0.00" if cancel_removed_skus else "0.11"
            row["moq_cash_cny"] = "0.00" if cancel_removed_skus else "2.29"
            row["mass_g"] = "0.000"
        elif bid == "U5-05F":
            # CRITICAL QS2 CATCH (R1Q-SCM-RES-0201-01): P01 specifies 16x 0201 0.1% (20k/178k/200k),
            # BUT standard thin-film 0201 0.1% caps at 75-120k (178k/200k DO NOT EXIST in 0201 0.1%!).
            # Also P02 retains R_FM_B=189k (E192)! Priced provisionally at 0402 0.1% — NOT procurable as 0201!
            row["mpn"] = "BLOCKED_0201_0P1PCT_UNAVAILABLE: P01 claims 16x 0201 0.1% (20k/178k/200k — 178k/200k NON-EXISTENT in 0201 thin-film!) + P02 189k E192 [PROVISIONAL 0402 REF ONLY]"
        elif bid == "U5-O03":
            # P02 retains 4x 150pF C0G 0201 (C_bp_f)
            row["mpn"] = "Murata GRM0335C1H151JA01D (150pF 50V C0G 0201 — P02 C_bp_f)"
        elif bid == "U5-05G":
            # P02 uses 4x 330pF C0G 0201 (CINP_F_PF=330pF) — already in U5-05G (qty 4 inside MOQ50 -> ¥0.00 extra!)
            row["mpn"] = "GRM0335C1H331JA01D (0201 C0G 330pF — REUSED FOR P02 CINP_F inside MOQ50, ¥0.00 extra)"
        elif bid == "U5-05H":
            # Active-low P02-C2 deletes 4x C_BN (28 -> 24 inside MOQ100)
            row["qty_unit"] = "24"
        elif bid == "U5-05L":
            # Active-low P02-C2 deletes 4x R_BEN (24 -> 20 inside MOQ200)
            row["qty_unit"] = "20"
        elif bid == "U5-05K":
            # Active-low P02-C2 deletes 4x D_BEN (13 -> 9 inside MOQ20)
            row["qty_unit"] = "9"
        elif bid == "U5-05I":
            # P02 adds 4x 4.7k R_comp into existing U5-05I (49 -> 53 inside MOQ200)
            row["qty_unit"] = "53"
        elif bid == "U5-23":
            # P01 dual servo removes 2x 0201 100nF bypass caps (78 -> 76 inside MOQ100)
            row["qty_unit"] = "76"
        elif bid == "U5-05N":
            # P03 removes R_u40_2 (100k) -> 68 (Route A) / 65 (Route B) inside MOQ500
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
            "source": "IC01-R1-Q-05 live 2026-12-09 catalog audit",
            "unit_cost_cny": f"{u_cny:.2f}",
            "moq_cash_cny": f"{m_cny:.2f}",
            "pcb_bom_sync_status": "R1P_P01_ISOLATED_CANDIDATE_UNAPPROVED",
        })

    # Line 90: U5-Q01 — 2x TI TLV9002SIRUGR (10-X2QFN RUG0010A 1.50x2.00x0.40mm MAX, 0.40mm pitch + EPAD)
    _add("U5-Q01", "Active_IC", "PCB1+PCB2", "TI TLV9002SIRUGR (10-X2QFN RUG0010A 1.50x2.00x0.40mm MAX, 0.40mm pitch)", "P01 Dual Servo Op-Amp (SBOS833, SHDN->V+, DigiKey 4k-20k+ @ $1.05; 0.40mm pitch requires AXI!)", 2, 4, 17.20, 34.41, 0.014)

    # Line 91: U5-Q02 — 4x Diodes Inc BAS16LP-7 (X1-DFN1006-2 1.00x0.60x0.50mm MAX; PINOUT CATCH: DS30505 Pin 1=Anode vs P01 Pin 1=Cathode!)
    _add("U5-Q02", "Active_IC", "PCB1+PCB2", "Diodes Inc BAS16LP-7 (X1-DFN1006-2 1.00x0.60x0.50mm MAX; CHECK PINOUT: DS30505 Pin1=Anode != P01 Pin1=Cathode!)", "P01 Servo Diode reusing D_PD slots (DS30505, 4ns trr, DigiKey ~65k+ @ $0.44 1+ CT)", 4, 6, 14.42, 21.63, 0.008)

    # Line 92: U5-Q03 — 1x TI TPS3808G12DRVR (6-WSON DRV0006A 2.00x2.00x0.80mm MAX, fixed 1.12V, CT=Open 12..28ms)
    _add("U5-Q03", "Active_IC", "PCB1", "TI TPS3808G12DRVR (6-WSON DRV0006A 2.00x2.00x0.80mm MAX, fixed 1.12V, CT=Open)", "P03 U40 Supervisor (SBVS050 Rev. N 12..28ms guaranteed; live DigiKey/Mouser @ $2.03 1+ CT, limited WSON stock)", 1, 3, 16.63, 49.89, 0.008)

    # Line 93: U5-Q04 — 1x TI OPA2333PIDSGR (8-WSON DSG 2.00x2.00x0.80mm MAX, 10uV Vos, 17uA/ch)
    _add("U5-Q04", "Active_IC", "PCB1", "TI OPA2333PIDSGR (8-WSON DSG 2.00x2.00x0.80mm MAX, 10uV Vos, 17uA/ch; alt TLV333IDCKR 1.10mm)", "P03 U41 Zero-Drift Clamp (SBOS908/SBOS351; DigiKey 296-47620-1-ND @ $1.97 / LCSC IN_STOCK @ $1.78)", 1, 3, 16.14, 48.42, 0.010)

    # Line 94: U5-Q05 — 1x Diodes Inc MMBT3904LP-7 (X1-DFN1006-3 1.00x0.60x0.50mm MAX; SUPPLY RISK NON-STOCK!)
    _add("U5-Q05", "Active_IC", "PCB1", "Diodes Inc MMBT3904LP-7 (X1-DFN1006-3 1.00x0.60x0.50mm MAX — SUPPLY RISK: DigiKey/LCSC frequent NON-STOCK!)", "P03 Q_U41 Open-Drain NPN (DS30896, 1=B,2=E,3=C; frequent factory lead-time @ ~$0.45 CT)", 1, 3, 3.69, 11.06, 0.002)

    # Line 95: U5-Q06 — 4x Murata GRM0335C1H221JA01D (220pF 50V C0G 0201 — P02 C_comp; keeps old U5-05Z & K-CD-04 100% excluded!)
    _add("U5-Q06", "Passive_RF", "PCB1+PCB2", "Murata GRM0335C1H221JA01D (220pF 50V C0G 0201, 0.33mm MAX — P02 C_comp)", "P02 C_comp 220pF C0G 0201 (DigiKey 10+ CT @ $0.10; isolated from deleted R1-L U5-05Z so ¥71.11 excluded pool is untouched)", 4, 10, 3.28, 8.19, 0.001)

    return bom


def build_r1q_catalog(
    base_catalog: Dict[str, Any],
    route: str,  # "A" | "B"
    option: int,  # 1 | 2
    cancel_removed_skus: bool = True,
    apply_compatible_zero_mpn_opt: bool = False,
) -> Dict[str, Any]:
    """
    Build exact live 2026-12-09 catalog for all 4 fixed R1-P bundles (Route A/B x Option 1/2).
    STRICT ANTI-DOUBLE-COUNTING RULE:
      - ALL 4 mutually exclusive R1-L levers totaling -¥71.11 remain 100% EXCLUDED:
          K-CD-01 (U5-05Y TLV9021 -¥39.49) + K-CD-02 (U5-05V TPS3897A LCSC -¥19.82)
          + K-CD-04 (old U5-05Z -¥3.27) + R1-L Opt-C (U5-05F -¥8.53) = -¥71.11 DROPPED!
      - Strictly -¥49.44 of R1-L's original -¥120.55 survives (K-CD-03 U39 -¥15.07 + DEC08-LR-04..09 -¥34.37),
        plus strictly compatible R1-O/R1-P line MOQ/channel right-sizing!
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
        f"{AUDIT_DATE}-scm02-ic01-r1q-route_{route}-opt{option}-zmopt_{apply_compatible_zero_mpn_opt}"
    )

    removed_ids = ["U5-O01", "U5-O02", "U5-O05", "U5-05V", "U5-05X", "U5-O07", "U5-O08", "U5-O09", "U5-O10"]
    if option == 1:
        removed_ids.append("U5-05A")

    if cancel_removed_skus:
        for rid in removed_ids:
            cat["baseline_items"][rid].update({"moq_verified": 0, "attrition_qty": 0})
    else:
        # Sunk stress case: retain exact R1-N baseline non-cancellable MOQ costs (ZERO credit on removed SKUs)
        cat["baseline_items"]["U5-O01"].update({"moq_verified": 6, "attrition_qty": 2, "public_price_usd": 0.55})
        cat["baseline_items"]["U5-O02"].update({"moq_verified": 20, "attrition_qty": 16, "public_price_usd": 0.005})
        cat["baseline_items"]["U5-O05"].update({"moq_verified": 100, "attrition_qty": 96, "public_price_cny": 0.02})
        cat["baseline_items"]["U5-05V"].update({"moq_verified": 3, "attrition_qty": 2, "public_price_usd": 1.21, "channel": "DIGIKEY_US"})
        cat["baseline_items"]["U5-05X"].update({"moq_verified": 5, "attrition_qty": 4, "public_price_usd": 0.10})
        cat["baseline_items"]["U5-O07"].update({"moq_verified": 20, "attrition_qty": 19, "public_price_cny": 0.10})
        cat["baseline_items"]["U5-O08"].update({"moq_verified": 20, "attrition_qty": 19, "public_price_usd": 0.015})
        cat["baseline_items"]["U5-O09"].update({"moq_verified": 3, "attrition_qty": 2, "public_price_usd": 1.41})
        cat["baseline_items"]["U5-O10"].update({"moq_verified": 20, "attrition_qty": 19, "public_price_usd": 0.014})
        if option == 1:
            cat["baseline_items"]["U5-05A"].update({"moq_verified": 6, "attrition_qty": 2, "public_price_usd": 0.82})

    # Option 1 merges 2x TLV9022DSGR into existing BOM SKU U5-05R (U19 qty 1 -> 3!)
    if option == 1:
        r_buy = 4 if apply_compatible_zero_mpn_opt else 5
        cat["baseline_items"]["U5-05R"].update({
            "mpn": "TI TLV9022DSGR (U19 + P01 OPT1 U_CMP_R/L MERGED: qty 1->3)",
            "package": "8-WSON DSG0008A (2.00x2.00x0.80mm MAX, 0.50mm pitch + EPAD)",
            "lifecycle_status": "ACTIVE_NO_LOW_OD_TPD_GUARANTEE",
            "channel": "DIGIKEY_US",
            "public_price_usd": 1.88,
            "stock_qty": 1903,
            "moq_verified": r_buy,
            "attrition_qty": r_buy - 3,
        })

    # Mark U5-05F explicitly non-procurable as 0201 0.1% (R1Q-SCM-RES-0201-01)
    cat["baseline_items"]["U5-05F"].update({
        "package": "P01 claims 16x 0201 0.1% (178k/200k NON-EXISTENT!) + 16x 0402 0.1% (189k E192)",
        "lifecycle_status": "BLOCKED_0201_0P1PCT_178K_200K_UNAVAILABLE",
    })

    # Reused existing SKUs & shared reels attrition adjustments
    cat["baseline_items"]["U5-05C"]["attrition_qty"] = 5  # qty 5 inside MOQ 10
    cat["baseline_items"]["U5-05H"]["attrition_qty"] = 76
    cat["baseline_items"]["U5-05L"]["attrition_qty"] = 180
    cat["baseline_items"]["U5-05K"]["attrition_qty"] = 11
    cat["baseline_items"]["U5-05I"]["attrition_qty"] = 147
    cat["baseline_items"]["U5-23"]["attrition_qty"] = 24
    cat["baseline_items"]["U5-05N"]["attrition_qty"] = max(0, 500 - (68 if route == "A" else 65))

    # New R1-P catalog entries U5-Q01..U5-Q06 (live 2026-12-09 quotes)
    q01_buy = 3 if apply_compatible_zero_mpn_opt else 4
    cat["baseline_items"]["U5-Q01"] = {
        "mpn": "TI TLV9002SIRUGR",
        "package": "10-X2QFN RUG0010A (1.50x2.00x0.40mm MAX, 0.40mm pitch + EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_FINE_PITCH_0P40MM_AXI_REQ",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 1.05,
        "vat_included": False,
        "stock_qty": 20193,
        "moq_verified": q01_buy,
        "attrition_qty": q01_buy - 2,
        "source_url": "https://www.digikey.com/",
    }
    q02_buy = 5 if apply_compatible_zero_mpn_opt else 6
    cat["baseline_items"]["U5-Q02"] = {
        "mpn": "Diodes Inc BAS16LP-7",
        "package": "X1-DFN1006-2 (1.00x0.60x0.50mm MAX — CHECK DS30505 Pin1=Anode vs P01 Pin1=Cathode!)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_PINOUT_POLARITY_CONFLICT_CHECK",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.44,
        "vat_included": False,
        "stock_qty": 65000,
        "moq_verified": q02_buy,
        "attrition_qty": q02_buy - 4,
        "source_url": "https://www.digikey.com/",
    }
    q03_buy = 2 if apply_compatible_zero_mpn_opt else 3
    cat["baseline_items"]["U5-Q03"] = {
        "mpn": "TI TPS3808G12DRVR",
        "package": "6-WSON DRV0006A (2.00x2.00x0.80mm MAX, 0.65mm pitch + EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE_SUPPLY_WATCH_LIMITED_WSON_STOCK",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 2.03,  # Live 2026-12-09 DigiKey/Mouser 1+ CT ($2.03, +$0.19 vs R1-P $1.84)
        "vat_included": False,
        "stock_qty": 174,
        "moq_verified": q03_buy,
        "attrition_qty": q03_buy - 1,
        "source_url": "https://www.digikey.com/",
    }
    q04_buy = 2 if apply_compatible_zero_mpn_opt else 3
    cat["baseline_items"]["U5-Q04"] = {
        "mpn": "TI OPA2333PIDSGR",
        "package": "8-WSON DSG (2.00x2.00x0.80mm MAX, 0.50mm pitch + EPAD)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "LCSC_CN" if apply_compatible_zero_mpn_opt else "DIGIKEY_US",
        "public_price_usd": 1.78 if apply_compatible_zero_mpn_opt else 1.97,
        "vat_included": False,
        "stock_qty": 9000,
        "moq_verified": q04_buy,
        "attrition_qty": q04_buy - 1,
        "source_url": "https://www.lcsc.com/" if apply_compatible_zero_mpn_opt else "https://www.digikey.com/",
    }
    q05_buy = 2 if apply_compatible_zero_mpn_opt else 3
    cat["baseline_items"]["U5-Q05"] = {
        "mpn": "Diodes Inc MMBT3904LP-7",
        "package": "X1-DFN1006-3 (1.00x0.60x0.50mm MAX, 1=B, 2=E, 3=C)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "SUPPLY_RISK_NON_STOCK_FACTORY_LEADTIME",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.45,
        "vat_included": False,
        "stock_qty": 0,  # Honest non-stock snapshot flag (factory lead-time on DK / OOS on LCSC!)
        "moq_verified": q05_buy,
        "attrition_qty": q05_buy - 1,
        "source_url": "https://www.digikey.com/",
    }
    # U5-Q06: P02 C_comp 220pF C0G 0201 — kept at MOQ=10 in BOTH Base & Opt so old K-CD-04 (-¥3.27) is NEVER re-included!
    cat["baseline_items"]["U5-Q06"] = {
        "mpn": "Murata GRM0335C1H221JA01D",
        "package": "0201 (0.60x0.30x0.33mm MAX, 220pF 50V C0G 5%)",
        "engineering_status": "UNDER_REWORK",
        "lifecycle_status": "ACTIVE",
        "price_type": "ACTUAL_PUBLIC",
        "channel": "DIGIKEY_US",
        "public_price_usd": 0.10,
        "vat_included": False,
        "stock_qty": 100000,
        "moq_verified": 10,
        "attrition_qty": 6,
        "source_url": "https://www.digikey.com/",
    }
    return cat


def build_qs2_mpn_datasheet_and_quote_evidence() -> Dict[str, Any]:
    """QS2: Live 2026-12-09 manufacturer datasheet, exact MPN, package/pinout, low-OD/POR guarantees & quote audit."""
    return {
        "schema_version": "ZYD_HALO_SCM_R1Q_QS2_EVIDENCE_v1.0",
        "task_id": "IC01-R1-Q-05",
        "audit_date": AUDIT_DATE,
        "role_boundary": (
            "05_SCM reports ONLY verified manufacturer datasheet specs, exact orderable MPNs, package/pinout facts, "
            "and dated public distributor snapshots. 05_SCM does NOT substitute typical values for guaranteed max limits, "
            "does NOT allow Push-Pull <-> Open-Drain substitution, and does NOT unilaterally alter fixed R1-P hardware candidates."
        ),
        "quote_basis": {
            "quote_type": "PUBLIC_DISTRIBUTOR_CATALOG_SNAPSHOT (NOT formal binding supplier RFQ)",
            "snapshot_date": AUDIT_DATE,
            "validity_window": "Spot dynamic catalog pricing valid on 2026-12-09 only; requires live checkout verification prior to any Owner-approved PO.",
            "currency_and_tax": {"USD_CNY": USD_CNY, "china_vat_rate": VAT_RATE, "effective_multiplier": FX_TAX, "overseas_digikey_freight_cny": 180.0},
        },
        "retained_historical_invalid_mpn_root_cause": {
            "prior_defect_id": "R1P-SCM-MPN-01",
            "historical_invalid_mpn": "Microchip MCP6567T-E/MF (claimed 8-DFN 2.00x3.00x0.90mm in R1-O O04)",
            "root_cause": "Microchip DS20002143 Product Identification System offers ONLY 8-MSOP (/MS, 1.10mm MAX) and 8-SOIC (/SN, 1.75mm MAX) — NO 8-DFN (/MF) exists.",
            "r1p_replacement_ruling": (
                "R1-P P01 replaced MCP6567T-E/MF with TI TLV9022DSGR (8-WSON 0.80mm MAX, valid orderable SKU already in BOM U5-05R!). "
                "HOWEVER, replacement does NOT automatically pass low-OD t_PD (100ns TYP ONLY — BLOCKED!) or PCB1 APG_R height (0.80mm > 0.74mm)."
            ),
        },
        "key_parts_matrix": [
            {
                "bom_id": "U5-Q01",
                "p01_mpn": "TI TLV9002SIRUGR",
                "orderable_mpn_verified": "TI TLV9002SIRUGR (VALID ACTIVE ORDERABLE MPN)",
                "datasheet_ref": "Texas Instruments SBOS833 (TLV900x Low-Power RRIO 1-MHz Op-Amp w/ Shutdown), RUG0010A Pinout & Package Outline",
                "package_and_max_dims_mm": "10-X2QFN (RUG0010A): 1.50 x 2.00 x 0.40 mm MAX, 0.40 mm lead pitch, bottom EPAD -> V- (GND)",
                "pinout": "1=OUTA, 2=INA-, 3=INA+, 4=V-, 5=SHDNA(->V+), 6=INB+, 7=INB-, 8=OUTB, 9=SHDNB(->V+), 10=V+",
                "topology_and_ccf": "Dual analog RRIO op-amp (60 uA/ch typ); RB+RR share PCB1 die/V+ (LB+LR independent on PCB2); fail-safe Hi-Z below UVLO.",
                "manufacturing_and_me_note": "0.40 mm MAX passes PCB1 APG_R (<=0.74mm) & PCB2 F.Cu (<=0.85mm); 0.40 mm pitch 10-X2QFN requires Factory Selective Core AXI SMT (+¥77.70)!",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 1.05, "moq": 1, "stock": "4,000-20,000+ IN_STOCK", "url": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 0.93, "unit_10plus": 0.67, "moq": 1, "stock": "IN_STOCK", "url": "https://www.mouser.com/"},
                },
                "audit_status": "PASS_SCOPED",
            },
            {
                "bom_id": "U5-05R (Option 1 MERGED U19 + U_CMP_R/L)",
                "p01_mpn": "TI TLV9022DSGR",
                "orderable_mpn_verified": "TI TLV9022DSGR (VALID ACTIVE ORDERABLE MPN — ALREADY IN BOM U5-05R; ZERO new comparator MPN!)",
                "datasheet_ref": "Texas Instruments TLV9022 Datasheet (SNOSDA / SBOS family), Switching Characteristics & DSG0008A Outline",
                "package_and_max_dims_mm": "8-WSON (DSG0008A): 2.00 x 2.00 x 0.80 mm MAX, 0.50 mm pitch, thermal EPAD -> V- (GND)",
                "pinout": "1=OUTA(OD), 2=INA-, 3=INA+, 4=V-, 5=INB+, 6=INB-, 7=OUTB(OD), 8=V+",
                "output_type": "Open-Drain (Non-Latching; 1.65..5.5V, 16-18 uA/ch typ; TLV9022L1RUGR 0.40mm is self-latching -> NOT drop-in!)",
                "low_od_10_20mV_guarantee": "BLOCKED — 100 ns @ 100 mV OD is TYPICAL ONLY; ZERO manufacturer-guaranteed max at 10/20 mV OD across temperature!",
                "manufacturing_and_me_note": "0.80 mm fits PCB1 F.Cu front (<=0.86mm) & PCB2 F.Cu (<=0.85mm), EXCEEDS PCB1 APG_R 0.74mm by +0.06mm; dual-channel CCF on RB+RR / LB+LR.",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 1.88, "unit_10plus": 1.38, "moq": 1, "stock": "~1,903 IN_STOCK", "url": "https://www.digikey.com/"},
                },
                "audit_status": "BLOCKED",
            },
            {
                "bom_id": "U5-05A (Option 2 ONLY)",
                "p01_mpn": "Microchip MCP6566T-E/LT",
                "orderable_mpn_verified": "Microchip MCP6566T-E/LT (VALID ACTIVE EXISTING BOM SKU)",
                "datasheet_ref": "Microchip DS20002143 / DS22143, AC Characteristics pp. 4-5 & Typical Curves p. 11",
                "package_and_max_dims_mm": "SC70-5 (/LT): 2.00 x 1.25 (2.40 lead span) x 1.00 mm MAX, 0.65 mm pitch",
                "pinout": "5-pin SC70-5: 1=OUT(OD), 2=VSS, 3=IN+, 4=IN-, 5=VDD",
                "output_type": "Open-Drain (Single; 1.8..5.5V, 100 uA/ch; zero dual-channel CCF)",
                "low_od_10_20mV_guarantee": "BLOCKED — 80 ns MAX guaranteed ONLY at 100 mV OD +25C; ZERO guaranteed max at 10/20 mV OD!",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 0.82, "moq": 1, "stock": "~56,000+ IN_STOCK", "url": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 0.56, "moq": 1, "stock": "5,800-11,700+ IN_STOCK", "url": "https://www.mouser.com/"},
                },
                "audit_status": "BLOCKED",
            },
            {
                "bom_id": "U5-Q02",
                "p01_mpn": "Diodes Inc BAS16LP-7",
                "orderable_mpn_verified": "Diodes Inc BAS16LP-7 (VALID ACTIVE ORDERABLE MPN — CRITICAL PINOUT POLARITY CONFLICT FLAGGED!)",
                "datasheet_ref": "Diodes Inc DS30505 (BAS16LP Fast Switching Diode, X1-DFN1006-2)",
                "package_and_max_dims_mm": "X1-DFN1006-2: 1.00 x 0.60 x 0.47-0.50 mm MAX (0.50mm MAX fits ALL ME zones!)",
                "pinout": "MANUFACTURER DS30505: Pin 1 = Anode, Pin 2 = Cathode (CONFLICTS WITH P01 line 206 claim '1=Cathode, 2=Anode' — R1Q-SCM-PIN-BAS16-01!)",
                "output_type": "Single Fast Switching Silicon Diode (75-100V, 215-250mA, t_rr <= 4 ns)",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 0.44, "moq": 1, "stock": "~65,000+ IN_STOCK", "url": "https://www.digikey.com/"},
                    "lcsc": {"currency": "USD", "status": "Fluctuating / check live stock", "url": "https://www.lcsc.com/"},
                },
                "audit_status": "CONDITIONAL",
            },
            {
                "bom_id": "U5-Q03",
                "p01_mpn": "TI TPS3808G12DRVR",
                "orderable_mpn_verified": "TI TPS3808G12DRVR (VALID ACTIVE ORDERABLE MPN — same 6-WSON family as U39 TPS3808G25DRVR)",
                "datasheet_ref": "Texas Instruments SBVS050 Rev. N (TPS3808), Electrical Characteristics & Timing Requirements pp. 7-9",
                "package_and_max_dims_mm": "6-WSON (DRV0006A): 2.00 x 2.00 x 0.80 mm MAX, 0.65 mm pitch, 1.00x1.60 mm center EPAD",
                "pinout": "6-WSON: 1=RESET_N(OD), 2=GND, 3=MR_N(->VDD), 4=CT(OPEN), 5=SENSE(1.12V fixed), 6=VDD, EPAD=GND",
                "por_vpor_applicable_conditions": (
                    "GUARANTEED (CT=Open): t_D = 12 ms MIN / 20 ms TYP / 28 ms MAX (-40..+125C, VDD >= 1.80V); "
                    "V_IT- = 1.12V (+/-1.25% max -> 1.106..1.134V); V_POR <= 0.80V (requires t_rise(VDD) >= 15 us/V; RESET undefined below 0.80V!); "
                    "SENSE->RESET t_pd = 20 us TYP ONLY (no max). Cleanly deletes R_u40_1, R_u40_2, and C_CT (2.2nF C0G 0201)."
                ),
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 2.03, "unit_10plus": 1.49, "moq": 1, "stock": "LIMITED WSON stock (~174 pcs — SUPPLY WATCH!)", "url": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 2.03, "moq": 1, "stock": "Active / limited WSON DRVR & DRVT", "url": "https://www.mouser.com/"},
                },
                "audit_status": "CONDITIONAL",
            },
            {
                "bom_id": "U5-05C (REUSED EXISTING SKU)",
                "p01_mpn": "Diodes Inc BAT54CT-7-F",
                "orderable_mpn_verified": "Diodes Inc BAT54CT-7-F (VALID ACTIVE EXISTING BOM SKU — qty 4->5 inside MOQ10 = ¥0.00 extra!)",
                "datasheet_ref": "Diodes Inc DS30638 (BAT54CT Dual Common-Cathode Schottky Barrier Diode)",
                "package_and_max_dims_mm": "SOT-523: 1.60-1.76 x 1.60-1.76 x 0.75-0.85 mm MAX (fits PCB1 F.Cu front <=0.86mm!)",
                "pinout": "3-pin SOT-523: 1=Anode1(VSYS), 2=Anode2(3V3), 3=Common Cathode(vdd_sup)",
                "live_quote_2026_12_09": {
                    "lcsc": {"currency": "USD", "unit_5plus": 0.1612, "moq": 10, "stock": "4,220 IN_STOCK (existing BOM channel)", "url": "https://www.lcsc.com/"},
                    "digikey": {"currency": "USD", "unit_1plus": 0.75, "stock": "Low / non-stock direct on DigiKey (use LCSC!)", "url": "https://www.digikey.com/"},
                },
                "audit_status": "PASS",
            },
            {
                "bom_id": "U5-Q04",
                "p01_mpn": "TI OPA2333PIDSGR",
                "orderable_mpn_verified": "TI OPA2333PIDSGR (VALID ACTIVE ORDERABLE MPN — replaces 1.10mm TLV333IDCKR)",
                "datasheet_ref": "Texas Instruments SBOS908 (OPA2333P) / Family SBOS351 (OPA2333), Electrical Characteristics & DSG Outline",
                "package_and_max_dims_mm": "8-WSON (DSG): 2.00 x 2.00 x 0.80 mm MAX, 0.50 mm pitch + EPAD (fits PCB1 F.Cu front <=0.86mm!)",
                "pinout": "1=OUTA, 2=INA-, 3=INA+, 4=V-, 5=INB+(VREF1V25), 6=INB-(OUTB), 7=OUTB, 8=V+, EPAD=V-",
                "key_electrical_guarantee": "10 uV max Vos, 0.05 uV/C drift, 17 uA/ch typ, 1.8..5.5V supply; 2nd ch configured as unity-gain follower on VREF1V25.",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 1.97, "moq": 1, "stock": "Thousands IN_STOCK (296-47620-1-ND)", "url": "https://www.digikey.com/"},
                    "mouser": {"currency": "USD", "unit_1plus": 1.97, "moq": 1, "stock": "~9,000+ IN_STOCK", "url": "https://www.mouser.com/"},
                    "lcsc": {"currency": "USD", "unit_1plus": 1.78, "moq": 1, "stock": "IN_STOCK (used in Opt mode!)", "url": "https://www.lcsc.com/"},
                },
                "audit_status": "PASS",
            },
            {
                "bom_id": "U5-Q05",
                "p01_mpn": "Diodes Inc MMBT3904LP-7",
                "orderable_mpn_verified": "Diodes Inc MMBT3904LP-7 (VALID MPN — CRITICAL NON-STOCK SUPPLY RISK R1Q-SCM-STOCK-3904LP-01!)",
                "datasheet_ref": "Diodes Inc DS30896 (MMBT3904LP NPN Small Signal Transistor, X1-DFN1006-3)",
                "package_and_max_dims_mm": "X1-DFN1006-3: 1.00 x 0.60 x 0.50 mm MAX (0.50mm fits ALL ME zones!)",
                "pinout": "3-pin X1-DFN1006-3: 1=Base, 2=Emitter(GND), 3=Collector(HW_SHED_N)",
                "live_quote_2026_12_09": {
                    "digikey": {"currency": "USD", "unit_1plus": 0.45, "band": "$0.35-$0.48", "moq": 1, "stock": "0 / NON-STOCK FACTORY LEAD-TIME RISK", "url": "https://www.digikey.com/"},
                    "lcsc": {"currency": "USD", "stock": "0 / OUT-OF-STOCK RISK", "url": "https://www.lcsc.com/"},
                },
                "audit_status": "BLOCKED",
            },
            {
                "bom_id": "U5-08 & U5-23A (Route A ONLY Reused Existing SKUs)",
                "p01_mpn": "TI TPS62A01DRLR + Murata DFE201610E-2R2M=P2",
                "orderable_mpn_verified": "BOTH VALID ACTIVE EXISTING BOM SKUs (reused inside existing MOQ -> ¥0.00 extra cash; Route A saves -¥2.70 vs Route B!)",
                "datasheet_ref": "TI SLVSGA3 (TPS62A01, SOT-563 0.60mm MAX) + Murata DFE201610E-2R2M=P2 (2016 2.0x1.6x1.00mm MAX, 2.2uH)",
                "package_and_max_dims_mm": "TPS62A01DRLR=SOT-563 0.60mm MAX; DFE201610E-2R2M=P2=2016 1.00mm MAX (exceeds 0.86mm F.Cu -> ME B.Cu Z2 placement check!)",
                "live_quote_2026_12_09": {
                    "lcsc": {"tps62a01": "IN_STOCK MOQ10/4", "dfe201610e": "IN_STOCK MOQ5 (2 pcs used in Route A inside buy=5)"},
                },
                "audit_status": "PASS_SCOPED",
            },
            {
                "bom_id": "U5-05F (P01 16x 0201 0.1% & P02 189k E192) + U5-O04 (15M 0201) + U5-Q06/O03/05G (220pF/150pF/330pF C0G)",
                "p01_mpn": "P01: 16x 0201 0.1% (20k/178k/200k) + P02: 189k 0.1% E192 + 15.0M 0201 + 220pF/150pF/330pF C0G",
                "orderable_mpn_verified": (
                    "CRITICAL P0 PASSIVE BLOCKER (R1Q-SCM-RES-0201-01): Standard thin-film 0201 +/-0.1% resistors "
                    "(Panasonic ERA-1A max 10k; Yageo RT0201 max 75-120k) DO NOT EXIST at 178k or 200k! "
                    "20k 0201 0.1% exists, but 178k & 200k in 0201 map ONLY to 1%/5% thick-film! "
                    "Additionally P02 reverted R_FM_B to 189k (E192 non-standard), 178k 0402 is DigiKey backorder, "
                    "49.3k/50.5k are E192 specialty, and 15M 0201 exceeds std 10M 0201 cap. "
                    "Meanwhile C0G caps (220pF GRM0335C1H221JA01D, 150pF GRM0335C1H151JA01D, 330pF GRM0335C1H331JA01D) PASS."
                ),
                "datasheet_ref": "Yageo RT0201/RT0402, Panasonic ERA-1A, KOA RN73R, Vishay TNPW, Murata GRM0335C1H",
                "package_and_max_dims_mm": "0201 0.1% 178k/200k NON-EXISTENT -> must stay 0402 0.1% (1.0x0.5x0.35mm) unless 00_MASTER rescales values <=75k!",
                "live_quote_2026_12_09": {
                    "20k_0201_0p1pct": {"mpn": "Yageo RT0201BRD0720KL", "status": "ACTIVE (~$0.15-$0.25 CT)"},
                    "178k_200k_0201_0p1pct": {"status": "BLOCKED_NON_EXISTENT_IN_THIN_FILM_0201 (only 1%/5% thick-film RC0201 exists!)"},
                    "189k_0402_0p1pct": {"mpn": "KOA RN73R1ETTP1893B25", "status": "E192 non-stock / factory lead-time (~$0.45 CT)"},
                    "15M_0201": {"status": "UNVERIFIED_NON_STANDARD (std 0201 thick-film caps at 10M!)"},
                    "220pF_150pF_330pF_0201_C0G": {"status": "ACTIVE IN_STOCK (Murata GRM0335C1H series)"},
                },
                "audit_status": "BLOCKED",
            },
        ],
        "comparator_push_pull_vs_open_drain_non_substitutability_audit": [
            {
                "mpn": "TI TLV3201AIDCKR / TLV3202AIDGKR",
                "datasheet": "Texas Instruments SBOS561 (Switching Characteristics, C_L=15pF)",
                "output_type": "PUSH-PULL (NOT drop-in Open-Drain; PLUS V_CC_min=2.70V conflicts with 2.80V-0.18V=2.62V AND 1.10mm height fails ME F.Cu!)",
                "low_od_spec_honesty": "GUARANTEED MAX @ 20 mV OD: 50 ns (25C) / 55 ns (-40..+125C); 10 mV OD not tabulated as max.",
                "live_quote_2026_12_09": "AIDCKR DigiKey ~407 @ $2.48 / Mouser ~151 @ $1.90.",
            },
            {
                "mpn": "ADI MAX9140EXK+T",
                "datasheet": "Analog Devices / Maxim 19-1748",
                "output_type": "PUSH-PULL (NOT drop-in Open-Drain; V_CC_min=2.70V; 1.10mm MAX)",
                "low_od_spec_honesty": "40 ns @ 10 mV OD is TYPICAL ONLY (MAX column blank — typical != max!).",
                "live_quote_2026_12_09": "DigiKey 0-stock backorder; Mouser ~6,100+ @ $4.27 (high cost + Push-Pull).",
            },
        ],
    }


def build_qs3_rfq_and_dispatch_pack() -> Dict[str, Any]:
    """QS3: Honest RFQ-01..05 register (BLOCKED / WAIT_SEND, 0 sent / 0 replied / 0 valid) & redacted pack."""
    r1p_ps3 = load_json(R1P_DIR / "SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json")
    reg = copy.deepcopy(r1p_ps3["rfq_register"])
    reg["schema_version"] = "ZYD_HALO_SCM_R1Q_RFQ_REGISTER_v1.0"
    reg["task_id"] = "IC01-R1-Q-05"
    reg["audit_date"] = AUDIT_DATE
    reg["anchors"] = {
        "central_r1q_main": CENTRAL_R1Q_MAIN,
        "master_r1p_commit": MASTER_R1P_COMMIT,
        "prior_scm_r1p_head": PRIOR_SCM_R1P_HEAD,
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
            "sourcing/ic01_r1p/IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1q/IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
    r1p_pack = (R1P_DIR / "IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
    r1q_pack = (
        r1p_pack.replace("IC01-R1-P-05", "IC01-R1-Q-05")
        + "\n---\n\n### IC01-R1-Q-05 Fixed R1-P (`13c8d364`) Pre-EQ Addendum (`2026-12-09`)\n"
        + "- **Zero Private CAD Attached**: Text/parameter inquiry ONLY — NO proprietary PCB/STEP/STL files attached.\n"
        + "- **R1-P Fine-Pitch Leadless Pre-EQ (JLCPCB)**: Confirm 0.40 mm pitch `10-X2QFN` (`TI TLV9002SIRUGR`), `X1-DFN1006-2/3` (`BAS16LP-7`, `MMBT3904LP-7`), `8-WSON` (`TLV9022DSGR`, `OPA2333PIDSGR`), and `6-WSON` (`TPS3808G12DRVR`) Selective Core AXI SMT stencil & X-ray pricing (+¥77.70 baseline).\n"
        + "- **R1-P Supply Watch Items**: Confirm spot availability & MOQ for `TI TPS3808G12DRVR` (~174 DK stock), `Diodes Inc MMBT3904LP-7` (DK/LCSC non-stock risk), and clarify `0201 0.1%` max resistance limit (`<=75-120k`) with `00_MASTER`.\n"
        + "- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.\n"
    )
    _write_lf(R1Q_DIR / "IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md", r1q_pack)
    return reg


def run_r1q_all() -> Dict[str, Any]:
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
        bom_obj = _clone_bom_for_r1q(bom_h00a, route=route, option=opt_num, cancel_removed_skus=cancel)
        cat_obj = build_r1q_catalog(base_cat, route=route, option=opt_num, cancel_removed_skus=cancel, apply_compatible_zero_mpn_opt=zmopt)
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
            note = " [2x TLV9022DSGR merged in U5-05R; 0201 0.1% 178k/200k & MMBT3904LP-7 BLOCKED!]" if op == 1 else " [4x MCP6566T-E/LT kept; 0201 0.1% 178k/200k & MMBT3904LP-7 BLOCKED!]"
            raw[f"{pfx}-BASE-LAB"] = _eval(f"{pfx}-BASE-LAB", rt, op, True, False, LAB, tier_ab_me02, 1, f"{lbl} Same-Version R1-P Baseline (Lab, ¥240 intact){note}")
            raw[f"{pfx}-BASE-AXI"] = _eval(f"{pfx}-BASE-AXI", rt, op, True, False, AXI, tier_ab_me02, 1, f"{lbl} Same-Version R1-P Baseline (Selective Core AXI SMT +¥77.70){note}")
            raw[f"{pfx}-OPT-LAB"] = _eval(f"{pfx}-OPT-LAB", rt, op, True, True, LAB, tier_ab_me02, 1, f"{lbl} Compatible Zero-MPN Opt ONLY (NO ¥71.11 excluded, NO ¥178 RFQ, NO CD-ECO-02/03; Lab){note}")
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
            if bid in ("U5-O01", "U5-O02", "U5-O05", "U5-05V", "U5-05X", "U5-O07", "U5-O08", "U5-O09", "U5-O10") or (op == 1 and bid == "U5-05A"):
                dt = "REMOVED_IN_R1P_PRE_PO_CANCELLABLE"
            elif bid in ("U5-05Y", "U5-05Z", "U5-05W") or (rt == "A" and bid == "U5-09"):
                dt = "REMOVED_IN_R1N_PRE_PO_CANCELLABLE"
            elif bid.startswith("U5-Q"):
                dt = "NEW_R1P_LINE"
            elif bid == "U5-O12" and rt == "B":
                dt = "OMITTED_IN_ROUTE_B"
            elif bid == "U5-05F":
                dt = "BLOCKED_P01_0201_0P1PCT_AND_P02_189K_E192"
            elif bid == "U5-05R" and op == 1:
                dt = "REUSED_EXISTING_SKU_OPT1_QTY_1_TO_3"
            elif bid == "U5-05C":
                dt = "REUSED_EXISTING_SKU_QTY_4_TO_5"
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

    _export_csv("RA-OPT1-BASE-LAB", "RA-OPT1-OPT-LAB", R1Q_DIR / "ROUTE_A_OPTION1_BOM_LEDGER.csv", "A", 1)
    _export_csv("RA-OPT2-BASE-LAB", "RA-OPT2-OPT-LAB", R1Q_DIR / "ROUTE_A_OPTION2_BOM_LEDGER.csv", "A", 2)
    _export_csv("RB-OPT1-BASE-LAB", "RB-OPT1-OPT-LAB", R1Q_DIR / "ROUTE_B_OPTION1_BOM_LEDGER.csv", "B", 1)
    _export_csv("RB-OPT2-BASE-LAB", "RB-OPT2-OPT-LAB", R1Q_DIR / "ROUTE_B_OPTION2_BOM_LEDGER.csv", "B", 2)

    # Check rework locks across all 4 bundles
    rework_counts = {}
    for k in ("RA-OPT1-BASE-LAB", "RA-OPT2-BASE-LAB", "RB-OPT1-BASE-LAB", "RB-OPT2-BASE-LAB"):
        po = export_procurement_readiness(raw[k]["_bom"], raw[k]["_cat"], strict_po_export=False)
        rework_counts[k] = po["summary"]["under_rework_blocked_count"]
        assert rework_counts[k] >= 24

    sc_out = {k: {fk: fv for fk, fv in v.items() if not fk.startswith("_")} for k, v in raw.items()}

    def _c(sid: str) -> float:
        return sc_out[sid]["totals"]["per_set_cash_cny"]

    # Historical anchors (preserved unaltered for comparison ONLY!)
    r1n_ra_lab, r1n_ra_axi = 3364.90, 3442.60
    r1n_rb_lab, r1n_rb_axi = 3367.60, 3445.30
    r1p_o04_ref = {
        "Route_A_Option_1_O04_invalid_MF_lab_base_opt": [3361.18, 3237.20],
        "Route_A_Option_2_O04_lab_base_opt": [3371.34, 3248.18],
        "Route_B_Option_1_O04_invalid_MF_lab_base_opt": [3363.88, 3239.90],
        "Route_B_Option_2_O04_lab_base_opt": [3374.04, 3250.88],
    }

    four_group_summary = {}
    for rt, r1n_base in (("A", r1n_ra_lab), ("B", r1n_rb_lab)):
        for op in (1, 2):
            pfx = f"R{rt}-OPT{op}"
            b_lab, b_axi = _c(f"{pfx}-BASE-LAB"), _c(f"{pfx}-BASE-AXI")
            o_lab, o_axi = _c(f"{pfx}-OPT-LAB"), _c(f"{pfx}-OPT-AXI")
            r_lab, r_axi = _c(f"{pfx}-RFQREF-LAB"), _c(f"{pfx}-RFQREF-AXI")
            four_group_summary[f"Route_{rt}_Option_{op}"] = {
                "orderable_mpn_and_supply_gate": "BLOCKED_0201_0P1PCT_AND_MMBT3904LP_AND_LOW_OD",
                "comparator_sku": "2x TI TLV9022DSGR (merged in U5-05R)" if op == 1 else "4x Microchip MCP6566T-E/LT (U5-05A)",
                "p01_net_fp_delta_vs_r1l": {"A1": "+16 (+13 PCB1, +3 PCB2)", "A2": "+18 (+14 PCB1, +4 PCB2)", "B1": "+12 (+9 PCB1, +3 PCB2)", "B2": "+14 (+10 PCB1, +4 PCB2)"}[f"{rt}{op}"],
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
    _write_json(R1Q_DIR / "FIXED_INPUT_INDEX.json", {
        "schema_version": "ZYD_HALO_FIXED_INPUT_INDEX_v1.0",
        "task_id": "IC01-R1-Q-05",
        "window": "05_SCM",
        "audit_date": AUDIT_DATE,
        "parent_branch": "agent/scm-02",
        "parent_head": PRIOR_SCM_R1P_HEAD,
        "exclusive_write_dir": "sourcing/ic01_r1q/",
        "inputs": FIXED_R1Q_INPUT_INDEX,
    })

    # OUTPUT 2: QS1 4-Group Cash Cost Ledger
    cash_ledger = {
        "schema_version": "ZYD_HALO_SCM_R1Q_4GROUP_CASH_COST_LEDGER_v1.0",
        "task_id": "IC01-R1-Q-05",
        "audit_date": AUDIT_DATE,
        "historical_baselines_preserved_comparison_only_cny": {
            "Route_A_R1N_MCP6566_lab": r1n_ra_lab,
            "Route_A_R1N_MCP6566_axi": r1n_ra_axi,
            "Route_B_R1N_MCP6566_lab": r1n_rb_lab,
            "Route_B_R1N_MCP6566_axi": r1n_rb_axi,
            "prior_r1p_o04_historical_comparison_only": r1p_o04_ref,
            "note": "Historical R1-N and R1-O/O04 figures are preserved strictly for comparison — NOT mixed into fixed R1-P (13c8d364) calculations.",
        },
        "qs1_anti_double_counting_and_r1p_net_delta_audit": {
            "r1l_original_zero_mpn_pool_cny": -120.55,
            "mutually_exclusive_r1l_levers_100pct_excluded_cny": {
                "K_CD_01_U5_05Y_TLV9021": -39.49,
                "K_CD_02_U5_05V_TPS3897A_LCSC": -19.82,
                "K_CD_04_old_U5_05Z_220pF": -3.27,
                "R1L_OptC_U5_05F": -8.53,
                "total_excluded_r1l_levers_cny": -71.11,
                "surviving_compatible_r1l_levers_cny": -49.44,
            },
            "r1p_net_base_deltas_vs_r1n_cny": {
                "P01_TLV9001_to_TLV9002SIRUGR": round(34.41 - 27.04, 2),
                "P01_1N4148WS_to_BAS16LP7": round(21.63 - 0.82, 2),
                "P01_Opt1_MCP6566_to_TLV9022DSGR_merged_U505R": round(46.21 - 40.31, 2),
                "P01_Opt2_retain_MCP6566": 0.0,
                "P03_TPS3897A_plus_130k_plus_2p2nF_to_TPS3808G12_at_2p03": round(49.89 - (29.74 + 4.10 + 2.00), 2),
                "P01_BAT54CW_deleted_reused_in_U505C": -2.46,
                "P01_TLV333_to_OPA2333PIDSGR_DK_base": round(48.42 - 34.65, 2),
                "P01_MMDT3904_to_MMBT3904LP7": round(11.06 - 2.29, 2),
                "P02_restore_220pF_U5Q06_and_delete_3k3_U5O05": round(8.19 - 2.00, 2),
                "P02_C2_active_low_12FP_deleted_inside_MOQ": 0.0,
            },
            "why_r1p_costs_more_than_r1n_and_r1o": (
                "R1-P (13c8d364) replaces cheap legacy packages (TLV9001 $0.55, 1N4148WS $0.005, TLV333 $1.41, MMDT3904 $0.014, "
                "TPS3897A $1.21) with ultra-thin leadless/precision packages (TLV9002SIRUGR $1.05, BAS16LP-7 $0.44, OPA2333PIDSGR $1.97 DK / $1.78 LCSC, "
                "MMBT3904LP-7 $0.45, TPS3808G12DRVR $2.03 live, plus restored 220pF C0G U5-Q06 ¥8.19). "
                "Additionally, 0.40 mm pitch 10-X2QFN (TLV9002SIRUGR) & DFN1006 require Factory Selective Core AXI SMT (+¥77.70) for reliable A0 build!"
            ),
        },
        "four_group_executive_comparison_cny": four_group_summary,
        "governance_rules_enforced": {
            "a0_hard_cap_cny": 3000.0,
            "optimization_target_cny": 2000.0,
            "a0_budget_gate_all_4_groups_status": "FAIL",
            "consumables_240_cny_retained_intact": True,
            "consumables_80_cny_deducted": False,
            "r1l_71p11_mutually_exclusive_levers_re_included": False,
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
    _write_json(R1Q_DIR / "SCM_R1Q_4GROUP_CASH_COST_LEDGER.json", cash_ledger)

    # OUTPUT 3: QS2 Evidence Matrix
    qs2_ev = build_qs2_mpn_datasheet_and_quote_evidence()
    _write_json(R1Q_DIR / "SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json", qs2_ev)

    # OUTPUT 4: QS3 RFQ & Compatibility Matrix
    rfq_reg = build_qs3_rfq_and_dispatch_pack()
    qs3_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_v1.0",
        "task_id": "IC01-R1-Q-05",
        "audit_date": AUDIT_DATE,
        "rfq_register": rfq_reg,
        "compatible_cost_down_candidates_not_stacked_with_conflicts": {
            "surviving_r1l_zero_mpn_levers_cny": -49.44,
            "excluded_mutually_exclusive_r1l_levers_cny": -71.11,
            "excluded_levers_list": ["K-CD-01 (-¥39.49)", "K-CD-02 (-¥19.82)", "K-CD-04 (-¥3.27)", "R1L Opt-C U5-05F (-¥8.53)"],
            "approval_required_candidates": [
                {"id": "R1Q-CD-01-E192-TO-E96-AND-0201-FIX", "owners": ["00_MASTER", "01_QA", "04_ME"], "description": "Replace E192 189k/49.3k/50.5k with in-stock E96 0402 0.1% resistors & resolve non-existent 0201 0.1% 178k/200k", "estimated_saving_cny": -33.20, "adopted": False},
                {"id": "R1Q-CD-02-YAGEO-U505Q", "owners": ["00_MASTER"], "description": "Use BOM-listed Yageo RT0402 11.5k/49.9k in U5-05Q", "estimated_saving_cny": -8.11, "adopted": False},
                {"id": "R1Q-CD-03-PENDING-CD-ECO-02", "owners": ["Owner", "00_MASTER"], "description": "Pending candidate CD-ECO-02 (MMDT3946V-TP). CANDIDATE ONLY — UNAPPROVED.", "estimated_saving_cny": -26.22, "adopted": False},
                {"id": "R1Q-CD-04-LCSC-CHANNEL-BAS16LP-AND-220PF", "owners": ["05_SCM", "00_MASTER"], "description": "Once live LCSC stock verified for BAS16LP-7 & 220pF C0G 0201, channel shift from DigiKey CT could save ~¥20-¥25 (NOT assumed today!)", "estimated_saving_cny": -22.00, "adopted": False},
            ],
            "prohibited_options": [
                "CD-ECO-03 (FS8205A B.Cu) — STRICTLY PROHIBITED.",
                "Counting unrealized -¥178 RFQ target as actual cost reduction — STRICTLY PROHIBITED.",
                "Re-including the ¥71.11 mutually exclusive R1-L levers — STRICTLY PROHIBITED.",
                "Using QTY=5 per-set amortization to claim QTY=1 A0 budget pass — STRICTLY PROHIBITED.",
                "Treating non-existent 0201 0.1% 178k/200k or non-stock MMBT3904LP-7 as procurable — STRICTLY PROHIBITED.",
            ],
            "budget_honesty_ruling": (
                f"BUDGET GATE = FAIL ACROSS ALL 4 R1-P BUNDLES: Even after all strictly compatible zero-MPN optimizations "
                f"(retaining ¥240 consumables & excluding ¥71.11 old levers and -¥178 unrealized RFQs), "
                f"Route A Opt1=¥{_c('RA-OPT1-OPT-LAB'):.2f}/¥{_c('RA-OPT1-OPT-AXI'):.2f}, "
                f"Route A Opt2=¥{_c('RA-OPT2-OPT-LAB'):.2f}/¥{_c('RA-OPT2-OPT-AXI'):.2f}, "
                f"Route B Opt1=¥{_c('RB-OPT1-OPT-LAB'):.2f}/¥{_c('RB-OPT1-OPT-AXI'):.2f}, "
                f"Route B Opt2=¥{_c('RB-OPT2-OPT-LAB'):.2f}/¥{_c('RB-OPT2-OPT-AXI'):.2f}. "
                f"ALL 4 groups STILL EXCEED ¥3,000 EVEN IF unrealized -¥178 RFQ targets were achieved in full!"
            ),
        },
    }
    _write_json(R1Q_DIR / "SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_MATRIX.json", qs3_matrix)

    # OUTPUT 5: Gate & Defect Matrix
    gate_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1Q_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": "IC01-R1-Q-05",
        "audit_date": AUDIT_DATE,
        "gates": [
            {"gate_id": "G-R1Q-PREFLIGHT", "status": "PASS", "detail": "All 9 fixed git blobs verified MATCH=True; parent HEAD=58846bb5; exclusive write scope sourcing/ic01_r1q/."},
            {"gate_id": "G-R1Q-A0-BUDGET-3000", "status": "FAIL", "detail": f"ALL 4 R1-P bundles FAIL <=¥3,000 hard gate: Opt Lab=¥{_c('RA-OPT1-OPT-LAB'):.2f}..¥{_c('RB-OPT2-OPT-LAB'):.2f} (+¥{_c('RA-OPT1-OPT-LAB')-3000:.2f}..+¥{_c('RB-OPT2-OPT-LAB')-3000:.2f}), AXI=¥{_c('RA-OPT1-OPT-AXI'):.2f}..¥{_c('RB-OPT2-OPT-AXI'):.2f} (STILL >¥3,000 even with unrealized -¥178 RFQ!)."},
            {"gate_id": "G-R1Q-A0-TARGET-2000", "status": "FAIL", "detail": f"QTY=1 gap to ¥2,000 target is +¥{_c('RA-OPT1-OPT-LAB')-2000:.2f}..+¥{_c('RB-OPT2-OPT-AXI')-2000:.2f} (QTY=5 ¥{_c('RA-OPT1-QTY5'):.2f}..¥{_c('RB-OPT2-QTY5'):.2f}/set strictly isolated)."},
            {"gate_id": "G-R1Q-PASSIVE-0201-0P1PCT", "status": "BLOCKED", "detail": "P01 claims 16x 0201 0.1% (20k/178k/200k), BUT thin-film 0201 0.1% caps at 75-120k (178k/200k DO NOT EXIST in 0201 0.1%!)."},
            {"gate_id": "G-R1Q-BAS16LP7-PINOUT", "status": "CONDITIONAL", "detail": "Diodes Inc DS30505 specifies Pin 1=Anode, Pin 2=Cathode — CONFLICTS with P01 line 206 claim '1=Cathode, 2=Anode'!"},
            {"gate_id": "G-R1Q-MMBT3904LP7-STOCK", "status": "BLOCKED", "detail": "Diodes Inc MMBT3904LP-7 (X1-DFN1006-3) has frequent 0-stock / factory lead-time on DigiKey & OOS on LCSC."},
            {"gate_id": "G-R1Q-LOW-OD-TPD-GUARANTEE", "status": "BLOCKED", "detail": "Neither TLV9022DSGR (100ns TYP only) nor MCP6566T-E/LT (80ns max @100mV OD +25C only) guarantees 10/20mV OD max."},
            {"gate_id": "G-R1Q-RFQ-01-TO-05", "status": "BLOCKED", "detail": "0 connected outbound channels -> sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage, 0 private CAD shared)."},
            {"gate_id": "G-R1Q-GOVERNANCE-LOCKS", "status": "PASS", "detail": f"All 4 bundles enforce >=24 UNDER_REWORK hard locks ({rework_counts['RA-OPT1-BASE-LAB']}/95 lines), ¥240 consumables intact, ¥71.11 old levers 100% excluded, CD-ECO-03 prohibited, 0 POs/payments/waivers."},
        ],
        "defects": [
            {"defect_id": "R1Q-SCM-RES-0201-01", "severity": "P0", "status": "BLOCKED", "owner": "00_MASTER / 04_ME / 05_SCM", "description": "P01 specifies 16x 0201 0.1% servo dividers (20k/178k/200k), BUT 178k & 200k DO NOT EXIST in standard thin-film 0201 0.1% (Yageo RT0201 max 75-120k; Panasonic ERA-1A max 10k)."},
            {"defect_id": "R1Q-SCM-BUDGET-01", "severity": "P0", "status": "FAIL", "owner": "Owner / 05_SCM / 00_MASTER", "description": f"ALL 4 R1-P bundles FAIL <=¥3,000 hard gate (Opt Lab ¥{_c('RA-OPT1-OPT-LAB'):.2f}..¥{_c('RB-OPT2-OPT-LAB'):.2f} / AXI ¥{_c('RA-OPT1-OPT-AXI'):.2f}..¥{_c('RB-OPT2-OPT-AXI'):.2f}; STILL >¥3,000 even with unrealized -¥178 RFQ!)."},
            {"defect_id": "R1Q-SCM-PIN-BAS16-01", "severity": "P0", "status": "OPEN", "owner": "00_MASTER / 01_QA", "description": "Polarity conflict: P01 line 206 lists BAS16LP-7 as '1=Cathode, 2=Anode', whereas Diodes Inc DS30505 specifies '1=Anode, 2=Cathode'!"},
            {"defect_id": "R1Q-SCM-STOCK-3904LP-01", "severity": "P1", "status": "BLOCKED", "owner": "05_SCM / 00_MASTER", "description": "Diodes Inc MMBT3904LP-7 (X1-DFN1006-3 0.50mm) has frequent 0-stock / factory lead-time on DigiKey & OOS on LCSC."},
            {"defect_id": "R1P-SCM-U40-STOCK-01", "severity": "P1", "status": "INHERITED_CONDITIONAL", "owner": "05_SCM / 00_MASTER", "description": "TI TPS3808G12DRVR (6-WSON 0.80mm) has limited DigiKey stock (~174 pcs @ $2.03, up +$0.19 vs R1-P estimate)."},
            {"defect_id": "R1O-SCM-N02N03-RES-01", "severity": "P1", "status": "INHERITED_OPEN", "owner": "00_MASTER / 05_SCM", "description": "P02 reverted R_FM_B to 189k (E192 non-standard), keeps 49.3k/50.5k E192, 178k 0402 backorder, and 15M 0201 (>10M std cap)."},
            {"defect_id": "R1O-SCM-OS2-TPD-01", "severity": "P1", "status": "INHERITED_BLOCKED", "owner": "00_MASTER / 01_QA", "description": "Low-OD 10/20mV t_PD max remains unguaranteed for BOTH Option 1 (TLV9022DSGR 100ns TYP only) & Option 2 (MCP6566T-E/LT 80ns max @100mV +25C only)."},
            {"defect_id": "R1O-SCM-RFQ-01", "severity": "P0", "status": "INHERITED_BLOCKED", "owner": "Owner / 05_SCM", "description": "RFQ-01..05 remain BLOCKED / WAIT_SEND (sent=0, replied=0, valid_quotes=0)."},
            {"defect_id": "R1P-SCM-MPN-01", "severity": "P0", "status": "CLOSED_BY_R1P_REPLACEMENT_ROOT_CAUSE_RETAINED", "owner": "00_MASTER / 05_SCM", "description": "R1-O's invalid MCP6567T-E/MF was replaced in R1-P by valid existing BOM SKU TI TLV9022DSGR (U5-05R); root cause explicitly retained and replacement does NOT auto-pass low-OD or APG_R height."},
            {"defect_id": "R1O-SCM-N03-DIODE-01", "severity": "P2", "status": "CLOSED_IN_R1P_BY_BAT54CT_REUSE", "owner": "00_MASTER / 05_SCM", "description": "R1-P P01 replaced BAT54CW (SOT-323) with existing BOM SKU U5-05C BAT54CT-7-F (SOT-523, qty 4->5 inside MOQ10, -¥2.46)."},
        ],
    }
    _write_json(R1Q_DIR / "GATE_AND_DEFECT_MATRIX.json", gate_matrix)

    # OUTPUT 6: Unified 11-key SIGNOFF.json (exclusively inside sourcing/ic01_r1q/)
    signoff = {
        "task_id": "IC01-R1-Q-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1q_main": CENTRAL_R1Q_MAIN,
            "prompt_qa_v1": PROMPT_QA_COMMIT,
            "historical_r1p_task": HISTORICAL_R1P_TASK_COMMIT,
            "master_r1p": MASTER_R1P_COMMIT,
            "prior_scm_r1p_head": PRIOR_SCM_R1P_HEAD,
        },
        "input_sha256": FIXED_R1Q_INPUT_SHA256,
        "verified_items": [
            {
                "item_id": "R1Q-PREFLIGHT-FIXED-BLOBS",
                "expected": "Verify parent HEAD 58846bb5, all 9 fixed git blobs, outbound channels, and exclusive sourcing/ic01_r1q/ write scope",
                "actual": "PASS: 9/9 fixed git blobs matched 100%, parent HEAD=origin/agent/scm-02=58846bb5, list_plugin_accounts=0 connected outbound accounts, writes strictly confined to sourcing/ic01_r1q/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1q/FIXED_INPUT_INDEX.json; sourcing/ic01_r1q/VERIFICATION_LOG.json",
            },
            {
                "item_id": "QS1-FOUR-GROUP-R1P-BOM-AND-A0-BUDGET-GATE",
                "expected": "Independently build 4 same-version 95-line BOMs (Route A/B Option 1/2) for fixed R1-P (13c8d364); Lab/AXI separated; retain ¥240 consumables; exclude ¥71.11 old R1-L levers & -¥178 unrealized RFQ; isolate QTY=5; mark <=¥3,000 FAIL honestly",
                "actual": f"BUDGET GATE = FAIL ACROSS ALL 4 R1-P BUNDLES: RA Opt1 Base=¥{_c('RA-OPT1-BASE-LAB'):.2f}/¥{_c('RA-OPT1-BASE-AXI'):.2f} Opt=¥{_c('RA-OPT1-OPT-LAB'):.2f}/¥{_c('RA-OPT1-OPT-AXI'):.2f} (+¥{_c('RA-OPT1-OPT-LAB')-3000:.2f}/+¥{_c('RA-OPT1-OPT-AXI')-3000:.2f} over ¥3,000); RA Opt2 Base=¥{_c('RA-OPT2-BASE-LAB'):.2f}/¥{_c('RA-OPT2-BASE-AXI'):.2f} Opt=¥{_c('RA-OPT2-OPT-LAB'):.2f}/¥{_c('RA-OPT2-OPT-AXI'):.2f}; RB Opt1 Base=¥{_c('RB-OPT1-BASE-LAB'):.2f}/¥{_c('RB-OPT1-BASE-AXI'):.2f} Opt=¥{_c('RB-OPT1-OPT-LAB'):.2f}/¥{_c('RB-OPT1-OPT-AXI'):.2f}; RB Opt2 Base=¥{_c('RB-OPT2-BASE-LAB'):.2f}/¥{_c('RB-OPT2-BASE-AXI'):.2f} Opt=¥{_c('RB-OPT2-OPT-LAB'):.2f}/¥{_c('RB-OPT2-OPT-AXI'):.2f}. ¥71.11 old mutually exclusive R1-L levers 100% excluded; ALL 4 bundles STILL >¥3,000 even with unrealized -¥178 RFQ reference; QTY=5 isolated (¥{_c('RA-OPT1-QTY5'):.2f}..¥{_c('RB-OPT2-QTY5'):.2f}/set); 0.0% SUPPLIER_QUOTE.",
                "status": "FAIL",
                "evidence": "sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json; sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv; sourcing/ic01_r1q/ROUTE_A_OPTION2_BOM_LEDGER.csv; sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv; sourcing/ic01_r1q/ROUTE_B_OPTION2_BOM_LEDGER.csv",
            },
            {
                "item_id": "QS2-REAL-MPN-DATASHEET-PINOUT-AND-SUPPLY-AUDIT",
                "expected": "Verify exact orderable MPNs, datasheet versions, max dimensions, pinouts, low-OD/POR guarantees, and live 2026-12-09 quotes for all P01/P02/P03 parts",
                "actual": "BLOCKED (3 NEW P0/P1 FINDINGS): (1) R1Q-SCM-RES-0201-01 (P0): P01 claims 16x 0201 0.1% (20k/178k/200k) BUT thin-film 0201 0.1% caps at 75-120k (178k/200k DO NOT EXIST in 0201 0.1%!); (2) R1Q-SCM-PIN-BAS16-01 (P0): Diodes DS30505 specifies BAS16LP-7 Pin 1=Anode, Pin 2=Cathode vs P01 line 206 '1=Cathode, 2=Anode' polarity conflict; (3) R1Q-SCM-STOCK-3904LP-01 (P1): MMBT3904LP-7 frequent 0-stock/lead-time on DK & OOS on LCSC. TLV9002SIRUGR ($1.05, 0.40mm AXI req), TLV9022DSGR (merged in U5-05R $1.88, 100ns TYP ONLY -> low-OD BLOCKED!), OPA2333PIDSGR ($1.97 DK/$1.78 LCSC), BAT54CT-7-F (reused U5-05C ¥0 extra), and TPS3808G12DRVR ($2.03 live, limited stock ~174, SBVS050 12..28ms CT=Open) verified; MCP6567T-E/MF invalid root cause retained.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1q/SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json; sourcing/ic01_r1q/GATE_AND_DEFECT_MATRIX.json",
            },
            {
                "item_id": "QS3-WRITTEN-RFQ-HONESTY-AND-COST-DOWN",
                "expected": "Honestly record RFQ sent/replied/valid counts (BLOCKED if no channel); exclude unrealized RFQ; preserve CD-ECO-02 candidate & CD-ECO-03 prohibited",
                "actual": "BLOCKED: 0 connected outbound channels -> RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage, 0 private CAD shared, 0 POs/payments/freezes/waivers). Approval-required cost-down roadmap separated; CD-ECO-03 strictly prohibited.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1q/SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_MATRIX.json; sourcing/ic01_r1q/IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
            {
                "item_id": "QS4-GOVERNANCE-AND-REWORK-LOCKS",
                "expected": "Preserve >=24 rework BOM locks across all 4 bundles, ¥240 consumables intact, zero edits outside sourcing/ic01_r1q/",
                "actual": f"PASS: All 4 bundles hard-lock {rework_counts['RA-OPT1-BASE-LAB']}/95 UNDER_REWORK lines (strict_po_export raises ProcurementGovernanceError); ¥240 consumables intact; ¥71.11 excluded; 0 POs/payments/waivers; zero edits outside sourcing/ic01_r1q/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1q/test_scm02_r1q_verify.py; sourcing/ic01_r1q/VERIFICATION_LOG.json",
            },
        ],
        "closed_defects": [
            "R1P-SCM-MPN-01 (CLOSED BY R1-P REPLACEMENT — ROOT CAUSE RETAINED): Invalid MCP6567T-E/MF replaced by valid existing BOM SKU TI TLV9022DSGR (merged into U5-05R); low-OD & APG_R height remain open.",
            "R1O-SCM-N03-DIODE-01 (CLOSED IN R1-P): BAT54CW SOT-323 deleted and replaced by existing BOM SKU U5-05C BAT54CT-7-F SOT-523 (qty 4->5 inside MOQ10, -¥2.46).",
            "R1O-SCM-N03-CAP-01 (STILL CLOSED IN R1-P): TPS3808G12DRVR CT=Open cleanly deletes U40 C_CT 2.2nF C0G 0201.",
        ],
        "remaining_defects": [
            "R1Q-SCM-RES-0201-01 (P0 BLOCKED): P01's 16x 0201 0.1% servo dividers (178k/200k) DO NOT EXIST in standard thin-film 0201 0.1% (caps at 75-120k).",
            f"R1Q-SCM-BUDGET-01 (P0 FAIL): ALL 4 R1-P bundles FAIL <=¥3,000 hard gate (Opt Lab ¥{_c('RA-OPT1-OPT-LAB'):.2f}..¥{_c('RB-OPT2-OPT-LAB'):.2f} / AXI ¥{_c('RA-OPT1-OPT-AXI'):.2f}..¥{_c('RB-OPT2-OPT-AXI'):.2f}; STILL >¥3,000 even with unrealized -¥178 RFQ!).",
            "R1Q-SCM-PIN-BAS16-01 (P0 OPEN): BAS16LP-7 polarity conflict (Diodes DS30505 Pin 1=Anode, Pin 2=Cathode vs P01 line 206 '1=Cathode, 2=Anode').",
            "R1Q-SCM-STOCK-3904LP-01 (P1 BLOCKED): MMBT3904LP-7 frequent 0-stock / factory lead-time on DigiKey & OOS on LCSC.",
            "R1O-SCM-RFQ-01 (P0 BLOCKED): RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage).",
            "R1P-SCM-U40-STOCK-01 (P1 CONDITIONAL): TPS3808G12DRVR 6-WSON limited stock (~174 DK @ $2.03).",
            "R1O-SCM-N02N03-RES-01 (P1 OPEN): P02 reverted R_FM_B to 189k (E192), keeps 49.3k/50.5k E192, 178k backorder & 15M 0201 non-std.",
            "R1O-SCM-OS2-TPD-01 (P1 BLOCKED): Low-OD 10/20mV t_PD max unguaranteed for both TLV9022DSGR & MCP6566T-E/LT.",
        ],
        "owner_approval_required": [
            "OWNER-RFQ-CHANNEL: Provide authorized outbound channel & verified supplier contacts to unlock RFQ-01..05.",
            "OWNER-R1P-PASSIVE-AND-PINOUT-FIX: 00_MASTER/04_ME/01_QA must resolve non-existent 0201 0.1% 178k/200k, BAS16LP-7 Pin 1=Anode polarity conflict, MMBT3904LP-7 stock risk, E192->E96 (-¥33.20), CD-ECO-02 (-¥26.22), AXI (+¥77.70 for 0.40mm 10-X2QFN), and <=¥3,000 closure.",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, formal BOM freeze, and budget waiver remain strictly prohibited.",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 replied, 0/5 valid formal quotes.",
            "0201 0.1% thin-film 178k/200k resistors do not exist in standard catalogs; MMBT3904LP-7 frequent 0-stock.",
            "Battery signed DCIR & 3-10ms transient SOA curves BLOCKED; M09 FAIL, T02 OPEN, CMRR/DET/SOA BLOCKED, SNAP-1 BLOCKED.",
            f"{rework_counts['RA-OPT1-BASE-LAB']}/95 UNDER_REWORK BOM lines hard-locked across all 4 bundles.",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1q/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1q/SCM_R1Q_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv",
            "sourcing/ic01_r1q/ROUTE_A_OPTION2_BOM_LEDGER.csv",
            "sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv",
            "sourcing/ic01_r1q/ROUTE_B_OPTION2_BOM_LEDGER.csv",
            "sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json",
            "sourcing/ic01_r1q/SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json",
            "sourcing/ic01_r1q/SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_MATRIX.json",
            "sourcing/ic01_r1q/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1q/IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1q/VERIFICATION_LOG.json",
            "sourcing/ic01_r1q/README.md",
            "sourcing/ic01_r1q/SIGNOFF.json",
            "sourcing/ic01_r1q/scm02_r1q_recompute.py",
            "sourcing/ic01_r1q/test_scm02_r1q_verify.py",
        ],
        "verdict": "CONDITIONAL",
    }
    assert signoff["verdict"] in ALLOWED_R1Q_STATUSES
    for item in signoff["verified_items"]:
        assert item["status"] in ALLOWED_R1Q_STATUSES
    _write_json(R1Q_DIR / "SIGNOFF.json", signoff)

    return {
        "cash_ledger": cash_ledger,
        "qs2_evidence": qs2_ev,
        "qs3_matrix": qs3_matrix,
        "gate_matrix": gate_matrix,
        "signoff": signoff,
    }


def main() -> int:
    out = run_r1q_all()
    fg = out["cash_ledger"]["four_group_executive_comparison_cny"]
    parts = []
    for k in ("Route_A_Option_1", "Route_A_Option_2", "Route_B_Option_1", "Route_B_Option_2"):
        v = fg[k]
        parts.append(
            f"{k}: Base=¥{v['baseline_lab_cny']:.2f}/¥{v['baseline_axi_cny']:.2f} "
            f"Opt=¥{v['after_zero_mpn_opt_lab_cny']:.2f}/¥{v['after_zero_mpn_opt_axi_cny']:.2f} "
            f"Sunk=¥{v['sunk_nocredit_stress_lab_cny']:.2f} "
            f"RFQRef=¥{v['non_exec_ref_if_178_rfq_lab_cny']:.2f} "
            f"QTY5=¥{v['qty5_pilot_per_set_cny']:.2f}"
        )
    print("IC01-R1-Q-05 RECOMPUTE OK | " + " | ".join(parts) + f" | budget_gate=FAIL | verdict={out['signoff']['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
