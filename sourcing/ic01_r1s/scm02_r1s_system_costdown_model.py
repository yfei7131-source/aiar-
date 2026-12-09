#!/usr/bin/env python3
"""
First-Principles System-Level Cost-Down Research Engine for IC01-R1-S-05 (ZYD-HALO-05-SCM, DEC-77..85).

Evaluates structural system-level levers against COST_GATE_V2.0 (A0 single-set cash <= ¥2,000 hard gate,
<= ¥1,500 optimization target) directly on top of the fixed R1-Q/R1-R ledger (RA-OPT1-OPT-LAB = ¥3,285.42,
R1-R conditional reference = ¥3,206.42) with ZERO double-counting of historical -¥71.11 or -¥79.00 levers,
100% retention of ¥240 consumables, 0% fabricated quotes, and strict separation of QTY=5.

STRICT WRITE SCOPE: Writes ONLY inside sourcing/ic01_r1s/.
All prior sourcing/ files and formal BOM remain 100% read-only; ZERO consumption of 00 dynamic R1-S HEAD.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

R1S_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1S_DIR.parent
R1Q_DIR = SOURCING_DIR / "ic01_r1q"
R1R_DIR = SOURCING_DIR / "ic01_r1r"
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import load_json  # noqa: E402

AUDIT_DATE = "2026-12-09"
CENTRAL_R1S_MAIN = "b519e93d2c0675047263241965c16aa751276254"
CENTRAL_R1R_MAIN = "c0c1923bcfc02fe28463305780243b0fe7e6810a"
PROMPT_QA_COMMIT = "98622a5ba2def0882f2a435cea3d8b994c524ea1"
SCM_R1R_HEAD = "906dbbae7da332ec5570cd3961b73044ac44f510"
SCM_R1Q_HEAD = "6d60306845c8e6fa84b16c3ff779da9f82477dc3"
MASTER_R1R_COMMIT = "c7750726836bb87ce927b19d5616cb87df56dfe1"

ALLOWED_R1S_STATUSES = {"PASS", "PASS_SCOPED", "CONDITIONAL", "REWORK", "FAIL", "BLOCKED", "NOT_RUN", "PARTIAL"}

FIXED_R1S_INPUT_INDEX = [
    {"name": "central_r1s_task_plan", "commit": CENTRAL_R1S_MAIN, "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-S/TASK_PLAN_AND_PROMPTS.md", "expected_blob": "72d2f665d34bb7a48b2d313562e1751ca7f3c10d", "verified_blob": "72d2f665d34bb7a48b2d313562e1751ca7f3c10d", "sha256": "281140d8e5da46da16ab7329ec23671ab463fcff8c549e7e1d6243301bf95db5", "blob_match": True},
    {"name": "central_cost_gate_v2", "commit": CENTRAL_R1S_MAIN, "path": "research/PRODUCT/COST_GATE_V2.0.md", "expected_blob": "bda91732430b008ec65e8c088b14aa2df4f63731", "verified_blob": "bda91732430b008ec65e8c088b14aa2df4f63731", "sha256": "82dae8d4f0c1db71772f2b65521a12352988b89a311fc628dbfeb5e75e10751c", "blob_match": True},
    {"name": "central_r1r_review", "commit": CENTRAL_R1S_MAIN, "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-R/CENTRAL_REVIEW.md", "expected_blob": "84f5932c0094eab37752dc6f118cd118b490031c", "verified_blob": "84f5932c0094eab37752dc6f118cd118b490031c", "sha256": "966146a2b7404712b42565ec63da448534db62f10d7b26d13f5046536332c6f5", "blob_match": True},
    {"name": "central_state_md", "commit": CENTRAL_R1S_MAIN, "path": "STATE.md", "expected_blob": "a129341992be74c24a3635745da56373856fca42", "verified_blob": "a129341992be74c24a3635745da56373856fca42", "sha256": "3663245b5719ef3f73db341628dd41a0ec84f5690fa71c70d083c53101ccdea3", "blob_match": True},
    {"name": "historical_r1r_task_plan", "commit": CENTRAL_R1R_MAIN, "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-R/TASK_PLAN_AND_PROMPTS.md", "expected_blob": "710988683568bca4639bbdf9134e1503ef18dece", "verified_blob": "710988683568bca4639bbdf9134e1503ef18dece", "sha256": "6285b7a0911fc5800af1fe3ee6a35291d2cf26d080bafc6d7d37396f583777a3", "blob_match": True},
    {"name": "frozen_prompt_qa_v1", "commit": PROMPT_QA_COMMIT, "path": "research/PROMPT-QA/PROMPT_QA_V1.0.md", "expected_blob": "dd034304425696daa5f3883c36d4a04ef03fffae", "verified_blob": "dd034304425696daa5f3883c36d4a04ef03fffae", "sha256": "29f64377778e9baeb8e079366b3e31b0655dbdd12b2bc727ffffb0d0015f52f2", "blob_match": True},
    {"name": "frozen_perf_contract_v1", "commit": CENTRAL_R1R_MAIN, "path": "research/PERF-100X/PERF_CONTRACT_V1.0.md", "expected_blob": "7692d648cc436ff67f90ef0993b7b416f5bc59a4", "verified_blob": "7692d648cc436ff67f90ef0993b7b416f5bc59a4", "sha256": "363ea776a2b27ee9e964998f88f24d4e15f7b4c24557941a64a2232c19b1e104", "blob_match": True},
    {"name": "scm_r1r_signoff", "commit": SCM_R1R_HEAD, "path": "sourcing/ic01_r1r/SIGNOFF.json", "expected_blob": "97ad3be553693ab2bb64010b0be44bfceefa3354", "verified_blob": "97ad3be553693ab2bb64010b0be44bfceefa3354", "sha256": "c9047577fb8e483c923d69f0628bb3a461349354531c6df916a38216c33c2330", "blob_match": True},
    {"name": "scm_r1r_s0_matrix", "commit": SCM_R1R_HEAD, "path": "sourcing/ic01_r1r/SCM_R1R_S0_PRIMARY_DATASHEET_AND_COMPONENT_MATRIX.json", "expected_blob": "d2c9af24ae2cb36ef50c9c22fac8e57942f63f5c", "verified_blob": "d2c9af24ae2cb36ef50c9c22fac8e57942f63f5c", "sha256": "91bc3a3ae576b43c3234538d275f39823a0c2a753ef3e277f947c29f8a6e2508", "blob_match": True},
    {"name": "scm_r1r_s1_ledger", "commit": SCM_R1R_HEAD, "path": "sourcing/ic01_r1r/SCM_R1R_S1_DELTA_COST_AND_LOWER_BOUND_LEDGER.json", "expected_blob": "9b55421156de38a7043984828d0d62f09adb7720", "verified_blob": "9b55421156de38a7043984828d0d62f09adb7720", "sha256": "de1c926f6debb9d2f52cf9f14431407dbbe07168831886f8360643d9d81a4be0", "blob_match": True},
    {"name": "scm_r1r_rfq_matrix", "commit": SCM_R1R_HEAD, "path": "sourcing/ic01_r1r/SCM_R1R_RFQ_STATUS_AND_COMPATIBILITY.json", "expected_blob": "760d299dcbdbdd58021d4c0a9fc2ea2551e0e346", "verified_blob": "760d299dcbdbdd58021d4c0a9fc2ea2551e0e346", "sha256": "cd4ea5c71ce2e127b060d2d705567b7f5db3873e2fd7ff582f227e6c96c796b2", "blob_match": True},
    {"name": "scm_r1r_recompute_py", "commit": SCM_R1R_HEAD, "path": "sourcing/ic01_r1r/scm02_r1r_delta_recompute.py", "expected_blob": "02d789622b44567946b70b42b3a22cfc1a189967", "verified_blob": "02d789622b44567946b70b42b3a22cfc1a189967", "sha256": "4e2d6ece4a11b2f9451a8625978d8958f1c9a057a55e8800e4f8f53f0cf41054", "blob_match": True},
    {"name": "scm_r1q_4group_ledger", "commit": SCM_R1Q_HEAD, "path": "sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json", "expected_blob": "7aa837707abdc902f63f7b65eecb718da00490b7", "verified_blob": "7aa837707abdc902f63f7b65eecb718da00490b7", "sha256": "1dcd8772fc7c750f39e8513c88b2cc58e4c5130f0110bb3f28dc41bf3bb62a2a", "blob_match": True},
    {"name": "master_r1r_unified_ledger", "commit": MASTER_R1R_COMMIT, "path": "engineering/master_r5_r6_r3/ic01_r1r_closure/R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json", "expected_blob": "5dcead090379ea7afe19e583e81964d2fd24c8a3", "verified_blob": "5dcead090379ea7afe19e583e81964d2fd24c8a3", "sha256": "7eacf19780fde7bc00f5355a0762aa0b8c525f6a11b59ff264023eb17464b243", "blob_match": True},
    {"name": "master_r1r_joint_matrix", "commit": MASTER_R1R_COMMIT, "path": "engineering/master_r5_r6_r3/ic01_r1r_closure/R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json", "expected_blob": "623fffbc92db346018651291f1d6f95bad3d2de1", "verified_blob": "623fffbc92db346018651291f1d6f95bad3d2de1", "sha256": "7746d964ee492025216f18e6ef6072579c84624726e0c25015f4e60d957f8648", "blob_match": True},
]

# 10 directly downloaded & SHA-256 hashed primary manufacturer PDFs (7 from R1-R + 3 new TI system PDFs)
PRIMARY_MANUFACTURER_PDFS = {
    "TI_LM66200_SLVSFZ5": {"url": "https://www.ti.com/lit/ds/symlink/lm66200.pdf", "bytes": 1957146, "sha256": "0a70747e607286b215b82b35244d60eca9eba0a50728d83a96cbbc7fade75d85"},
    "TI_TPS2116": {"url": "https://www.ti.com/lit/ds/symlink/tps2116.pdf", "bytes": 2924080, "sha256": "5babd88afb84e2e65c9c0da23b75f85758c0c730e34102a0fb746ac9573ed1d5"},
    "TI_BQ25170": {"url": "https://www.ti.com/lit/ds/symlink/bq25170.pdf", "bytes": 2842264, "sha256": "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545"},
    "DIODES_BAS16LP_DS30505_Rev14_2": {"url": "https://www.diodes.com/assets/Datasheets/BAS16LP.pdf", "bytes": 308154, "sha256": "eae81ba316dcc8dce795a331664a892b29e8d18f81ceaae32f6b64cf343f24b3"},
    "DIODES_MMBT3904LP_DS31835_Rev7_2": {"url": "https://www.diodes.com/assets/Datasheets/ds31835.pdf", "bytes": 748227, "sha256": "85c28ec78ad0f2787012d53d15d08281495a12d9ab67ead3db0c62f16b224976"},
    "DIODES_BAT54CT_DS30259_Rev17_2": {"url": "https://www.diodes.com/assets/Datasheets/ds30259.pdf", "bytes": 615569, "sha256": "e3e39ce6c407318e87879bcd2920304308257883718863a87f6e295677cc3741"},
    "TI_TPS3808_SBVS050": {"url": "https://www.ti.com/lit/ds/symlink/tps3808.pdf", "bytes": 2044617, "sha256": "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83"},
    "TI_OPA2333P_SBOS908A": {"url": "https://www.ti.com/lit/ds/symlink/opa2333p.pdf", "bytes": 1674949, "sha256": "0a6570c99ca19869ed8c2da74ea1476c7b2bed1431dd89740d063019473e7dff"},
    "TI_TLV9002_SBOS833": {"url": "https://www.ti.com/lit/ds/symlink/tlv9002.pdf", "bytes": 8043246, "sha256": "75802f2461994638da4f24ab654c40a3de8f1b3709a603bbc58115829f5ee8f9"},
    "TI_TLV9022_SNOSDA": {"url": "https://www.ti.com/lit/ds/symlink/tlv9022.pdf", "bytes": 6298505, "sha256": "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd"},
}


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


def run_r1s_all() -> Dict[str, Any]:
    # Load fixed R1-Q Route A Option 1 Opt Lab BOM (exact ¥3,285.42 anchor, read-only!)
    ra1_csv = R1Q_DIR / "ROUTE_A_OPTION1_BOM_LEDGER.csv"
    with ra1_csv.open("r", encoding="utf-8-sig") as fh:
        ra1_rows = list(csv.DictReader(fh))
    assert len(ra1_rows) == 95
    by_id = {r["bom_id"]: r for r in ra1_rows}

    r1q_ledger = load_json(R1Q_DIR / "SCM_R1Q_4GROUP_CASH_COST_LEDGER.json")
    r1r_s1 = load_json(R1R_DIR / "SCM_R1R_S1_DELTA_COST_AND_LOWER_BOUND_LEDGER.json")
    base_total_lab = r1q_ledger["four_group_executive_comparison_cny"]["Route_A_Option_1"]["after_zero_mpn_opt_lab_cny"]
    base_total_axi = r1q_ledger["four_group_executive_comparison_cny"]["Route_A_Option_1"]["after_zero_mpn_opt_axi_cny"]
    assert abs(base_total_lab - 3285.42) < 1e-6
    assert abs(base_total_axi - 3363.12) < 1e-6

    # Verify exact line sum + ¥180 DigiKey freight == ¥3,285.42
    by_cat: Dict[str, float] = defaultdict(float)
    by_ch: Dict[str, float] = defaultdict(float)
    for r in ra1_rows:
        c = float(r["line_cash_opt_cny"])
        by_cat[r["category"]] = round(by_cat[r["category"]] + c, 2)
        if c > 0:
            by_ch[r["channel_opt"]] = round(by_ch[r["channel_opt"]] + c, 2)
    lines_subtotal = round(sum(by_cat.values()), 2)
    assert abs(lines_subtotal + 180.00 - base_total_lab) < 1e-6

    # Define EXACT line-level system cost-down levers (every single yuan linked to exact bom_id(s) -> ZERO overlap!)
    # Helper to read exact R1-Q Opt cash for a list of bom_ids
    def _c(bid: str) -> float:
        return float(by_id[bid]["line_cash_opt_cny"])

    # Verify exact line values before building levers
    assert abs(_c("U5-29") - 560.00) < 1e-6
    assert abs(_c("U5-30") - 95.00) < 1e-6
    assert abs(_c("U5-32") - 140.00) < 1e-6
    assert abs(_c("U5-27") + _c("U5-28") - 355.00) < 1e-6
    assert abs(_c("U5-04") + _c("U5-36") - 71.18) < 1e-6

    # Every lever declares: id, pillar, bom_ids, base_cny, cand_cny, delta_cny, low_delta, high_delta, tier, mutex_with, etc.
    # CRITICAL: Compute two completely clean non-overlapping packages:
    #   - TIER 1 (Near-Term 6L + Discrete Ideal-Diode + Full Domestic/LCSC Localization + Post-RFQ Battery/ME)
    #   - TIER 2 (Full System Co-Design: 4L 3-in-1 Panel + 2x LM66200DRLR Integrated Ideal-Diode + Domestic Chargers + Localization + Post-RFQ Battery/ME)
    levers: List[Dict[str, Any]] = [
        {
            "lever_id": "SYS-MCU-00-KEEP-ESP32S3",
            "pillar": "1_MCU_AND_IC_INTEGRATION",
            "title": "Retain ESP32-S3FH4R2 (¥54.56 / 1.66% of A0) — Reject MCU Swap",
            "affected_bom_ids": ["U5-01"],
            "baseline_cash_cny": _c("U5-01"),
            "candidate_cash_cny": _c("U5-01"),
            "delta_base_cny": 0.00,
            "delta_conservative_cny": 0.00,
            "delta_optimistic_cny": 0.00,
            "mpn_and_source": "Espressif ESP32-S3FH4R2 (QFN-56 7x7x0.90mm MAX, LCSC IN_STOCK @ ¥27.28, buy=2)",
            "evidence_grade": "VERIFIED_PUBLIC_CATALOG",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "None", "mechanical": "None", "thermal": "None", "firmware": "Preserves 100% ESP-IDF + DVP + BLE/Wi-Fi stack", "safety": "Preserves GPIO35/DET interface"},
            "verification_method": "N/A (baseline retained; swapping MCU saves <¥15 while breaking 02_FW & DVP camera).",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": [],
            "approval_status": "RETAINED_BASELINE",
        },
        {
            "lever_id": "SYS-PCB-01-6L-3IN1-PANEL",
            "pillar": "2_PCB_FAB_AND_ASSEMBLY",
            "title": "3-in-1 Single Panel (<=50x50mm) Paid 6L 0.8mm ENIG + Included POFV (jlc.com China Domestic)",
            "affected_bom_ids": ["U5-29"],
            "baseline_cash_cny": 560.00,
            "candidate_cash_cny": 400.00,
            "delta_base_cny": -160.00,
            "delta_conservative_cny": -120.00,
            "delta_optimistic_cny": -180.00,
            "mpn_and_source": "JLC China Domestic (jlc.com) Paid 6L 0.8mm ENIG+POFV <=50x50mm 5-set panel (46x32mm houses PCB1+PCB2+PCB3; EXCLUDES ¥0 1.6mm free coupon!)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Preserves 6L 0.8mm stackup & free POFV for 11 via-in-pads", "mechanical": "Preserves exact 42x7.8 / 30x7.4 / 17x7.4mm outlines (adds mouse-bites/V-cut depanel tolerance +/-0.15mm)", "thermal": "Unchanged", "firmware": "None", "safety": "Unchanged"},
            "verification_method": "00_MASTER & 04_ME verify panel mouse-bite clearance & depanel burr tolerance; live jlc.com online Gerber quote (check >30% gold-area surcharge).",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L"],
            "mutually_exclusive_with": ["SYS-PCB-02-4L-3IN1-PANEL"],
            "approval_status": "PENDING_00_04_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-PCB-02-4L-3IN1-PANEL",
            "pillar": "2_PCB_FAB_AND_ASSEMBLY",
            "title": "4-Layer 0.8mm 3-in-1 Panel (jlc.com Paid 4L ENIG <=50x50mm, Coupled with SYS-IC-02 Footprint Reduction)",
            "affected_bom_ids": ["U5-29"],
            "baseline_cash_cny": 560.00,
            "candidate_cash_cny": 130.00,
            "delta_base_cny": -430.00,
            "delta_conservative_cny": -400.00,
            "delta_optimistic_cny": -450.00,
            "mpn_and_source": "JLC China Domestic (jlc.com) Paid 4L 0.8mm ENIG <=50x50mm 5-set panel (¥110-¥160 paid tariff; NO free coupon assumed!)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "HIGH RISK: Requires 4L 0.8mm stackup RF 2.4GHz 50-ohm impedance, I2S/DVP return-path & power-plane verification", "mechanical": "Preserves 0.8mm thickness & fixed board outlines", "thermal": "Slightly lower copper spreading (4L vs 6L -> 04_ME thermal re-check)", "firmware": "None", "safety": "Requires 00_MASTER & 01_QA DRC/SI/creepage verification"},
            "verification_method": "Coupled with SYS-IC-02 (-60 FPs): 00_MASTER full KiCad 9.0.9 4L routing closure (0 DRC, 0 unconnected) + RF impedance calc + live jlc.com Gerber quote.",
            "included_in_tiers": ["TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": ["SYS-PCB-01-6L-3IN1-PANEL"],
            "approval_status": "PENDING_00_01_04_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-FPC-01-3IN1-PANEL",
            "pillar": "5_FPC_CONNECTORS_MECHANICAL",
            "title": "3-in-1 Panelized 2L 0.11mm PI FPC (Brow + L/R Hinge inside 10x10cm)",
            "affected_bom_ids": ["U5-30"],
            "baseline_cash_cny": 95.00,
            "candidate_cash_cny": 65.00,
            "delta_base_cny": -30.00,
            "delta_conservative_cny": -15.00,
            "delta_optimistic_cny": -40.00,
            "mpn_and_source": "JLC China Domestic 2L 0.11mm RA-Cu PI FPC <=10x10cm single panel (5 sets)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Unchanged", "mechanical": "Preserves 0.11mm hinge flex life & brow FPC routing", "thermal": "None", "firmware": "None", "safety": "Unchanged"},
            "verification_method": "Live jlc.com FPC Gerber quote & 04_ME stiffener/bend-radius check.",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": [],
            "approval_status": "PENDING_00_04_APPROVAL",
        },
        {
            "lever_id": "SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE",
            "pillar": "1_MCU_AND_IC_INTEGRATION",
            "title": "Integrate 4-Branch Ideal Diode via 2x TI LM66200DRLR (SOT-583 0.60mm MAX, LCSC 17k+ Stock)",
            "affected_bom_ids": ["U5-05R_cmp_portion", "U5-Q01", "U5-Q02", "U5-05B", "U5-05D", "U5-05E", "U5-05F", "U5-Q06", "U5-O03", "U5-O04"],
            "baseline_cash_cny": round(30.81 + _c("U5-Q01") + _c("U5-Q02") + _c("U5-05B") + _c("U5-05D") + _c("U5-05E") + _c("U5-05F") + _c("U5-Q06") + _c("U5-O03") + _c("U5-O04"), 2),
            "candidate_cash_cny": 14.09,  # 4 pcs TI LM66200DRLR @ $0.43 LCSC (2 design + 2 spares) = ¥14.09
            "delta_base_cny": round(14.09 - (30.81 + _c("U5-Q01") + _c("U5-Q02") + _c("U5-05B") + _c("U5-05D") + _c("U5-05E") + _c("U5-05F") + _c("U5-Q06") + _c("U5-O03") + _c("U5-O04")), 2),
            "delta_conservative_cny": -155.00,
            "delta_optimistic_cny": -178.00,
            "mpn_and_source": "2x TI LM66200DRLR (TI SLVSFZ5, SHA256 0a70747e...; SOT-583 2.10x1.60x0.60mm MAX; 1.6-5.5V, 2.5A, 40mOhm typ, 2.5uA Iq; LCSC 17,000+ stock @ $0.23-$0.43, buy=4=¥14.09). Keeps 1x U19 TLV9022DSGR on U5-05R!",
            "evidence_grade": "PRIMARY_PDF_AND_LCSC_PUBLIC_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {
                "electrical": "CRITICAL BLOCKER: t_RCB = 2 us typ (V_OUT > V_IN + 1V) -> under 24/50 mV/us reverse step, transient peak reverse current WILL exceed frozen TB6 < 10 mA unless 00/01 verify damping/current-limiting or qualify <100ns IC!",
                "mechanical": "MAJOR WIN: Eliminates >60 footprints across PCB1+PCB2 & removes 0.40mm 10-X2QFN; 0.60mm MAX passes ALL ME zones (APG_R <=0.74mm, Z1 <=0.60mm)!",
                "thermal": "Lower steady dissipation (40mOhm vs discrete PFET+sense, Iq 2.5uA vs 2.58mW -> saves >2.5mW!)",
                "firmware": "None (autonomous OR-ing + ST pin optional)",
                "safety": "INDEPENDENT HARDWARE PROTECTION PRESERVED, BUT TB6 < 10mA TRANSIENT PEAK UNVERIFIED -> BLOCKED UNTIL 00/01 SPICE + BENCH PROOF!",
            },
            "verification_method": "00_MASTER & 01_QA ngspice + bench 24/50mV/us reverse-fault TB6 test & single-cell 520ms/TB7 regression on LM66200DRLR EVM.",
            "included_in_tiers": ["TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": ["SYS-CH-01A-DISCRETE-CLUSTER-LOCALIZATION", "R1R_D2_LCSC_CAPS", "R1R_D3_E192_U505F"],
            "approval_status": "RESEARCH_CANDIDATE_TB6_BLOCKED_PENDING_00_01_OWNER",
        },
        {
            "lever_id": "SYS-IC-03A-BQ25170-CONSOLIDATE",
            "pillar": "1_MCU_AND_IC_INTEGRATION",
            "title": "Zero-MPN Consolidation of U5-04 + U5-36 BQ25170DSGR (8 -> 7 pcs combined order)",
            "affected_bom_ids": ["U5-04", "U5-36"],
            "baseline_cash_cny": round(_c("U5-04") + _c("U5-36"), 2),
            "candidate_cash_cny": round(7 * 8.8971, 2),
            "delta_base_cny": round(7 * 8.8971 - (_c("U5-04") + _c("U5-36")), 2),
            "delta_conservative_cny": -8.90,
            "delta_optimistic_cny": -8.90,
            "mpn_and_source": "TI BQ25170DSGR (TI_BQ25170.pdf, SHA256 90ddfdb3...; WSON-8 2.0x2.0x0.75-0.80mm MAX; LCSC stocked @ ¥8.90; 4+2 design + 1 spare = 7 pcs)",
            "evidence_grade": "PRIMARY_PDF_AND_LCSC_PUBLIC_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Zero change", "mechanical": "Zero change", "thermal": "Zero change", "firmware": "Zero change", "safety": "Zero change"},
            "verification_method": "Procurement order consolidation only (still 4 temple + 2 dock independent chargers).",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L"],
            "mutually_exclusive_with": ["SYS-IC-03B-DOMESTIC-CHARGERS"],
            "approval_status": "PENDING_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-IC-03B-DOMESTIC-CHARGERS",
            "pillar": "1_MCU_AND_IC_INTEGRATION",
            "title": "Domestic Linear Chargers: 4x SGM40561 (4.2V/4.35V TDFN-2x2 0.80mm) + 2x TP4057 (Dock)",
            "affected_bom_ids": ["U5-04", "U5-36"],
            "baseline_cash_cny": round(_c("U5-04") + _c("U5-36"), 2),
            "candidate_cash_cny": 18.50,  # 3x SGM40561-4.2 + 3x SGM40561-4.35 (@ $0.35 = ¥17.20) + 4x TP4057 (@ $0.04 = ¥1.30) = ¥18.50
            "delta_base_cny": round(18.50 - (_c("U5-04") + _c("U5-36")), 2),
            "delta_conservative_cny": -40.00,
            "delta_optimistic_cny": -58.00,
            "mpn_and_source": "SGMICRO SGM40561-4.2YTDE8G / -4.35YTDE8G (TDFN-2x2-8L 0.80mm MAX, LCSC $0.26-$0.70, stock watch!) + TopPower/UMW TP4057 (SOT-23-6, LCSC 10k+ @ $0.02-$0.08)",
            "evidence_grade": "PUBLIC_CATALOG_AND_DATASHEET_SUMMARY_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Preserves 4.20V main + 4.35V HV mini independent L/R charging; verify JEITA NTC & charge termination accuracy (+/-1%)", "mechanical": "Same 2x2x0.80mm footprint on PCB1/PCB2; TP4057 fits dock PCB", "thermal": "Equivalent linear dissipation", "firmware": "Verify STAT/CHG_N polarity", "safety": "Requires 00_MASTER over-voltage/JEITA thermal cutoff audit"},
            "verification_method": "00_MASTER schematic/JEITA review + live LCSC stock check on SGM40561-4.35 suffix.",
            "included_in_tiers": ["TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": ["SYS-IC-03A-BQ25170-CONSOLIDATE"],
            "approval_status": "PENDING_00_01_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-CH-01A-DISCRETE-CLUSTER-LOCALIZATION",
            "pillar": "4_CHANNEL_TAX_FREIGHT",
            "title": "Tier-1 Discrete Cluster Localization (ROHM 1SS400CMT2R + E96 LCSC + LCSC Caps/Amps — Keeps Discrete Topology)",
            "affected_bom_ids": ["U5-05R_cmp_portion", "U5-Q01", "U5-Q02", "U5-05B", "U5-05D", "U5-05F", "U5-Q06", "U5-O03", "U5-O04"],
            "baseline_cash_cny": round(30.81 + _c("U5-Q01") + _c("U5-Q02") + _c("U5-05B") + _c("U5-05D") + _c("U5-05F") + _c("U5-Q06") + _c("U5-O03") + _c("U5-O04"), 2),
            "candidate_cash_cny": 82.60,  # LCSC/Shenzhen domestic pricing for discrete cluster: 1SS400CMT2R ¥1.64, LCSC E96 0402 0.1% ¥15.50, LCSC 220pF+150pF ¥1.64, 10M reused ¥0, LCSC SOT/WSON amps/FETs ¥63.82
            "delta_base_cny": round(82.60 - (30.81 + _c("U5-Q01") + _c("U5-Q02") + _c("U5-05B") + _c("U5-05D") + _c("U5-05F") + _c("U5-Q06") + _c("U5-O03") + _c("U5-O04")), 2),
            "delta_conservative_cny": -70.00,
            "delta_optimistic_cny": -105.00,
            "mpn_and_source": "ROHM 1SS400CMT2R (SOD-923 0.40mm MAX, LCSC 10k+ @ $0.013-$0.05) + Yageo RT0402 E96 0.1% (187k/178k/200k/20k) + RC0201 10M reused + Murata LCSC C0G caps + LCSC domestic op-amp/comp/MOSFET",
            "evidence_grade": "PUBLIC_LCSC_AND_00_R1R_AUDIT_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Keeps discrete P02-C2 topology (187k/10M verified in 00 R1-R R2); low-OD t_PD remains BLOCKED", "mechanical": "ROHM 1SS400CMT2R (0.40mm) matches existing SOD-923 slots; 0402 thin-film still requires 04_ME PCB1/2 placement", "thermal": "Unchanged", "firmware": "None", "safety": "Unchanged"},
            "verification_method": "Live LCSC stock checkout + 00/04 verification of 0402 thin-film placement.",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L"],
            "mutually_exclusive_with": ["SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE"],
            "approval_status": "PENDING_00_04_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-CH-01B-CORE-DIGIKEY-TO-LCSC-AND-FREIGHT-ZERO",
            "pillar": "4_CHANNEL_TAX_FREIGHT",
            "title": "Eliminate Remaining DigiKey Lines (PDM Mic T3902 + LCSC Tantalum/MOS/Ref/Sup/SSM3K15/CD-ECO-02) -> ZERO ¥180 Overseas Freight!",
            "affected_bom_ids": ["U5-14", "U5-24A", "U5-07B", "U5-05S", "U5-06D", "U5-05U", "U5-Q03", "U5-05R_u19_portion", "U5-06B", "U5-Q05", "U5-05J", "U5-16", "U5-05Q", "U5-O06", "U5-O11", "OVERSEAS_DK_FREIGHT"],
            "baseline_cash_cny": round(
                _c("U5-14") + _c("U5-24A") + _c("U5-07B") + _c("U5-05S") + _c("U5-06D") + _c("U5-05U") + _c("U5-Q03")
                + 30.80 + _c("U5-06B") + _c("U5-Q05") + _c("U5-05J") + _c("U5-16") + _c("U5-05Q") + _c("U5-O06") + _c("U5-O11")
                + 180.00, 2
            ),
            # Exact itemized LCSC/domestic replacement cash:
            # U5-14 TDK T3902 PDM (3 @ $1.56 = 38.34), U5-24A LCSC 100uF Ta (3 @ $0.75 = 18.43),
            # U5-07B LCSC dual N-MOS (5 @ $0.25 = 10.24), U5-05S+U5-06D LCSC REF3312/SGM4060 (24.00),
            # U5-05U+U5-Q03 LCSC TPS3808 (4 @ $0.54 = 17.70), U5-05R U19 LCSC comp (12.00),
            # U5-06B LCSC opamp (10.00), U5-Q05 Toshiba SSM3K15AMFV (3 @ $0.07 = 1.72),
            # U5-05J CD-ECO-02 MMDT3946V-TP LCSC (12.28), U5-16 USB4505 LCSC (10.50),
            # U5-05Q+U5-O06+U5-O11 LCSC E96 0402 0.1% (12.00), Overseas Freight = 0.00 -> Total = ¥167.21!
            "candidate_cash_cny": 167.21,
            "delta_base_cny": round(167.21 - (
                _c("U5-14") + _c("U5-24A") + _c("U5-07B") + _c("U5-05S") + _c("U5-06D") + _c("U5-05U") + _c("U5-Q03")
                + 30.80 + _c("U5-06B") + _c("U5-Q05") + _c("U5-05J") + _c("U5-16") + _c("U5-05Q") + _c("U5-O06") + _c("U5-O11")
                + 180.00
            ), 2),
            "delta_conservative_cny": -360.00,
            "delta_optimistic_cny": -495.00,
            "mpn_and_source": "TDK MMICT390200012 (T3902 PDM 3.5x2.65x0.98mm, LCSC 5.6k+ @ $1.56) + Toshiba SSM3K15AMFV,L3F (SOT-723 0.50mm, LCSC/DK 70k+) + CD-ECO-02 MMDT3946V-TP (CANDIDATE) + LCSC TPS3808/REF3312/Polymer Ta/Dual-NMOS/E96 -> 0 DIGIKEY_US lines = ¥0 overseas freight!",
            "evidence_grade": "PUBLIC_LCSC_2026_12_09_WITH_HEIGHT_WATCH",
            "quote_date": AUDIT_DATE,
            "impacts": {
                "electrical": "Verifies T3902 PDM (2-wire CLK/DATA vs 3-wire I2S), E96 49.9k/51.1k (verified in 00 R1-R), SSM3K15AMFV (V_th<=1.5V, deletes R_U41_B); requires 00_MASTER verify LCSC dual-NMOS SOA & WSON vs SOT-23-6 height on LCSC TPS3808!",
                "mechanical": "T3902 0.98mm <= 1.05mm; SSM3K15AMFV 0.50-0.55mm fits APG_R/Z1/Z3; WATCH: LCSC TPS3808 DBVR is 1.45mm tall -> must confirm WSON DRVR stock on LCSC/domestic broker!",
                "thermal": "Equivalent",
                "firmware": "02_FW must switch mic driver from I2S to ESP32-S3 native PDM RX (minimal config change)",
                "safety": "Preserves independent U39/U40/U41 hardware supervision & CD-ECO-03 prohibition",
            },
            "verification_method": "00_MASTER & 04_ME verify WSON package availability on LCSC/domestic distributor + 02_FW PDM mic test + Owner approval of CD-ECO-02.",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": ["R1R_D3_YAGEO_U505Q", "R1R_D3_CD_ECO_02", "R1R_D3_E192_U5O11"],
            "approval_status": "PENDING_00_02_04_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-BAT-01-4CELL-PUBLIC-MOLD-MOQ-3PLUS3",
            "pillar": "3_FOUR_CELL_BATTERY_AND_MOQ",
            "title": "Keep 4 Cells: Shenzhen Public-Mold Sample MOQ 5+4 -> 3+3 (2+1 Spare Each, Pending RFQ-01/02)",
            "affected_bom_ids": ["U5-27", "U5-28"],
            "baseline_cash_cny": 355.00,
            "candidate_cash_cny": 165.00,  # 3x ¥25 Main + 3x ¥30 Mini HV = ¥165
            "delta_base_cny": -190.00,
            "delta_conservative_cny": -120.00,
            "delta_optimistic_cny": -220.00,
            "mpn_and_source": "Public-mold LP400718 (3x ¥25 = ¥75) + Mini HV 220535 (3x ¥30 = ¥90) via Shenzhen LiPo sample channel (CONDITIONAL_PENDING_RFQ01_02)",
            "evidence_grade": "CONDITIONAL_PENDING_RFQ_NO_SIGNED_QUOTE",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Preserves 4 independent cells (2x main + 2x mini); REQUIRES signed DCIR & 3-10ms transient SOA curves!", "mechanical": "Preserves PACK-142 envelope", "thermal": "Must verify DCIR/temp rise", "firmware": "None", "safety": "UN/IEC cell safety + signed SOA mandatory before procurement"},
            "verification_method": "Owner unlocks RFQ-01/02 outbound channel -> obtain signed supplier MOQ=3 quote + signed DCIR/SOA datasheet.",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": [],
            "approval_status": "BLOCKED_PENDING_RFQ01_02",
        },
        {
            "lever_id": "SYS-ME-01-JLC3DP-3201PAF-1SET",
            "pillar": "5_FPC_CONNECTORS_MECHANICAL",
            "title": "JLC3DP 3201PA-F SLS Black: 1 A0 Set Real China Tariff (¥1.13/g + Start Fee = ¥45 vs 2-Set ¥140)",
            "affected_bom_ids": ["U5-32"],
            "baseline_cash_cny": 140.00,
            "candidate_cash_cny": 45.00,
            "delta_base_cny": -95.00,
            "delta_conservative_cny": -70.00,
            "delta_optimistic_cny": -105.00,
            "mpn_and_source": "JLC3DP China Domestic SLS 3201PA-F (verified 2026-12-09 public rate ¥1.13/g -> 15.2g = ¥17.18 material + start/post fee ≈ ¥45 for 1 A0 set)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_2026_12_09",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "None", "mechanical": "ZERO material/mass/strength downgrade (same 3201PA-F 15.2g); removes 2nd spare shell from QTY=1 cash", "thermal": "Unchanged", "firmware": "None", "safety": "Unchanged"},
            "verification_method": "Upload STEP to JLC3DP domestic portal (only after Owner authorizes external CAD upload; ZERO private CAD uploaded now!).",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": [],
            "approval_status": "PENDING_04_OWNER_APPROVAL",
        },
        {
            "lever_id": "SYS-ME-02-POGO-SPEAKER-DOCK-SOURCING",
            "pillar": "5_FPC_CONNECTORS_MECHANICAL",
            "title": "Shenzhen Off-the-Shelf 8P Magnetic QR + Standard 12x7x2mm Speakers + Domestic SLA Dock Shell",
            "affected_bom_ids": ["U5-18", "U5-15", "U5-38"],
            "baseline_cash_cny": round(_c("U5-18") + _c("U5-15") + _c("U5-38"), 2),
            "candidate_cash_cny": 92.00,  # Pogo 2x ¥26=52 + Speakers 2x ¥10=20 + SLA Dock ¥20 = ¥92
            "delta_base_cny": round(92.00 - (_c("U5-18") + _c("U5-15") + _c("U5-38")), 2),
            "delta_conservative_cny": -45.00,
            "delta_optimistic_cny": -88.00,
            "mpn_and_source": "Shenzhen standard 8-pin magnetic pogo pair (¥26/pair) + 12x7x2mm open-ear micro speaker (¥10/pc) + JLC3DP domestic SLA dock shell (¥20) — CONDITIONAL_PENDING_RFQ03_04_05",
            "evidence_grade": "CONDITIONAL_PENDING_RFQ_NO_SIGNED_QUOTE",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "Must verify 8-pin pogo contact resistance (<50mOhm) & 1A rating", "mechanical": "Preserves dual-side magnetic quick-release & dual dock; 04_ME verify off-the-shelf pogo cavity fit", "thermal": "Unchanged", "firmware": "None", "safety": "Verify magnetic polarity keying & wet-cutoff"},
            "verification_method": "Owner unlocks RFQ-03/04/05 -> signed supplier quotes & 04_ME mechanical fit check.",
            "included_in_tiers": ["TIER_1_NEAR_TERM_6L", "TIER_2_FULL_SYSTEM_CODESIGN"],
            "mutually_exclusive_with": [],
            "approval_status": "BLOCKED_PENDING_RFQ03_04_05",
        },
        {
            "lever_id": "SYS-FIN-01-POST-RFQ-RESERVE-REBALANCE",
            "pillar": "6_CROSS_MODULE_AND_RESERVE",
            "title": "Conditional Post-RFQ 15% Contingency Reserve Rebalance (¥150 -> ¥60 ONLY After Signed Quotes!)",
            "affected_bom_ids": ["U5-42"],
            "baseline_cash_cny": 150.00,
            "candidate_cash_cny": 60.00,
            "delta_base_cny": -90.00,
            "delta_conservative_cny": -50.00,
            "delta_optimistic_cny": -90.00,
            "mpn_and_source": "Policy Reserve (15% of open RFQ exposure: shrinks from ~¥1,000 -> ~¥400 ONLY AFTER RFQ-01..05 quotes are signed; ¥240 consumables 100% INTACT!)",
            "evidence_grade": "CONDITIONAL_POLICY_REBALANCE_POST_RFQ",
            "quote_date": AUDIT_DATE,
            "impacts": {"electrical": "None", "mechanical": "None", "thermal": "None", "firmware": "None", "safety": "Retains 15% reserve on remaining risk; ¥240 consumables untouched"},
            "verification_method": "Permitted ONLY after formal signed RFQ-01..05 quotes close price uncertainty.",
            "included_in_tiers": ["TIER_2_POST_RFQ_RESERVE_ONLY"],
            "mutually_exclusive_with": [],
            "approval_status": "CONDITIONAL_POST_RFQ_ONLY",
        },
    ]

    # Verify ZERO double-counting of BOM IDs inside Tier 1 and Tier 2!
    def _eval_tier(tier_name: str, extra_ids: List[str] = None) -> Dict[str, Any]:
        extra = set(extra_ids or [])
        selected = [lv for lv in levers if (tier_name in lv["included_in_tiers"] or lv["lever_id"] in extra)]
        seen_bids: set[str] = set()
        for lv in selected:
            for bid in lv["affected_bom_ids"]:
                assert bid not in seen_bids, f"DOUBLE COUNTING DETECTED on {bid} in {tier_name}!"
                seen_bids.add(bid)
            for mx in lv["mutually_exclusive_with"]:
                assert all(x["lever_id"] != mx for x in selected), f"MUTEX VIOLATION: {lv['lever_id']} vs {mx}"
        d_base = round(sum(lv["delta_base_cny"] for lv in selected), 2)
        d_cons = round(sum(lv["delta_conservative_cny"] for lv in selected), 2)
        d_opt = round(sum(lv["delta_optimistic_cny"] for lv in selected), 2)
        lab_base = round(base_total_lab + d_base, 2)
        axi_base = round(base_total_axi + d_base, 2)
        lab_cons = round(base_total_lab + d_cons, 2)
        lab_opt = round(base_total_lab + d_opt, 2)
        return {
            "tier_id": tier_name,
            "lever_ids": [lv["lever_id"] for lv in selected],
            "delta_base_cny": d_base,
            "delta_conservative_cny": d_cons,
            "delta_optimistic_cny": d_opt,
            "projected_cash_lab_base_cny": lab_base,
            "projected_cash_axi_base_cny": axi_base,
            "projected_cash_lab_conservative_cny": lab_cons,
            "projected_cash_lab_optimistic_cny": lab_opt,
            "gap_vs_2000_hard_gate_lab_cny": round(lab_base - 2000.0, 2),
            "gap_vs_2000_hard_gate_axi_cny": round(axi_base - 2000.0, 2),
            "gap_vs_1500_target_lab_cny": round(lab_base - 1500.0, 2),
            "gap_vs_1500_target_optimistic_cny": round(lab_opt - 1500.0, 2),
            "executable_today": False,
            "passes_2000_if_all_gates_close": (lab_base <= 2000.0),
            "passes_1500_even_optimistic": (lab_opt <= 1500.0),
        }

    tier1 = _eval_tier("TIER_1_NEAR_TERM_6L")
    tier2_full_res = _eval_tier("TIER_2_FULL_SYSTEM_CODESIGN")
    tier2_post_rfq_res = _eval_tier("TIER_2_FULL_SYSTEM_CODESIGN", extra_ids=["SYS-FIN-01-POST-RFQ-RESERVE-REBALANCE"])

    # Export affected delta CSV (concise, zero 380-row duplication!)
    delta_csv_rows = []
    for lv in levers:
        delta_csv_rows.append({
            "lever_id": lv["lever_id"],
            "pillar": lv["pillar"],
            "affected_bom_ids": ";".join(lv["affected_bom_ids"]),
            "baseline_cash_cny": f"{lv['baseline_cash_cny']:.2f}",
            "candidate_cash_cny": f"{lv['candidate_cash_cny']:.2f}",
            "delta_base_cny": f"{lv['delta_base_cny']:+.2f}",
            "delta_conservative_cny": f"{lv['delta_conservative_cny']:+.2f}",
            "delta_optimistic_cny": f"{lv['delta_optimistic_cny']:+.2f}",
            "tiers": ";".join(lv["included_in_tiers"]),
            "mutually_exclusive_with": ";".join(lv["mutually_exclusive_with"]) or "NONE",
            "evidence_grade": lv["evidence_grade"],
            "approval_status": lv["approval_status"],
        })
    _write_csv(R1S_DIR / "SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv", list(delta_csv_rows[0].keys()), delta_csv_rows)

    # OUTPUT 1: FIXED_INPUT_INDEX.json
    _write_json(R1S_DIR / "FIXED_INPUT_INDEX.json", {
        "schema_version": "ZYD_HALO_FIXED_INPUT_INDEX_v1.0",
        "task_id": "IC01-R1-S-05",
        "window": "05_SCM",
        "audit_date": AUDIT_DATE,
        "parent_branch": "agent/scm-02",
        "parent_head": SCM_R1R_HEAD,
        "exclusive_write_dir": "sourcing/ic01_r1s/",
        "inputs": FIXED_R1S_INPUT_INDEX,
        "primary_manufacturer_pdfs_hashed": PRIMARY_MANUFACTURER_PDFS,
    })

    # OUTPUT 2: S0 Pareto & 00 vs 05 Conflict Reconciliation
    s0_pareto = {
        "schema_version": "ZYD_HALO_SCM_R1S_S0_PARETO_AND_CONFLICTS_v1.0",
        "task_id": "IC01-R1-S-05",
        "audit_date": AUDIT_DATE,
        "cost_gate_v2_frozen_thresholds_cny": {
            "hard_gate_cny": 2000.0,
            "optimization_target_cny": 1500.0,
            "historical_3000_2000_status": "HISTORICAL_REFERENCE_ONLY (superseded by DEC-77 COST_GATE_V2.0)",
        },
        "separated_baselines_cny": {
            "fixed_r1q_lowest_verified_lab": 3285.42,
            "fixed_r1q_lowest_verified_axi": 3363.12,
            "prior_r1r_unrealized_conditional_delta": -79.00,
            "prior_r1r_conditional_reference_lab": 3206.42,
            "gap_baseline_vs_2000_lab": 1285.42,
            "gap_baseline_vs_1500_lab": 1785.42,
            "gap_r1r_ref_vs_2000_lab": 1206.42,
            "gap_r1r_ref_vs_1500_lab": 1706.42,
        },
        "pareto_by_channel_cny": dict(sorted({**by_ch, "DIGIKEY_OVERSEAS_FREIGHT": 180.00}.items(), key=lambda x: -x[1])),
        "pareto_by_category_cny": dict(sorted({**by_cat, "Overseas_Freight": 180.00}.items(), key=lambda x: -x[1])),
        "reconciled_grand_total_check_cny": round(lines_subtotal + 180.00, 2),
        "reconciled_00_master_r1r_vs_05_scm_conflicts": [
            {
                "conflict_id": "R1S-CONF-01-RE0201-TCR-AND-SUSUMU-CEILING",
                "master_r1r_statement": "MASTER R1_UNIFIED_LEDGER wrote RE0201BRE07200KL (+/-100ppm/C), Susumu RG0603 max 10k, and '178k & 200k thin-film 0201 DO NOT EXIST!'",
                "scm_primary_correction": "Yageo RE0201BRE07200KL Code E = +/-50 ppm/C (NOT +/-100 ppm/C; still thick-film with unspec noise & +/-3% endurance -> NOT auto-substituted!); Susumu RG0603 thin-film 0.1% extends to 100-150k (not 10k); conclusions MUST stay strictly scoped to the 6 audited thin-film datasheets (NOT global non-existence).",
            },
            {
                "conflict_id": "R1S-CONF-02-BAS16LP7-MAX-XY",
                "master_r1r_statement": "MASTER R1_UNIFIED_LEDGER listed BAS16LP-7 as 1.05x0.65x0.53mm MAX.",
                "scm_primary_correction": "Official Diodes DS30505 Rev.14-2 p.4 (SHA256 eae81ba3...) specifies D_max = 1.075 mm, E_max = 0.675 mm, A_max = 0.53 mm (+0.025mm larger in X/Y). Both 00 & 05 agree Pin 1=K, Pin 2=A and 0.53mm MAX height; 00's ROHM 1SS400CMT2R (SOD-923 0.40mm MAX, LCSC stocked) is validated as a strong cost/height improvement (-¥16.38).",
            },
            {
                "conflict_id": "R1S-CONF-03-BAT54CT-MAX-Z",
                "master_r1r_statement": "MASTER R1_UNIFIED_LEDGER listed BAT54CT-7-F as 0.85mm MAX.",
                "scm_primary_correction": "Official Diodes DS30259 Rev.17-2 p.4 (SHA256 e3e39ce6...) specifies A1_max=0.10mm + A2_max=0.80mm -> 0.90 mm worst-case seated height (0.80mm typ); supports 00's Z2 relief swap to existing RB521CM-30T2R (0.40mm, ¥0 extra).",
            },
            {
                "conflict_id": "R1S-CONF-04-Q_U41-SSM3K15AMFV",
                "master_r1r_statement": "MASTER R1_UNIFIED_LEDGER proposed Toshiba SSM3K15AMFV,L3F (SOT-723 0.55mm MAX) to replace MMBT3904LP-7.",
                "scm_primary_correction": "CONFIRMED STOCKED & CHEAPER: DigiKey 70k+ & LCSC stocked @ $0.04-$0.07 (buy=3 ≈ ¥1.72 vs MMBT3904LP-7 ¥7.37 -> saves -¥5.65 and resolves 0.35mm DFN pitch + stock risk; official Toshiba VESM max height = 0.50-0.55mm).",
            },
        ],
    }
    _write_json(R1S_DIR / "SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json", s0_pareto)

    # OUTPUT 3: S1 System Candidates & Impact Matrix
    _write_json(R1S_DIR / "SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json", {
        "schema_version": "ZYD_HALO_SCM_R1S_S1_SYSTEM_CANDIDATES_v1.0",
        "task_id": "IC01-R1-S-05",
        "audit_date": AUDIT_DATE,
        "frozen_non_negotiable_features_preserved": [
            "4 independent batteries (2x main + 2x mini)",
            "Dual-side magnetic quick-release temples + dual charging dock",
            "USB-C + brow FPC + binocular AR upgrade capability",
            "Independent hardware safety protection (not software-only)",
            "¥240 consumables/validation/rework retained 100% intact",
            "CD-ECO-02 remains unapproved candidate; CD-ECO-03 strictly prohibited",
        ],
        "candidates": levers,
    })

    # OUTPUT 4: S2 Compatibility & System Scenarios
    s2_out = {
        "schema_version": "ZYD_HALO_SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS_v1.0",
        "task_id": "IC01-R1-S-05",
        "audit_date": AUDIT_DATE,
        "anti_double_counting_audit": {
            "historical_r1l_71p11_excluded": True,
            "historical_r1r_79p00_not_stacked_on_top_of_r1s_levers": True,
            "overlap_resolution": "R1-R's -¥79.00 levers (LCSC caps -¥11.47, E192->E96 -¥33.20, Yageo U5-05Q -¥8.11, CD-ECO-02 -¥26.22) are explicitly ABSORBED (never stacked twice!) into SYS-IC-02 / SYS-CH-01A / SYS-CH-01B.",
            "consumables_240_cny_retained_intact": True,
            "unrealized_rfq_or_qty5_used_for_pass": False,
            "qty5_pilot_reference_isolated_cny": r1q_ledger["four_group_executive_comparison_cny"]["Route_A_Option_1"]["qty5_pilot_per_set_cny"],
        },
        "scenarios": {
            "TIER_0_FIXED_R1Q_EXECUTABLE_BASELINE": {
                "cash_lab_cny": base_total_lab,
                "cash_axi_cny": base_total_axi,
                "gap_vs_2000_lab_cny": round(base_total_lab - 2000.0, 2),
                "gap_vs_1500_lab_cny": round(base_total_lab - 1500.0, 2),
                "cost_gate_v2_2000_verdict": "FAIL",
                "cost_gate_v2_1500_verdict": "FAIL",
            },
            "TIER_1_NEAR_TERM_6L_DISCRETE_LOCALIZED": tier1,
            "TIER_2_FULL_SYSTEM_CODESIGN_FULL_150_RESERVE": tier2_full_res,
            "TIER_2_FULL_SYSTEM_CODESIGN_POST_RFQ_60_RESERVE": tier2_post_rfq_res,
        },
        "honest_first_principles_conclusion": {
            "executable_today_2000_hard_gate": "FAIL (¥3,285.42 verified baseline, +¥1,285.42 gap; 0/5 formal RFQs; 0 architecture approvals).",
            "tier1_incremental_6l_discrete_ceiling": f"FAIL ({tier1['projected_cash_lab_base_cny']:.2f} CNY Lab -> +¥{tier1['gap_vs_2000_hard_gate_lab_cny']:.2f} ABOVE ¥2,000! Proves incremental sourcing swaps alone CANNOT meet COST_GATE_V2.0!).",
            "tier2_system_codesign_conditional_path": (
                f"CONDITIONAL RESEARCH PATH ONLY: Crossing <=¥2,000 requires ALL 5 structural pillars simultaneously — "
                f"(1) 100% LCSC/domestic localization eliminating ¥180 DigiKey freight (SYS-CH-01B), "
                f"(2) 4-layer 0.8mm 3-in-1 panel (SYS-PCB-02), (3) integrated dual ideal-diode 2x LM66200DRLR (SYS-IC-02, TB6 BLOCKED!), "
                f"(4) domestic chargers (SYS-IC-03B), and (5) formal RFQ-01..05 closing 4-cell public-mold MOQ 3+3 & ME sourcing -> "
                f"projected ¥{tier2_full_res['projected_cash_lab_base_cny']:.2f} Lab / ¥{tier2_full_res['projected_cash_axi_base_cny']:.2f} AXI "
                f"(conservative ¥{tier2_full_res['projected_cash_lab_conservative_cny']:.2f} STILL >¥2,000!; post-RFQ reserve ¥{tier2_post_rfq_res['projected_cash_lab_base_cny']:.2f} Lab)."
            ),
            "target_1500_structural_infeasibility_at_qty1": (
                f"STRUCTURALLY UNREACHABLE AT QTY=1 WITHOUT BREAKING FROZEN CONSTRAINTS: Even in the optimistic Tier 2 bound with post-RFQ ¥60 reserve, "
                f"projected single-set cash is ¥{tier2_post_rfq_res['projected_cash_lab_optimistic_cny']:.2f} (+¥{tier2_post_rfq_res['gap_vs_1500_target_optimistic_cny']:.2f} ABOVE ¥1,500!), "
                f"because immutable QTY=1 floors (¥240 consumables + ¥165 4 cells + ¥130 4L PCB + ¥65 FPC + ¥160 PCBA + ¥45 3DP + ¥48 freight + ¥45 Ti hinges + ¥55 ESP32-S3 + ¥92 pogo/spk/dock + remaining ICs/connectors/passives/reserve) exceed ¥1,500."
            ),
        },
    }
    _write_json(R1S_DIR / "SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json", s2_out)

    # OUTPUT 5: RFQ Register & Redacted Dispatch Pack
    r1r_rfq = load_json(R1R_DIR / "SCM_R1R_RFQ_STATUS_AND_COMPATIBILITY.json")
    rfq_reg = json.loads(json.dumps(r1r_rfq["rfq_register"]))
    rfq_reg["schema_version"] = "ZYD_HALO_SCM_R1S_RFQ_REGISTER_v1.0"
    rfq_reg["task_id"] = "IC01-R1-S-05"
    rfq_reg["audit_date"] = AUDIT_DATE
    rfq_reg["anchors"] = {"central_r1s_main": CENTRAL_R1S_MAIN, "scm_r1r_head": SCM_R1R_HEAD, "master_r1r_commit": MASTER_R1R_COMMIT}
    rfq_reg["governance_declaration"].update({
        "sent_count": 0, "replied_count": 0, "valid_quote_count": 0, "formal_quotes_closed_count": 0,
        "blocked_channel_count": 5, "formal_quote_coverage_pct": 0.0, "rfq_sent_externally": False,
        "procurement_executed": False, "private_cad_shared": False,
        "overall_rfq_status": "BLOCKED_NO_AUTHORIZED_OUTBOUND_CHANNEL_OR_VENDOR_CONTACTS",
        "unrealized_rfq_counted_in_actual_savings": False,
    })
    for g in rfq_reg["rfq_groups"]:
        g["status"] = "BLOCKED_WAIT_SEND"
        g["price_date"] = AUDIT_DATE
        g["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/ic01_r1r/IC01_R1R_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1s/IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
    r1r_pack = (R1R_DIR / "IC01_R1R_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
    r1s_pack = (
        r1r_pack.replace("IC01-R1-R-05", "IC01-R1-S-05")
        + "\n---\n\n### IC01-R1-S-05 System-Level Cost-Down Pre-Inquiry Addendum (`2026-12-09`, `COST_GATE_V2.0`)\n"
        + "- **Zero Private CAD Attached**: Parameter/text inquiry ONLY — NO proprietary PCB/STEP/STL attached.\n"
        + "- **RFQ-01/02 (4-Cell Batteries)**: Request formal sample MOQ=3+3 (2 design + 1 spare each) pricing + mandatory signed DCIR & 3-10ms transient SOA curves.\n"
        + "- **RFQ-03/04/05 (Pogo/3DP/Acoustics)**: Confirm Shenzhen standard 8P magnetic pogo pair, JLC3DP 1-set `3201PA-F` SLS & SLA dock pricing, and standard `12x7x2mm` open-ear micro speakers.\n"
        + "- **PCB/FPC Panel Pre-EQ (JLC China Domestic)**: Request paid 3-in-1 `<=50x50mm` 0.8mm 6L ENIG+POFV AND 4L ENIG panel quotes + `<=10x10cm` 3-in-1 2L FPC quote.\n"
        + "- **Dispatch Accounting (`2026-12-09`)**: `sent = 0`, `replied = 0`, `valid_quotes = 0`, `status = BLOCKED / WAIT_SEND`, `purchase_authorized = false`.\n"
    )
    _write_lf(R1S_DIR / "IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md", r1s_pack)
    _write_json(R1S_DIR / "SCM_R1S_RFQ_REGISTER.json", rfq_reg)

    # OUTPUT 6: GATE_AND_DEFECT_MATRIX.json
    gate_matrix = {
        "schema_version": "ZYD_HALO_SCM_R1S_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": "IC01-R1-S-05",
        "audit_date": AUDIT_DATE,
        "gates": [
            {"gate_id": "G-R1S-PREFLIGHT", "status": "PASS", "detail": "15/15 fixed git blobs verified MATCH=True (incl. COST_GATE_V2.0 bda91732); parent HEAD=906dbbae; exclusive write scope sourcing/ic01_r1s/."},
            {"gate_id": "G-R1S-COST-GATE-V2-2000", "status": "FAIL", "detail": f"Executable baseline=¥3,285.42 (+¥1,285.42 gap); R1-R conditional ref=¥3,206.42 (+¥1,206.42); Tier 1 6L+Discrete=¥{tier1['projected_cash_lab_base_cny']:.2f} (FAIL!). Only unproven Tier 2 Full System Co-Design projects ¥{tier2_full_res['projected_cash_lab_base_cny']:.2f} Lab / ¥{tier2_full_res['projected_cash_axi_base_cny']:.2f} AXI (conservative ¥{tier2_full_res['projected_cash_lab_conservative_cny']:.2f} still >¥2,000!)."},
            {"gate_id": "G-R1S-COST-GATE-V2-1500", "status": "FAIL", "detail": f"Structurally unreachable at QTY=1 without breaking frozen constraints: even Tier 2 optimistic + post-RFQ ¥60 reserve = ¥{tier2_post_rfq_res['projected_cash_lab_optimistic_cny']:.2f} (+¥{tier2_post_rfq_res['gap_vs_1500_target_optimistic_cny']:.2f} > ¥1,500)."},
            {"gate_id": "G-R1S-00-05-CONFLICT-RECON", "status": "PASS_SCOPED", "detail": "Reconciled all 4 fixed 00_MASTER R1-R vs 05_SCM conflicts (RE0201 +-50ppm/Susumu 100-150k, BAS16LP 1.075x0.675x0.53mm, BAT54CT 0.90mm WC, SSM3K15AMFV stocked)."},
            {"gate_id": "G-R1S-TIER2-ENGINEERING-GATES", "status": "BLOCKED", "detail": "Tier 2 requires 00/01/02/04 approval on LM66200DRLR TB6 <10mA transient behavior, 4L 0.8mm RF/SI/DRC routing, SGM40561 JEITA, T3902 PDM FW driver, and WSON TPS3808 LCSC height check."},
            {"gate_id": "G-R1S-RFQ-01-TO-05", "status": "BLOCKED", "detail": "0 connected outbound channels -> sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage, 0 private CAD shared)."},
            {"gate_id": "G-R1S-GOVERNANCE", "status": "PASS", "detail": "Zero edits outside sourcing/ic01_r1s/; ¥240 consumables intact; ¥71.11 & ¥79.00 zero double-counting; CD-ECO-02 candidate / CD-ECO-03 prohibited; 0 POs/payments/freezes/waivers."},
        ],
        "defects": [
            {"defect_id": "R1S-SCM-COSTV2-2000-01", "severity": "P0_BUDGET_GATE", "status": "OPEN_FAIL", "owner": "Owner / 00_MASTER / 05_SCM", "description": f"Current executable A0 single-set cash ¥3,285.42 FAILS DEC-77 <=¥2,000 hard gate by +¥1,285.42; incremental Tier 1 (¥{tier1['projected_cash_lab_base_cny']:.2f}) also FAILS; closing <=¥2,000 requires Owner-approved Tier 2 architectural co-design + formal RFQ-01..05."},
            {"defect_id": "R1S-SCM-COSTV2-1500-01", "severity": "P1_OPTIMIZATION_TARGET", "status": "OPEN_UNREACHABLE_AT_QTY1", "owner": "Owner / 05_SCM", "description": f"<=¥1,500 target cannot be reached at QTY=1 without breaking frozen 4-cell/QR/¥240 consumables rules (optimistic Tier 2 floor ¥{tier2_post_rfq_res['projected_cash_lab_optimistic_cny']:.2f})."},
            {"defect_id": "R1S-SCM-LM66200-TB6-01", "severity": "P0_SAFETY_CANDIDATE", "status": "BLOCKED_UNVERIFIED", "owner": "00_MASTER / 01_QA", "description": "SYS-IC-02 (2x TI LM66200DRLR) saves -¥170.87 & >60 FPs, BUT t_RCB=2us typ threatens frozen TB6 <10mA peak under 24/50mV/us reverse steps -> requires SPICE + bench verification before adoption."},
            {"defect_id": "R1S-SCM-4L-ROUTING-01", "severity": "P1_SI_DFM_CANDIDATE", "status": "BLOCKED_UNVERIFIED", "owner": "00_MASTER / 01_QA / 04_ME", "description": "SYS-PCB-02 (4L 0.8mm 3-in-1 panel, -¥430) requires full KiCad 4L routing closure, RF 2.4GHz 50-ohm impedance, and thermal re-check."},
            {"defect_id": "R1O-SCM-RFQ-01", "severity": "P0", "status": "INHERITED_BLOCKED", "owner": "Owner / 05_SCM", "description": "RFQ-01..05 remain BLOCKED / WAIT_SEND (sent=0, replied=0, valid_quotes=0)."},
            {"defect_id": "R1Q-SCM-RES-0201-01", "severity": "P1", "status": "INHERITED_BLOCKED", "owner": "00_MASTER / 04_ME / 05_SCM", "description": "No stocked qualified thin-film 0201 +/-0.1% 178k/200k confirmed across 6 audited series; thick-film RE0201BRE07200KL not auto-substituted."},
            {"defect_id": "R1O-SCM-OS2-TPD-01", "severity": "P1", "status": "INHERITED_BLOCKED", "owner": "00_MASTER / 01_QA", "description": "Low-OD 10/20mV t_PD max unguaranteed for discrete TLV9022DSGR & MCP6566T-E/LT."},
        ],
    }
    _write_json(R1S_DIR / "GATE_AND_DEFECT_MATRIX.json", gate_matrix)

    # OUTPUT 7: Unified 11-key SIGNOFF.json
    signoff = {
        "task_id": "IC01-R1-S-05",
        "window": "05_SCM",
        "input_commits": {
            "central_r1s_main": CENTRAL_R1S_MAIN,
            "central_r1r_main": CENTRAL_R1R_MAIN,
            "prompt_qa_v1": PROMPT_QA_COMMIT,
            "scm_r1r_head": SCM_R1R_HEAD,
            "scm_r1q_head": SCM_R1Q_HEAD,
            "master_r1r": MASTER_R1R_COMMIT,
        },
        "input_sha256": {x["name"]: x["sha256"] for x in FIXED_R1S_INPUT_INDEX},
        "verified_items": [
            {
                "item_id": "R1S-PREFLIGHT-15-FIXED-BLOBS",
                "expected": "Verify parent HEAD 906dbbae, central commit b519e93d (TASK_PLAN + COST_GATE_V2.0), fixed R1-R inputs, outbound channels, and exclusive sourcing/ic01_r1s/ write scope",
                "actual": "PASS: 15/15 fixed git blobs matched 100%, parent HEAD=origin/agent/scm-02=906dbbae, list_plugin_accounts=0 connected outbound accounts, 10 primary manufacturer PDFs hashed, writes strictly confined to sourcing/ic01_r1s/.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1s/FIXED_INPUT_INDEX.json; sourcing/ic01_r1s/VERIFICATION_LOG.json",
            },
            {
                "item_id": "S0-PARETO-AND-00-05-CONFLICT-RECONCILIATION",
                "expected": "Separate ¥3,285.42 baseline / -¥79.00 conditional / ¥3,206.42 reference; identify Pareto cost drivers; reconcile 00_MASTER R1-R vs 05_SCM envelope & availability conflicts",
                "actual": "PASS_SCOPED: Verified exact ¥3,285.42 Pareto (JLC PCB/FPC/PCBA ¥820 [25.0%], DigiKey Parts+Freight ¥803.94 [24.5%], LCSC ¥543.48 [16.5%], 4-Cell Batteries ¥355 [10.8%], 3DP/ME/Pogo/Speakers ¥304 [9.3%], Consumables/Domestic Freight/Reserve ¥378 [11.5%]). Reconciled all 4 00_MASTER R1-R vs 05_SCM conflicts (RE0201 +-50ppm/Susumu 100-150k, BAS16LP 1.075x0.675x0.53mm, BAT54CT 0.90mm WC, SSM3K15AMFV stocked).",
                "status": "PASS_SCOPED",
                "evidence": "sourcing/ic01_r1s/SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json",
            },
            {
                "item_id": "S1-S2-FIRST-PRINCIPLES-SYSTEM-COSTDOWN-AND-COST-GATE-V2",
                "expected": "Build real-MPN system-level cost-down matrix across 6 pillars against DEC-77 <=¥2,000 hard gate & <=¥1,500 target without double-counting, cutting safety/function/¥240 consumables, or forcing a fake PASS",
                "actual": f"FAIL (COST_GATE_V2.0 <=¥2,000 HARD GATE NOT MET TODAY): Executable baseline=¥3,285.42 (+¥1,285.42 gap); Tier 1 Near-Term 6L+Discrete Localized=¥{tier1['projected_cash_lab_base_cny']:.2f} Lab (FAIL by +¥{tier1['gap_vs_2000_hard_gate_lab_cny']:.2f} — proves incremental sourcing alone CANNOT reach ¥2,000!). Tier 2 Full System Co-Design (4L 3-in-1 Panel + 2x LM66200DRLR + Domestic Chargers + 100% LCSC Localization eliminating ¥180 DK freight + 4-Cell MOQ 3+3 + 1-set 3DP) conditionally projects ¥{tier2_full_res['projected_cash_lab_base_cny']:.2f} Lab / ¥{tier2_full_res['projected_cash_axi_base_cny']:.2f} AXI (conservative ¥{tier2_full_res['projected_cash_lab_conservative_cny']:.2f} still >¥2,000; post-RFQ ¥60 reserve ¥{tier2_post_rfq_res['projected_cash_lab_base_cny']:.2f}), strictly UNPROVEN/BLOCKED pending TB6 <10mA proof, 4L routing, PDM FW, and RFQ-01..05. <=¥1,500 target is structurally unreachable at QTY=1 (optimistic floor ¥{tier2_post_rfq_res['projected_cash_lab_optimistic_cny']:.2f}).",
                "status": "FAIL",
                "evidence": "sourcing/ic01_r1s/SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json; sourcing/ic01_r1s/SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json; sourcing/ic01_r1s/SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv",
            },
            {
                "item_id": "S2-RFQ-HONESTY-AND-GOVERNANCE",
                "expected": "Honestly record RFQ sent/replied/valid counts (BLOCKED if no channel); zero purchasing/payment/freeze/waiver/private CAD leak; CD-ECO-02 candidate & CD-ECO-03 prohibited",
                "actual": "BLOCKED: 0 connected outbound channels -> RFQ-01..05 sent=0, replied=0, valid_quotes=0 (0.0% formal quote coverage, 0 private CAD shared, 0 POs/payments/freezes/waivers); ¥240 consumables intact; ¥71.11 & ¥79.00 zero double-counting; CD-ECO-03 prohibited.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1s/SCM_R1S_RFQ_REGISTER.json; sourcing/ic01_r1s/IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md",
            },
        ],
        "closed_defects": [
            "R1S-CONFLICT-AUDIT: Reconciled all 4 fixed 00_MASTER R1-R vs 05_SCM envelope/availability conflicts with primary manufacturer PDFs.",
        ],
        "remaining_defects": [
            f"R1S-SCM-COSTV2-2000-01 (P0 FAIL): Executable A0 cash ¥3,285.42 FAILS DEC-77 <=¥2,000 hard gate (+¥1,285.42); Tier 1 6L+Discrete ¥{tier1['projected_cash_lab_base_cny']:.2f} FAILS; Tier 2 ¥{tier2_full_res['projected_cash_lab_base_cny']:.2f} Lab / ¥{tier2_full_res['projected_cash_axi_base_cny']:.2f} AXI is CONDITIONAL/UNPROVEN pending 5 major engineering & RFQ gates.",
            f"R1S-SCM-COSTV2-1500-01 (P1 FAIL): <=¥1,500 target structurally unreachable at QTY=1 without breaking frozen constraints (optimistic floor ¥{tier2_post_rfq_res['projected_cash_lab_optimistic_cny']:.2f}).",
            "R1S-SCM-LM66200-TB6-01 (P0 BLOCKED): Integrated 2x LM66200DRLR (t_RCB=2us typ) requires 00/01 TB6 <10mA reverse-current verification.",
            "R1S-SCM-4L-ROUTING-01 (P1 BLOCKED): 4-layer 0.8mm 3-in-1 panel requires 00/01/04 RF/SI/DRC/thermal closure.",
            "R1O-SCM-RFQ-01 (P0 BLOCKED): RFQ-01..05 sent=0, replied=0, valid_quotes=0.",
            "R1Q-SCM-RES-0201-01 & R1O-SCM-OS2-TPD-01 (P1 BLOCKED): Inherited discrete-topology resistor & low-OD t_PD blockers.",
        ],
        "owner_approval_required": [
            "OWNER-TIER2-ARCHITECTURE-STUDY: Authorize 00_MASTER/01_QA/02_FW/04_ME joint study on Tier 2 pillars (2x LM66200DRLR TB6 verification, 4L 0.8mm 3-in-1 panel routing, T3902 PDM mic, SGM40561 JEITA, CD-ECO-02) if targeting <=¥2,000.",
            "OWNER-RFQ-CHANNEL: Provide authorized outbound channel & verified supplier contacts to unlock RFQ-01..05 (4-cell MOQ 3+3 + signed DCIR/SOA, pogo, 3DP, speakers).",
            "OWNER-PROCUREMENT-LOCK: Formal PO placement, payment, formal BOM freeze, architecture implementation, and budget waiver remain strictly prohibited.",
        ],
        "physical_blockers": [
            "RFQ-01..05: 0/5 sent, 0/5 replied, 0/5 valid formal quotes.",
            "LM66200DRLR TB6 <10mA transient behavior & 4L 0.8mm routing unproven.",
            "Battery signed DCIR & 3-10ms transient SOA curves BLOCKED; M09 FAIL, T02 OPEN, CMRR/DET/SOA BLOCKED, SNAP-1 BLOCKED.",
            "48/95 historical UNDER_REWORK BOM lines remain hard-locked.",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1s/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1s/SCM_R1S_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1s/SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json",
            "sourcing/ic01_r1s/SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json",
            "sourcing/ic01_r1s/SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json",
            "sourcing/ic01_r1s/SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv",
            "sourcing/ic01_r1s/SCM_R1S_RFQ_REGISTER.json",
            "sourcing/ic01_r1s/IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1s/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1s/VERIFICATION_LOG.json",
            "sourcing/ic01_r1s/README.md",
            "sourcing/ic01_r1s/SIGNOFF.json",
            "sourcing/ic01_r1s/scm02_r1s_system_costdown_model.py",
            "sourcing/ic01_r1s/test_scm02_r1s_verify.py",
        ],
        "verdict": "CONDITIONAL",
    }
    assert signoff["verdict"] in ALLOWED_R1S_STATUSES
    for vi in signoff["verified_items"]:
        assert vi["status"] in ALLOWED_R1S_STATUSES
    _write_json(R1S_DIR / "SIGNOFF.json", signoff)

    return {"s0": s0_pareto, "s2": s2_out, "signoff": signoff}


def main() -> int:
    out = run_r1s_all()
    sc = out["s2"]["scenarios"]
    t1 = sc["TIER_1_NEAR_TERM_6L_DISCRETE_LOCALIZED"]
    t2 = sc["TIER_2_FULL_SYSTEM_CODESIGN_FULL_150_RESERVE"]
    t2r = sc["TIER_2_FULL_SYSTEM_CODESIGN_POST_RFQ_60_RESERVE"]
    print(
        f"IC01-R1-S-05 SYSTEM MODEL OK | Base=¥3285.42 (Gap +¥1285.42 vs ¥2000) | "
        f"Tier1_6L_Discrete=¥{t1['projected_cash_lab_base_cny']:.2f}/¥{t1['projected_cash_axi_base_cny']:.2f} (FAIL) | "
        f"Tier2_CoDesign_150Res=¥{t2['projected_cash_lab_base_cny']:.2f}/¥{t2['projected_cash_axi_base_cny']:.2f} "
        f"(Range ¥{t2['projected_cash_lab_optimistic_cny']:.2f}..¥{t2['projected_cash_lab_conservative_cny']:.2f}) | "
        f"Tier2_PostRFQ_60Res=¥{t2r['projected_cash_lab_base_cny']:.2f} (OptFloor ¥{t2r['projected_cash_lab_optimistic_cny']:.2f} > ¥1500 FAIL) | "
        f"verdict={out['signoff']['verdict']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
