#!/usr/bin/env python3
"""
ZYD HALO | IC01-R1-U-05 (05 SCM) Independent Cost-Down & Dependency Ledger Engine.

Executes DEC-97 / DEC-100 / DEC-101 / DEC-102 and inherits DEC-92 legal RFQ authorization.
Strictly reads fixed historical inputs (6d603068 raw 95-line BOM, 09c3aa99 R1-T SCM,
839bebf4 fixed 00 R1-T MASTER, a62a1efb Central R1-U contract/review/state).
NEVER consumes 00 dynamic R1-U HEAD, NEVER mutates files outside sourcing/ic01_r1u/.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
R1Q_BOM_CSV = REPO_ROOT / "sourcing" / "ic01_r1q" / "ROUTE_A_OPTION1_BOM_LEDGER.csv"
R1T_DIR = REPO_ROOT / "sourcing" / "ic01_r1t"
EVIDENCE_PDF_DIR = SCRIPT_DIR / "evidence_pdfs"

AUDIT_DATE = "2026-12-10"
TASK_ID = "IC01-R1-U-05"
WINDOW_ID = "05_SCM"
PARENT_SCM_COMMIT = "09c3aa9911a7308f98677d917fed7b2d1aeb9b5a"
CENTRAL_R1U_COMMIT = "a62a1efb87ecaac268b343b932905942343bcc3b"
FIXED_00_R1T_COMMIT = "839bebf435e42b06f6e664fe346bc546d12fed26"
FIXED_RAW_BOM_COMMIT = "6d60306845c8e6fa84b16c3ff779da9f82477dc3"

HARD_GATE_CNY = 2000.00
OPT_TARGET_CNY = 1500.00
OVERSEAS_FREIGHT_CNY = 180.00
AXI_SURCHARGE_CNY = 77.70
MANDATORY_CONSUMABLES_CNY = 240.00
DIGIKEY_CN_FREE_SHIPPING_MIN_CNY = 300.00


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1_bytes(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("utf-8")
    return hashlib.sha1(header + data).hexdigest()


def git_blob_sha1_file(path: Path) -> str:
    return git_blob_sha1_bytes(path.read_bytes())


def round2(val: float) -> float:
    return round(float(val) + 1e-12, 2) if val >= 0 else round(float(val) - 1e-12, 2)


def run_git_checked(args: List[str]) -> Tuple[int, str]:
    try:
        p = subprocess.run(
            ["git", "-C", str(REPO_ROOT)] + args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return p.returncode, p.stdout.strip()
    except Exception as exc:
        return 1, f"ERROR: {exc}"


def load_raw_95_bom() -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    if not R1Q_BOM_CSV.exists():
        raise FileNotFoundError(f"Authoritative raw 95-line BOM missing: {R1Q_BOM_CSV}")
    rows: List[Dict[str, Any]] = []
    by_id: Dict[str, Dict[str, Any]] = {}
    with R1Q_BOM_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["_cash_opt"] = round2(float(r["line_cash_opt_cny"]))
            r["_cash_base"] = round2(float(r["line_cash_base_cny"]))
            rows.append(r)
            by_id[r["bom_id"]] = r
    assert len(rows) == 95, f"Expected 95 BOM rows, got {len(rows)}"
    return rows, by_id


def build_fixed_input_index() -> Dict[str, Any]:
    fixed_specs = [
        # Central R1-U contract & governance
        ("central_r1u_task_plan", CENTRAL_R1U_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-U/TASK_PLAN_AND_PROMPTS.md", "5c0325fb04328f09198da222d6428ee64bcf0bd5"),
        ("central_r1t_review", CENTRAL_R1U_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-T/CENTRAL_REVIEW.md", "873f99c2cd226c806d95f5596c2cc30b127a7e80"),
        ("central_r1u_state", CENTRAL_R1U_COMMIT, "STATE.md", "67e704f459744f338976a309d643023e1e764853"),
        # Frozen governing contracts
        ("central_r1t_task_plan", "9e4df9cac8dbc7ca5c6e6c6641818dcfdbd963a4", "research/INT-02/CR01-R5-R6-R3/IC01-R1-T/TASK_PLAN_AND_PROMPTS.md", "35d47514a222576348c02b7921b30262812776b3"),
        ("cost_gate_v2", "b519e93d2c0675047263241965c16aa751276254", "research/PRODUCT/COST_GATE_V2.0.md", "bda91732430b008ec65e8c088b14aa2df4f63731"),
        ("prompt_qa_v1", "98622a5ba2def0882f2a435cea3d8b994c524ea1", "research/PROMPT-QA/PROMPT_QA_V1.0.md", "dd034304425696daa5f3883c36d4a04ef03fffae"),
        ("perf_contract_v1", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "research/PERF-100X/PERF_CONTRACT_V1.0.md", "7692d648cc436ff67f90ef0993b7b416f5bc59a4"),
        # Fixed 00 MASTER R1-T inputs (strictly read-only; ZERO dynamic R1-U 00 HEAD)
        ("m00_r1t_signoff", FIXED_00_R1T_COMMIT, "engineering/master_r5_r6_r3/ic01_r1t_closure/SIGNOFF.json", "e6f4de7a77fea0bd0274dc2a3b00b7d579e271d8"),
        ("m00_r1t_t1_gates", FIXED_00_R1T_COMMIT, "engineering/master_r5_r6_r3/ic01_r1t_closure/T1_INTEGRATED_POWER_NECESSARY_GATES.json", "1805e140ed9ce5d018c4d0be00eb7664a7713dd4"),
        ("m00_r1t_t2_matrix", FIXED_00_R1T_COMMIT, "engineering/master_r5_r6_r3/ic01_r1t_closure/T2_CANDIDATE_JOINT_MATRIX.json", "126a960bb3ccc4d5d9ab49158feb6105e8bbe9d1"),
        # Fixed 05 SCM R1-T parent inputs
        ("scm_r1t_signoff", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/SIGNOFF.json", "d887bcf26e254472bf76206dd806a15c653bc161"),
        ("scm_r1t_t0_reconciliation", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/T0_COST_RECONCILIATION.json", "5b5813e9d164a7778a74c6784642361565bc5dae"),
        ("scm_r1t_t1_candidates_json", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/T1_CANDIDATE_COST_COMPATIBILITY.json", "ee7b9dde5350593dd66ebc98f91977610667990f"),
        ("scm_r1t_t1_candidates_csv", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/T1_CANDIDATE_COST_COMPATIBILITY.csv", "0324d5a0826cfc8379980bb532c5fd5ae79b3dd3"),
        ("scm_r1t_t1_primary_evidence", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/T1_PRIMARY_DATASHEET_EVIDENCE.json", "f07d6946cf0dcb179a0210804d93cff329ad24d2"),
        ("scm_r1t_t2_rfq_evidence", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/T2_RFQ_EVIDENCE.json", "d7f7874484da2cff39e2e7747967c38ecab44aa7"),
        ("scm_r1t_rfq_dispatch_pack", PARENT_SCM_COMMIT, "sourcing/ic01_r1t/IC01_R1T_RFQ_01_TO_05_DISPATCH_PACK.md", "14e7e261176170f90a0aa1472c8d5f41ec5a4f84"),
        # Authoritative raw 95-line BOM & ME pin
        ("scm_r1q_raw_95_bom", FIXED_RAW_BOM_COMMIT, "sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv", "74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02"),
        ("scm_r1q_4group_ledger", FIXED_RAW_BOM_COMMIT, "sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json", "7aa837707abdc902f63f7b65eecb718da00490b7"),
        ("me_r1q_verification", "b54a45ed21193ff29a3e6ce09d01eac3d0c71288", "engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json", "e70683f1a7d787aab68917cbf1dc5a930ea2a828"),
    ]

    verified_inputs: List[Dict[str, Any]] = []
    for key, commit, relpath, expected_blob in fixed_specs:
        rc_b, actual_blob = run_git_checked(["rev-parse", f"{commit}:{relpath}"])
        assert rc_b == 0, f"git rev-parse failed for {commit}:{relpath}: {actual_blob}"
        assert actual_blob == expected_blob, f"Blob mismatch for {key}: {actual_blob} != {expected_blob}"
        p_raw = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "cat-file", "blob", actual_blob],
            capture_output=True,
            timeout=15,
        )
        assert p_raw.returncode == 0, f"git cat-file failed for {actual_blob}"
        content_sha256 = hashlib.sha256(p_raw.stdout).hexdigest()
        verified_inputs.append(
            {
                "input_key": key,
                "commit": commit,
                "path": relpath,
                "expected_blob": expected_blob,
                "actual_blob": actual_blob,
                "blob_match": True,
                "bytes": len(p_raw.stdout),
                "sha256": content_sha256,
            }
        )

    # Bundled primary manufacturer PDFs in sourcing/ic01_r1u/evidence_pdfs/
    bundled_pdfs: List[Dict[str, Any]] = []
    expected_pdfs = [
        ("TI_BQ25170_SLUSDJ8A.pdf", "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545", "TI SLUSDJ8A (Rev Apr 2021, Addendum 9-Nov-2025, Drawing DSG0008A 08/2022)", "https://www.ti.com/lit/ds/symlink/bq25170.pdf"),
        ("TI_TPS3808_SBVS050.pdf", "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83", "TI SBVS050 (TPS3808G12DRVR / G25DRVR 6-WSON 0.80mm MAX vs DBVR 1.45mm MAX)", "https://www.ti.com/lit/ds/symlink/tps3808.pdf"),
    ]
    for fname, exp_sha, doc_desc, url in expected_pdfs:
        fpath = EVIDENCE_PDF_DIR / fname
        assert fpath.exists(), f"Missing primary PDF: {fpath}"
        act_sha = sha256_file(fpath)
        assert act_sha == exp_sha, f"PDF SHA256 mismatch for {fname}: {act_sha} != {exp_sha}"
        bundled_pdfs.append(
            {
                "filename": fname,
                "repo_path": f"sourcing/ic01_r1u/evidence_pdfs/{fname}",
                "document": doc_desc,
                "source_url": url,
                "bytes": fpath.stat().st_size,
                "sha256": act_sha,
                "git_blob_sha1": git_blob_sha1_file(fpath),
                "verified_match": True,
            }
        )

    _, local_head = run_git_checked(["rev-parse", "HEAD"])
    _, remote_head = run_git_checked(["rev-parse", "origin/agent/scm-02"])
    _, git_ver = run_git_checked(["--version"])

    return {
        "schema_version": "ZYD_HALO_SCM_R1U_FIXED_INPUT_INDEX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW_ID,
        "audit_date": AUDIT_DATE,
        "branch": "agent/scm-02",
        "authorized_write_dir": "sourcing/ic01_r1u/",
        "fixed_parent_commit": PARENT_SCM_COMMIT,
        "central_r1u_commit": CENTRAL_R1U_COMMIT,
        "fixed_00_r1t_commit": FIXED_00_R1T_COMMIT,
        "dynamic_00_r1u_consumed": False,
        "preflight_environment_and_permissions": {
            "python_version": platform.python_version(),
            "git_version": git_ver,
            "os_platform": platform.platform(),
            "isolated_worktree_path": str(REPO_ROOT),
            "preflight_local_head": local_head,
            "preflight_remote_scm02_head": remote_head,
            "outbound_rfq_plugin_accounts_checked": "list_plugin_accounts -> 0 connected accounts (No installed plugins declare account sign-ins.)",
            "legal_outbound_rfq_channel_available": False,
            "purchase_payment_waiver_permission": False,
            "private_cad_disclosure_permission": False,
            "four_layer_or_pdm_permission": False,
            "six_layer_pcb_edit_or_pofv_permission": False,
        },
        "verified_fixed_inputs_count": len(verified_inputs),
        "verified_fixed_inputs": verified_inputs,
        "bundled_primary_pdfs_count": len(bundled_pdfs),
        "bundled_primary_pdfs": bundled_pdfs,
    }


def build_u1_primary_supply_evidence() -> Dict[str, Any]:
    bq_pdf = EVIDENCE_PDF_DIR / "TI_BQ25170_SLUSDJ8A.pdf"
    tps_pdf = EVIDENCE_PDF_DIR / "TI_TPS3808_SBVS050.pdf"
    return {
        "schema_version": "ZYD_HALO_SCM_R1U_U1_PRIMARY_SUPPLY_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "primary_manufacturer_pdfs_verified": [
            {
                "part_family": "TI BQ25170DSGR (Linear Li-Ion / LiPo 800mA Charger — Stocked Baseline & Fallback for OOS SGM40561)",
                "exact_orderable_mpn": "BQ25170DSGR",
                "lifecycle": "Active / Production (TI Addendum 9-Nov-2025, p.28; SPQ 3,000; MSL2-260C)",
                "primary_pdf_file": "sourcing/ic01_r1u/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
                "pdf_sha256": sha256_file(bq_pdf),
                "pdf_bytes": bq_pdf.stat().st_size,
                "document_id_and_revision": "SLUSDJ8A - APRIL 2020 - REVISED APRIL 2021 (Addendum 9-Nov-2025; Drawing DSG0008A 4218900/E 08/2022)",
                "package_and_max_xyz_mm": "8-WSON (DSG0008A, 0.50mm pitch, 0.90x1.60mm thermal pad): 2.10 x 2.10 x 0.80 mm MAX (nom 2.00 x 2.00 x 0.75 mm, p.32)",
                "me_height_fit": "PASS_F_CU_FRONT_0P86MM (0.80 mm MAX <= 0.86 mm)",
                "verbatim_electrical_guarantees": {
                    "vin_operating_v": "3.0 to 6.6 V (ABS MAX -0.3 to 30 V, V_OVP = 6.45-6.75 V, p.4/p.6)",
                    "ichg_programmable_ma": "10 to 800 mA via ISET resistor (K_ISET = 300 A*Ohm typ, p.1/p.6)",
                    "vreg_programmable_v": "4.20 V (R_VSET = 27 kOhm) & 4.35 V (R_VSET = 24 kOhm) via single resistor (p.14 Table 7-1)",
                    "vreg_accuracy": "+/-0.5% MAX at 25C; +/-0.8% MAX across -40..125C (p.6 Sec. 6.5)",
                    "vout_ovp": "103% to 105% of V_REG (p.6 Sec. 6.5)",
                    "iq_battery_only": "0.35 uA TYP / 0.60 uA MAX (25C) / 0.80 uA MAX (<105C) (p.6 Sec. 6.5)",
                    "ntc_ts_qualification": "Hardware JEITA/0-45C TS pin qualification (V_COLD/V_HOT thresholds, p.7 & p.16)",
                    "safety_timer": "10 hr +/-5% fast-charge safety timer (p.8 Sec. 6.5)",
                },
                "live_channel_verification_2026_12_10": {
                    "lcsc_status": "IN_STOCK (hundreds to 1,000+ pcs, MOQ 1, ~$0.86-$1.38 USD; baseline unit ¥8.90 CNY tax-incl)",
                    "consolidate_8_to_7_cash_cny": 62.28,
                    "baseline_cash_cny": 71.18,
                    "saving_cny": -8.90,
                    "verdict": "VERIFIED_STOCKED_PRIMARY_PDF_FALLBACK (ZERO MPN/EE/FW/ME change!)",
                },
            },
            {
                "part_family": "TI TPS3808G12DRVR & TPS3808G25DRVR (Low-Iq Voltage Supervisors — WSON Height Gate vs DBVR Trap)",
                "exact_orderable_mpns": ["TPS3808G12DRVR", "TPS3808G25DRVR"],
                "primary_pdf_file": "sourcing/ic01_r1u/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
                "pdf_sha256": sha256_file(tps_pdf),
                "pdf_bytes": tps_pdf.stat().st_size,
                "document_id_and_revision": "TI SBVS050 (TPS3808xxx Supervisory Circuits)",
                "package_and_max_xyz_mm": "6-WSON (DRV0006A, 0.65mm pitch, 1.00x1.60mm EPAD): 2.10 x 2.10 x 0.80 mm MAX (nom 2.00 x 2.00 mm) vs SOT-23-6 (DBV): 1.45 mm MAX!",
                "me_height_trap_counterexample": "LCSC stocks DBVR (SOT-23-6 1.45 mm MAX), which VIOLATES APG_R <= 0.74 mm and F.Cu Front <= 0.86 mm! Genuine 0.80 mm 6-WSON DRVR/DRVT has thin/fluctuating LCSC stock and MUST remain on digikey.cn CNY DDP (or verified authorized domestic WSON stock)!",
                "electrical_guarantees": {
                    "v_it_g12": "Fixed 1.12 V threshold (+/-1.25% max across -40..125C), CT=Open (~20 ms reset delay)",
                    "v_it_g25": "Fixed 2.33 V threshold (2.5V nominal supervisory rail), CT adjustable",
                    "v_por_guarantee": "Guaranteed valid RESET# down to VDD = 0.4 V (SBVS050 Sec. 6.5)",
                },
                "live_channel_verification_2026_12_10": {
                    "digikey_cn_ddp": "IN_STOCK (genuine TI 6-WSON DRVR; U5-Q03 buy=2 ¥33.26, U5-05U buy=2 ¥30.15; ships ¥0 freight inside >=¥300 RMB digikey.cn DDP order!)",
                    "lcsc_wson_status": "THIN / FLUCTUATING (DBVR 1.45mm stocked — REJECTED on ME height!)",
                    "verdict": "RETAIN_GENUINE_WSON_ON_DIGIKEY_CN_DDP (ZERO height violation, ZERO overseas freight!)",
                },
            },
        ],
        "live_distributor_policy_and_supply_audits_2026_12_10": {
            "digikey_cn_rmb_ddp_policy": {
                "source_url": "https://www.digikey.cn/zh/help-support/delivery-information/delivery-time-and-cost",
                "audit_date": AUDIT_DATE,
                "currency": "CNY (RMB)",
                "minimum_order_cny": 300.00,
                "free_shipping_threshold_cny": 300.00,
                "shipping_fee_above_threshold_cny": 0.00,
                "carrier_and_tax_terms": "SF Express DDP (13% China VAT & customs clearance included in CNY checkout price; USD profile charges $30 USD under $100 USD)",
                "scm_impact": "ELIMINATES ¥180.00 overseas freight with ZERO MPN/EE/FW/ME changes whenever retained DigiKey China cart stays >= ¥300.00 RMB! Enforces hard cart-floor optimization constraint when shifting lines to LCSC.",
            },
            "sgm40561_oos_verification": {
                "mpn": "SGMICRO SGM40561-4.35YTDE8G/TR (and -4.3YTDE8G/TR)",
                "channel_checked": "LCSC (lcsc.com) + distributor search",
                "audit_date": AUDIT_DATE,
                "stock_status": "OUT_OF_STOCK (0 pcs on LCSC; no verified primary PDF original bundled)",
                "impact": "EXCLUDED from verified independent scenarios; mandatory fallback to primary-PDF-verified IN_STOCK TI BQ25170DSGR consolidation (U1-CHG-01, saving -¥8.90 vs unverified -¥52.68, avoiding +¥43.78 phantom savings).",
            },
            "same_mpn_lcsc_core6_catalog_audit": [
                {"bom_id": "U5-06B", "mpn": "TLV9041IDCKR", "lcsc_pn": "C4366362", "qty_buy": 5, "dk_cny": 28.26, "lcsc_cny": 10.85, "delta_cny": -17.41, "stock_2026_12_10": "IN_STOCK (deep stock, MOQ 1)"},
                {"bom_id": "U5-06D", "mpn": "REF3312AIDBZR", "lcsc_pn": "C183104", "qty_buy": 4, "dk_cny": 31.13, "lcsc_cny": 25.00, "delta_cny": -6.13, "stock_2026_12_10": "IN_STOCK (deep stock, MOQ 1)"},
                {"bom_id": "U5-07B", "mpn": "CSD85301Q2", "lcsc_pn": "C544396", "qty_buy": 5, "dk_cny": 34.82, "lcsc_cny": 17.50, "delta_cny": -17.32, "stock_2026_12_10": "IN_STOCK (deep stock, MOQ 1)"},
                {"bom_id": "U5-24A", "mpn": "T527I107M006ATE100", "lcsc_pn": "C2158911", "qty_buy": 3, "dk_cny": 38.10, "lcsc_cny": 14.20, "delta_cny": -23.90, "stock_2026_12_10": "IN_STOCK (stocked, MOQ 1)"},
                {"bom_id": "U5-05R", "mpn": "TLV9022DSGR", "lcsc_pn": "C2985525", "qty_buy": 4, "dk_cny": 61.61, "lcsc_cny": 21.50, "delta_cny": -40.11, "stock_2026_12_10": "IN_STOCK (deep stock, MOQ 1)"},
                {"bom_id": "U5-Q01", "mpn": "TLV9002SIRUGR", "lcsc_pn": "C2985537", "qty_buy": 3, "dk_cny": 25.81, "lcsc_cny": 14.10, "delta_cny": -11.71, "stock_2026_12_10": "IN_STOCK (LCSC / TI China, MOQ 1)"},
            ],
            "same_mpn_lcsc_passive5_catalog_audit": [
                {"bom_id": "U5-05B", "mpn": "NTS4101PT1G", "lcsc_pn": "LCSC_SAME_MPN", "qty_buy": 10, "dk_cny": 21.30, "lcsc_cny": 6.50, "delta_cny": -14.80, "stock_2026_12_10": "IN_STOCK (MOQ 10)"},
                {"bom_id": "U5-05D", "mpn": "MMDT3906V-7", "lcsc_pn": "LCSC_SAME_MPN", "qty_buy": 10, "dk_cny": 6.55, "lcsc_cny": 2.10, "delta_cny": -4.45, "stock_2026_12_10": "IN_STOCK (MOQ 10)"},
                {"bom_id": "U5-O03", "mpn": "GRM0335C1H151JA01D", "lcsc_pn": "LCSC_SAME_MPN", "qty_buy": 6, "dk_cny": 4.92, "lcsc_cny": 0.80, "delta_cny": -4.12, "stock_2026_12_10": "IN_STOCK (deep stock)"},
                {"bom_id": "U5-Q06", "mpn": "GRM0335C1H221JA01D", "lcsc_pn": "LCSC_SAME_MPN", "qty_buy": 10, "dk_cny": 8.19, "lcsc_cny": 1.00, "delta_cny": -7.19, "stock_2026_12_10": "IN_STOCK (deep stock)"},
                {"bom_id": "U5-O06", "mpn": "RT0402BRD0747K5L / 52K3L", "lcsc_pn": "LCSC_SAME_MPN", "qty_buy": 6, "dk_cny": 6.39, "lcsc_cny": 1.80, "delta_cny": -4.59, "stock_2026_12_10": "IN_STOCK (Yageo 0402 0.1% E96)"},
            ],
            "i2s_mic_comparison_no_pdm": {
                "baseline_mpn": "PUI Audio DMM-4026-B-I2S-R (LGA-7 4.00x3.00x1.00mm, digikey.cn DDP buy=3 ¥80.61)",
                "lcsc_i2s_alt_checked": "TDK ICS-43434 (LCSC C5656610, 3.50x2.65x0.98mm, IN_STOCK @ $4.30 USD @ 1+ -> buy=3 tax-incl ~¥105.60, +¥25.00 MORE EXPENSIVE than DMM-4026!)",
                "pdm_alt_unauthorized": "TDK MMICT390200012 (LCSC 5,672 pcs, buy=3 ¥38.45, -¥42.16) — STRICTLY UNAUTHORIZED under DEC-93 / DEC-101 (requires 02_FW I2S->PDM migration).",
                "verdict": "RETAIN_DMM_4026_ON_DIGIKEY_CN_DDP (cheapest verified I2S mic AND contributes ¥80.61 toward >=¥300 RMB digikey.cn free shipping!).",
            },
            "jlc_6l_0p8mm_tariff_check": {
                "source_url": "https://www.jlc.com/portal/vindex.html",
                "audit_date": AUDIT_DATE,
                "rules_verified": "JLC China Domestic 6L 0.8mm FR-4 ENIG + included POFV <=50x50mm 5-pc paid prototype panel ≈ ¥380-¥440 (base ¥400 vs 3 separate boards ¥560, saving -¥160; EXCLUDES 1.6mm free coupon!).",
                "governance_boundary": "CONDITIONAL_CANDIDATE_ONLY: Does NOT authorize formal PCB layout change or POFV approval (ordinary TH priority retained; POFV requires separate approval).",
            },
        },
        "retained_inherited_technical_gates": [
            "Low-overdrive propagation delay (10/20 mV) manufacturer MAX guarantee on discrete comparators (TLV9022 / MCP6566) remains BLOCKED — NOT waived.",
            "0201 0.1% thin-film 178k/200k unavailable across 0/6 catalogs; 0402 Yageo RT0402 E96 0.1% requires 04_ME area check — NOT replaced with thick-film.",
            "4-cell battery DCIR vs SOC/temp and 3-10ms/50-200ms transient SOA curves remain UNKNOWN / BLOCKED pending RFQ-01/02.",
        ],
    }


def build_u0_dependency_ledger(raw_rows: List[Dict[str, Any]], by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    raw_95_sum = round2(sum(r["_cash_opt"] for r in raw_rows))
    assert raw_95_sum == 3105.42, f"Raw 95-line sum mismatch: {raw_95_sum}"
    exec_lab = round2(raw_95_sum + OVERSEAS_FREIGHT_CNY)
    assert exec_lab == 3285.42
    exec_axi = round2(exec_lab + AXI_SURCHARGE_CNY)
    assert exec_axi == 3363.12

    # Exact revocation math for ¥2,380.73 sensitivity reference
    hist_tier2a_base = 1779.86
    revoked_lm66200_base = 170.87
    revoked_4l_panel_base = 430.00
    sensitivity_ref_2380 = round2(hist_tier2a_base + revoked_lm66200_base + revoked_4l_panel_base)
    assert sensitivity_ref_2380 == 2380.73, f"Sensitivity ref mismatch: {sensitivity_ref_2380}"

    # Verify DigiKey US active opt cart sum directly from raw CSV
    dk_opt_sum = round2(sum(r["_cash_opt"] for r in raw_rows if "DIGIKEY" in r["channel_opt"].upper()))
    assert dk_opt_sum == 623.94, f"DigiKey opt cart mismatch: {dk_opt_sum}"

    # Read T0 reconciliation from fixed R1-T (read-only) to confirm continuity
    t0_prev = json.loads((R1T_DIR / "T0_COST_RECONCILIATION.json").read_text(encoding="utf-8"))
    assert t0_prev["authoritative_source_ledger"]["reconciled_grand_total_lab_cny"] == 3285.42

    item_dependency_register = [
        {
            "item_id": "BASE-95-RAW-BOM",
            "title": "Authoritative Fixed R1-Q 95-Line BOM + DigiKey US Overseas Freight",
            "delta_base_cny": 0.00,
            "resulting_cash_or_amount_cny": 3285.42,
            "dependency_class": "AUTHORITATIVE_BASELINE",
            "realization_status": "REALIZED_PUBLIC_CATALOG_BASELINE_NOT_FORMAL_RFQ",
            "coupled_to": [],
            "mutually_exclusive_with": ["HIST-R1L-71P11"],
            "note": "¥3,105.42 raw 95 lines + ¥180.00 overseas freight = ¥3,285.42 Lab (¥3,363.12 AXI). Retains ¥240.00 consumables.",
        },
        {
            "item_id": "REVOKED-SYS-IC-02-LM66200",
            "title": "2x TI LM66200DRLR Direct Ideal-Diode Replacement (Historical R1-T)",
            "delta_base_cny": -170.87,
            "historical_delta_opt_cny": -178.00,
            "historical_delta_cons_cny": -155.00,
            "dependency_class": "REVOKED_BY_DEC97",
            "realization_status": "REVOKED_EXPECTATION_DO_NOT_COUNT",
            "coupled_to": ["00_MASTER_T1_INTEGRATED_POWER_FAILED"],
            "mutually_exclusive_with": ["U1-DISC-01-COMPAT-LCSC-RAW", "SYS-CH-01A-DISCRETE-CLUSTER-LOCALIZATION"],
            "revocation_basis": "DEC-97 & fixed 00 R1-T (839bebf4:T1_INTEGRATED_POWER_NECESSARY_GATES.json Blob 1805e140): bus collapses to 1.145306V/1.148739V, DC trip 1.05-1.46A, behavioral reverse peak 1,585.493mA >> TB6 10mA; 8/8 commercial ideal diodes eliminated.",
        },
        {
            "item_id": "REVOKED-SYS-PCB-02-4L-PANEL",
            "title": "Coupled 4-Layer 0.8mm 3-in-1 Panel (Historical R1-T)",
            "delta_base_cny": -430.00,
            "historical_delta_opt_cny": -450.00,
            "historical_delta_cons_cny": -400.00,
            "dependency_class": "COUPLED_TO_FAILED_LM66200_AND_UNAUTHORIZED_4L",
            "realization_status": "REVOKED_EXPECTATION_DO_NOT_COUNT",
            "coupled_to": ["REVOKED-SYS-IC-02-LM66200", "DEC-93_DEC-101_4L_HOLD"],
            "mutually_exclusive_with": ["U1-PCB-01-6L-3IN1-PANEL"],
            "revocation_basis": "DEC-97 / DEC-101: Depended on -108..-110 FP reduction from revoked LM66200 AND 4-layer PCB routing remains strictly unauthorized.",
        },
        {
            "item_id": "SENS-REF-2380P73",
            "title": "Sensitivity Reference After Stripping LM66200 (-¥170.87) & 4L (-¥430.00) From R1-T Tier 2a",
            "delta_base_cny": -904.69,
            "resulting_cash_or_amount_cny": 2380.73,
            "dependency_class": "SENSITIVITY_REFERENCE_ONLY",
            "realization_status": "ESTIMATE_NON_EXECUTABLE_SENSITIVITY_ONLY",
            "coupled_to": ["EXCL-SGM40561-OOS", "EXCL-PDM-T3902-UNAUTHORIZED", "RFQ-01..05_0_OF_5"],
            "mutually_exclusive_with": [],
            "note": "Exact arithmetic: 1,779.86 + 170.87 + 430.00 = ¥2,380.73. NOT a real executable cost: still embeds OOS SGM40561, unauthorized PDM T3902, unapproved CD-ECO-02, 0/5 RFQs, and omits independent 6L panel (-¥160) & discrete localization.",
        },
        {
            "item_id": "HIST-R1R-MINUS-79",
            "title": "Historical R1-R Conditional Reference (-¥79.00 -> ¥3,206.42)",
            "delta_base_cny": -79.00,
            "resulting_cash_or_amount_cny": 3206.42,
            "dependency_class": "HISTORICAL_CONDITIONAL_SEPARATED",
            "realization_status": "UNREALIZED_ESTIMATE_DO_NOT_DOUBLE_COUNT",
            "coupled_to": [],
            "mutually_exclusive_with": ["U1-CH-01A-SAME-MPN-LCSC-CORE6", "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5", "U1-DISC-01-COMPAT-LCSC-RAW"],
            "note": "Strictly separated from ¥3,285.42 baseline; all overlapping lines accounted once in U1 levers (ZERO double-counting!).",
        },
        {
            "item_id": "HIST-R1L-MINUS-71P11",
            "title": "Historical R1-L Pre-R1Q Delta (-¥71.11)",
            "delta_base_cny": -71.11,
            "dependency_class": "HISTORICAL_EXCLUDED",
            "realization_status": "EXCLUDED_INCOMPATIBLE_WITH_R1Q_BASELINE",
            "coupled_to": [],
            "mutually_exclusive_with": ["BASE-95-RAW-BOM"],
            "note": "100% excluded from all R1-U calculations; ZERO double-counting.",
        },
        {
            "item_id": "U1-CHG-01-BQ25170-CONSOLIDATE",
            "title": "Zero-MPN Consolidation of Stocked TI BQ25170DSGR (8 -> 7 pcs)",
            "delta_base_cny": -8.90,
            "dependency_class": "INDEPENDENT_ZERO_ARCH_ZERO_MPN",
            "realization_status": "PUBLIC_CATALOG_IN_STOCK_PRIMARY_PDF_VERIFIED",
            "coupled_to": ["OWNER_ORDER_CONSOLIDATION_APPROVAL"],
            "mutually_exclusive_with": ["EXCL-SGM40561-OOS"],
            "note": "Primary PDF TI SLUSDJ8A verified; LCSC IN_STOCK; replaces OOS SGM40561 safely.",
        },
        {
            "item_id": "U1-CH-01A-SAME-MPN-LCSC-CORE6",
            "title": "Same-MPN Domestic Shift to LCSC (6 Core Deep-Stock ICs/Caps)",
            "delta_base_cny": -116.58,
            "dependency_class": "INDEPENDENT_ZERO_ARCH_ZERO_MPN",
            "realization_status": "PUBLIC_CATALOG_ESTIMATE_NOT_RFQ",
            "coupled_to": ["DIGIKEY_CN_300_RMB_FLOOR_CHECK_PASSES_404P21"],
            "mutually_exclusive_with": ["U1-CH-01A-FLOOR4-RETAIN-06D-07B", "HIST-R1R-MINUS-79"],
            "note": "Moves U5-06B/06D/07B/24A/05R/Q01 exact same MPNs to LCSC; remaining digikey.cn cart = ¥404.21 >= ¥300.00.",
        },
        {
            "item_id": "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
            "title": "Same-MPN Domestic Shift to LCSC (5 Discretes/Passives)",
            "delta_base_cny": -35.15,
            "dependency_class": "INDEPENDENT_ZERO_ARCH_ZERO_MPN",
            "realization_status": "PUBLIC_CATALOG_ESTIMATE_NOT_RFQ",
            "coupled_to": ["DIGIKEY_CN_300_RMB_FLOOR_CHECK_PASSES_356P86"],
            "mutually_exclusive_with": ["HIST-R1R-MINUS-79"],
            "note": "Moves U5-05B/05D/O03/Q06/O06 exact same MPNs to LCSC; remaining digikey.cn cart = ¥356.86 >= ¥300.00.",
        },
        {
            "item_id": "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
            "title": "digikey.cn CNY/RMB Checkout >=¥300 Free SF Express DDP Shipping",
            "delta_base_cny": -180.00,
            "dependency_class": "COUPLED_TO_DIGIKEY_300_RMB_FLOOR",
            "realization_status": "PUBLIC_DISTRIBUTOR_POLICY_VERIFIED_2026_12_10",
            "coupled_to": ["DIGIKEY_CN_CART_GE_300_RMB"],
            "mutually_exclusive_with": [],
            "note": "Eliminates ¥180 USD overseas freight ONLY while retained digikey.cn CNY cart >= ¥300.00 RMB (or cart == ¥0.00 if fully localized).",
        },
        {
            "item_id": "U1-DISC-01-COMPAT-LCSC-RAW",
            "title": "Compatible Discrete LCSC Swaps (1SS400CMT2R, SSM3K15AMFV, RT0402 E96, 10M Reused)",
            "delta_base_cny": -101.85,
            "dependency_class": "INDEPENDENT_OF_LM66200_COUPLED_TO_CART_FLOOR_AND_00_04",
            "realization_status": "PUBLIC_CATALOG_ESTIMATE_PENDING_00_04",
            "coupled_to": ["U1-CH-01A-FLOOR4-RETAIN-06D-07B", "00_MASTER_AND_04_ME_APPROVAL"],
            "mutually_exclusive_with": ["REVOKED-SYS-IC-02-LM66200", "U1-CH-01A-SAME-MPN-LCSC-CORE6", "HIST-R1R-MINUS-79"],
            "note": "Requires pairing with U1-CH-01A-FLOOR4 (retaining U5-06D+U5-07B on digikey.cn, +¥23.45) so digikey.cn cart = ¥303.20 >= ¥300.00 (net incremental delta -¥78.40).",
        },
        {
            "item_id": "U1-PCB-01-6L-3IN1-PANEL",
            "title": "Independent 6-Layer 0.8mm ENIG + Included POFV 3-in-1 Paid Panel (<=50x50mm)",
            "delta_base_cny": -160.00,
            "dependency_class": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "realization_status": "PUBLIC_FACTORY_TARIFF_NOT_RFQ",
            "coupled_to": ["00_MASTER_AND_04_ME_PANEL_DFM", "SEPARATE_POFV_APPROVAL_IF_USED"],
            "mutually_exclusive_with": ["REVOKED-SYS-PCB-02-4L-PANEL"],
            "note": "Independent of failed LM66200 & 4L! Explicitly does NOT authorize formal PCB edit or POFV.",
        },
        {
            "item_id": "U1-FPC-01-2L-3IN1-PANEL",
            "title": "Independent 2-Layer 0.11mm RA-Cu PI FPC 3-in-1 Panel (<=10x10cm)",
            "delta_base_cny": -30.00,
            "dependency_class": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "realization_status": "PUBLIC_FACTORY_TARIFF_NOT_RFQ",
            "coupled_to": ["04_ME_FPC_STIFFENER_CHECK"],
            "mutually_exclusive_with": [],
            "note": "Independent of failed LM66200.",
        },
        {
            "item_id": "U1-BAT-01-4CELL-MOQ-3PLUS3",
            "title": "4-Cell Public-Mold Sample MOQ 5+4 -> 3+3 (PACK-142 Priority)",
            "delta_base_cny": -190.00,
            "dependency_class": "COUPLED_TO_RFQ_01_02",
            "realization_status": "UNKNOWN_BLOCKED_PENDING_RFQ01_02",
            "coupled_to": ["RFQ-01", "RFQ-02", "SIGNED_CELL_DCIR_AND_SOA"],
            "mutually_exclusive_with": [],
            "note": "Preserves all 4 cells; 0/5 formal RFQs sent -> unconfirmed estimate only.",
        },
        {
            "item_id": "U1-ME-01-JLC3DP-3201PAF-1SET",
            "title": "JLC3DP 3201PA-F SLS Black 1 A0 Set (15.2g) vs 2 Sets",
            "delta_base_cny": -95.00,
            "dependency_class": "COUPLED_TO_RFQ_04_AND_04_ME",
            "realization_status": "PUBLIC_FACTORY_TARIFF_NO_STL_DFM_QUOTE",
            "coupled_to": ["RFQ-04", "04_ME_FROZEN_STL_AND_OWNER_DISCLOSURE"],
            "mutually_exclusive_with": [],
            "note": "Accepts 0 spare shells in QTY=1 cash; ZERO private CAD uploaded now.",
        },
        {
            "item_id": "U1-ME-02-POGO-SPK-DOCK-RFQ",
            "title": "Standard 8P Magnetic QR + 12x7x2mm Open-Ear Speakers + SLA Dock",
            "delta_base_cny": -72.00,
            "dependency_class": "COUPLED_TO_RFQ_03_04_05",
            "realization_status": "UNKNOWN_BLOCKED_PENDING_RFQ03_04_05",
            "coupled_to": ["RFQ-03", "RFQ-04", "RFQ-05", "04_ME_CAVITY_AND_ACOUSTIC_VERIFY"],
            "mutually_exclusive_with": [],
            "note": "0/5 formal RFQs sent -> unconfirmed estimate only.",
        },
        {
            "item_id": "U1-FIN-01-POST-RFQ-RESERVE-60",
            "title": "Post-RFQ Contingency Reserve Rebalance (¥150 -> ¥60 ONLY After 5/5 Signed RFQs)",
            "delta_base_cny": -90.00,
            "dependency_class": "COUPLED_TO_ALL_5_SIGNED_RFQS",
            "realization_status": "CONDITIONAL_POLICY_POST_RFQ_ONLY",
            "coupled_to": ["RFQ-01", "RFQ-02", "RFQ-03", "RFQ-04", "RFQ-05"],
            "mutually_exclusive_with": [],
            "note": "Strictly barred until all 5 RFQs return binding quotes; ¥240 consumables remain 100% intact.",
        },
        {
            "item_id": "EXCL-SGM40561-OOS",
            "title": "SGM40561-4.35 + TP4057 Domestic Charger Swap (EXCLUDED)",
            "delta_base_cny": -52.68,
            "dependency_class": "BLOCKED_SUPPLY_OOS",
            "realization_status": "BLOCKED_LCSC_OOS_AND_NO_PRIMARY_PDF",
            "coupled_to": ["STOCKED_4P35V_ALTERNATE_QUALIFICATION"],
            "mutually_exclusive_with": ["U1-CHG-01-BQ25170-CONSOLIDATE"],
            "note": "LCSC OUT_OF_STOCK re-verified 2026-12-10; excluded in favor of stocked TI BQ25170DSGR.",
        },
        {
            "item_id": "EXCL-PDM-T3902-UNAUTHORIZED",
            "title": "TDK MMICT390200012 PDM Mic Migration (EXCLUDED)",
            "delta_base_cny": -42.16,
            "dependency_class": "COUPLED_TO_02FW_PDM_UNAUTHORIZED",
            "realization_status": "BLOCKED_UNAUTHORIZED_DEC93_DEC101",
            "coupled_to": ["02_FW_PDM_MIGRATION_AUTHORIZATION"],
            "mutually_exclusive_with": [],
            "note": "LCSC stocked (5,672 pcs), but PDM migration remains unauthorized under DEC-93/DEC-101.",
        },
        {
            "item_id": "EXCL-CD-ECO-02-UNAPPROVED",
            "title": "CD-ECO-02 MMDT3946V-TP 180-deg Rotation (CANDIDATE ONLY; CD-ECO-03 PROHIBITED)",
            "delta_base_cny": -26.22,
            "net_delta_under_digikey_floor_cny": -2.32,
            "dependency_class": "UNAPPROVED_CANDIDATE_COUPLED_TO_CART_FLOOR",
            "realization_status": "UNAPPROVED_CANDIDATE_ONLY",
            "coupled_to": ["OWNER_AND_00_APPROVAL", "DIGIKEY_CN_300_RMB_FLOOR"],
            "mutually_exclusive_with": [],
            "note": "Removing U5-05J (¥38.50) from ¥303.20 digikey.cn cart drops cart to ¥264.70 < ¥300.00, forcing retention of U5-24A (+¥23.90 vs LCSC) so net saving is only -¥2.32 unless DigiKey is fully zeroed! CD-ECO-03 remains STRICTLY PROHIBITED.",
        },
    ]

    return {
        "schema_version": "ZYD_HALO_SCM_R1U_U0_DEPENDENCY_COST_LEDGER_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "inherited_closed_r1t_remediations_not_repeated": {
            "R1S-GPT-SCM-01_81_CNY_and_10_CNY_drift": "CLOSED_IN_R1T_DEC95 (inherited as verified; NOT re-researched)",
            "R1S-GPT-SCM-02_global_impossibility_retraction": "CLOSED_IN_R1T_DEC96 (inherited; all R1-U conclusions strictly scoped to finite evaluated candidates)",
        },
        "authoritative_retained_baseline": {
            "source_commit": FIXED_RAW_BOM_COMMIT,
            "source_path": "sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv",
            "source_blob": "74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02",
            "row_count": len(raw_rows),
            "raw_95_line_subtotal_cny": raw_95_sum,
            "overseas_digikey_freight_cny": OVERSEAS_FREIGHT_CNY,
            "digikey_us_active_parts_subtotal_cny": dk_opt_sum,
            "executable_a0_cash_lab_cny": exec_lab,
            "axi_xray_surcharge_cny": AXI_SURCHARGE_CNY,
            "executable_a0_cash_axi_cny": exec_axi,
            "historical_r1r_conditional_delta_cny": -79.00,
            "historical_r1r_conditional_reference_lab_cny": 3206.42,
            "historical_r1l_71p11_excluded": True,
            "historical_r1r_79p00_double_count_prevented": True,
        },
        "cost_gate_v2_baseline_verdict": {
            "hard_gate_cny": HARD_GATE_CNY,
            "optimization_target_cny": OPT_TARGET_CNY,
            "baseline_verdict_2000": "FAIL",
            "baseline_verdict_1500": "FAIL",
            "baseline_gap_vs_2000_lab_cny": round2(exec_lab - HARD_GATE_CNY),
            "baseline_gap_vs_1500_lab_cny": round2(exec_lab - OPT_TARGET_CNY),
        },
        "strict_accounting_layer_separation_cny": t0_prev["accounting_separation"]["strict_cost_layer_decomposition_cny"],
        "qty5_pilot_amortized_reference_isolated_cny": t0_prev["accounting_separation"]["qty5_pilot_amortized_reference_isolated_cny"],
        "qty5_never_used_as_qty1_pass": True,
        "consumables_240_intact_across_all_scenarios": True,
        "dec97_revocation_and_sensitivity_reconciliation": {
            "revoked_levers": {
                "SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE": {
                    "revoked_delta_base_cny": -170.87,
                    "revoked_delta_opt_cny": -178.00,
                    "revoked_delta_cons_cny": -155.00,
                    "basis": "DEC-97 + fixed 00 R1-T 839bebf4 (LM66200 bus collapse 1.145306V/1.148739V, 1,585.493mA >> TB6 10mA; 8/8 commercial ideal diodes failed)",
                },
                "SYS-PCB-02-4L-3IN1-PANEL": {
                    "revoked_delta_base_cny": -430.00,
                    "revoked_delta_opt_cny": -450.00,
                    "revoked_delta_cons_cny": -400.00,
                    "basis": "DEC-97 + DEC-101 (coupled to revoked LM66200 FP reduction AND 4-layer PCB unauthorized)",
                },
            },
            "total_revoked_base_expectation_cny": round2(revoked_lm66200_base + revoked_4l_panel_base),
            "historical_r1t_tier2a_base_lab_cny": hist_tier2a_base,
            "sensitivity_reference_2380p73_formula": "1779.86 + 170.87 + 430.00 = 2380.73 CNY EXACT",
            "sensitivity_reference_2380p73_cny": sensitivity_ref_2380,
            "sensitivity_reference_classification": "SENSITIVITY_REFERENCE_ONLY_NOT_NEW_REAL_COST",
            "why_2380p73_is_not_real_cost": [
                "Still embeds SGM40561 (-¥52.68) which is OUT_OF_STOCK on LCSC (re-verified 2026-12-10).",
                "Still embeds TDK T3902 PDM mic (-¥42.16) which is UNAUTHORIZED under DEC-93/DEC-101.",
                "Still embeds unapproved CD-ECO-02 (-¥26.22) and unverified domestic 6-WSON TPS3808 channel.",
                "Still embeds 0/5 unquoted RFQs (4-cell MOQ -¥190, 3DP -¥95, Pogo/Spk/Dock -¥72).",
                "Simultaneously omits independent 6L paid panel (-¥160) and independent discrete localization.",
            ],
            "historical_tier2_archive": {
                "R1T_TIER_2A_BASE_LAB_CNY": 1779.86,
                "R1T_TIER_2B_BASE_LAB_CNY": 1689.86,
                "R1T_TIER_2A_WITH_BQ25170_BASE_LAB_CNY": 1823.64,
                "archive_status": "HISTORICAL_REVOKED_ARCHIVE_ONLY_DO_NOT_USE_AS_ACTIVE_PROJECTION",
            },
        },
        "item_dependency_and_realization_register": item_dependency_register,
    }


def build_u1_candidates(by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    # Verify exact raw BOM subtotals for every independent lever directly from the 95-line CSV!
    def bom_sum(ids: List[str]) -> float:
        return round2(sum(by_id[i]["_cash_opt"] for i in ids))

    core6_ids = ["U5-06B", "U5-06D", "U5-07B", "U5-24A", "U5-05R", "U5-Q01"]
    core4_floor_ids = ["U5-06B", "U5-24A", "U5-05R", "U5-Q01"]
    pass5_ids = ["U5-05B", "U5-05D", "U5-O03", "U5-Q06", "U5-O06"]
    disc6_ids = ["U5-Q02", "U5-Q05", "U5-05F", "U5-05Q", "U5-O11", "U5-O04"]

    assert bom_sum(["U5-01"]) == 54.56
    assert bom_sum(["U5-04", "U5-36"]) == 71.18
    assert bom_sum(core6_ids) == 219.73
    assert bom_sum(core4_floor_ids) == 153.78
    assert bom_sum(pass5_ids) == 47.35
    assert bom_sum(disc6_ids) == 119.61
    assert bom_sum(["U5-29"]) == 560.00
    assert bom_sum(["U5-30"]) == 95.00
    assert bom_sum(["U5-27", "U5-28"]) == 355.00
    assert bom_sum(["U5-32"]) == 140.00
    assert bom_sum(["U5-18", "U5-15", "U5-38"]) == 164.00
    assert bom_sum(["U5-42"]) == 150.00

    levers: List[Dict[str, Any]] = [
        {
            "lever_id": "U1-MCU-00-KEEP-ESP32S3",
            "pillar": "1_MCU_BASELINE",
            "title": "Retain ESP32-S3FH4R2 (¥54.56 / 1.66% of A0; Zero FW/HW Risk)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-01"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 54.56,
            "candidate_cash_base_cny": 54.56,
            "delta_opt_cny": 0.00,
            "delta_base_cny": 0.00,
            "delta_cons_cny": 0.00,
            "mpn_and_primary_spec": "Espressif ESP32-S3FH4R2 (QFN-56 7.0x7.0x0.90mm MAX, LCSC IN_STOCK @ ¥27.28, buy=2)",
            "evidence_grade": "VERIFIED_PUBLIC_CATALOG",
            "mutually_exclusive_with": [],
            "approval_status": "RETAINED_BASELINE",
            "engineering_prerequisites": ["None (baseline retained)"],
        },
        {
            "lever_id": "U1-CHG-01-BQ25170-CONSOLIDATE",
            "pillar": "2_CHARGER_STOCKED_FALLBACK",
            "title": "Zero-MPN Consolidation of Stocked TI BQ25170DSGR (8 -> 7 pcs; Replaces OOS SGM40561)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-04", "U5-36"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 71.18,
            "candidate_cash_base_cny": 62.28,
            "delta_opt_cny": -8.90,
            "delta_base_cny": -8.90,
            "delta_cons_cny": -8.90,
            "mpn_and_primary_spec": "TI BQ25170DSGR (Primary PDF SLUSDJ8A p.6/p.14/p.32: WSON-8 2.10x2.10x0.80mm MAX, 4.20V/4.35V +/-0.5% @25C / +/-0.8% full temp, NTC TS, LCSC IN_STOCK @ ¥8.90, 6 design + 1 spare = 7 pcs)",
            "evidence_grade": "PRIMARY_PDF_SLUSDJ8A_AND_LCSC_IN_STOCK_2026_12_10",
            "mutually_exclusive_with": ["EXCL-SGM40561-OOS"],
            "approval_status": "CONDITIONAL_PENDING_OWNER_APPROVAL",
            "engineering_prerequisites": ["Zero HW/FW/ME change; reduces spare count 2 -> 1"],
        },
        {
            "lever_id": "U1-CH-01A-SAME-MPN-LCSC-CORE6",
            "pillar": "3_SAME_MPN_DOMESTIC_SOURCING",
            "title": "Same-MPN LCSC Shift — 6 Core Deep-Stock ICs/Caps (Zero MPN/EE/FW/ME Change)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": core6_ids,
            "digikey_cart_removed_cny": 219.73,
            "baseline_cash_cny": 219.73,
            "candidate_cash_base_cny": 103.15,
            "delta_opt_cny": -130.00,
            "delta_base_cny": -116.58,
            "delta_cons_cny": -92.00,
            "mpn_and_primary_spec": "Exact same MPNs on LCSC (2026-12-10 IN_STOCK): TLV9041IDCKR C4366362 (¥10.85), REF3312AIDBZR C183104 (¥25.00), CSD85301Q2 C544396 (¥17.50), T527I107M006ATE100 C2158911 (¥14.20), TLV9022DSGR C2985525 (¥21.50), TLV9002SIRUGR C2985537 (¥14.10)",
            "evidence_grade": "PUBLIC_LCSC_SAME_MPN_2026_12_10",
            "mutually_exclusive_with": ["U1-CH-01A-FLOOR4-RETAIN-06D-07B", "U1-DISC-01-COMPAT-LCSC-RAW"],
            "approval_status": "CONDITIONAL_PENDING_OWNER_APPROVAL",
            "engineering_prerequisites": ["Zero MPN/EE/FW/ME change; leaves digikey.cn cart ¥404.21 (or ¥356.86 with PASSIVE5) >= ¥300.00 RMB"],
        },
        {
            "lever_id": "U1-CH-01A-FLOOR4-RETAIN-06D-07B",
            "pillar": "3_SAME_MPN_DOMESTIC_SOURCING",
            "title": "Same-MPN LCSC Shift — 4 Core ICs/Caps (Retains U5-06D & U5-07B on digikey.cn for >=¥300 Cart Floor!)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": core4_floor_ids,
            "digikey_cart_removed_cny": 153.78,
            "baseline_cash_cny": 153.78,
            "candidate_cash_base_cny": 60.65,
            "delta_opt_cny": -104.00,
            "delta_base_cny": -93.13,
            "delta_cons_cny": -74.00,
            "mpn_and_primary_spec": "Moves U5-06B/24A/05R/Q01 to LCSC while keeping U5-06D (¥31.13, +¥6.13 vs LCSC) & U5-07B (¥34.82, +¥17.32 vs LCSC) on digikey.cn so paired U1-DISC-01 retains ¥303.20 >= ¥300.00 RMB free DDP shipping!",
            "evidence_grade": "PUBLIC_LCSC_SAME_MPN_AND_DIGIKEY_FLOOR_ARBITRAGE",
            "mutually_exclusive_with": ["U1-CH-01A-SAME-MPN-LCSC-CORE6"],
            "approval_status": "CONDITIONAL_PENDING_OWNER_APPROVAL",
            "engineering_prerequisites": ["Zero MPN/EE/FW/ME change; optimal minimum-penalty pair (+¥23.45) to preserve ¥180 free shipping when U1-DISC-01 is active"],
        },
        {
            "lever_id": "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
            "pillar": "3_SAME_MPN_DOMESTIC_SOURCING",
            "title": "Same-MPN LCSC Shift — 5 Discretes/Passives (Zero MPN/EE/FW/ME Change)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": pass5_ids,
            "digikey_cart_removed_cny": 47.35,
            "baseline_cash_cny": 47.35,
            "candidate_cash_base_cny": 12.20,
            "delta_opt_cny": -38.00,
            "delta_base_cny": -35.15,
            "delta_cons_cny": -26.00,
            "mpn_and_primary_spec": "Exact same MPNs on LCSC: NTS4101PT1G (¥6.50), MMDT3906V-7 (¥2.10), GRM0335C1H151JA01D (¥0.80), GRM0335C1H221JA01D (¥1.00), RT0402BRD0747K5L/52K3L (¥1.80)",
            "evidence_grade": "PUBLIC_LCSC_SAME_MPN_2026_12_10",
            "mutually_exclusive_with": [],
            "approval_status": "CONDITIONAL_PENDING_OWNER_APPROVAL",
            "engineering_prerequisites": ["Zero MPN/EE/FW/ME change; live checkout lot/MOQ confirmation"],
        },
        {
            "lever_id": "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
            "pillar": "4_FREIGHT_AND_CHANNEL_POLICY",
            "title": "digikey.cn CNY/RMB Checkout (>=¥300 RMB -> ¥0 SF Express DDP Shipping; Keeps Genuine I2S & WSON!)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["OVERSEAS_DK_FREIGHT"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 180.00,
            "candidate_cash_base_cny": 0.00,
            "delta_opt_cny": -180.00,
            "delta_base_cny": -180.00,
            "delta_cons_cny": -150.00,
            "mpn_and_primary_spec": "Official digikey.cn CNY delivery policy (verified 2026-12-10): >=¥300 RMB -> ¥0 SF Express DDP (13% VAT incl.). Retains genuine DMM-4026 I2S mic, REF35250YBHR, 0.80mm WSON TPS3808G12/G25DRVR, and USB4505!",
            "evidence_grade": "OFFICIAL_DIGIKEY_CN_POLICY_2026_12_10",
            "mutually_exclusive_with": [],
            "approval_status": "CONDITIONAL_PENDING_OWNER_CHECKOUT",
            "engineering_prerequisites": ["HARD CART-FLOOR CONSTRAINT: Retained digikey.cn CNY subtotal MUST be >= ¥300.00 RMB (asserted programmatically in every bundle!)"],
        },
        {
            "lever_id": "U1-DISC-01-COMPAT-LCSC-RAW",
            "pillar": "5_INDEPENDENT_COMPATIBLE_DISCRETES",
            "title": "Compatible Discrete LCSC Swaps (1SS400CMT2R, SSM3K15AMFV, Yageo RT0402 E96, 10M Reused)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": disc6_ids,
            "digikey_cart_removed_cny": 119.61,
            "baseline_cash_cny": 119.61,
            "candidate_cash_base_cny": 17.76,
            "delta_opt_cny": -112.00,
            "delta_base_cny": -101.85,
            "delta_cons_cny": -78.00,
            "mpn_and_primary_spec": "ROHM 1SS400CMT2R (SOD-923 0.40mm, ¥1.64), Toshiba SSM3K15AMFV,L3F (¥1.72), Yageo RT0402 0.1% E96 thin-film (U5-05F ¥9.60, U5-05Q ¥2.40, U5-O11 ¥2.40 — NO thick-film!), 10M 0201 reused (¥0.00)",
            "evidence_grade": "PUBLIC_LCSC_CATALOG_PENDING_00_04",
            "mutually_exclusive_with": ["U1-CH-01A-SAME-MPN-LCSC-CORE6", "REVOKED-SYS-IC-02-LM66200"],
            "approval_status": "CONDITIONAL_PENDING_00_04_OWNER",
            "engineering_prerequisites": [
                "MUST pair with U1-CH-01A-FLOOR4 (retaining U5-06D+U5-07B on digikey.cn) to satisfy >=¥300 RMB cart floor (¥303.20)",
                "00_MASTER primary PDF sign-off for 1SS400CMT2R & SSM3K15AMFV; 04_ME area check for 0402 RT0402 thin-film",
                "Preserves low-OD t_PD comparator gate (BLOCKED) and thin-film 0.1% specification",
            ],
        },
        {
            "lever_id": "U1-PCB-01-6L-3IN1-PANEL",
            "pillar": "6_INDEPENDENT_6L_PCB_PANEL",
            "title": "Independent 6-Layer 0.8mm ENIG + Included POFV 3-in-1 Paid Panel (<=50x50mm; NO Formal PCB/POFV Approval!)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-29"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 560.00,
            "candidate_cash_base_cny": 400.00,
            "delta_opt_cny": -180.00,
            "delta_base_cny": -160.00,
            "delta_cons_cny": -120.00,
            "mpn_and_primary_spec": "JLC China Domestic (jlc.com) Paid 6L 0.80mm FR-4 ENIG + included POFV <=50x50mm 5-set panel (EXCLUDES ¥0 1.6mm free coupon; ordinary TH priority retained)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NOT_FORMAL_RFQ",
            "mutually_exclusive_with": ["REVOKED-SYS-PCB-02-4L-PANEL"],
            "approval_status": "CONDITIONAL_PENDING_00_04_OWNER_NO_PCB_OR_POFV_APPROVAL",
            "engineering_prerequisites": [
                "GOVERNANCE BOUNDARY: 6L panel candidate does NOT authorize formal PCB edit or POFV approval (ordinary TH priority intact; POFV requires separate sign-off)",
                "00_MASTER & 04_ME mouse-bite/V-cut depanel clearance (+/-0.15mm)",
                "Live jlc.com Gerber checkout confirming 0.8mm thickness & ENIG gold area",
            ],
        },
        {
            "lever_id": "U1-FPC-01-2L-3IN1-PANEL",
            "pillar": "7_FPC_PANEL",
            "title": "Independent 2-Layer 0.11mm RA-Cu PI FPC 3-in-1 Panel (<=10x10cm)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-30"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 95.00,
            "candidate_cash_base_cny": 65.00,
            "delta_opt_cny": -40.00,
            "delta_base_cny": -30.00,
            "delta_cons_cny": -15.00,
            "mpn_and_primary_spec": "JLC China Domestic 2L 0.11mm RA-Cu PI FPC <=10x10cm 5-set panel",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NOT_FORMAL_RFQ",
            "mutually_exclusive_with": [],
            "approval_status": "CONDITIONAL_PENDING_00_04_OWNER",
            "engineering_prerequisites": ["04_ME dynamic hinge bend-radius & stiffener verification", "Live jlc.com Gerber quote"],
        },
        {
            "lever_id": "U1-BAT-01-4CELL-MOQ-3PLUS3",
            "pillar": "8_FOUR_CELL_BATTERY_MOQ",
            "title": "Keep 4 Cells: Shenzhen Public-Mold Sample MOQ 5+4 -> 3+3 (PACK-142 Priority; Pending RFQ-01/02)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-27", "U5-28"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 355.00,
            "candidate_cash_base_cny": 165.00,
            "delta_opt_cny": -220.00,
            "delta_base_cny": -190.00,
            "delta_cons_cny": -120.00,
            "mpn_and_primary_spec": "Public-mold LP400718 (3x ¥25 = ¥75) + GRP220535 HV 4.35V (3x ¥30 = ¥90); preserves all 4 cells (+¥75 if PACK-149 locked)",
            "evidence_grade": "CONDITIONAL_PENDING_RFQ01_02_NO_SIGNED_QUOTE",
            "mutually_exclusive_with": [],
            "approval_status": "BLOCKED_PENDING_RFQ01_02",
            "engineering_prerequisites": ["Binding RFQ-01 & RFQ-02 quotes (0/5 sent)", "Signed DCIR vs SOC/temp, 3-10ms/50-200ms SOA curves & weighed mass"],
        },
        {
            "lever_id": "U1-ME-01-JLC3DP-3201PAF-1SET",
            "pillar": "9_MECHANICAL_ENCLOSURE_AND_HARDWARE",
            "title": "JLC3DP 3201PA-F SLS Black: 1 A0 Set (15.2g, ¥1.13/g + Start Fee = ¥45 vs 2 Sets ¥140)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-32"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 140.00,
            "candidate_cash_base_cny": 45.00,
            "delta_opt_cny": -105.00,
            "delta_base_cny": -95.00,
            "delta_cons_cny": -70.00,
            "mpn_and_primary_spec": "JLC3DP China Domestic SLS 3201PA-F (public ¥1.13/g, 15.2g = ¥17.18 material + start/post ≈ ¥45; 0 spare shell)",
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NO_STL_DFM_QUOTE",
            "mutually_exclusive_with": [],
            "approval_status": "BLOCKED_PENDING_RFQ04_AND_04_ME",
            "engineering_prerequisites": ["04_ME frozen STL & Owner disclosure authorization (ZERO private CAD uploaded now)"],
        },
        {
            "lever_id": "U1-ME-02-POGO-SPK-DOCK-RFQ",
            "pillar": "9_MECHANICAL_ENCLOSURE_AND_HARDWARE",
            "title": "Shenzhen Standard 8P Magnetic QR + 12x7x2mm Open-Ear Speakers + SLA Dock Shell",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-18", "U5-15", "U5-38"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 164.00,
            "candidate_cash_base_cny": 92.00,
            "delta_opt_cny": -88.00,
            "delta_base_cny": -72.00,
            "delta_cons_cny": -45.00,
            "mpn_and_primary_spec": "Shenzhen standard 2x4 1.27mm magnetic QR pogo (zero-mold MECH-11) + 12x7x2mm speaker + JLC3DP SLA dock",
            "evidence_grade": "CONDITIONAL_PENDING_RFQ03_04_05_NO_SIGNED_QUOTE",
            "mutually_exclusive_with": [],
            "approval_status": "BLOCKED_PENDING_RFQ03_04_05",
            "engineering_prerequisites": ["Binding RFQ-03/04/05 quotes (0/5 sent)", "04_ME Pin7 0.18mm recess, <=50mOhm, IPX4 & acoustic SPL verification"],
        },
        {
            "lever_id": "U1-FIN-01-POST-RFQ-RESERVE-60",
            "pillar": "10_POST_RFQ_RESERVE_POLICY",
            "title": "Post-RFQ Contingency Reserve Rebalance (¥150 -> ¥60 ONLY After All 5/5 Signed RFQs!)",
            "independent_of_lm66200_and_4l": True,
            "affected_bom_ids": ["U5-42"],
            "digikey_cart_removed_cny": 0.00,
            "baseline_cash_cny": 150.00,
            "candidate_cash_base_cny": 60.00,
            "delta_opt_cny": -90.00,
            "delta_base_cny": -90.00,
            "delta_cons_cny": -50.00,
            "mpn_and_primary_spec": "Policy contingency rebalance ONLY after RFQ-01..05 binding quotes (¥240.00 mandatory consumables 100% INTACT!)",
            "evidence_grade": "CONDITIONAL_POLICY_POST_RFQ_ONLY",
            "mutually_exclusive_with": [],
            "approval_status": "CONDITIONAL_POST_RFQ_ONLY",
            "engineering_prerequisites": ["HARD GATE: Barred until 5/5 formal RFQs return binding quotes; ¥240 consumables untouched"],
        },
    ]

    lever_map = {lv["lever_id"]: lv for lv in levers}

    def eval_bundle(bundle_id: str, title: str, lever_ids: List[str], notes: str) -> Dict[str, Any]:
        seen_bom: set = set()
        for lid in lever_ids:
            lv = lever_map[lid]
            for bid in lv["affected_bom_ids"]:
                assert bid not in seen_bom, f"BOM overlap on {bid} in {bundle_id}"
                seen_bom.add(bid)
            for mx in lv["mutually_exclusive_with"]:
                assert mx not in lever_ids, f"Mutex violation {lid} vs {mx} in {bundle_id}"

        d_opt = round2(sum(lever_map[lid]["delta_opt_cny"] for lid in lever_ids))
        d_base = round2(sum(lever_map[lid]["delta_base_cny"] for lid in lever_ids))
        d_cons = round2(sum(lever_map[lid]["delta_cons_cny"] for lid in lever_ids))

        dk_removed = round2(sum(lever_map[lid]["digikey_cart_removed_cny"] for lid in lever_ids))
        dk_remaining = round2(623.94 - dk_removed)
        if "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE" in lever_ids:
            assert dk_remaining >= DIGIKEY_CN_FREE_SHIPPING_MIN_CNY or dk_remaining == 0.0, (
                f"digikey.cn cart-floor violated in {bundle_id}: remaining {dk_remaining} < {DIGIKEY_CN_FREE_SHIPPING_MIN_CNY}"
            )

        lab_opt = round2(3285.42 + d_opt)
        lab_base = round2(3285.42 + d_base)
        lab_cons = round2(3285.42 + d_cons)
        axi_opt = round2(lab_opt + AXI_SURCHARGE_CNY)
        axi_base = round2(lab_base + AXI_SURCHARGE_CNY)
        axi_cons = round2(lab_cons + AXI_SURCHARGE_CNY)

        return {
            "scenario_id": bundle_id,
            "title": title,
            "lever_ids": lever_ids,
            "independent_of_lm66200_4l_pdm_sgm40561": True,
            "zero_bom_overlap_verified": True,
            "zero_mutex_violation_verified": True,
            "consumables_240_retained": True,
            "digikey_cn_remaining_cart_cny": dk_remaining,
            "digikey_cn_300_rmb_floor_satisfied": (dk_remaining >= DIGIKEY_CN_FREE_SHIPPING_MIN_CNY or dk_remaining == 0.0),
            "delta_opt_cny": d_opt,
            "delta_base_cny": d_base,
            "delta_cons_cny": d_cons,
            "projected_lab_opt_cny": lab_opt,
            "projected_lab_base_cny": lab_base,
            "projected_lab_cons_cny": lab_cons,
            "projected_axi_opt_cny": axi_opt,
            "projected_axi_base_cny": axi_base,
            "projected_axi_cons_cny": axi_cons,
            "gap_vs_2000_lab_opt_cny": round2(lab_opt - HARD_GATE_CNY),
            "gap_vs_2000_lab_base_cny": round2(lab_base - HARD_GATE_CNY),
            "gap_vs_2000_lab_cons_cny": round2(lab_cons - HARD_GATE_CNY),
            "gap_vs_1500_lab_opt_cny": round2(lab_opt - OPT_TARGET_CNY),
            "gap_vs_1500_lab_base_cny": round2(lab_base - OPT_TARGET_CNY),
            "gap_vs_1500_lab_cons_cny": round2(lab_cons - OPT_TARGET_CNY),
            "reduction_pct_base_lab": round2((-d_base / 3285.42) * 100.0),
            "meets_2000_hard_gate_base_lab": lab_base <= HARD_GATE_CNY,
            "meets_2000_hard_gate_opt_lab": lab_opt <= HARD_GATE_CNY,
            "meets_1500_target_opt_lab": lab_opt <= OPT_TARGET_CNY,
            "cost_gate_v2_verdict": "PASS" if lab_base <= HARD_GATE_CNY else "FAIL",
            "executable_today_without_rfq_or_approvals": False,
            "notes": notes,
        }

    scenarios = {
        "U0_BASELINE_EXECUTABLE_TODAY": {
            "scenario_id": "U0_BASELINE_EXECUTABLE_TODAY",
            "title": "Authoritative R1-Q Fixed 95-Line BOM + DigiKey US Overseas Freight",
            "lever_ids": ["U1-MCU-00-KEEP-ESP32S3"],
            "independent_of_lm66200_4l_pdm_sgm40561": True,
            "zero_bom_overlap_verified": True,
            "zero_mutex_violation_verified": True,
            "consumables_240_retained": True,
            "digikey_cn_remaining_cart_cny": 623.94,
            "digikey_cn_300_rmb_floor_satisfied": True,
            "delta_opt_cny": 0.00,
            "delta_base_cny": 0.00,
            "delta_cons_cny": 0.00,
            "projected_lab_opt_cny": 3285.42,
            "projected_lab_base_cny": 3285.42,
            "projected_lab_cons_cny": 3285.42,
            "projected_axi_opt_cny": 3363.12,
            "projected_axi_base_cny": 3363.12,
            "projected_axi_cons_cny": 3363.12,
            "gap_vs_2000_lab_opt_cny": 1285.42,
            "gap_vs_2000_lab_base_cny": 1285.42,
            "gap_vs_2000_lab_cons_cny": 1285.42,
            "gap_vs_1500_lab_opt_cny": 1785.42,
            "gap_vs_1500_lab_base_cny": 1785.42,
            "gap_vs_1500_lab_cons_cny": 1785.42,
            "reduction_pct_base_lab": 0.00,
            "meets_2000_hard_gate_base_lab": False,
            "meets_2000_hard_gate_opt_lab": False,
            "meets_1500_target_opt_lab": False,
            "cost_gate_v2_verdict": "FAIL",
            "executable_today_without_rfq_or_approvals": False,
            "notes": "Current verified public-catalog baseline (0/5 formal RFQs). Retains ¥240 consumables.",
        },
        "U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY": eval_bundle(
            "U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY",
            "Zero-MPN / Zero-RFQ Domestic Channel & digikey.cn CNY DDP Free Shipping Only",
            [
                "U1-MCU-00-KEEP-ESP32S3",
                "U1-CHG-01-BQ25170-CONSOLIDATE",
                "U1-CH-01A-SAME-MPN-LCSC-CORE6",
                "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
                "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
            ],
            "Zero MPN/EE/FW/ME/PCB/RFQ dependency! Moves 11 exact same-MPN lines to LCSC + consolidates BQ25170 (8->7) + retains ¥356.86 >= ¥300.00 on digikey.cn CNY DDP for ¥0 freight (-¥340.63 base -> ¥2,944.79 Lab, FAIL vs <=¥2,000 by +¥944.79).",
        ),
        "U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS": eval_bundle(
            "U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS",
            "Zero-MPN Independent 6L Panel + FPC + Stocked BQ25170 + digikey.cn DDP + RFQ-01..05",
            [
                "U1-MCU-00-KEEP-ESP32S3",
                "U1-CHG-01-BQ25170-CONSOLIDATE",
                "U1-CH-01A-SAME-MPN-LCSC-CORE6",
                "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
                "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
                "U1-PCB-01-6L-3IN1-PANEL",
                "U1-FPC-01-2L-3IN1-PANEL",
                "U1-BAT-01-4CELL-MOQ-3PLUS3",
                "U1-ME-01-JLC3DP-3201PAF-1SET",
                "U1-ME-02-POGO-SPK-DOCK-RFQ",
            ],
            "Zero MPN/EE/FW changes; adds conditional 6L panel (does NOT authorize PCB edit/POFV) + FPC panel + 4-cell MOQ 3+3 + 1-set 3DP + Pogo/Spk/Dock RFQs. Base Lab ¥2,397.79 (Opt ¥2,295.52 / Cons ¥2,638.52) -> FAIL vs <=¥2,000 by +¥397.79.",
        ),
        "U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE": eval_bundle(
            "U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE",
            "Independent 6L + Compatible Discrete LCSC Swaps (Floor-Adjusted >=¥300 digikey.cn) + Full ¥150 Reserve",
            [
                "U1-MCU-00-KEEP-ESP32S3",
                "U1-CHG-01-BQ25170-CONSOLIDATE",
                "U1-CH-01A-FLOOR4-RETAIN-06D-07B",
                "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
                "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
                "U1-DISC-01-COMPAT-LCSC-RAW",
                "U1-PCB-01-6L-3IN1-PANEL",
                "U1-FPC-01-2L-3IN1-PANEL",
                "U1-BAT-01-4CELL-MOQ-3PLUS3",
                "U1-ME-01-JLC3DP-3201PAF-1SET",
                "U1-ME-02-POGO-SPK-DOCK-RFQ",
            ],
            "Independent of LM66200, 4L, PDM, OOS SGM40561 & unapproved CD-ECO-02; retains U5-06D+U5-07B on digikey.cn (cart ¥303.20 >= ¥300.00 RMB) + full ¥150 reserve + ¥240 consumables. Base Lab ¥2,319.39 (Opt ¥2,209.52 / Cons ¥2,578.52) -> FAIL vs <=¥2,000 by +¥319.39.",
        ),
        "U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE": eval_bundle(
            "U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE",
            "U1_S3 + Post-RFQ ¥150->¥60 Reserve Rebalance (ONLY After 5/5 Signed RFQs; ¥240 Consumables Intact)",
            [
                "U1-MCU-00-KEEP-ESP32S3",
                "U1-CHG-01-BQ25170-CONSOLIDATE",
                "U1-CH-01A-FLOOR4-RETAIN-06D-07B",
                "U1-CH-01B-SAME-MPN-LCSC-PASSIVE5",
                "U1-FR-01-DIGIKEY-CN-RMB-DDP-FREE",
                "U1-DISC-01-COMPAT-LCSC-RAW",
                "U1-PCB-01-6L-3IN1-PANEL",
                "U1-FPC-01-2L-3IN1-PANEL",
                "U1-BAT-01-4CELL-MOQ-3PLUS3",
                "U1-ME-01-JLC3DP-3201PAF-1SET",
                "U1-ME-02-POGO-SPK-DOCK-RFQ",
                "U1-FIN-01-POST-RFQ-RESERVE-60",
            ],
            "Lowest modeled architecture-independent 6L/I2S/BQ25170 scenario ONLY after 5/5 signed RFQs: Base Lab ¥2,229.39 (Opt ¥2,119.52 / Cons ¥2,528.52) -> STILL FAIL vs <=¥2,000 by +¥229.39 (+¥119.52 Opt) and +¥729.39 vs <=¥1,500. Scoped to evaluated finite set; NOT a proof of global impossibility.",
        ),
    }

    counterexamples = [
        {
            "counterexample_id": "CE-01_DIGIKEY_CN_CART_FLOOR_VIOLATION",
            "category": "CHANNEL_COUPLING_TRAP",
            "naive_invalid_combination": "U1-CH-01A (6 core, -¥219.73 cart) + U1-CH-01B (5 passive, -¥47.35 cart) + U1-DISC-01 (6 compat, -¥119.61 cart) + U1-FR-01 (-¥180 free shipping)",
            "computed_remaining_digikey_cart_cny": round2(623.94 - 219.73 - 47.35 - 119.61),
            "policy_threshold_cny": 300.00,
            "violation_amount_cny": round2(300.00 - (623.94 - 219.73 - 47.35 - 119.61)),
            "verdict": "REJECTED_NAIVE_STACKING (Remaining cart ¥237.25 < ¥300.00 RMB fails digikey.cn free shipping & min-order floor!)",
            "remediated_valid_solution": "Pair U1-DISC-01 with U1-CH-01A-FLOOR4 (retain U5-06D ¥31.13 + U5-07B ¥34.82 on digikey.cn, penalty +¥23.45 vs LCSC) -> cart = ¥303.20 >= ¥300.00 RMB, legally preserving ¥180.00 free shipping (+¥156.55 net arbitrage!).",
        },
        {
            "counterexample_id": "CE-02_SGM40561_OOS_PHANTOM_SAVING",
            "category": "SUPPLY_OOS_TRAP",
            "naive_invalid_combination": "Claiming -¥52.68 from SGM40561-4.35YTDE8G/TR (SYS-IC-03B)",
            "live_check_2026_12_10": "LCSC OUT_OF_STOCK (0 pcs) & no verified primary PDF bundled",
            "verdict": "REJECTED_OOS (+¥43.78 phantom saving vs stocked TI BQ25170DSGR consolidation U1-CHG-01 -¥8.90)",
        },
        {
            "counterexample_id": "CE-03_TPS3808_DBVR_HEIGHT_TRAP",
            "category": "PACKAGE_HEIGHT_TRAP",
            "naive_invalid_combination": "Shifting TPS3808G12/G25 to LCSC stocked SOT-23-6 DBVR",
            "primary_pdf_fact": "TI SBVS050: SOT-23-6 DBVR = 1.45 mm MAX vs 6-WSON DRVR = 0.80 mm MAX (violates APG_R <= 0.74 mm & F.Cu Front <= 0.86 mm!)",
            "verdict": "REJECTED_ME_HEIGHT (Keep genuine 0.80 mm 6-WSON DRVR on digikey.cn CNY DDP!)",
        },
        {
            "counterexample_id": "CE-04_SENSITIVITY_2380P73_NOT_REAL_COST",
            "category": "SENSITIVITY_MISUSE_TRAP",
            "formula": "1779.86 + 170.87 + 430.00 = 2380.73 CNY",
            "verdict": "REJECTED_AS_REAL_COST (Sensitivity reference ONLY — still hides OOS SGM40561, unauthorized PDM T3902, unapproved CD-ECO-02, and 0/5 RFQs!)",
        },
        {
            "counterexample_id": "CE-05_CD_ECO_02_CART_FLOOR_EROSION",
            "category": "UNAPPROVED_CANDIDATE_COUPLING",
            "naive_invalid_combination": "Adding unapproved CD-ECO-02 (U5-05J ¥38.50 -> ¥12.28, -¥26.22) on top of U1_S3 (¥303.20 cart)",
            "computed_remaining_digikey_cart_cny": round2(303.20 - 38.50),
            "verdict": "UNAPPROVED_AND_MARGINAL (Drops cart to ¥264.70 < ¥300.00; retaining U5-24A ¥38.10 to restore cart to ¥302.80 costs +¥23.90 vs LCSC, eroding CD-ECO-02 net saving to just -¥2.32! CD-ECO-03 strictly prohibited.)",
        },
    ]

    reference_non_independent_rows = {
        "REF_SENSITIVITY_2380P73": {
            "lab_base_cny": 2380.73,
            "classification": "SENSITIVITY_REFERENCE_ONLY",
            "note": "1,779.86 + 170.87 + 430.00 = ¥2,380.73. Not executable real cost.",
        },
        "REF_HISTORICAL_R1T_TIER1_6L_WITH_UNAUTHORIZED_PDM": {
            "lab_opt_cny": 2043.52,
            "lab_base_cny": 2175.39,
            "lab_cons_cny": 2476.52,
            "classification": "HISTORICAL_REFERENCE_REQUIRES_UNAUTHORIZED_PDM_AND_CD_ECO_02",
            "note": "Fixed R1-T Tier 1 (still > ¥2,000 FAIL even with unauthorized PDM T3902 & unapproved CD-ECO-02).",
        },
        "REF_HISTORICAL_R1T_TIER2A_REVOKED": {
            "lab_base_cny": 1779.86,
            "classification": "HISTORICAL_REVOKED_ARCHIVE_ONLY_DEC97",
            "note": "Revoked by DEC-97 (LM66200 failed 00 T1; 4L unauthorized).",
        },
        "REF_HISTORICAL_R1T_TIER2B_REVOKED": {
            "lab_base_cny": 1689.86,
            "classification": "HISTORICAL_REVOKED_ARCHIVE_ONLY_DEC97",
            "note": "Revoked by DEC-97 (LM66200 failed 00 T1; 4L unauthorized).",
        },
    }

    return {
        "schema_version": "ZYD_HALO_SCM_R1U_U1_INDEPENDENT_COST_CANDIDATES_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "governance_guards": {
            "independent_of_revoked_lm66200": True,
            "four_layer_pcb_authorized": False,
            "six_layer_panel_authorizes_pcb_edit_or_pofv": False,
            "pdm_migration_authorized": False,
            "consumed_00_dynamic_r1u_head": False,
            "assumed_future_00_validation_passed": False,
            "formal_part_swap_or_eco_executed": False,
            "purchase_payment_waiver_executed": False,
            "consumables_240_retained_all_scenarios": True,
            "qty5_used_as_qty1_pass": False,
            "cd_eco_02_status": "UNAPPROVED_CANDIDATE_ONLY",
            "cd_eco_03_status": "STRICTLY_PROHIBITED",
        },
        "independent_levers": levers,
        "independent_scenarios": scenarios,
        "explicit_counterexamples_and_coupling_traps": counterexamples,
        "separated_historical_and_sensitivity_references": reference_non_independent_rows,
        "scoped_boundary_conclusions_no_overclaim": {
            "executable_today_2000_hard_gate": "FAIL (¥3,285.42 verified baseline, +¥1,285.42 gap; 0/5 formal RFQs).",
            "zero_mpn_zero_rfq_immediate_channel_bound": "U1_S1 = ¥2,944.79 Base Lab (Opt ¥2,928.52 / Cons ¥3,008.52; -¥340.63 / -10.37% via same-MPN LCSC + BQ25170 consolidation + digikey.cn CNY >=¥300 free DDP shipping) -> STILL FAIL vs <=¥2,000 (+¥944.79).",
            "independent_6l_full_finite_set_bound": "Within the currently evaluated finite architecture-independent 6L/I2S/BQ25170 candidate set, U1_S3 (full ¥150 reserve) = ¥2,319.39 Base Lab (Opt ¥2,209.52 / Cons ¥2,578.52, +¥319.39 gap) and U1_S4 (post-RFQ ¥60 reserve) = ¥2,229.39 Base Lab (Opt ¥2,119.52 / Cons ¥2,528.52, +¥229.39 Base / +¥119.52 Opt gap). Both remain UNREACHED / FAIL vs <=¥2,000 and <=¥1,500 within this finite set.",
            "no_global_optimality_or_impossibility_claim": "EXPLICITLY SCOPED: These bounds apply strictly to the finite set of independent candidates evaluated in IC01-R1-U-05 and do NOT constitute a proof of global optimality or global impossibility for <=¥2,000 or <=¥1,500 across future 00_MASTER-verified architectures, future binding RFQ pricing, or future authorized manufacturing structures.",
        },
    }


def write_u1_csv(u1_data: Dict[str, Any]) -> None:
    csv_path = SCRIPT_DIR / "U1_INDEPENDENT_COST_CANDIDATES.csv"
    fieldnames = [
        "row_type",
        "id",
        "pillar_or_scope",
        "title",
        "independent_of_lm66200_4l",
        "affected_bom_ids",
        "baseline_cash_cny",
        "candidate_or_projected_base_lab_cny",
        "delta_opt_cny",
        "delta_base_cny",
        "delta_cons_cny",
        "projected_lab_opt_cny",
        "projected_lab_cons_cny",
        "projected_axi_base_cny",
        "gap_vs_2000_lab_base_cny",
        "gap_vs_1500_lab_base_cny",
        "digikey_cn_cart_impact_or_rem_cny",
        "evidence_or_verdict",
        "approval_status",
    ]
    with csv_path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for lv in u1_data["independent_levers"]:
            w.writerow(
                {
                    "row_type": "INDEPENDENT_LEVER",
                    "id": lv["lever_id"],
                    "pillar_or_scope": lv["pillar"],
                    "title": lv["title"],
                    "independent_of_lm66200_4l": lv["independent_of_lm66200_and_4l"],
                    "affected_bom_ids": ";".join(lv["affected_bom_ids"]),
                    "baseline_cash_cny": f"{lv['baseline_cash_cny']:.2f}",
                    "candidate_or_projected_base_lab_cny": f"{lv['candidate_cash_base_cny']:.2f}",
                    "delta_opt_cny": f"{lv['delta_opt_cny']:.2f}",
                    "delta_base_cny": f"{lv['delta_base_cny']:.2f}",
                    "delta_cons_cny": f"{lv['delta_cons_cny']:.2f}",
                    "projected_lab_opt_cny": "",
                    "projected_lab_cons_cny": "",
                    "projected_axi_base_cny": "",
                    "gap_vs_2000_lab_base_cny": "",
                    "gap_vs_1500_lab_base_cny": "",
                    "digikey_cn_cart_impact_or_rem_cny": f"-{lv['digikey_cart_removed_cny']:.2f}" if lv["digikey_cart_removed_cny"] > 0 else "0.00",
                    "evidence_or_verdict": lv["evidence_grade"],
                    "approval_status": lv["approval_status"],
                }
            )
        for sc in u1_data["independent_scenarios"].values():
            w.writerow(
                {
                    "row_type": "INDEPENDENT_SCENARIO",
                    "id": sc["scenario_id"],
                    "pillar_or_scope": "SYSTEM_BUNDLE_6L_I2S_BQ25170",
                    "title": sc["title"],
                    "independent_of_lm66200_4l": sc["independent_of_lm66200_4l_pdm_sgm40561"],
                    "affected_bom_ids": ";".join(sc["lever_ids"]),
                    "baseline_cash_cny": "3285.42",
                    "candidate_or_projected_base_lab_cny": f"{sc['projected_lab_base_cny']:.2f}",
                    "delta_opt_cny": f"{sc['delta_opt_cny']:.2f}",
                    "delta_base_cny": f"{sc['delta_base_cny']:.2f}",
                    "delta_cons_cny": f"{sc['delta_cons_cny']:.2f}",
                    "projected_lab_opt_cny": f"{sc['projected_lab_opt_cny']:.2f}",
                    "projected_lab_cons_cny": f"{sc['projected_lab_cons_cny']:.2f}",
                    "projected_axi_base_cny": f"{sc['projected_axi_base_cny']:.2f}",
                    "gap_vs_2000_lab_base_cny": f"{sc['gap_vs_2000_lab_base_cny']:.2f}",
                    "gap_vs_1500_lab_base_cny": f"{sc['gap_vs_1500_lab_base_cny']:.2f}",
                    "digikey_cn_cart_impact_or_rem_cny": f"REM_{sc['digikey_cn_remaining_cart_cny']:.2f}",
                    "evidence_or_verdict": f"COST_GATE_2000_{sc['cost_gate_v2_verdict']}",
                    "approval_status": "NOT_EXECUTABLE_TODAY_PENDING_APPROVALS_AND_RFQ",
                }
            )
        w.writerow(
            {
                "row_type": "SENSITIVITY_REF_ONLY",
                "id": "REF_SENSITIVITY_2380P73",
                "pillar_or_scope": "NON_EXECUTABLE_SENSITIVITY",
                "title": "Historical Tier 2a + Revoked LM66200 (+170.87) + Revoked 4L (+430.00) = ¥2,380.73",
                "independent_of_lm66200_4l": False,
                "affected_bom_ids": "SENSITIVITY_REFERENCE_ONLY",
                "baseline_cash_cny": "3285.42",
                "candidate_or_projected_base_lab_cny": "2380.73",
                "delta_opt_cny": "",
                "delta_base_cny": "-904.69",
                "delta_cons_cny": "",
                "projected_lab_opt_cny": "",
                "projected_lab_cons_cny": "",
                "projected_axi_base_cny": "2458.43",
                "gap_vs_2000_lab_base_cny": "380.73",
                "gap_vs_1500_lab_base_cny": "880.73",
                "digikey_cn_cart_impact_or_rem_cny": "N/A",
                "evidence_or_verdict": "SENSITIVITY_REFERENCE_ONLY_NOT_REAL_COST",
                "approval_status": "NON_EXECUTABLE_REFERENCE",
            }
        )


def build_u2_rfq_evidence() -> Dict[str, Any]:
    prev_rfq = json.loads((R1T_DIR / "T2_RFQ_EVIDENCE.json").read_text(encoding="utf-8"))
    groups = []
    for g in prev_rfq["rfq_groups"]:
        g2 = dict(g)
        g2["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/ic01_r1t/IC01_R1T_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g2["r1u_audit_date"] = AUDIT_DATE
        g2["r1u_scope_update"] = (
            "Aligned to IC01-R1-U DEC-97/100/101: 6L ordinary TH priority (conditional 6L panel quote only; NO 4L or LM66200 assumptions, NO private CAD attached)."
            if g["rfq_id"] == "RFQ-04"
            else "Inherited unchanged under DEC-92/100; ZERO private CAD attached; WAIT_SEND due to 0 connected outbound accounts."
        )
        g2["wait_send_reason"] = (
            "Re-verified 2026-12-10 in IC01-R1-U-05 via list_plugin_accounts: 0 connected outbound email/portal plugin accounts "
            "and 0 verified supplier contact records on file -> BLOCKED / WAIT_SEND (0 fabricated sends/replies/quotes)."
        )
        groups.append(g2)

    return {
        "schema_version": "ZYD_HALO_SCM_R1U_U2_RFQ_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "authorization_basis": "DEC-04 + DEC-92 (inherited under DEC-100): Written RFQ permitted ONLY via verified legal outbound channel with explicit minimum disclosure scope; ZERO purchasing/payment/order terms/budget waiver/private CAD leak.",
        "outbound_channel_preflight": {
            "tool_checked": "list_plugin_accounts",
            "check_date": AUDIT_DATE,
            "connected_accounts_count": 0,
            "raw_tool_result": "No installed plugins declare account sign-ins.",
            "verified_vendor_contacts_on_file": False,
            "authorized_sender_identity_present": False,
            "legal_outbound_channel_ready": False,
            "private_cad_disclosure_authorized": False,
            "honest_status": "BLOCKED / WAIT_SEND",
        },
        "rfq_counts_strict": {
            "total_rfq_groups": 5,
            "actually_sent_count": 0,
            "actually_replied_count": 0,
            "valid_formal_quotes_count": 0,
            "wait_send_blocked_count": 5,
            "formal_quote_coverage_pct": 0.0,
            "private_cad_leaked_count": 0,
            "fabricated_sends_or_quotes_count": 0,
            "unverified_discounts_booked_cny": 0.00,
        },
        "owner_manual_dispatch_pack": "sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md",
        "minimum_disclosure_policy": "Text-only parametric tables & target commercial terms ONLY. ZERO private KiCad/Gerber/STEP/STL/schematic files attached without explicit Owner authorization.",
        "rfq_groups": groups,
    }


def build_gate_and_defect_matrix(u0: Dict[str, Any], u1: Dict[str, Any], u2: Dict[str, Any]) -> Dict[str, Any]:
    s1 = u1["independent_scenarios"]["U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY"]
    s2 = u1["independent_scenarios"]["U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS"]
    s3 = u1["independent_scenarios"]["U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE"]
    s4 = u1["independent_scenarios"]["U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE"]
    return {
        "schema_version": "ZYD_HALO_SCM_R1U_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "gates": [
            {
                "gate_id": "COST_GATE_V2_HARD_2000",
                "requirement": "A0 single-set real purchasable cash <= ¥2,000.00 (retaining ¥240 consumables & all features/safety)",
                "baseline_actual": "¥3,285.42 Lab (¥3,363.12 AXI), gap +¥1,285.42",
                "independent_6l_modeled_range": f"U1_S1 ¥{s1['projected_lab_base_cny']:.2f} | U1_S2 ¥{s2['projected_lab_base_cny']:.2f} | U1_S3 ¥{s3['projected_lab_base_cny']:.2f} | U1_S4 ¥{s4['projected_lab_base_cny']:.2f} (Opt ¥{s4['projected_lab_opt_cny']:.2f})",
                "status": "FAIL",
                "note": "Unreached in baseline and all currently evaluated finite independent 6L/I2S/BQ25170 scenarios; NOT a proof of global impossibility.",
            },
            {
                "gate_id": "COST_GATE_V2_OPT_1500",
                "requirement": "A0 single-set optimization target <= ¥1,500.00",
                "baseline_actual": "¥3,285.42 Lab, gap +¥1,785.42",
                "independent_6l_modeled_range": f"Lowest modeled independent Opt = ¥{s4['projected_lab_opt_cny']:.2f} (+¥{s4['gap_vs_1500_lab_opt_cny']:.2f} gap)",
                "status": "FAIL",
                "note": "Unreached within finite evaluated independent set; global impossibility NOT claimed.",
            },
            {
                "gate_id": "DEC97_LM66200_AND_4L_REVOCATION",
                "requirement": "Revoke -¥170.87 LM66200 & -¥430.00 coupled 4L realization expectation; classify ¥2,380.73 as sensitivity reference only",
                "actual": "1,779.86 + 170.87 + 430.00 = ¥2,380.73 reconciled & strictly isolated as SENSITIVITY_REFERENCE_ONLY; Tier 2 archived.",
                "status": "PASS",
            },
            {
                "gate_id": "DIGIKEY_CN_300_RMB_CART_FLOOR",
                "requirement": "Verify real distributor free-shipping floor (>=¥300 RMB CNY DDP) in every channel scenario",
                "actual": f"U1_S1/S2 cart ¥{s1['digikey_cn_remaining_cart_cny']:.2f} >= ¥300; U1_S3/S4 floor-adjusted cart ¥{s3['digikey_cn_remaining_cart_cny']:.2f} >= ¥300; naive ¥237.25 trap caught as CE-01.",
                "status": "PASS",
            },
            {
                "gate_id": "DEC92_DEC100_RFQ_01_TO_05",
                "requirement": "Dispatch RFQ-01..05 ONLY via verified legal channel with minimum disclosure; otherwise BLOCKED/WAIT_SEND 0/5",
                "actual": "list_plugin_accounts = 0 connected accounts; sent=0, replied=0, valid_quotes=0; updated 6L dispatch pack delivered; 0 private CAD leaked.",
                "status": "BLOCKED",
            },
            {
                "gate_id": "GOVERNANCE_BOUNDARIES_DEC101_102",
                "requirement": "6L panel != PCB/POFV approval; 4L/PDM unauthorized; ¥240 consumables intact; zero double-count of -¥71.11/-¥79.00; no QTY=5 as QTY=1; no dynamic 00 U consumption",
                "actual": "All 11 governance guards asserted programmatically in scm02_r1u_independent_cost_engine.py & test_scm02_r1u_verify.py.",
                "status": "PASS",
            },
        ],
        "inherited_closed_defects": [
            {"defect_id": "R1S-GPT-SCM-01", "status": "CLOSED_IN_R1T_DEC95", "note": "¥81 + ¥10 drift fixed in R1-T; not re-researched."},
            {"defect_id": "R1S-GPT-SCM-02", "status": "CLOSED_IN_R1T_DEC96", "note": "Global impossibility retracted in R1-T; anti-overclaim strictly enforced in R1-U."},
        ],
        "open_defects_and_physical_blockers": [
            {"id": "SCM-R1U-BLK-01", "severity": "P0", "status": "FAIL", "summary": f"COST_GATE_V2.0 <=¥2,000 hard gate FAIL (executable baseline ¥3,285.42; finite independent 6L/I2S/BQ25170 set U1_S1 ¥{s1['projected_lab_base_cny']:.2f} .. U1_S4 ¥{s4['projected_lab_base_cny']:.2f} Base / ¥{s4['projected_lab_opt_cny']:.2f} Opt)."},
            {"id": "SCM-R1U-BLK-02", "severity": "P0", "status": "BLOCKED", "summary": "RFQ-01..05 0/5 sent/replied/quoted (0 connected outbound accounts); 4-cell DCIR & 3-10ms/50-200ms transient SOA remain UNKNOWN / BLOCKED."},
            {"id": "SCM-R1U-BLK-03", "severity": "P0", "status": "BLOCKED", "summary": "Inherited discrete low-OD (10/20mV) comparator t_PD MAX guarantee gap & 0201 0.1% thin-film 178k/200k unavailability (0/6 catalogs) remain open."},
            {"id": "SCM-R1U-BLK-04", "severity": "P1", "status": "BLOCKED", "summary": "SGM40561-4.35 LCSC OUT_OF_STOCK & no primary PDF -> mandatory fallback to stocked TI BQ25170DSGR (+¥43.78 vs unverified domestic charger)."},
            {"id": "SCM-R1U-BLK-05", "severity": "P1", "status": "BLOCKED", "summary": "TPS3808G12/G25 LCSC stocks 1.45mm SOT-23-6 DBVR (ME height trap); genuine 0.80mm 6-WSON DRVR kept on digikey.cn DDP."},
            {"id": "SCM-R1U-BLK-06", "severity": "P1", "status": "WAIT_APPROVAL", "summary": "6L 3-in-1 panel (-¥160), FPC panel (-¥30), compatible discretes (-¥78.40 net), 4L PCB (HOLD), PDM mic (HOLD), and CD-ECO-02 (UNAPPROVED) all require explicit Owner / 00 / 02 / 04 authorization."},
        ],
    }


def build_signoff(
    idx: Dict[str, Any],
    u0: Dict[str, Any],
    u1: Dict[str, Any],
    u2: Dict[str, Any],
) -> Dict[str, Any]:
    s1 = u1["independent_scenarios"]["U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY"]
    s2 = u1["independent_scenarios"]["U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS"]
    s3 = u1["independent_scenarios"]["U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE"]
    s4 = u1["independent_scenarios"]["U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE"]

    input_sha256_map = {item["input_key"]: item["sha256"] for item in idx["verified_fixed_inputs"]}
    for pdf in idx["bundled_primary_pdfs"]:
        input_sha256_map[pdf["filename"]] = pdf["sha256"]

    return {
        "task_id": TASK_ID,
        "window": WINDOW_ID,
        "input_commits": {
            "central_r1u_commit": CENTRAL_R1U_COMMIT,
            "fixed_scm_parent_commit": PARENT_SCM_COMMIT,
            "fixed_00_r1t_commit": FIXED_00_R1T_COMMIT,
            "fixed_raw_95_bom_commit": FIXED_RAW_BOM_COMMIT,
            "dynamic_00_r1u_consumed": False,
        },
        "input_sha256": input_sha256_map,
        "verified_items": [
            {
                "item_id": "U0_BASELINE_AND_REVOCATION_LEDGER",
                "expected": "Preserve ¥3,285.42 baseline & ¥240 consumables; revoke LM66200 (-¥170.87) & coupled 4L (-¥430.00); classify ¥2,380.73 as sensitivity reference only; zero double-counting of -¥71.11/-¥79.00.",
                "actual": "Verified exact raw 95-line BOM ¥3,105.42 + ¥180.00 freight = ¥3,285.42 Lab (¥3,363.12 AXI; ¥240 consumables intact; QTY=5 ¥1,906.68 isolated); 1,779.86 + 170.87 + 430.00 = ¥2,380.73 reconciled strictly as SENSITIVITY_REFERENCE_ONLY; Tier 2 archived under DEC-97.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1u/U0_DEPENDENCY_COST_LEDGER.json",
            },
            {
                "item_id": "U1_PRIMARY_SUPPLY_AND_DISTRIBUTOR_POLICY",
                "expected": "Verify primary PDF specs (BQ25170 fallback for OOS SGM40561; TPS3808 WSON 0.80mm vs DBVR 1.45mm), same-MPN LCSC stock, digikey.cn CNY DDP >=¥300 policy, and 6L 0.8mm paid panel tariff.",
                "actual": "Bundled TI_BQ25170_SLUSDJ8A.pdf (WSON-8 2.10x2.10x0.80mm MAX, +/-0.5%/+/-0.8% Vreg, LCSC IN_STOCK) & TI_TPS3808_SBVS050.pdf (6-WSON 0.80mm vs DBVR 1.45mm trap); confirmed SGM40561 LCSC OOS; verified digikey.cn >=¥300 RMB ¥0 SF DDP policy & CE-01 ¥237.25 cart-floor counterexample.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1u/U1_PRIMARY_SUPPLY_EVIDENCE.json",
            },
            {
                "item_id": "U1_INDEPENDENT_SCENARIOS_VS_COST_GATE_V2",
                "expected": "Compute Optimistic/Base/Conservative independent 6L/I2S/BQ25170 scenarios vs <=¥2,000 hard gate & <=¥1,500 target without overclaiming global optimality/impossibility.",
                "actual": (
                    f"Executable baseline ¥3,285.42 FAIL (+¥1,285.42); "
                    f"U1_S1 (zero-MPN/zero-RFQ channel, cart ¥{s1['digikey_cn_remaining_cart_cny']:.2f}) ¥{s1['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{s1['projected_lab_opt_cny']:.2f} / Cons ¥{s1['projected_lab_cons_cny']:.2f}) FAIL (+¥{s1['gap_vs_2000_lab_base_cny']:.2f}); "
                    f"U1_S2 (zero-MPN+6L+RFQs) ¥{s2['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{s2['projected_lab_opt_cny']:.2f} / Cons ¥{s2['projected_lab_cons_cny']:.2f}) FAIL (+¥{s2['gap_vs_2000_lab_base_cny']:.2f}); "
                    f"U1_S3 (6L+compat discretes, floor-adj cart ¥{s3['digikey_cn_remaining_cart_cny']:.2f}, ¥150 reserve) ¥{s3['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{s3['projected_lab_opt_cny']:.2f} / Cons ¥{s3['projected_lab_cons_cny']:.2f}) FAIL (+¥{s3['gap_vs_2000_lab_base_cny']:.2f}); "
                    f"U1_S4 (post-RFQ ¥60 reserve) ¥{s4['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{s4['projected_lab_opt_cny']:.2f} / Cons ¥{s4['projected_lab_cons_cny']:.2f}) FAIL (+¥{s4['gap_vs_2000_lab_base_cny']:.2f} vs ¥2,000, +¥{s4['gap_vs_1500_lab_base_cny']:.2f} vs ¥1,500). Strictly scoped to evaluated finite set."
                ),
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1u/U1_INDEPENDENT_COST_CANDIDATES.json",
            },
            {
                "item_id": "U2_RFQ_01_TO_05_LEGAL_CHANNEL_AUDIT",
                "expected": "Verify legal outbound channel & disclosure permissions under DEC-92; record sent/replied/valid counts honestly; deliver audited manual dispatch pack if blocked.",
                "actual": "list_plugin_accounts = 0 connected accounts -> BLOCKED / WAIT_SEND; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; updated 6L dispatch pack delivered.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1u/U2_RFQ_EVIDENCE.json",
            },
        ],
        "closed_defects": [
            "R1S-GPT-SCM-01 (¥81 & ¥10 ledger/report drift — closed in R1-T DEC-95, inherited intact)",
            "R1S-GPT-SCM-02 (global impossibility overclaim — retracted in R1-T DEC-96, strictly enforced in R1-U)",
            "DEC-97 LM66200 (-¥170.87) & coupled 4L (-¥430.00) realization expectation cleanly revoked; ¥2,380.73 isolated as sensitivity reference only",
        ],
        "remaining_defects": [
            f"COST_GATE_V2.0 <=¥2,000 hard gate FAIL (executable baseline ¥3,285.42, +¥1,285.42 gap; finite independent 6L/I2S/BQ25170 U1_S1 ¥{s1['projected_lab_base_cny']:.2f} .. U1_S4 ¥{s4['projected_lab_base_cny']:.2f} Base / ¥{s4['projected_lab_opt_cny']:.2f} Opt Lab).",
            f"COST_GATE_V2.0 <=¥1,500 optimization target UNREACHED within finite evaluated independent set (+¥{s4['gap_vs_1500_lab_opt_cny']:.2f} Opt / +¥{s4['gap_vs_1500_lab_base_cny']:.2f} Base Lab gap; global impossibility NOT claimed).",
            "RFQ-01..05 remain 0/5 sent/replied/valid quotes (BLOCKED / WAIT_SEND due to 0 outbound channels).",
            "4-cell battery DCIR vs SOC/temp & 3-10ms/50-200ms transient SOA curves remain UNKNOWN / BLOCKED pending RFQ-01/02.",
            "SGM40561-4.35 LCSC OUT_OF_STOCK & no primary PDF -> mandatory fallback to stocked TI BQ25170DSGR (+¥43.78 vs unverified domestic charger).",
            "Inherited discrete low-OD comparator t_PD MAX guarantee gap & 0201 0.1% thin-film 178k/200k unavailability remain open.",
        ],
        "owner_approval_required": [
            "Owner manual dispatch of RFQ-01..05 using sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md (text-only minimum disclosure; ZERO private CAD until authorized).",
            "Owner authorization before executing zero-MPN channel shift U1_S1 (LCSC same-MPN + BQ25170 consolidation + digikey.cn CNY >=¥300 checkout, -¥340.63 base).",
            "Owner + 00_MASTER + 04_ME authorization for 6L 3-in-1 paid panel (separate POFV sign-off if used; ordinary TH priority retained), FPC panel, and compatible discrete LCSC swaps (U1-DISC-01).",
            "DEC-93 / DEC-101 holds remain intact: 4-layer PCB, 02_FW PDM mic migration, CD-ECO-02 (candidate only), and CD-ECO-03 (strictly prohibited) are NOT approved.",
            "ZERO purchasing, payment, ordering, formal BOM swap, or budget waiver executed.",
        ],
        "physical_blockers": [
            "0 connected outbound email/portal plugin accounts for automated RFQ dispatch.",
            "No signed manufacturer DCIR/SOA datasheets or binding quotes for 4-cell LiPo packs (LP400718 / GRP220535).",
            "SGM40561-4.35 LCSC OUT_OF_STOCK (0 pcs on 2026-12-10).",
            "TPS3808G12/G25 LCSC stocked DBVR is 1.45 mm MAX (violates ME height); genuine 0.80 mm 6-WSON DRVR kept on digikey.cn DDP.",
            "6L architecture-independent finite set still exceeds ¥2,000 hard gate by +¥229.39..+¥397.79 Base Lab (pending binding RFQs and/or future 00_MASTER verified architecture).",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1u/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1u/U0_DEPENDENCY_COST_LEDGER.json",
            "sourcing/ic01_r1u/U1_INDEPENDENT_COST_CANDIDATES.json",
            "sourcing/ic01_r1u/U1_INDEPENDENT_COST_CANDIDATES.csv",
            "sourcing/ic01_r1u/U1_PRIMARY_SUPPLY_EVIDENCE.json",
            "sourcing/ic01_r1u/U2_RFQ_EVIDENCE.json",
            "sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1u/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1u/SCM_R1U_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1u/scm02_r1u_independent_cost_engine.py",
            "sourcing/ic01_r1u/test_scm02_r1u_verify.py",
            "sourcing/ic01_r1u/VERIFICATION_LOG.json",
            "sourcing/ic01_r1u/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
            "sourcing/ic01_r1u/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
        ],
        "verdict": "CONDITIONAL",
    }


def dump_json(path: Path, data: Any) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def main() -> int:
    raw_rows, by_id = load_raw_95_bom()
    idx = build_fixed_input_index()
    u0 = build_u0_dependency_ledger(raw_rows, by_id)
    u1_ev = build_u1_primary_supply_evidence()
    u1 = build_u1_candidates(by_id)
    u2 = build_u2_rfq_evidence()
    matrix = build_gate_and_defect_matrix(u0, u1, u2)
    signoff = build_signoff(idx, u0, u1, u2)

    dump_json(SCRIPT_DIR / "FIXED_INPUT_INDEX.json", idx)
    dump_json(SCRIPT_DIR / "U0_DEPENDENCY_COST_LEDGER.json", u0)
    dump_json(SCRIPT_DIR / "U1_PRIMARY_SUPPLY_EVIDENCE.json", u1_ev)
    dump_json(SCRIPT_DIR / "U1_INDEPENDENT_COST_CANDIDATES.json", u1)
    write_u1_csv(u1)
    dump_json(SCRIPT_DIR / "U2_RFQ_EVIDENCE.json", u2)
    dump_json(SCRIPT_DIR / "GATE_AND_DEFECT_MATRIX.json", matrix)
    dump_json(SCRIPT_DIR / "SIGNOFF.json", signoff)

    print("=== IC01-R1-U-05 INDEPENDENT COST ENGINE COMPLETE ===")
    print(f"Verified fixed inputs: {idx['verified_fixed_inputs_count']} + {idx['bundled_primary_pdfs_count']} primary PDFs")
    print(f"Authoritative baseline: ¥{u0['authoritative_retained_baseline']['executable_a0_cash_lab_cny']:.2f} Lab / ¥{u0['authoritative_retained_baseline']['executable_a0_cash_axi_cny']:.2f} AXI")
    print(f"Sensitivity ref (NOT real cost): ¥{u0['dec97_revocation_and_sensitivity_reconciliation']['sensitivity_reference_2380p73_cny']:.2f}")
    for sid, sc in u1["independent_scenarios"].items():
        print(
            f"  {sid:56s} | Opt=¥{sc['projected_lab_opt_cny']:7.2f} Base=¥{sc['projected_lab_base_cny']:7.2f} Cons=¥{sc['projected_lab_cons_cny']:7.2f} "
            f"| AXI=¥{sc['projected_axi_base_cny']:7.2f} | Gap2k=+¥{sc['gap_vs_2000_lab_base_cny']:7.2f} | DK_Cart=¥{sc['digikey_cn_remaining_cart_cny']:6.2f} | {sc['cost_gate_v2_verdict']}"
        )
    print(f"RFQ strict counts: sent={u2['rfq_counts_strict']['actually_sent_count']} replied={u2['rfq_counts_strict']['actually_replied_count']} valid={u2['rfq_counts_strict']['valid_formal_quotes_count']} status={u2['outbound_channel_preflight']['honest_status']}")
    print(f"SIGNOFF verdict: {signoff['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
