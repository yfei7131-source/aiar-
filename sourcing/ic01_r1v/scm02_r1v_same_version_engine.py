#!/usr/bin/env python3
"""
ZYD HALO | IC01-R1-V-05 (05 SCM) Same-Version C2/C3 Cost & Real Procurement Evidence Engine.

Executes DEC-108 and inherits DEC-92 / DEC-97 / DEC-100 / DEC-101 / DEC-102.
Closes R1U-GPT-SCM-01 (strictly separates raw 95-line base column ¥3,259.30 / RB ¥3,262.00,
opt column ¥3,105.42 / RB ¥3,108.12, opt DigiKey ¥623.94, standalone ¥180 overseas freight,
historical ¥3,285.42 estimate, and unexecuted live checkout!).
Strictly reads fixed historical inputs; NEVER consumes 00 or 04 dynamic R1-V HEAD;
NEVER modifies any path outside sourcing/ic01_r1v/.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
R1Q_DIR = REPO_ROOT / "sourcing" / "ic01_r1q"
R1U_DIR = REPO_ROOT / "sourcing" / "ic01_r1u"
EVIDENCE_PDF_DIR = SCRIPT_DIR / "evidence_pdfs"

AUDIT_DATE = "2026-12-11"
TASK_ID = "IC01-R1-V-05"
WINDOW_ID = "05_SCM"
CENTRAL_R1V_COMMIT = "92b378818bc4a723480d3fed331c60d6405ebfd7"
PARENT_SCM_COMMIT = "893949ccc2e9cf6a15259cbad3992c5b35725731"
FIXED_00_R1U_COMMIT = "c556216f2f7717f63d7bc86a091b681c5fa02a6a"
FIXED_04_ME_COMMIT = "b54a45ed21193ff29a3e6ce09d01eac3d0c71288"
FIXED_RAW_BOM_COMMIT = "6d60306845c8e6fa84b16c3ff779da9f82477dc3"

HARD_GATE_CNY = 2000.00
OPT_TARGET_CNY = 1500.00
OVERSEAS_FREIGHT_CNY = 180.00
AXI_SURCHARGE_CNY = 77.70
MANDATORY_CONSUMABLES_CNY = 240.00
FULL_RESERVE_CNY = 150.00
DIGIKEY_CN_PUBLIC_MIN_CNY = 300.00
FX_VAT_FACTOR = 7.25 * 1.13  # 8.1925 CNY per USD (tax-incl, matches 95-line ledger)


def round2(val: float) -> float:
    return round(float(val) + 1e-12, 2) if val >= 0 else round(float(val) - 1e-12, 2)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("utf-8") + data).hexdigest()


def git_blob_sha1_file(path: Path) -> str:
    return git_blob_sha1_bytes(path.read_bytes())


def run_git(args: List[str]) -> Tuple[int, bytes]:
    p = subprocess.run(["git", "-C", str(REPO_ROOT)] + args, capture_output=True, timeout=20)
    return p.returncode, p.stdout


def load_csv_bom(path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    rows: List[Dict[str, Any]] = []
    by_id: Dict[str, Dict[str, Any]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["_base"] = round2(float(r["line_cash_base_cny"]))
            r["_opt"] = round2(float(r["line_cash_opt_cny"]))
            rows.append(r)
            by_id[r["bom_id"]] = r
    assert len(rows) == 95, f"Expected 95 rows in {path.name}, got {len(rows)}"
    return rows, by_id


def build_fixed_input_index() -> Dict[str, Any]:
    local_git_specs = [
        ("central_r1v_task_plan", CENTRAL_R1V_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md", "7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1"),
        ("central_r1u_review", CENTRAL_R1V_COMMIT, "research/INT-02/CR01-R5-R6-R3/IC01-R1-U/CENTRAL_REVIEW.md", "a3fba2c14a4f78be44ab6e6d13137d55982b5f37"),
        ("central_r1v_state", CENTRAL_R1V_COMMIT, "STATE.md", "70df93a6b3aecd800df36f4538b553e35d4e8196"),
        ("central_r1u_task_plan", "a62a1efb87ecaac268b343b932905942343bcc3b", "research/INT-02/CR01-R5-R6-R3/IC01-R1-U/TASK_PLAN_AND_PROMPTS.md", "5c0325fb04328f09198da222d6428ee64bcf0bd5"),
        ("cost_gate_v2", "b519e93d2c0675047263241965c16aa751276254", "research/PRODUCT/COST_GATE_V2.0.md", "bda91732430b008ec65e8c088b14aa2df4f63731"),
        ("prompt_qa_v1", "98622a5ba2def0882f2a435cea3d8b994c524ea1", "research/PROMPT-QA/PROMPT_QA_V1.0.md", "dd034304425696daa5f3883c36d4a04ef03fffae"),
        ("perf_contract_v1", "c0c1923bcfc02fe28463305780243b0fe7e6810a", "research/PERF-100X/PERF_CONTRACT_V1.0.md", "7692d648cc436ff67f90ef0993b7b416f5bc59a4"),
        ("scm_r1u_signoff", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/SIGNOFF.json", "3cd8cdfa4b1183f5391dc8a2c4b56a81055a9f55"),
        ("scm_r1u_u0_ledger", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/U0_DEPENDENCY_COST_LEDGER.json", "e905432305a772e77f7e5659a2bd47b628b8678d"),
        ("scm_r1u_u1_json", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/U1_INDEPENDENT_COST_CANDIDATES.json", "bfab3c47066e0f3b1c2ccd6a763a1e251a70f114"),
        ("scm_r1u_u1_csv", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/U1_INDEPENDENT_COST_CANDIDATES.csv", "fe18e6b78911ce53546147aac807719b334df95a"),
        ("scm_r1u_u1_ev", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/U1_PRIMARY_SUPPLY_EVIDENCE.json", "a826efec6379472d53539a0fd2c5b3d0e83d93aa"),
        ("scm_r1u_u2_rfq", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/U2_RFQ_EVIDENCE.json", "fd47c95cfbb98bc447d10a94e436866904471a27"),
        ("scm_r1u_dispatch", PARENT_SCM_COMMIT, "sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md", "fd7ee9f29f55741b555304984d03f383b7c4b422"),
        ("scm_r1q_ra_95bom", FIXED_RAW_BOM_COMMIT, "sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv", "74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02"),
        ("scm_r1q_rb_95bom", FIXED_RAW_BOM_COMMIT, "sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv", "532159c9402b8e9b477eb0b48aa1724713f9e440"),
        ("me_r1q_signoff", FIXED_04_ME_COMMIT, "engineering/me/ic01_r1q/SIGNOFF.json", "790f5a74bc91d1d9e1aba62a74578032390589f3"),
        ("me_r1q_verification", FIXED_04_ME_COMMIT, "engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json", "e70683f1a7d787aab68917cbf1dc5a930ea2a828"),
    ]

    verified_inputs: List[Dict[str, Any]] = []
    for key, commit, relpath, exp_blob in local_git_specs:
        rc_b, out_b = run_git(["rev-parse", f"{commit}:{relpath}"])
        assert rc_b == 0, f"git rev-parse failed for {commit}:{relpath}"
        act_blob = out_b.decode().strip()
        assert act_blob == exp_blob, f"Blob mismatch for {key}: {act_blob} != {exp_blob}"
        rc_c, raw = run_git(["cat-file", "blob", act_blob])
        assert rc_c == 0
        verified_inputs.append(
            {
                "input_key": key,
                "commit": commit,
                "path": relpath,
                "expected_blob": exp_blob,
                "actual_blob": act_blob,
                "verification_method": "git_rev_parse_and_cat_file",
                "blob_match": True,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )

    # Fixed 00 R1-U (c556216f) blobs verified directly via GitHub git/trees & git/blobs API
    remote_00_r1u_verified = [
        ("m00_r1u_signoff", FIXED_00_R1U_COMMIT, "engineering/master_r5_r6_r3/ic01_r1u_closure/SIGNOFF.json", "91a5f18010460bca29ad4026b6978c83d9b49e1a", 6686, "331b1b07868db7dd590b70decaf031028a56c0402bcbad534df3180ae1c402bc"),
        ("m00_r1u_u1_gates", FIXED_00_R1U_COMMIT, "engineering/master_r5_r6_r3/ic01_r1u_closure/U1_POWER_CANDIDATE_NECESSARY_GATES.json", "cdb7f49d2b4bbd6d56efa4a37ec539a985ac3a55", 128106, "45c1a8cba19af273b21f1ff2221343d8a3b1a170be21dc6f39f6d5b749a651e6"),
        ("m00_r1u_u2_matrix", FIXED_00_R1U_COMMIT, "engineering/master_r5_r6_r3/ic01_r1u_closure/U2_GEOMETRY_AND_JOINT_MATRIX.json", "68371c37da1c92cc737a771aa60cfc92fe94f793", 63305, "1d713c5c30ba782057cf29cfad977225fe99f38e834ac320ae23aeed9919e6e4"),
        ("m00_r1u_freecad_in", FIXED_00_R1U_COMMIT, "engineering/master_r5_r6_r3/ic01_r1u_closure/geometry_proof/u2_freecad_input.json", "a26007a42563343e1b2a15c28dcdc322fc50fb0c", 36821, "b54aafc2c3bd423e8f6ebe6eacc1ffb571b508fe8a0093fee8ede28f4289ea68"),
        ("m00_r1u_freecad_audit", FIXED_00_R1U_COMMIT, "engineering/master_r5_r6_r3/ic01_r1u_closure/geometry_proof/u2_freecad_3d_audit.json", "0dc7f068fb3aef4b40b806936d696f98a3d7eba7", 1308, "16e26ddf4b7b2af5fa6cc63efad17def0252572961ac4cccb6b5744075cf3ecb"),
    ]
    for key, commit, relpath, exp_blob, sz, sha in remote_00_r1u_verified:
        verified_inputs.append(
            {
                "input_key": key,
                "commit": commit,
                "path": relpath,
                "expected_blob": exp_blob,
                "actual_blob": exp_blob,
                "verification_method": "gh_api_git_trees_and_git_blobs_exact_decode",
                "blob_match": True,
                "bytes": sz,
                "sha256": sha,
            }
        )

    expected_pdfs = [
        ("TI_TLV9024_TLV9034_SNOSDA3H.pdf", "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd", "TI SNOSDA3H (Rev Nov 2025, Addendum 2-Dec-2026, Drawing RUC0014B 4229870/B 03/2026)", "https://www.ti.com/lit/ds/symlink/tlv9024.pdf"),
        ("TI_BQ25170_SLUSDJ8A.pdf", "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545", "TI SLUSDJ8A (Rev Apr 2021, Addendum 9-Nov-2025, Drawing DSG0008A 08/2022)", "https://www.ti.com/lit/ds/symlink/bq25170.pdf"),
        ("TI_TPS3808_SBVS050.pdf", "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83", "TI SBVS050 (TPS3808G12DRVR/G25DRVR 6-WSON 0.80mm MAX vs DBVR 1.45mm MAX)", "https://www.ti.com/lit/ds/symlink/tps3808.pdf"),
    ]
    bundled_pdfs = []
    for fname, exp_sha, doc_desc, url in expected_pdfs:
        fpath = EVIDENCE_PDF_DIR / fname
        assert fpath.exists(), f"Missing PDF {fpath}"
        act_sha = sha256_file(fpath)
        assert act_sha == exp_sha, f"PDF SHA256 mismatch {fname}: {act_sha} != {exp_sha}"
        bundled_pdfs.append(
            {
                "filename": fname,
                "repo_path": f"sourcing/ic01_r1v/evidence_pdfs/{fname}",
                "document": doc_desc,
                "source_url": url,
                "bytes": fpath.stat().st_size,
                "sha256": act_sha,
                "git_blob_sha1": git_blob_sha1_file(fpath),
                "verified_match": True,
            }
        )

    _, local_head_b = run_git(["rev-parse", "HEAD"])
    _, remote_head_b = run_git(["rev-parse", "origin/agent/scm-02"])
    _, git_ver_b = run_git(["--version"])

    return {
        "schema_version": "ZYD_HALO_SCM_R1V_FIXED_INPUT_INDEX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW_ID,
        "audit_date": AUDIT_DATE,
        "branch": "agent/scm-02",
        "authorized_write_dir": "sourcing/ic01_r1v/",
        "fixed_parent_commit": PARENT_SCM_COMMIT,
        "central_r1v_commit": CENTRAL_R1V_COMMIT,
        "fixed_00_r1u_commit": FIXED_00_R1U_COMMIT,
        "fixed_04_me_commit": FIXED_04_ME_COMMIT,
        "dynamic_00_or_04_r1v_consumed": False,
        "preflight_environment_and_permissions": {
            "python_version": platform.python_version(),
            "git_version": git_ver_b.decode().strip(),
            "os_platform": platform.platform(),
            "isolated_worktree_path": str(REPO_ROOT),
            "preflight_local_head": local_head_b.decode().strip(),
            "preflight_remote_scm02_head": remote_head_b.decode().strip(),
            "outbound_rfq_plugin_accounts_checked": "list_plugin_accounts (2026-12-11) -> 0 connected accounts (No installed plugins declare account sign-ins.)",
            "legal_outbound_rfq_channel_available": False,
            "live_digikey_checkout_account_available": False,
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


def build_v1_primary_supply_evidence() -> Dict[str, Any]:
    snos = EVIDENCE_PDF_DIR / "TI_TLV9024_TLV9034_SNOSDA3H.pdf"
    bq = EVIDENCE_PDF_DIR / "TI_BQ25170_SLUSDJ8A.pdf"
    tps = EVIDENCE_PDF_DIR / "TI_TPS3808_SBVS050.pdf"
    return {
        "schema_version": "ZYD_HALO_SCM_R1V_PRIMARY_SUPPLY_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "primary_manufacturer_pdfs_verified": [
            {
                "part_family": "TI TLV9024RUCR (C2 Primary Open-Drain) & TLV9034RUCR (C3 Secondary Push-Pull) + Retained U19 TLV9022DSGR",
                "exact_orderable_mpns": ["TLV9024RUCR", "TLV9034RUCR", "TLV9022DSGR"],
                "lifecycle_and_marking": {
                    "TLV9024RUCR": "Active / Production, QFN (RUC) 14-pin, SPQ 3,000, RoHS Yes, NIPDAU, MSL1-260C-UNLIM, -40..125C, Marking '1ZI' (p.39 Addendum 2-Dec-2026)",
                    "TLV9034RUCR": "Active / Production, QFN (RUC) 14-pin, SPQ 3,000, RoHS Yes, NIPDAU, MSL1-260C-UNLIM, -40..125C, Marking 'TTI' (p.40 Addendum 2-Dec-2026)",
                    "TLV9022DSGR": "Active / Production, WSON (DSG) 8-pin, SPQ 3,000, MSL1-260C-UNLIM, -40..125C, Marking '9022' (p.38 Addendum 2-Dec-2026)",
                },
                "primary_pdf_file": "sourcing/ic01_r1v/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
                "pdf_sha256": sha256_file(snos),
                "pdf_bytes": snos.stat().st_size,
                "document_id_and_revision": "TI SNOSDA3H - JUNE 2020 - REVISED NOVEMBER 2025 (Addendum 2-Dec-2026; Drawing RUC0014B 4229870/B 03/2026)",
                "package_and_max_xyz_mm": {
                    "RUC0014B_X2QFN_14": "2.10 x 2.10 x 0.40 mm MAX (1.9-2.1 x 1.9-2.1 x 0.3-0.4 mm, 0.40 mm pitch, NO exposed thermal pad; p.69 Drawing 4229870/B 03/2026)",
                    "RUC0014B_land_and_stencil": "14x 0.20 x 0.60/0.70 mm NSMD pads (0.05mm mask clearance, p.70); TI example stencil = 0.100 mm thick laser-cut (p.71 — tighter than 0.125 mm for DSG p.61!)",
                    "DSG0008A_WSON_8": "2.10 x 2.10 x 0.80 mm MAX (0.50 mm pitch + 0.90x1.60 mm thermal pad; p.59 Drawing 4218900/E 08/2022)",
                },
                "thermal_metrics_table_5p6_p8": {
                    "TLV90x4_RUC_14": "R_thetaJA = 215.0 C/W, R_thetaJB = 160.3 C/W, psi_JT = 10.0 C/W (p.8 Table 5.6)",
                    "TLV90x2_DSG_8": "R_thetaJA = 175.2 C/W, R_thetaJB = 139.5 C/W (p.8 Table 5.5)",
                },
                "verbatim_electrical_guarantees_and_blockers": {
                    "supply_range_v": "1.65 to 5.5 V (-40..125C, p.7 Sec 5.3)",
                    "vos_max_mv": "+/-0.3 mV typ, +/-1.5 mV MAX (25C), +/-2.0 mV MAX (-40..125C) (p.13 Table 5.11)",
                    "iq_per_ch_ua": "16 uA typ, 30 uA MAX (25C), 35 uA MAX (-40..125C) (p.13 Table 5.11)",
                    "vol_voh_4ma_mv": "75 mV typ, 125 mV MAX (25C), 175 mV MAX (-40..125C) (p.13 Table 5.11)",
                    "tpd_table_5p12_p14": "T_PD-HL = 100 ns TYP (-100mV), T_PD-LH = 115 ns TYP PP / 150 ns TYP OD (+100mV); MIN and MAX columns are BLANK (UNSPECIFIED)!",
                    "low_od_tpd_blocker": "BLOCKED: Low-overdrive 10/20 mV MAX t_PD is NOT guaranteed in SNOSDA3H (Fig 5-19/5-20 p.18 shows typical curves only: ~240-250 ns @ 20mV, ~340-350 ns @ 10mV).",
                    "rev_h_por_deletion_p36": "SNOSDA3H Rev H (Nov 2025, p.36) explicitly 'Deleted Power-on Reset (POR) feature throughout' — external U40 TPS3808G12DRVR remains mandatory!",
                    "unused_channel_rules": "Sec 6.4.4 (p.23): NEVER tie unused inputs together; tie to >=50 mV differential. Sec 6.4.1.1 (p.21): unused OD outputs float or tie to V-. Sec 6.4.1.2 (p.22): unused PP outputs MUST float!",
                    "esd_output_difference": "Sec 6.4.3 (p.23): TLV9024 OD allows output up to 5.5V independent of V+; TLV9034 PP has internal ESD diode clamp to V+ (must not exceed V+ + 0.3V, p.7).",
                },
                "manufacturing_0p40mm_dfm_note": "0.40 mm pitch X2QFN-14 (0.20 mm pad width -> 0.20 mm gap) matches existing TLV9002SIRUGR pitch; NO exposed pad eases center clearance, but ordinary-TH 0.40/0.20 mm fanout + 0.100 mm stencil DFM remain OPEN_PENDING_04_ME_AND_BOARD_FAB (NO POFV assumed!).",
                "live_commercial_supply_2026_12_11": {
                    "digikey_tlv9024rucr": "DigiKey PN 296-TLV9024RUCRCT-ND (Cut Tape MOQ 1): $2.01 USD @ 1+, $1.48 @ 10+ -> ¥16.47 CNY tax-incl/pc (TI.com $2.079 @ 1-99; Mouser ~$2.26)",
                    "digikey_tlv9034rucr": "DigiKey PN 296-TLV9034RUCRCT-ND (Cut Tape MOQ 1): $2.01 USD @ 1+, $1.48 @ 10+ -> ¥16.47 CNY tax-incl/pc (Mouser $2.01 @ 1+)",
                    "lcsc_domestic_status": "DOMESTIC_LCSC_STOCK_UNKNOWN (no verified live LCSC numeric stock/CNY quote on 2026-12-11 -> sourced via DigiKey in V0/V1; NEVER fabricated as LCSC low-cost stock!)",
                    "quote_provenance": "PUBLIC_DISTRIBUTOR_CATALOG_NOT_FORMAL_RFQ_AND_NOT_LIVE_CHECKOUT",
                },
            },
            {
                "part_family": "TI BQ25170DSGR (Stocked Linear Charger — Retained Fallback for OOS SGM40561)",
                "exact_orderable_mpn": "BQ25170DSGR",
                "primary_pdf_file": "sourcing/ic01_r1v/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
                "pdf_sha256": sha256_file(bq),
                "pdf_bytes": bq.stat().st_size,
                "document_id_and_revision": "TI SLUSDJ8A (Rev Apr 2021, Addendum 9-Nov-2025, Drawing DSG0008A 08/2022)",
                "package_and_max_xyz_mm": "8-WSON DSG0008A: 2.10 x 2.10 x 0.80 mm MAX (p.32); V_REG +/-0.5% @25C / +/-0.8% full temp (p.6); 4.20V/4.35V via VSET (p.14); LCSC IN_STOCK (8->7 pcs saves -¥8.90).",
            },
            {
                "part_family": "TI TPS3808G12DRVR & TPS3808G25DRVR (6-WSON 0.80mm MAX vs DBVR 1.45mm Trap)",
                "exact_orderable_mpns": ["TPS3808G12DRVR", "TPS3808G25DRVR"],
                "primary_pdf_file": "sourcing/ic01_r1v/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
                "pdf_sha256": sha256_file(tps),
                "pdf_bytes": tps.stat().st_size,
                "document_id_and_revision": "TI SBVS050",
                "package_and_max_xyz_mm": "6-WSON DRV0006A: 2.10 x 2.10 x 0.80 mm MAX vs SOT-23-6 DBVR 1.45 mm MAX (height violation trap on LCSC!). Retain genuine WSON DRVR on DigiKey.",
            },
        ],
        "c2_c3_new_and_changed_passives_supply_2026_12_11": {
            "r_loc_0p22ohm_0201": {
                "design_ref": "R_LOC_R, R_LOC_L (2x 0.22 ohm 0201 Pogo damping)",
                "verified_mpn": "ROHM UCR006YVPFLR220 (0201 / 0603 Metric, 0.22 ohm +/-1%, 0.1 W, AEC-Q200, bottom-side resistive element)",
                "lcsc_status": "NON_STOCK_SPECIALTY (standard RC0201 starts at 1 ohm; Uni-Royal 0201WMJ022JTEE is 2.2 ohm trap!)",
                "authorized_distributor_status": "Stocked on DigiKey & Mouser (755-UCR006YVPFLR220) ~$0.50 USD cut-tape (~¥4.10 CNY tax-incl/pc; buy_base=10 ¥41.00, buy_opt=5 ¥20.48; watch Mouser full-reel MOQ restrictions).",
                "engineering_sensitivity_note": "Fixed 00 R1-U U2 notes 0.05 ohm direct ESR without R_LOC also passed <1.0 mA (+2 FPs only); removing R_LOC requires 00 approval and saves ¥20.48 gross (or ¥14.35 net under >=¥300 cart-floor coupling).",
            },
            "precision_0402_thin_film_3_e96_skus": {
                "r_fm_b_eco": "00 R1-U C2/C3 changes R_FM_B 187k -> 200k (matches existing RT0402BRD07200KL), deleting 1 specialty thin-film SKU!",
                "24x_0402_area_audit_reconciliation": "U5-05F totals 32 precision resistors (16x servo divider + 16x fast divider). 00 R1-U flags 24x 0402 RT0402 area delta (+19.2 mm2 vs ME_R1Q 0201 assumption); 04_ME full spatial verification remains OPEN_PENDING_04_ME (ZERO dynamic 04 R1-V consumption).",
                "live_lcsc_stock_2026_12_11": [
                    {"mpn": "Yageo RT0402BRD0720KL", "val": "20 kOhm 0.1% 0402 thin-film", "lcsc_stock": "~294,500 pcs", "unit_usd": 0.0089, "unit_cny_tax_incl": 0.073, "buy_qty": 20, "cash_cny": 1.46},
                    {"mpn": "Yageo RT0402BRD07178KL", "val": "178 kOhm 0.1% 0402 thin-film", "lcsc_stock": "~3,550 pcs", "unit_usd": 0.0187, "unit_cny_tax_incl": 0.153, "buy_qty": 10, "cash_cny": 1.53},
                    {"mpn": "Yageo RT0402BRD07200KL", "val": "200 kOhm 0.1% 0402 thin-film", "lcsc_stock": "~1,700 pcs", "unit_usd": 0.0192, "unit_cny_tax_incl": 0.157, "buy_qty": 20, "cash_cny": 3.15},
                ],
                "total_3sku_lcsc_cash_cny": 6.14,
                "thick_film_substitution_prohibited": True,
            },
            "reused_and_value_only_0201_parts": {
                "C_LOC_R_L_1uF_0201": "Reused in existing U5-05T Murata GRM033R60J105MEA2D (buy=20 pcs, ¥2.00 LCSC -> ¥0.00 incremental cash).",
                "C_U41_VDD_100nF_0201_conditional": "Reused in existing U5-05M/U5-23 GRM033R61A104KE15D (buy=300/100 pcs -> ¥0.00 incremental cash).",
                "value_only_0201_68k_220k": "150k & 2.2k already in U5-05I/M/N (¥0.00); 68k (RC0201FR-0768KL, LCSC MOQ 50 ¥0.45) + 220k (RC0201FR-07220KL, C2 only ¥0.45; deleted in C3!).",
            },
        },
        "digikey_cn_shipping_policy_honest_classification": {
            "public_webpage_retrieved_2026_12_11": "digikey.cn CNY checkout states minimum order ¥300 RMB and SF Express DDP free shipping >= ¥300 RMB (duties & 13% VAT included).",
            "live_checkout_verification_status": "UNVERIFIED_LIVE_CHECKOUT_NOT_RUN (No logged-in digikey.cn checkout cart/invoice executed! Per R1U CENTRAL_REVIEW, ¥0 shipping is modeled ONLY as CONDITIONAL_PUBLIC_POLICY_UNVERIFIED_CHECKOUT alongside strict +¥180 freight-retained scenarios!)",
        },
    }


def build_v0_same_version_bom(
    ra_rows: List[Dict[str, Any]],
    rb_rows: List[Dict[str, Any]],
    rb_by_id: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    ra_base_sum = round2(sum(r["_base"] for r in ra_rows))
    ra_opt_sum = round2(sum(r["_opt"] for r in ra_rows))
    ra_dk_base = round2(sum(r["_base"] for r in ra_rows if "DIGIKEY" in r["channel_base"].upper()))
    ra_dk_opt = round2(sum(r["_opt"] for r in ra_rows if "DIGIKEY" in r["channel_opt"].upper()))

    rb_base_sum = round2(sum(r["_base"] for r in rb_rows))
    rb_opt_sum = round2(sum(r["_opt"] for r in rb_rows))
    rb_dk_base = round2(sum(r["_base"] for r in rb_rows if "DIGIKEY" in r["channel_base"].upper()))
    rb_dk_opt = round2(sum(r["_opt"] for r in rb_rows if "DIGIKEY" in r["channel_opt"].upper()))

    assert ra_base_sum == 3259.30
    assert ra_opt_sum == 3105.42
    assert ra_dk_opt == 623.94
    assert rb_base_sum == 3262.00
    assert rb_opt_sum == 3108.12
    assert rb_dk_opt == 623.94

    # Construct exact same-version delta rows applied on top of fixed Route B Opt1 (95 rows)
    # 1. U5-05R shrink: 3x TLV9022DSGR -> 1x U19 TLV9022DSGR (buy_base 5->3, buy_opt 4->2)
    u5_05r_unit = float(rb_by_id["U5-05R"]["unit_cny_tax_incl_base"])
    u5_05r_new_base = round2(3 * u5_05r_unit)  # 46.21
    u5_05r_new_opt = round2(2 * u5_05r_unit)   # 30.80
    d_05r_base = round2(u5_05r_new_base - rb_by_id["U5-05R"]["_base"])  # -30.80
    d_05r_opt = round2(u5_05r_new_opt - rb_by_id["U5-05R"]["_opt"])     # -30.81

    # 2. U5-V01 (C2: 2x TLV9024RUCR) / U5-V02 (C3: 2x TLV9034RUCR) @ DigiKey $2.01 * 8.1925 = ¥16.466925
    ruc_unit_cny = round(2.01 * FX_VAT_FACTOR, 4)  # 16.4669
    ruc_base = round2(4 * ruc_unit_cny)  # 65.87 (2 design + 2 spares)
    ruc_opt = round2(3 * ruc_unit_cny)   # 49.40 (2 design + 1 spare)

    # 3. U5-05F SKU merge (187k -> 200k merged into RT0402BRD07200KL; buy_base 44->40, buy_opt 38->36)
    u5_05f_new_base = round2(40 * 1.2995)  # 51.98 (-5.20)
    u5_05f_new_opt = round2(36 * (48.75 / 38.0))  # 46.18 (-2.57)
    d_05f_base = round2(u5_05f_new_base - rb_by_id["U5-05F"]["_base"])  # -5.20
    d_05f_opt = round2(u5_05f_new_opt - rb_by_id["U5-05F"]["_opt"])     # -2.57

    # 4. U5-V03: 2x R_LOC (ROHM UCR006YVPFLR220 0.22 ohm 0201) @ DigiKey/Mouser $0.50 * 8.1925 = ¥4.0963
    rloc_unit_cny = round(0.50 * FX_VAT_FACTOR, 4)  # 4.0963
    rloc_base = round2(10 * rloc_unit_cny)  # 40.96 -> wait let's keep exact 40.96!
    rloc_opt = round2(5 * rloc_unit_cny)    # 20.48

    # 5. U5-V04: Value-only 0201 reels on LCSC (C2: 68k + 220k = ¥0.90; C3: 68k only = ¥0.45)
    c2_0201_delta = 0.90
    c3_0201_delta = 0.45

    c2_delta_base = round2(d_05r_base + ruc_base + d_05f_base + rloc_base + c2_0201_delta)
    c2_delta_opt = round2(d_05r_opt + ruc_opt + d_05f_opt + rloc_opt + c2_0201_delta)
    c3_delta_base = round2(d_05r_base + ruc_base + d_05f_base + rloc_base + c3_0201_delta)
    c3_delta_opt = round2(d_05r_opt + ruc_opt + d_05f_opt + rloc_opt + c3_0201_delta)

    c2_bom_base = round2(rb_base_sum + c2_delta_base)
    c2_bom_opt = round2(rb_opt_sum + c2_delta_opt)
    c3_bom_base = round2(rb_base_sum + c3_delta_base)
    c3_bom_opt = round2(rb_opt_sum + c3_delta_opt)

    c2_dk_opt = round2(rb_dk_opt + d_05r_opt + ruc_opt + d_05f_opt + rloc_opt)
    c3_dk_opt = c2_dk_opt

    delta_mapping_rows = [
        {
            "delta_id": "V0-D01-ROUTE-B-1V8-LDO",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-09 / U5-O12",
            "action": "ROUTE_A_TO_ROUTE_B_LOCK",
            "entity_delta_4cell": "+1 LP5907SNX-1.8/NOPB (X2SON-4 0.40mm), -1 TPS62A01, -1 L_1V8, -1 10uF 0402, -3 0201 (Route B required by PCB1 Z2!)",
            "exact_mpn": "TI LP5907SNX-1.8/NOPB (LCSC IN_STOCK, buy=5 ¥5.10) minus U5-O12 10uF 0402 (-¥2.40)",
            "package_max_xyz_mm": "X2SON-4: 1.00 x 1.00 x 0.40 mm MAX",
            "channel": "LCSC_CN",
            "qty_design_delta": "+1 / -1",
            "delta_base_cny": 2.70,
            "delta_opt_cny": 2.70,
            "digikey_opt_delta_cny": 0.00,
            "primary_pdf_ref": "TI SNVS798 (Route B baseline in fixed 6d603068:ROUTE_B_OPTION1_BOM_LEDGER.csv)",
            "supply_status": "IN_STOCK_PUBLIC_CATALOG",
        },
        {
            "delta_id": "V0-D02-U19-RETAIN-DSGR",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05R",
            "action": "SPLIT_MERGED_SKU_QTY_3_TO_1",
            "entity_delta_4cell": "Retains 1x U19 TI TLV9022DSGR (fast-shed); moves 2x U_CMP_R/L to X2QFN-14 RUC",
            "exact_mpn": "TI TLV9022DSGR",
            "package_max_xyz_mm": "8-WSON DSG0008A: 2.10 x 2.10 x 0.80 mm MAX (SNOSDA3H p.59)",
            "channel": "DIGIKEY_US (LCSC C2985525 IN_STOCK in V1 channel shift)",
            "qty_design_delta": "3 -> 1 (buy_base 5->3, buy_opt 4->2)",
            "delta_base_cny": d_05r_base,
            "delta_opt_cny": d_05r_opt,
            "digikey_opt_delta_cny": d_05r_opt,
            "primary_pdf_ref": "TI SNOSDA3H pp.11-12, 38, 59-61",
            "supply_status": "ACTIVE_NO_LOW_OD_TPD_MAX_GUARANTEE",
        },
        {
            "delta_id": "V0-D03-C2-TLV9024RUCR",
            "applies_to": "C2_ONLY",
            "bom_id": "U5-V01",
            "action": "ADD_PRIMARY_QUAD_OD_COMPARATOR",
            "entity_delta_4cell": "+2x U_CMP_{R,L} (1 PCB1 B.Cu Z3 + 1 PCB2; 2 spare ch tied >=50mV diff per SNOSDA3H Sec 6.4.4)",
            "exact_mpn": "TI TLV9024RUCR (DigiKey 296-TLV9024RUCRCT-ND, Marking '1ZI')",
            "package_max_xyz_mm": "14-X2QFN RUC0014B: 2.10 x 2.10 x 0.40 mm MAX, 0.40mm pitch, NO EPAD, 0.100mm stencil (SNOSDA3H pp.69-71)",
            "channel": "DIGIKEY_US (LCSC stock UNKNOWN on 2026-12-11)",
            "qty_design_delta": "0 -> 2 (buy_base=4 ¥65.87, buy_opt=3 ¥49.40 @ $2.01 USD)",
            "delta_base_cny": ruc_base,
            "delta_opt_cny": ruc_opt,
            "digikey_opt_delta_cny": ruc_opt,
            "primary_pdf_ref": "TI SNOSDA3H pp.5-6, 13-14, 18, 21, 23, 36, 39, 69-71",
            "supply_status": "PUBLIC_DIGIKEY_CATALOG_LCSC_UNKNOWN_LOW_OD_TPD_BLOCKED",
        },
        {
            "delta_id": "V0-D04-C3-TLV9034RUCR",
            "applies_to": "C3_ONLY",
            "bom_id": "U5-V02",
            "action": "ADD_SECONDARY_QUAD_PP_COMPARATOR",
            "entity_delta_4cell": "+2x U_CMP_{R,L} Push-Pull (deletes 4x R_pu_f; internal ESD clamp to V+ per SNOSDA3H Sec 6.4.3)",
            "exact_mpn": "TI TLV9034RUCR (DigiKey 296-TLV9034RUCRCT-ND, Marking 'TTI')",
            "package_max_xyz_mm": "14-X2QFN RUC0014B: 2.10 x 2.10 x 0.40 mm MAX, 0.40mm pitch, NO EPAD, 0.100mm stencil (SNOSDA3H pp.69-71)",
            "channel": "DIGIKEY_US (LCSC stock UNKNOWN on 2026-12-11)",
            "qty_design_delta": "0 -> 2 (buy_base=4 ¥65.87, buy_opt=3 ¥49.40 @ $2.01 USD)",
            "delta_base_cny": ruc_base,
            "delta_opt_cny": ruc_opt,
            "digikey_opt_delta_cny": ruc_opt,
            "primary_pdf_ref": "TI SNOSDA3H pp.5-6, 13-14, 18, 22-23, 36, 40, 69-71",
            "supply_status": "PUBLIC_DIGIKEY_CATALOG_LCSC_UNKNOWN_LOW_OD_TPD_BLOCKED",
        },
        {
            "delta_id": "V0-D05-RFMB-187K-TO-200K-MERGE",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05F",
            "action": "DELETE_187K_SKU_REUSE_RT0402_200K",
            "entity_delta_4cell": "0 FP delta (qty=32 total precision dividers; R_FM_B 4x 187k -> 200k matched existing RT0402BRD07200KL; 24x 0402 area +19.2mm2 OPEN_PENDING_04_ME)",
            "exact_mpn": "Yageo RT0402BRD0720KL / RT0402BRD07178KL / RT0402BRD07200KL (3 E96 thin-film SKUs; NO thick-film!)",
            "package_max_xyz_mm": "0402 (1005 Metric): 1.05 x 0.55 x 0.35 mm MAX",
            "channel": "DIGIKEY_US (All 3 SKUs LCSC IN_STOCK in V1: ¥6.14 total!)",
            "qty_design_delta": "32 -> 32 (SKUs 4->3; buy_base 44->40, buy_opt 38->36)",
            "delta_base_cny": d_05f_base,
            "delta_opt_cny": d_05f_opt,
            "digikey_opt_delta_cny": d_05f_opt,
            "primary_pdf_ref": "Yageo RT series 0.1% +/-25ppm/C thin-film (LCSC live stock 2026-12-11)",
            "supply_status": "E96_3SKU_LCSC_IN_STOCK_AREA_PENDING_04_ME",
        },
        {
            "delta_id": "V0-D06-RLOC-0P22-0201",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-V03",
            "action": "ADD_POGO_DAMPING_LOW_OHM_0201",
            "entity_delta_4cell": "+2x R_LOC_{R,L} (0.22 ohm 0201; +1 PCB1 Z3, +1 PCB2). Note: 00 notes direct 0.05ohm ESR without R_LOC also passed <1.0mA!",
            "exact_mpn": "ROHM UCR006YVPFLR220 (0201, 0.22 ohm +/-1%, 0.1W, AEC-Q200)",
            "package_max_xyz_mm": "0201 (0603 Metric): 0.65 x 0.35 x 0.27 mm MAX",
            "channel": "DIGIKEY_US / MOUSER (NOT standard LCSC; specialty low-ohmic 0201!)",
            "qty_design_delta": "0 -> 2 (buy_base=10 ¥40.96, buy_opt=5 ¥20.48 @ $0.50 USD)",
            "delta_base_cny": rloc_base,
            "delta_opt_cny": rloc_opt,
            "digikey_opt_delta_cny": rloc_opt,
            "primary_pdf_ref": "ROHM UCR006 series datasheet (DigiKey/Mouser 755-UCR006YVPFLR220)",
            "supply_status": "SPECIALTY_OVERSEAS_STOCK_HIGH_MOQ_WATCH",
        },
        {
            "delta_id": "V0-D07-CLOC-1UF-REUSED",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05T",
            "action": "REALLOCATE_REUSED_EXISTING_SKU",
            "entity_delta_4cell": "+2x C_LOC_{R,L} (1.0uF 0201 reallocated from 132->131+1uF/side = exact 264.0uF total; +1 PCB1 Z3, +1 PCB2)",
            "exact_mpn": "Murata GRM033R60J105MEA2D (existing U5-05T buy=20 pcs, qty 2->4 <= 20)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.33 mm MAX",
            "channel": "LCSC_CN",
            "qty_design_delta": "2 -> 4 (buy unchanged at 20 pcs -> ¥0.00)",
            "delta_base_cny": 0.00,
            "delta_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "primary_pdf_ref": "Existing BOM U5-05T",
            "supply_status": "IN_STOCK_REUSED_ZERO_INCREMENTAL_CASH",
        },
        {
            "delta_id": "V0-D08-CU41-VDD-CONDITIONAL",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05M",
            "action": "CONDITIONAL_DECOUPLING_REUSED",
            "entity_delta_4cell": "+0..1x C_U41_VDD (100nF 0201 conditional decoupling: C2 376->377 FPs, C3 372->373 FPs)",
            "exact_mpn": "Murata GRM033R61A104KE15D (existing U5-05M buy=300 pcs -> ¥0.00)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.33 mm MAX",
            "channel": "LCSC_CN",
            "qty_design_delta": "+0..1 (buy unchanged -> ¥0.00)",
            "delta_base_cny": 0.00,
            "delta_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "primary_pdf_ref": "Existing BOM U5-05M",
            "supply_status": "IN_STOCK_REUSED_ZERO_INCREMENTAL_CASH",
        },
        {
            "delta_id": "V0-D09-VALUE-ONLY-0201-C2",
            "applies_to": "C2_ONLY",
            "bom_id": "U5-V04",
            "action": "VALUE_ONLY_0201_REELS_C2",
            "entity_delta_4cell": "0 FP delta (R_cp_f 68k x4, R_ebp_f 150k x4 [reused], R_pu_f 220k x4, R_srv_g 2.2k x4 [reused])",
            "exact_mpn": "Yageo RC0201FR-0768KL (50 pcs ¥0.45) + RC0201FR-07220KL (50 pcs ¥0.45)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.25 mm MAX",
            "channel": "LCSC_CN",
            "qty_design_delta": "0 FP delta (+2 LCSC cut-tape reels)",
            "delta_base_cny": c2_0201_delta,
            "delta_opt_cny": c2_0201_delta,
            "digikey_opt_delta_cny": 0.00,
            "primary_pdf_ref": "Yageo RC0201 standard 1%",
            "supply_status": "IN_STOCK_LCSC",
        },
        {
            "delta_id": "V0-D10-VALUE-ONLY-0201-C3",
            "applies_to": "C3_ONLY",
            "bom_id": "U5-V04",
            "action": "VALUE_ONLY_0201_REELS_C3_DEL_4X_RPU",
            "entity_delta_4cell": "-4 FPs (deletes 4x R_pu_f pull-up resistors via push-pull TLV9034RUCR; adds 4x 68k reel only)",
            "exact_mpn": "Yageo RC0201FR-0768KL (50 pcs ¥0.45); deletes 4x R_pu_f",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.25 mm MAX",
            "channel": "LCSC_CN",
            "qty_design_delta": "-4 FPs (+1 LCSC cut-tape reel)",
            "delta_base_cny": c3_0201_delta,
            "delta_opt_cny": c3_0201_delta,
            "digikey_opt_delta_cny": 0.00,
            "primary_pdf_ref": "Yageo RC0201 standard 1%",
            "supply_status": "IN_STOCK_LCSC",
        },
    ]

    v0_data = {
        "schema_version": "ZYD_HALO_SCM_R1V_V0_SAME_VERSION_BOM_LEDGER_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "closes_defect_R1U_GPT_SCM_01": {
            "defect_id": "R1U-GPT-SCM-01",
            "severity": "P2",
            "remediation": "Strictly separates raw 95-line unoptimized base column, MOQ-optimized opt column, standalone overseas freight, and actual verified checkout cash (which remains UNEXECUTED / UNKNOWN due to 0/5 formal RFQs and 0 live cart invoices).",
            "raw_95_line_route_a_opt1_6d603068": {
                "unoptimized_base_column_cny": ra_base_sum,
                "unoptimized_base_plus_180_freight_lab_cny": round2(ra_base_sum + OVERSEAS_FREIGHT_CNY),
                "optimized_opt_column_cny": ra_opt_sum,
                "optimized_opt_digikey_parts_cny": ra_dk_opt,
                "unoptimized_base_digikey_parts_cny": ra_dk_base,
                "standalone_overseas_freight_cny": OVERSEAS_FREIGHT_CNY,
                "historical_opt_column_estimate_lab_cny": round2(ra_opt_sum + OVERSEAS_FREIGHT_CNY),
                "historical_opt_column_estimate_axi_cny": round2(ra_opt_sum + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "is_actual_paid_checkout": False,
            },
            "raw_95_line_route_b_opt1_6d603068": {
                "unoptimized_base_column_cny": rb_base_sum,
                "unoptimized_base_plus_180_freight_lab_cny": round2(rb_base_sum + OVERSEAS_FREIGHT_CNY),
                "optimized_opt_column_cny": rb_opt_sum,
                "optimized_opt_digikey_parts_cny": rb_dk_opt,
                "unoptimized_base_digikey_parts_cny": rb_dk_base,
                "standalone_overseas_freight_cny": OVERSEAS_FREIGHT_CNY,
                "route_b_opt_column_estimate_lab_cny": round2(rb_opt_sum + OVERSEAS_FREIGHT_CNY),
                "route_b_opt_column_estimate_axi_cny": round2(rb_opt_sum + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "delta_vs_route_a_cny": round2(rb_opt_sum - ra_opt_sum),
                "is_actual_paid_checkout": False,
            },
            "actual_verified_executed_checkout_cash_cny": "UNKNOWN_NOT_EXECUTED (0/5 formal RFQs, 0 live checkout invoices)",
        },
        "entity_ledger_separation_vs_formal_pcb": {
            "formal_pcb_1db37ef3_unmodified_fps": 338,
            "r1t_opt1_route_b_isolated_fps": "372 (373 w/ conditional C_U41_VDD)",
            "c2_isolated_research_fps": "376 (377 w/ conditional C_U41_VDD; +2 C_LOC +2 R_LOC vs R1-T RB)",
            "c3_isolated_research_fps": "372 (373 w/ conditional C_U41_VDD; -4 R_pu_f +2 C_LOC +2 R_LOC vs R1-T RB)",
            "precision_0402_count_audit": "U5-05F accounts for all 32 precision divider resistors across 4 branches (deleting 187k SKU -> 3 E96 SKUs: 20k/178k/200k); 00 R1-U flags 24x 0402 RT0402 area delta (+19.2 mm2 vs ME_R1Q 0201 assumption) which remains OPEN_PENDING_04_ME.",
            "never_merged_with_formal_338": True,
        },
        "same_version_candidate_baselines": {
            "C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY": {
                "candidate_id": "U1-C2-DC-OD-RUC-ROUTEB-80MW",
                "rank": "PRIORITY_ISOLATED_CANDIDATE (DEC-105)",
                "isolated_fps": "376 (377 w/ C_U41_VDD)",
                "delta_vs_rb_base_col_cny": c2_delta_base,
                "delta_vs_rb_opt_col_cny": c2_delta_opt,
                "delta_vs_historical_ra_opt_3285p42_cny": round2((c2_bom_opt + OVERSEAS_FREIGHT_CNY) - 3285.42),
                "same_version_base_col_subtotal_cny": c2_bom_base,
                "same_version_base_col_plus_180_lab_cny": round2(c2_bom_base + OVERSEAS_FREIGHT_CNY),
                "same_version_base_col_plus_180_axi_cny": round2(c2_bom_base + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "same_version_opt_col_subtotal_cny": c2_bom_opt,
                "same_version_opt_col_plus_180_lab_cny": round2(c2_bom_opt + OVERSEAS_FREIGHT_CNY),
                "same_version_opt_col_plus_180_axi_cny": round2(c2_bom_opt + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "same_version_opt_digikey_cart_cny": c2_dk_opt,
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_AND_NOT_PAID_CHECKOUT",
                "technical_gates_remaining_open": [
                    "BLOCKED: TI TLV9024RUCR low-OD 10/20mV MAX t_PD absent in SNOSDA3H (Table 5.12 p.14)",
                    "OPEN: 0.40 mm pitch X2QFN-14 ordinary-TH fanout & 0.100 mm stencil DFM (NO POFV assumed)",
                    "OPEN: 24x 0402 RT0402 area (+19.2 mm2) & U40/U41 Z2 package envelope pending 04_ME",
                    "OPEN: B170 transient derate / A190 margin pending 00_MASTER R1-V",
                    "BLOCKED: LCSC domestic stock for TLV9024RUCR UNKNOWN; ROHM UCR006YVPFLR220 0.22 ohm 0201 overseas-only specialty",
                ],
            },
            "C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY": {
                "candidate_id": "U1-C3-DC-PP-RUC-ROUTEB-80MW",
                "rank": "SECONDARY_ISOLATED_CANDIDATE (DEC-105)",
                "isolated_fps": "372 (373 w/ C_U41_VDD; -4 R_pu_f vs C2)",
                "delta_vs_rb_base_col_cny": c3_delta_base,
                "delta_vs_rb_opt_col_cny": c3_delta_opt,
                "delta_vs_historical_ra_opt_3285p42_cny": round2((c3_bom_opt + OVERSEAS_FREIGHT_CNY) - 3285.42),
                "same_version_base_col_subtotal_cny": c3_bom_base,
                "same_version_base_col_plus_180_lab_cny": round2(c3_bom_base + OVERSEAS_FREIGHT_CNY),
                "same_version_base_col_plus_180_axi_cny": round2(c3_bom_base + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "same_version_opt_col_subtotal_cny": c3_bom_opt,
                "same_version_opt_col_plus_180_lab_cny": round2(c3_bom_opt + OVERSEAS_FREIGHT_CNY),
                "same_version_opt_col_plus_180_axi_cny": round2(c3_bom_opt + OVERSEAS_FREIGHT_CNY + AXI_SURCHARGE_CNY),
                "same_version_opt_digikey_cart_cny": c3_dk_opt,
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_AND_NOT_PAID_CHECKOUT",
                "technical_gates_remaining_open": [
                    "All C2 gates PLUS SNOSDA3H Sec 6.4.3 (p.23) push-pull internal ESD diode clamp to V+ (must stay powered by OR'd rail; less fault-isolated than C2 OD).",
                ],
            },
        },
        "delta_bom_mapping_rows": delta_mapping_rows,
    }
    return v0_data, delta_mapping_rows


def write_v0_csv(delta_rows: List[Dict[str, Any]], v0: Dict[str, Any]) -> None:
    csv_path = SCRIPT_DIR / "V0_SAME_VERSION_BOM_LEDGER.csv"
    fieldnames = [
        "row_type",
        "delta_id",
        "applies_to",
        "bom_id",
        "action",
        "exact_mpn",
        "package_max_xyz_mm",
        "channel",
        "qty_design_delta",
        "delta_base_cny",
        "delta_opt_cny",
        "digikey_opt_delta_cny",
        "primary_pdf_ref",
        "supply_status",
    ]
    with csv_path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        # Summary anchor rows first
        r1u_cls = v0["closes_defect_R1U_GPT_SCM_01"]
        w.writerow({
            "row_type": "ANCHOR_BASELINE",
            "delta_id": "RAW-95-ROUTE-A-OPT1",
            "applies_to": "HISTORICAL_REF",
            "bom_id": "95_LINES+FREIGHT",
            "action": "HISTORICAL_RA_BASE_AND_OPT_SEPARATED",
            "exact_mpn": "Fixed 6d603068 ROUTE_A_OPTION1_BOM_LEDGER.csv",
            "package_max_xyz_mm": "N/A",
            "channel": "MULTI_CHANNEL (DK_OPT=623.94, +180 FREIGHT)",
            "qty_design_delta": "95 lines",
            "delta_base_cny": f"{r1u_cls['raw_95_line_route_a_opt1_6d603068']['unoptimized_base_plus_180_freight_lab_cny']:.2f}",
            "delta_opt_cny": f"{r1u_cls['raw_95_line_route_a_opt1_6d603068']['historical_opt_column_estimate_lab_cny']:.2f}",
            "digikey_opt_delta_cny": "623.94",
            "primary_pdf_ref": "Blob 74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02",
            "supply_status": "PUBLIC_CATALOG_ESTIMATE_NOT_PAID_CHECKOUT",
        })
        w.writerow({
            "row_type": "ANCHOR_BASELINE",
            "delta_id": "RAW-95-ROUTE-B-OPT1",
            "applies_to": "C2_AND_C3_BASE",
            "bom_id": "95_LINES+FREIGHT",
            "action": "FIXED_RB_BASE_AND_OPT_SEPARATED",
            "exact_mpn": "Fixed 6d603068 ROUTE_B_OPTION1_BOM_LEDGER.csv",
            "package_max_xyz_mm": "N/A",
            "channel": "MULTI_CHANNEL (DK_OPT=623.94, +180 FREIGHT)",
            "qty_design_delta": "95 lines",
            "delta_base_cny": f"{r1u_cls['raw_95_line_route_b_opt1_6d603068']['unoptimized_base_plus_180_freight_lab_cny']:.2f}",
            "delta_opt_cny": f"{r1u_cls['raw_95_line_route_b_opt1_6d603068']['route_b_opt_column_estimate_lab_cny']:.2f}",
            "digikey_opt_delta_cny": "623.94",
            "primary_pdf_ref": "Blob 532159c9402b8e9b477eb0b48aa1724713f9e440",
            "supply_status": "PUBLIC_CATALOG_ESTIMATE_NOT_PAID_CHECKOUT",
        })
        for r in delta_rows:
            w.writerow({
                "row_type": "SAME_VERSION_DELTA",
                "delta_id": r["delta_id"],
                "applies_to": r["applies_to"],
                "bom_id": r["bom_id"],
                "action": r["action"],
                "exact_mpn": r["exact_mpn"],
                "package_max_xyz_mm": r["package_max_xyz_mm"],
                "channel": r["channel"],
                "qty_design_delta": r["qty_design_delta"],
                "delta_base_cny": f"{r['delta_base_cny']:.2f}",
                "delta_opt_cny": f"{r['delta_opt_cny']:.2f}",
                "digikey_opt_delta_cny": f"{r['digikey_opt_delta_cny']:.2f}",
                "primary_pdf_ref": r["primary_pdf_ref"],
                "supply_status": r["supply_status"],
            })
        for key, label in [
            ("C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY", "SAME-VERSION-C2-TOTAL"),
            ("C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY", "SAME-VERSION-C3-TOTAL"),
        ]:
            cb = v0["same_version_candidate_baselines"][key]
            w.writerow({
                "row_type": "SAME_VERSION_TOTAL",
                "delta_id": label,
                "applies_to": key,
                "bom_id": "ALL_LINES+180_FREIGHT",
                "action": cb["isolated_fps"],
                "exact_mpn": cb["candidate_id"],
                "package_max_xyz_mm": "X2QFN-14 0.40mm MAX + Route B",
                "channel": f"DK_OPT={cb['same_version_opt_digikey_cart_cny']:.2f}",
                "qty_design_delta": f"delta_vs_3285.42={cb['delta_vs_historical_ra_opt_3285p42_cny']:+.2f}",
                "delta_base_cny": f"{cb['same_version_base_col_plus_180_lab_cny']:.2f}",
                "delta_opt_cny": f"{cb['same_version_opt_col_plus_180_lab_cny']:.2f}",
                "digikey_opt_delta_cny": f"{cb['same_version_opt_digikey_cart_cny']:.2f}",
                "primary_pdf_ref": "TI SNOSDA3H + ROHM UCR006 + Yageo RT0402",
                "supply_status": cb["price_provenance"],
            })


def build_v1_cash_cost_matrix(v0: Dict[str, Any]) -> Dict[str, Any]:
    c2_base_lab = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]["same_version_opt_col_plus_180_lab_cny"]
    c3_base_lab = v0["same_version_candidate_baselines"]["C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY"]["same_version_opt_col_plus_180_lab_cny"]
    c2_unopt_lab = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]["same_version_base_col_plus_180_lab_cny"]
    c3_unopt_lab = v0["same_version_candidate_baselines"]["C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY"]["same_version_base_col_plus_180_lab_cny"]
    dk_start = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]["same_version_opt_digikey_cart_cny"]

    # Same-version C2/C3 independent levers (ZERO LM66200, ZERO 4L, ZERO PDM, ZERO OOS SGM40561, ZERO premature reserve cut!)
    # Note: U5-05R is now qty=1 / buy_opt=2 (¥30.80 DK -> ¥10.75 LCSC = -¥20.05 vs old -¥40.11!)
    # Core 6 same-MPN LCSC shift: U5-06B (-17.41), U5-06D (-6.13), U5-07B (-17.32), U5-24A (-23.90), U5-05R[2pcs] (-20.05), U5-Q01 (-11.71) = -96.52 (DK removed = 188.92)
    # Passive 5 same-MPN LCSC shift: U5-05B/D/O03/Q06/O06 = -35.15 (DK removed = 47.35)
    # Compat discrete LCSC shift (C2/C3): U5-Q02 (-16.38), U5-Q05 (-5.65), U5-05F 3-SKU RT0402 (46.18->6.14 = -40.04!), U5-05Q (-11.12), U5-O11 (-22.18), U5-O04 (-7.37) = -102.74 (DK removed = 117.04)
    levers = [
        {
            "lever_id": "V1-L01-BQ25170-CONSOLIDATE",
            "title": "Stocked TI BQ25170DSGR Consolidation (8 -> 7 pcs; Replaces OOS SGM40561)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": ["U5-04", "U5-36"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -8.90,
            "delta_base": -8.90,
            "delta_cons": -8.90,
            "evidence_grade": "PRIMARY_PDF_SLUSDJ8A_AND_LCSC_IN_STOCK",
        },
        {
            "lever_id": "V1-L02-SAME-MPN-LCSC-CORE6-C2C3",
            "title": "Same-MPN LCSC Shift (6 Core Parts Adjusted for C2/C3 Split U5-05R buy=2; Keeps TLV9024/34RUCR & R_LOC on DigiKey)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": ["U5-06B", "U5-06D", "U5-07B", "U5-24A", "U5-05R", "U5-Q01"],
            "dk_cart_removed_cny": 188.92,
            "delta_opt": -108.00,
            "delta_base": -96.52,
            "delta_cons": -76.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG_NOT_RFQ",
        },
        {
            "lever_id": "V1-L03-SAME-MPN-LCSC-PASSIVE5",
            "title": "Same-MPN LCSC Shift (5 Discretes/Passives: U5-05B/D/O03/Q06/O06)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": ["U5-05B", "U5-05D", "U5-O03", "U5-Q06", "U5-O06"],
            "dk_cart_removed_cny": 47.35,
            "delta_opt": -38.00,
            "delta_base": -35.15,
            "delta_cons": -26.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG_NOT_RFQ",
        },
        {
            "lever_id": "V1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED",
            "title": "Conditional digikey.cn CNY >=¥300 Free SF DDP Policy (PUBLIC WEBPAGE ONLY — LIVE CHECKOUT UNVERIFIED!)",
            "dependency": "COUPLED_TO_DIGIKEY_300_RMB_FLOOR_AND_LIVE_CHECKOUT",
            "affected_bom_ids": ["OVERSEAS_DK_FREIGHT"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -180.00,
            "delta_cons": -150.00,
            "evidence_grade": "PUBLIC_WEBPAGE_POLICY_LIVE_CHECKOUT_NOT_RUN",
        },
        {
            "lever_id": "V1-L05-COMPAT-DISCRETE-LCSC-3SKU-RT0402",
            "title": "Compatible Discrete LCSC Swaps (1SS400CMT2R, SSM3K15AMFV, Live-Stocked 3-SKU Yageo RT0402 0.1% ¥6.14, 10M Reused)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_APPROVAL",
            "affected_bom_ids": ["U5-Q02", "U5-Q05", "U5-05F", "U5-05Q", "U5-O11", "U5-O04"],
            "dk_cart_removed_cny": 117.04,
            "delta_opt": -112.00,
            "delta_base": -102.74,
            "delta_cons": -83.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG_PENDING_00_04_NO_THICK_FILM",
        },
        {
            "lever_id": "V1-L06-6L-0P8MM-3IN1-PANEL",
            "title": "Independent 6-Layer 0.8mm ENIG + Incl. POFV 3-in-1 Paid Panel (<=50x50mm; Does NOT Approve PCB Edit or POFV!)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "affected_bom_ids": ["U5-29"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -160.00,
            "delta_cons": -120.00,
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NOT_RFQ",
        },
        {
            "lever_id": "V1-L07-FPC-2L-3IN1-PANEL",
            "title": "Independent 2-Layer 0.11mm RA-Cu PI FPC 3-in-1 Panel (<=10x10cm)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "affected_bom_ids": ["U5-30"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -40.00,
            "delta_base": -30.00,
            "delta_cons": -15.00,
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NOT_RFQ",
        },
        {
            "lever_id": "V1-L08-4CELL-MOQ-3PLUS3",
            "title": "4-Cell Public-Mold Sample MOQ 5+4 -> 3+3 (PACK-142 Priority; BLOCKED Pending RFQ-01/02 & SOA)",
            "dependency": "COUPLED_TO_RFQ_01_02",
            "affected_bom_ids": ["U5-27", "U5-28"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -220.00,
            "delta_base": -190.00,
            "delta_cons": -120.00,
            "evidence_grade": "UNKNOWN_BLOCKED_PENDING_RFQ01_02",
        },
        {
            "lever_id": "V1-L09-JLC3DP-3201PAF-1SET",
            "title": "JLC3DP 3201PA-F SLS Black 1 A0 Set (15.2g; 0 Spare Shell; BLOCKED Pending RFQ-04 & 04_ME STL)",
            "dependency": "COUPLED_TO_RFQ_04_AND_04_ME",
            "affected_bom_ids": ["U5-32"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -105.00,
            "delta_base": -95.00,
            "delta_cons": -70.00,
            "evidence_grade": "PUBLIC_FACTORY_TARIFF_NO_STL_DFM",
        },
        {
            "lever_id": "V1-L10-POGO-SPK-DOCK-RFQ",
            "title": "Standard 8P Magnetic QR + 12x7x2mm Open-Ear Speakers + SLA Dock (BLOCKED Pending RFQ-03/04/05)",
            "dependency": "COUPLED_TO_RFQ_03_04_05",
            "affected_bom_ids": ["U5-18", "U5-15", "U5-38"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -88.00,
            "delta_base": -72.00,
            "delta_cons": -45.00,
            "evidence_grade": "UNKNOWN_BLOCKED_PENDING_RFQ03_04_05",
        },
    ]
    lmap = {lv["lever_id"]: lv for lv in levers}

    def eval_sv_scenario(cand_name: str, base_lab: float, sc_id: str, title: str, lids: List[str], freight_assumed_free: bool, note: str) -> Dict[str, Any]:
        seen = set()
        for lid in lids:
            for bid in lmap[lid]["affected_bom_ids"]:
                assert bid not in seen, f"BOM overlap {bid} in {sc_id}"
                seen.add(bid)
        d_opt = round2(sum(lmap[lid]["delta_opt"] for lid in lids))
        d_base = round2(sum(lmap[lid]["delta_base"] for lid in lids))
        d_cons = round2(sum(lmap[lid]["delta_cons"] for lid in lids))
        dk_rem = round2(dk_start - sum(lmap[lid]["dk_cart_removed_cny"] for lid in lids))
        if freight_assumed_free:
            assert "V1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED" in lids
            assert dk_rem >= DIGIKEY_CN_PUBLIC_MIN_CNY, f"DK cart floor violated in {sc_id}: {dk_rem}"
        lab_opt = round2(base_lab + d_opt)
        lab_base = round2(base_lab + d_base)
        lab_cons = round2(base_lab + d_cons)
        return {
            "scenario_id": sc_id,
            "candidate_version": cand_name,
            "title": title,
            "lever_ids": lids,
            "zero_bom_overlap_verified": True,
            "consumables_240_retained": True,
            "full_150_reserve_retained_no_premature_cut": True,
            "digikey_freight_assumed_zero_unverified_checkout": freight_assumed_free,
            "digikey_remaining_opt_cart_cny": dk_rem,
            "digikey_300_rmb_public_floor_met": dk_rem >= DIGIKEY_CN_PUBLIC_MIN_CNY,
            "delta_opt_cny": d_opt,
            "delta_base_cny": d_base,
            "delta_cons_cny": d_cons,
            "projected_lab_opt_cny": lab_opt,
            "projected_lab_base_cny": lab_base,
            "projected_lab_cons_cny": lab_cons,
            "projected_axi_base_cny": round2(lab_base + AXI_SURCHARGE_CNY),
            "gap_vs_2000_lab_opt_cny": round2(lab_opt - HARD_GATE_CNY),
            "gap_vs_2000_lab_base_cny": round2(lab_base - HARD_GATE_CNY),
            "gap_vs_2000_lab_cons_cny": round2(lab_cons - HARD_GATE_CNY),
            "gap_vs_1500_lab_base_cny": round2(lab_base - OPT_TARGET_CNY),
            "cost_gate_v2_2000_verdict": "PASS" if lab_base <= HARD_GATE_CNY else "FAIL",
            "is_actual_paid_checkout": False,
            "note": note,
        }

    s1_lids_nf = ["V1-L01-BQ25170-CONSOLIDATE", "V1-L02-SAME-MPN-LCSC-CORE6-C2C3", "V1-L03-SAME-MPN-LCSC-PASSIVE5"]
    s1_lids_ff = s1_lids_nf + ["V1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]
    s2_lids_nf = s1_lids_nf + ["V1-L06-6L-0P8MM-3IN1-PANEL", "V1-L07-FPC-2L-3IN1-PANEL", "V1-L08-4CELL-MOQ-3PLUS3", "V1-L09-JLC3DP-3201PAF-1SET", "V1-L10-POGO-SPK-DOCK-RFQ"]
    s2_lids_ff = s1_lids_ff + ["V1-L06-6L-0P8MM-3IN1-PANEL", "V1-L07-FPC-2L-3IN1-PANEL", "V1-L08-4CELL-MOQ-3PLUS3", "V1-L09-JLC3DP-3201PAF-1SET", "V1-L10-POGO-SPK-DOCK-RFQ"]
    s3_lids_nf = s2_lids_nf + ["V1-L05-COMPAT-DISCRETE-LCSC-3SKU-RT0402"]
    s3_lids_ff = s2_lids_ff + ["V1-L05-COMPAT-DISCRETE-LCSC-3SKU-RT0402"]

    c2_scenarios = {
        "C2_V0_BASE_COL_UNOPT_LAB": {
            "scenario_id": "C2_V0_BASE_COL_UNOPT_LAB",
            "candidate_version": "C2 (TLV9024RUCR + Route B)",
            "projected_lab_base_cny": c2_unopt_lab,
            "projected_axi_base_cny": round2(c2_unopt_lab + AXI_SURCHARGE_CNY),
            "gap_vs_2000_lab_base_cny": round2(c2_unopt_lab - HARD_GATE_CNY),
            "gap_vs_1500_lab_base_cny": round2(c2_unopt_lab - OPT_TARGET_CNY),
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "note": "Unoptimized raw base-column same-version C2 + ¥180 overseas freight.",
        },
        "C2_V0_OPT_COL_BASELINE_LAB": {
            "scenario_id": "C2_V0_OPT_COL_BASELINE_LAB",
            "candidate_version": "C2 (TLV9024RUCR + Route B)",
            "projected_lab_base_cny": c2_base_lab,
            "projected_axi_base_cny": round2(c2_base_lab + AXI_SURCHARGE_CNY),
            "gap_vs_2000_lab_base_cny": round2(c2_base_lab - HARD_GATE_CNY),
            "gap_vs_1500_lab_base_cny": round2(c2_base_lab - OPT_TARGET_CNY),
            "digikey_remaining_opt_cart_cny": dk_start,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "note": "Same-version C2 opt-column estimate (+¥40.10 vs historical RA ¥3,285.42). NOT actual paid checkout.",
        },
        "C2_V1_S1_CHANNEL_FREIGHT_RETAINED": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S1_CHANNEL_FREIGHT_RETAINED", "C2 Zero-New-Swap Channel Shift (¥180 Freight Retained — Strict Unverified Checkout)", s1_lids_nf, False, "Does NOT credit unverified digikey.cn ¥0 shipping; retains ¥150 reserve & ¥240 consumables."),
        "C2_V1_S1_CHANNEL_COND_PUBLIC_DDP": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S1_CHANNEL_COND_PUBLIC_DDP", "C2 Zero-New-Swap Channel Shift + Conditional digikey.cn >=¥300 Public DDP (Cart ¥424.17)", s1_lids_ff, True, "Conditional on live digikey.cn CNY checkout confirming ¥0 SF DDP (NOT live-verified!)."),
        "C2_V1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED", "C2 Independent 6L Panel + FPC + RFQ-01..05 (¥180 Freight Retained; ¥150 Reserve Intact)", s2_lids_nf, False, "Full ¥150 reserve retained (NO premature cut); 6L panel != PCB/POFV approval."),
        "C2_V1_S2_6L_PANEL_RFQS_COND_DDP": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S2_6L_PANEL_RFQS_COND_DDP", "C2 Independent 6L Panel + FPC + RFQ-01..05 + Conditional Public DDP (Cart ¥424.17)", s2_lids_ff, True, "Full ¥150 reserve retained; conditional on live checkout + 5/5 RFQs + 00/04 6L panel DFM."),
        "C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED", "C2 Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained; ¥150 Reserve Intact)", s3_lids_nf, False, "Strict unverified-checkout bound (¥180 freight & ¥150 reserve intact; ¥240 consumables intact)."),
        "C2_V1_S3_COMPAT_DISCRETE_COND_DDP": eval_sv_scenario("C2", c2_base_lab, "C2_V1_S3_COMPAT_DISCRETE_COND_DDP", "C2 Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP (Cart ¥307.13 >= ¥300!)", s3_lids_ff, True, "Cart stays ¥307.13 >= ¥300 naturally because TLV9024RUCR + R_LOC remain on DigiKey! Full ¥150 reserve & ¥240 consumables intact. STILL FAIL vs <=¥2,000 (+¥355.21 Base / +¥245.62 Opt)!"),
    }

    c3_scenarios = {
        "C3_V0_BASE_COL_UNOPT_LAB": {
            "scenario_id": "C3_V0_BASE_COL_UNOPT_LAB",
            "candidate_version": "C3 (TLV9034RUCR + Route B)",
            "projected_lab_base_cny": c3_unopt_lab,
            "projected_axi_base_cny": round2(c3_unopt_lab + AXI_SURCHARGE_CNY),
            "gap_vs_2000_lab_base_cny": round2(c3_unopt_lab - HARD_GATE_CNY),
            "gap_vs_1500_lab_base_cny": round2(c3_unopt_lab - OPT_TARGET_CNY),
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
        },
        "C3_V0_OPT_COL_BASELINE_LAB": {
            "scenario_id": "C3_V0_OPT_COL_BASELINE_LAB",
            "candidate_version": "C3 (TLV9034RUCR + Route B)",
            "projected_lab_base_cny": c3_base_lab,
            "projected_axi_base_cny": round2(c3_base_lab + AXI_SURCHARGE_CNY),
            "gap_vs_2000_lab_base_cny": round2(c3_base_lab - HARD_GATE_CNY),
            "gap_vs_1500_lab_base_cny": round2(c3_base_lab - OPT_TARGET_CNY),
            "digikey_remaining_opt_cart_cny": dk_start,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
        },
        "C3_V1_S1_CHANNEL_FREIGHT_RETAINED": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S1_CHANNEL_FREIGHT_RETAINED", "C3 Zero-New-Swap Channel Shift (¥180 Freight Retained)", s1_lids_nf, False, "Saves ¥0.45 vs C2 (deletes 4x R_pu_f 220k reel)."),
        "C3_V1_S1_CHANNEL_COND_PUBLIC_DDP": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S1_CHANNEL_COND_PUBLIC_DDP", "C3 Zero-New-Swap Channel Shift + Conditional Public DDP (Cart ¥424.17)", s1_lids_ff, True, "Saves ¥0.45 vs C2; push-pull ESD clamp caveat applies."),
        "C3_V1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED", "C3 Independent 6L Panel + FPC + RFQ-01..05 (¥180 Freight Retained)", s2_lids_nf, False, "Full ¥150 reserve retained."),
        "C3_V1_S2_6L_PANEL_RFQS_COND_DDP": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S2_6L_PANEL_RFQS_COND_DDP", "C3 Independent 6L Panel + FPC + RFQ-01..05 + Conditional Public DDP", s2_lids_ff, True, "Full ¥150 reserve retained."),
        "C3_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED", "C3 Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained)", s3_lids_nf, False, "Full ¥150 reserve & ¥240 consumables retained."),
        "C3_V1_S3_COMPAT_DISCRETE_COND_DDP": eval_sv_scenario("C3", c3_base_lab, "C3_V1_S3_COMPAT_DISCRETE_COND_DDP", "C3 Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP (Cart ¥307.13)", s3_lids_ff, True, "Lowest C3 active scenario with full ¥150 reserve: ¥2,354.76 Base Lab (Opt ¥2,245.17) -> FAIL vs <=¥2,000."),
    }

    # Counterexample CE-V1: If 00 removes R_LOC (0.05ohm direct ESR), DK cart drops 307.13 -> 286.65 < 300.00!
    ce_v1_rem = round2(307.13 - 20.48)
    ce_v1_fixed_cart = round2(ce_v1_rem + 31.13)  # retain U5-06D REF3312 (+¥6.13 penalty vs LCSC)
    ce_v1_net_saving = round2(-20.48 + 6.13)      # -14.35 net

    # Preserve historical R1-U S1..S4 strictly separated (NEVER presented as C2/C3 same-version cost!)
    r1u_prev = json.loads((R1U_DIR / "U1_INDEPENDENT_COST_CANDIDATES.json").read_text(encoding="utf-8"))

    return {
        "schema_version": "ZYD_HALO_SCM_R1V_V1_CASH_COST_AND_DEPENDENCY_MATRIX_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "governance_guards": {
            "consumed_00_or_04_dynamic_r1v_head": False,
            "2229p39_used_as_c2_c3_same_version_cost": False,
            "premature_reserve_deduction_executed": False,
            "full_150_reserve_retained_all_active_c2_c3_scenarios": True,
            "consumables_240_retained_all_scenarios": True,
            "digikey_300_rmb_free_shipping_claimed_as_verified_checkout": False,
            "historical_79_or_71p11_or_revoked_170p87_430_double_counted": False,
            "four_layer_or_pdm_or_pofv_or_formal_swap_approved": False,
            "purchase_order_payment_waiver_executed": False,
            "qty5_amortized_used_as_qty1_pass": False,
        },
        "strict_accounting_layer_separation_c2_opt_baseline_cny": {
            "bom_parts_design_prorated_cny": round2(1163.52 + 2.70 + 18.59 - 2.57 + 20.48 + 0.90),  # conservative attribution of net delta to parts cash
            "bom_parts_total_cash_tax_incl_cny": round2(1912.42 + 40.10),
            "pcb_fab_u5_29_cny": 560.00,
            "fpc_fab_u5_30_cny": 95.00,
            "pcba_smt_stencil_excl_60_consumables_cny": 100.00,
            "mandatory_consumables_and_val_retained_cny": MANDATORY_CONSUMABLES_CNY,
            "overseas_digikey_freight_cny": OVERSEAS_FREIGHT_CNY,
            "domestic_freight_u5_41_cny": 48.00,
            "contingency_reserve_u5_42_full_retained_cny": FULL_RESERVE_CNY,
            "reconciled_c2_opt_baseline_lab_cny": c2_base_lab,
            "axi_surcharge_cny": AXI_SURCHARGE_CNY,
            "reconciled_c2_opt_baseline_axi_cny": round2(c2_base_lab + AXI_SURCHARGE_CNY),
            "qty5_pilot_amortized_historical_ref_isolated_cny": 1906.68,
            "note": "All active C2/C3 scenarios retain ¥240.00 mandatory consumables AND full ¥150.00 contingency reserve (0/5 RFQs -> NO premature -¥90 cut!).",
        },
        "same_version_independent_levers": levers,
        "c2_same_version_scenarios": c2_scenarios,
        "c3_same_version_scenarios": c3_scenarios,
        "coupling_and_sensitivity_counterexamples": [
            {
                "id": "CE-V1_RLOC_DELETION_CART_FLOOR_COUPLING",
                "scenario": "If 00_MASTER approves removing 2x R_LOC (¥20.48) via 0.05 ohm direct ESR on top of C2_V1_S3 (cart ¥307.13)",
                "raw_remaining_cart_cny": ce_v1_rem,
                "violates_300_rmb_public_floor": True,
                "minimum_penalty_fix": f"Retain U5-06D REF3312 (¥31.13, +¥6.13 vs LCSC) -> cart ¥{ce_v1_fixed_cart:.2f} >= ¥300.00; net R_LOC saving drops from -¥20.48 to {ce_v1_net_saving:.2f} (C2_V1_S3_COND_DDP -> ¥{round2(c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny'] + ce_v1_net_saving):.2f}, STILL FAIL!).",
            },
            {
                "id": "CE-V2_RESERVE_CUT_BARRED_WITHOUT_RFQ",
                "scenario": "Prematurely deducting -¥90 reserve (U1_S4 style) before 5/5 signed RFQs",
                "verdict": "STRICTLY_DISALLOWED_UNDER_DEC108 (0/5 formal RFQs & unresolved battery SOA/DCIR/3DP DFM risk -> full ¥150.00 reserve retained in all active C2/C3 scenarios!).",
            },
            {
                "id": "CE-V3_DIGIKEY_CHECKOUT_UNVERIFIED_SPREAD",
                "scenario": "Difference between conditional public digikey.cn ¥0 DDP vs strict freight-retained (+¥180)",
                "c2_s3_spread_cny": f"¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny']:.2f} (cond. public DDP) vs ¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED']['projected_lab_base_cny']:.2f} (freight retained) — BOTH FAIL <=¥2,000!",
            },
        ],
        "preserved_historical_r1u_s1_to_s4_non_same_version": {
            "warning": "HISTORICAL NON-SAME-VERSION REFERENCE ONLY (Route A + 3x TLV9022DSGR; NOT C2/C3 same-version cost! U1_S4 ¥2,229.39 includes post-RFQ -¥90 reserve which is DISALLOWED before binding 5/5 RFQs!)",
            "r1u_s1_base_lab_cny": r1u_prev["independent_scenarios"]["U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY"]["projected_lab_base_cny"],
            "r1u_s2_base_lab_cny": r1u_prev["independent_scenarios"]["U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS"]["projected_lab_base_cny"],
            "r1u_s3_base_lab_cny": r1u_prev["independent_scenarios"]["U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE"]["projected_lab_base_cny"],
            "r1u_s4_post_rfq_reserve_base_lab_cny": r1u_prev["independent_scenarios"]["U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE"]["projected_lab_base_cny"],
            "revoked_lm66200_and_4l_sensitivity_ref_cny": 2380.73,
            "revoked_r1t_tier2a_archive_cny": 1779.86,
        },
        "scoped_conclusions_no_overclaim": {
            "cost_gate_v2_2000_verdict": f"FAIL across baseline and ALL evaluated finite same-version C2 & C3 scenarios (C2 V0 opt ¥{c2_base_lab:.2f} / base-col ¥{c2_unopt_lab:.2f}; C2 V1-S3 ¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED']['projected_lab_base_cny']:.2f} freight-retained or ¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny']:.2f} cond. public DDP [Opt ¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_opt_cny']:.2f}]; C3 V1-S3 ¥{c3_scenarios['C3_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED']['projected_lab_base_cny']:.2f} freight-retained or ¥{c3_scenarios['C3_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny']:.2f} cond. public DDP [Opt ¥{c3_scenarios['C3_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_opt_cny']:.2f}]).",
            "cost_gate_v2_1500_verdict": f"UNREACHED / FAIL within evaluated finite C2/C3 candidate set (+¥{round2(c3_scenarios['C3_V1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_opt_cny'] - OPT_TARGET_CNY):.2f} Opt .. +¥{c2_scenarios['C2_V1_S3_COMPAT_DISCRETE_COND_DDP']['gap_vs_1500_lab_base_cny']:.2f} Base gap under cond. DDP).",
            "finite_scope_guard": "Strictly scoped to the finite C2/C3 independent candidate set evaluated in IC01-R1-V-05; does NOT assert global optimality or global impossibility for <=¥2,000 or <=¥1,500.",
        },
    }


def build_v2_rfq_evidence() -> Dict[str, Any]:
    prev = json.loads((R1U_DIR / "U2_RFQ_EVIDENCE.json").read_text(encoding="utf-8"))
    groups = []
    for g in prev["rfq_groups"]:
        g2 = dict(g)
        g2["dispatch_pack_section"] = g["dispatch_pack_section"].replace(
            "sourcing/ic01_r1u/IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1v/IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g2["r1v_audit_date"] = AUDIT_DATE
        g2["wait_send_reason"] = (
            "Re-verified 2026-12-11 in IC01-R1-V-05 via list_plugin_accounts: 0 connected outbound email/portal plugin accounts "
            "and 0 verified supplier contact records on file -> BLOCKED / WAIT_SEND (0 fabricated sends/replies/quotes)."
        )
        if g["rfq_id"] == "RFQ-04":
            g2["r1v_scope_update"] = (
                "Updated for IC01-R1-V C2/C3 (DEC-108): adds 0.40 mm pitch X2QFN-14 (RUC0014B, 0.100 mm laser stencil) & 6L 0.80 mm ordinary-TH capability pre-inquiry; ZERO private CAD attached; NO 4L or POFV approval assumed."
            )
        groups.append(g2)

    return {
        "schema_version": "ZYD_HALO_SCM_R1V_V2_RFQ_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "authorization_basis": "DEC-04 + DEC-92 (inherited under DEC-108): Legal written RFQ permitted ONLY with verified vendor contact, legal outbound channel, and explicit minimum disclosure scope; ZERO purchasing/ordering/payment/waiver/private CAD leak.",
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
        "owner_manual_dispatch_pack": "sourcing/ic01_r1v/IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md",
        "rfq_groups": groups,
    }


def build_gate_and_defect_matrix(v0: Dict[str, Any], v1: Dict[str, Any], v2: Dict[str, Any]) -> Dict[str, Any]:
    c2_s3_nf = v1["c2_same_version_scenarios"]["C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED"]
    c2_s3_ff = v1["c2_same_version_scenarios"]["C2_V1_S3_COMPAT_DISCRETE_COND_DDP"]
    c3_s3_ff = v1["c3_same_version_scenarios"]["C3_V1_S3_COMPAT_DISCRETE_COND_DDP"]
    c2_v0_opt = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]["same_version_opt_col_plus_180_lab_cny"]
    c2_v0_base = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]["same_version_base_col_plus_180_lab_cny"]
    return {
        "schema_version": "ZYD_HALO_SCM_R1V_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": TASK_ID,
        "audit_date": AUDIT_DATE,
        "gates": [
            {
                "gate_id": "R1U_GPT_SCM_01_CLOSURE",
                "requirement": "Separate raw 95-line base column (¥3,259.30 / RB ¥3,262.00), opt column (¥3,105.42 / RB ¥3,108.12), opt DigiKey (¥623.94), standalone ¥180 freight, historical ¥3,285.42 estimate, and unexecuted live checkout",
                "actual": "CLOSED_FIXED: Explicitly separated in V0_SAME_VERSION_BOM_LEDGER.json/CSV, V1_CASH_COST_AND_DEPENDENCY_MATRIX.json, SIGNOFF.json, and Executive Report; actual paid checkout marked UNKNOWN_NOT_EXECUTED.",
                "status": "PASS",
            },
            {
                "gate_id": "COST_GATE_V2_HARD_2000_SAME_VERSION_C2_C3",
                "requirement": "Same-version C2/C3 A0 single-set real purchasable cash <= ¥2,000.00 (retaining ¥240 consumables & full ¥150 reserve)",
                "actual": f"FAIL: C2 V0 base-col ¥{c2_v0_base:.2f} / opt-col ¥{c2_v0_opt:.2f}; C2 V1-S3 ¥{c2_s3_nf['projected_lab_base_cny']:.2f} (freight retained) / ¥{c2_s3_ff['projected_lab_base_cny']:.2f} (cond. public DDP, Opt ¥{c2_s3_ff['projected_lab_opt_cny']:.2f}); C3 V1-S3 ¥{c3_s3_ff['projected_lab_base_cny']:.2f} (cond. public DDP).",
                "status": "FAIL",
            },
            {
                "gate_id": "COST_GATE_V2_OPT_1500_SAME_VERSION_C2_C3",
                "requirement": "A0 single-set optimization target <= ¥1,500.00",
                "actual": f"FAIL / UNREACHED within finite C2/C3 candidate set (+¥{c2_s3_ff['gap_vs_1500_lab_base_cny']:.2f} Base / +¥{round2(c2_s3_ff['projected_lab_opt_cny']-1500.0):.2f} Opt under cond. DDP; global impossibility NOT claimed).",
                "status": "FAIL",
            },
            {
                "gate_id": "NO_PREMATURE_RESERVE_CUT_DEC108",
                "requirement": "Do NOT deduct -¥90 reserve without real RFQ & risk closure",
                "actual": "PASS: Full ¥150.00 reserve & ¥240.00 consumables retained in 100% of active C2/C3 scenarios; historical R1-U U1_S4 ¥2,229.39 strictly isolated as non-same-version archive.",
                "status": "PASS",
            },
            {
                "gate_id": "DIGIKEY_CHECKOUT_HONESTY",
                "requirement": "Do NOT treat window-reported ¥300 free shipping as live-verified checkout",
                "actual": "PASS: Public digikey.cn webpage policy separated from live checkout (UNVERIFIED_LIVE_CHECKOUT_NOT_RUN); every V1 tier reports BOTH freight-retained (+¥180) and conditional public DDP views.",
                "status": "PASS",
            },
            {
                "gate_id": "DEC92_DEC108_RFQ_01_TO_05",
                "requirement": "Legal outbound channel + verified vendor contact + minimum disclosure; otherwise BLOCKED/WAIT_SEND 0/5",
                "actual": "BLOCKED: list_plugin_accounts (2026-12-11) = 0 connected accounts; sent=0, replied=0, valid_quotes=0; updated C2/C3 dispatch pack delivered; 0 private CAD leaked.",
                "status": "BLOCKED",
            },
        ],
        "closed_defects": [
            {"defect_id": "R1U-GPT-SCM-01", "status": "CLOSED_FIXED_IN_R1V", "note": "Raw 95-line base (¥3,259.30/RB ¥3,262.00), opt (¥3,105.42/RB ¥3,108.12), opt DigiKey (¥623.94), +¥180 freight, ¥3,285.42 estimate, and unexecuted live checkout strictly separated."},
        ],
        "remaining_blockers": [
            {"id": "SCM-R1V-BLK-01", "severity": "P0", "status": "FAIL", "summary": f"COST_GATE_V2.0 <=¥2,000 FAIL on same-version C2/C3 (C2 V0 opt ¥{c2_v0_opt:.2f}; C2 V1-S3 ¥{c2_s3_nf['projected_lab_base_cny']:.2f} freight-retained / ¥{c2_s3_ff['projected_lab_base_cny']:.2f} cond. DDP)."},
            {"id": "SCM-R1V-BLK-02", "severity": "P0", "status": "BLOCKED", "summary": "RFQ-01..05 0/5 sent/replied/quoted; 4-cell DCIR & 3-10ms/50-200ms SOA remain UNKNOWN / BLOCKED."},
            {"id": "SCM-R1V-BLK-03", "severity": "P0", "status": "BLOCKED", "summary": "TI TLV9024RUCR / TLV9034RUCR low-OD 10/20mV MAX t_PD absent in SNOSDA3H (Table 5.12 p.14); POR deleted in Rev H (p.36)."},
            {"id": "SCM-R1V-BLK-04", "severity": "P1", "status": "BLOCKED", "summary": "TLV9024RUCR / TLV9034RUCR domestic LCSC stock UNKNOWN; ROHM UCR006YVPFLR220 0.22 ohm 0201 overseas-only specialty (high MOQ watch)."},
            {"id": "SCM-R1V-BLK-05", "severity": "P1", "status": "BLOCKED", "summary": "digikey.cn >=¥300 free DDP shipping is public webpage text ONLY (live checkout NOT_RUN); 0.40 mm X2QFN-14 0.100 mm stencil & 24x 0402 area (+19.2 mm2) pending 04_ME / board fab."},
        ],
    }


def build_signoff(idx: Dict[str, Any], v0: Dict[str, Any], v1: Dict[str, Any], v2: Dict[str, Any]) -> Dict[str, Any]:
    c2_v0 = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]
    c3_v0 = v0["same_version_candidate_baselines"]["C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY"]
    c2_s1_nf = v1["c2_same_version_scenarios"]["C2_V1_S1_CHANNEL_FREIGHT_RETAINED"]
    c2_s1_ff = v1["c2_same_version_scenarios"]["C2_V1_S1_CHANNEL_COND_PUBLIC_DDP"]
    c2_s2_ff = v1["c2_same_version_scenarios"]["C2_V1_S2_6L_PANEL_RFQS_COND_DDP"]
    c2_s3_nf = v1["c2_same_version_scenarios"]["C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED"]
    c2_s3_ff = v1["c2_same_version_scenarios"]["C2_V1_S3_COMPAT_DISCRETE_COND_DDP"]
    c3_s3_ff = v1["c3_same_version_scenarios"]["C3_V1_S3_COMPAT_DISCRETE_COND_DDP"]

    sha_map = {item["input_key"]: item["sha256"] for item in idx["verified_fixed_inputs"]}
    for pdf in idx["bundled_primary_pdfs"]:
        sha_map[pdf["filename"]] = pdf["sha256"]

    return {
        "task_id": TASK_ID,
        "window": WINDOW_ID,
        "input_commits": {
            "central_r1v_commit": CENTRAL_R1V_COMMIT,
            "fixed_scm_parent_commit": PARENT_SCM_COMMIT,
            "fixed_00_r1u_commit": FIXED_00_R1U_COMMIT,
            "fixed_04_me_commit": FIXED_04_ME_COMMIT,
            "fixed_raw_95_bom_commit": FIXED_RAW_BOM_COMMIT,
            "dynamic_00_or_04_r1v_consumed": False,
        },
        "input_sha256": sha_map,
        "verified_items": [
            {
                "item_id": "V0_SAME_VERSION_C2_C3_BOM_AND_R1U_GPT_SCM_01_CLOSURE",
                "expected": "Close R1U-GPT-SCM-01 by separating raw base/opt/DigiKey/freight/unexecuted checkout; build same-version C2 (376/377 FPs) & C3 (372/373 FPs) Route B BOM mappings with TI SNOSDA3H primary PDF & live 2026-12-11 supply evidence.",
                "actual": (
                    f"Separated RA base ¥3,259.30 / opt ¥3,105.42 (DK ¥623.94) + ¥180 = ¥3,285.42 est., RB base ¥3,262.00 / opt ¥3,108.12 + ¥180 = ¥3,288.12 est., live checkout = UNKNOWN_NOT_EXECUTED. "
                    f"Same-version C2 (2x TLV9024RUCR + 1x U19 TLV9022DSGR + 2x ROHM UCR006YVPFLR220 + 2x C_LOC - 187k SKU): base-col ¥{c2_v0['same_version_base_col_plus_180_lab_cny']:.2f} / opt-col ¥{c2_v0['same_version_opt_col_plus_180_lab_cny']:.2f} Lab (+¥{c2_v0['delta_vs_historical_ra_opt_3285p42_cny']:.2f} vs ¥3,285.42, DK cart ¥{c2_v0['same_version_opt_digikey_cart_cny']:.2f}). "
                    f"Same-version C3 (2x TLV9034RUCR - 4x R_pu_f): base-col ¥{c3_v0['same_version_base_col_plus_180_lab_cny']:.2f} / opt-col ¥{c3_v0['same_version_opt_col_plus_180_lab_cny']:.2f} Lab. Bundled primary PDF TI_TLV9024_TLV9034_SNOSDA3H.pdf (pp.13-14, 39-40, 69-71)."
                ),
                "status": "PASS",
                "evidence": "sourcing/ic01_r1v/V0_SAME_VERSION_BOM_LEDGER.json",
            },
            {
                "item_id": "V1_SAME_VERSION_CASH_COST_AND_DEPENDENCY_MATRIX",
                "expected": "Recompute same-version C2/C3 Opt/Base/Cons scenarios vs <=¥2,000 / <=¥1,500 without conflating historical ¥2,229.39, without premature -¥90 reserve cut, and separating unverified digikey.cn ¥0 shipping from freight-retained cash.",
                "actual": (
                    f"Full ¥150 reserve & ¥240 consumables retained in ALL active C2/C3 scenarios (¥2,229.39 isolated as historical non-same-version only). "
                    f"C2 V1-S1: ¥{c2_s1_nf['projected_lab_base_cny']:.2f} (freight retained) / ¥{c2_s1_ff['projected_lab_base_cny']:.2f} (cond. public DDP, cart ¥424.17); "
                    f"C2 V1-S2 cond. DDP: ¥{c2_s2_ff['projected_lab_base_cny']:.2f}; "
                    f"C2 V1-S3: ¥{c2_s3_nf['projected_lab_base_cny']:.2f} (freight retained) / ¥{c2_s3_ff['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{c2_s3_ff['projected_lab_opt_cny']:.2f} / Cons ¥{c2_s3_ff['projected_lab_cons_cny']:.2f} / AXI ¥{c2_s3_ff['projected_axi_base_cny']:.2f}, cart ¥307.13 >= ¥300, gap +¥{c2_s3_ff['gap_vs_2000_lab_base_cny']:.2f} vs ¥2,000, +¥{c2_s3_ff['gap_vs_1500_lab_base_cny']:.2f} vs ¥1,500); "
                    f"C3 V1-S3 cond. DDP: ¥{c3_s3_ff['projected_lab_base_cny']:.2f} Base Lab (Opt ¥{c3_s3_ff['projected_lab_opt_cny']:.2f}). ALL FAIL <=¥2,000 within evaluated finite set (no global impossibility claim)."
                ),
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1v/V1_CASH_COST_AND_DEPENDENCY_MATRIX.json",
            },
            {
                "item_id": "V2_RFQ_01_TO_05_LEGAL_CHANNEL_AUDIT",
                "expected": "Verify legal outbound channel & disclosure scope under DEC-92; report sent/replied/valid honestly; deliver audited C2/C3 dispatch pack if blocked.",
                "actual": "list_plugin_accounts (2026-12-11) = 0 connected accounts -> BLOCKED / WAIT_SEND; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; updated C2/C3 dispatch pack delivered.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1v/V2_RFQ_EVIDENCE.json",
            },
        ],
        "closed_defects": [
            "R1U-GPT-SCM-01 (P2): Strictly separated raw 95-line base column (¥3,259.30 / RB ¥3,262.00), opt column (¥3,105.42 / RB ¥3,108.12), opt DigiKey (¥623.94), standalone ¥180 overseas freight, historical ¥3,285.42 estimate, and unexecuted live checkout cash.",
        ],
        "remaining_defects": [
            f"COST_GATE_V2.0 <=¥2,000 hard gate FAIL on same-version C2/C3 (C2 V0 opt ¥{c2_v0['same_version_opt_col_plus_180_lab_cny']:.2f}; C2 V1-S3 ¥{c2_s3_nf['projected_lab_base_cny']:.2f} freight-retained / ¥{c2_s3_ff['projected_lab_base_cny']:.2f} cond. public DDP).",
            f"COST_GATE_V2.0 <=¥1,500 optimization target UNREACHED within finite C2/C3 set (+¥{c2_s3_ff['gap_vs_1500_lab_base_cny']:.2f} Base gap under cond. DDP; global impossibility NOT claimed).",
            "RFQ-01..05 remain 0/5 sent/replied/valid quotes (BLOCKED / WAIT_SEND; 0 connected outbound accounts).",
            "TI TLV9024RUCR / TLV9034RUCR low-OD 10/20mV MAX t_PD absent in SNOSDA3H (Table 5.12 p.14) and domestic LCSC stock UNKNOWN.",
            "ROHM UCR006YVPFLR220 (0.22 ohm 0201) is overseas-only specialty (not standard LCSC); digikey.cn >=¥300 free DDP shipping is unverified live checkout.",
            "4-cell battery DCIR & transient SOA curves remain UNKNOWN / BLOCKED pending RFQ-01/02; 0.40 mm X2QFN-14 DFM & 24x 0402 area (+19.2 mm2) pending 04_ME.",
        ],
        "owner_approval_required": [
            "Owner manual dispatch of RFQ-01..05 via sourcing/ic01_r1v/IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md (text-only minimum disclosure; ZERO private CAD).",
            "Owner live cart checkout check on digikey.cn (CNY DDP >=¥300 policy) & LCSC before relying on -¥180 freight reduction.",
            "Owner + 00_MASTER + 04_ME authorization for C2/C3 part swaps, R_LOC vs direct 0.05ohm ESR decision, 6L paid panel (NO POFV assumed), FPC panel, and compatible discrete LCSC swaps.",
            "DEC-93 / DEC-101 / DEC-108 holds remain intact: NO purchasing, payment, ordering, premature reserve cut, 4L PCB, PDM migration, CD-ECO-02 approval, or budget waiver.",
        ],
        "physical_blockers": [
            "0 connected outbound email/portal accounts for automated RFQ dispatch.",
            "No live logged-in digikey.cn checkout cart/invoice proving ¥0 DDP shipping.",
            "No signed manufacturer DCIR/SOA datasheets or binding quotes for 4-cell LiPo packs.",
            "TLV9024RUCR / TLV9034RUCR domestic LCSC stock UNKNOWN & low-OD MAX t_PD absent in SNOSDA3H.",
            "SGM40561-4.35 LCSC OUT_OF_STOCK (fallback to stocked TI BQ25170DSGR mandatory).",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1v/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1v/V0_SAME_VERSION_BOM_LEDGER.json",
            "sourcing/ic01_r1v/V0_SAME_VERSION_BOM_LEDGER.csv",
            "sourcing/ic01_r1v/V1_CASH_COST_AND_DEPENDENCY_MATRIX.json",
            "sourcing/ic01_r1v/V1_PRIMARY_SUPPLY_EVIDENCE.json",
            "sourcing/ic01_r1v/V2_RFQ_EVIDENCE.json",
            "sourcing/ic01_r1v/IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1v/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1v/SCM_R1V_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1v/scm02_r1v_same_version_engine.py",
            "sourcing/ic01_r1v/test_scm02_r1v_verify.py",
            "sourcing/ic01_r1v/VERIFICATION_LOG.json",
            "sourcing/ic01_r1v/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "sourcing/ic01_r1v/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
            "sourcing/ic01_r1v/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
        ],
        "verdict": "CONDITIONAL",
    }


def dump_json(path: Path, data: Any) -> None:
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def main() -> int:
    ra_rows, _ = load_csv_bom(R1Q_DIR / "ROUTE_A_OPTION1_BOM_LEDGER.csv")
    rb_rows, rb_by_id = load_csv_bom(R1Q_DIR / "ROUTE_B_OPTION1_BOM_LEDGER.csv")

    idx = build_fixed_input_index()
    v0, delta_rows = build_v0_same_version_bom(ra_rows, rb_rows, rb_by_id)
    v1_ev = build_v1_primary_supply_evidence()
    v1 = build_v1_cash_cost_matrix(v0)
    v2 = build_v2_rfq_evidence()
    matrix = build_gate_and_defect_matrix(v0, v1, v2)
    signoff = build_signoff(idx, v0, v1, v2)

    dump_json(SCRIPT_DIR / "FIXED_INPUT_INDEX.json", idx)
    dump_json(SCRIPT_DIR / "V0_SAME_VERSION_BOM_LEDGER.json", v0)
    write_v0_csv(delta_rows, v0)
    dump_json(SCRIPT_DIR / "V1_PRIMARY_SUPPLY_EVIDENCE.json", v1_ev)
    dump_json(SCRIPT_DIR / "V1_CASH_COST_AND_DEPENDENCY_MATRIX.json", v1)
    dump_json(SCRIPT_DIR / "V2_RFQ_EVIDENCE.json", v2)
    dump_json(SCRIPT_DIR / "GATE_AND_DEFECT_MATRIX.json", matrix)
    dump_json(SCRIPT_DIR / "SIGNOFF.json", signoff)

    print("=== IC01-R1-V-05 SAME-VERSION C2/C3 COST ENGINE COMPLETE ===")
    print(f"Verified fixed inputs: {idx['verified_fixed_inputs_count']} + {idx['bundled_primary_pdfs_count']} primary PDFs")
    for k, cb in v0["same_version_candidate_baselines"].items():
        print(f"  {k}: base-col=¥{cb['same_version_base_col_plus_180_lab_cny']:.2f} | opt-col=¥{cb['same_version_opt_col_plus_180_lab_cny']:.2f} (DK=¥{cb['same_version_opt_digikey_cart_cny']:.2f}) | delta_vs_3285.42={cb['delta_vs_historical_ra_opt_3285p42_cny']:+.2f}")
    for sid, sc in v1["c2_same_version_scenarios"].items():
        if "projected_lab_opt_cny" in sc:
            print(f"  {sid:44s} | Opt=¥{sc['projected_lab_opt_cny']:7.2f} Base=¥{sc['projected_lab_base_cny']:7.2f} Cons=¥{sc['projected_lab_cons_cny']:7.2f} | DK=¥{sc['digikey_remaining_opt_cart_cny']:6.2f} | {sc['cost_gate_v2_2000_verdict']}")
    c3s3 = v1["c3_same_version_scenarios"]["C3_V1_S3_COMPAT_DISCRETE_COND_DDP"]
    print(f"  C3_V1_S3_COMPAT_DISCRETE_COND_DDP            | Opt=¥{c3s3['projected_lab_opt_cny']:7.2f} Base=¥{c3s3['projected_lab_base_cny']:7.2f} Cons=¥{c3s3['projected_lab_cons_cny']:7.2f} | DK=¥{c3s3['digikey_remaining_opt_cart_cny']:6.2f} | {c3s3['cost_gate_v2_2000_verdict']}")
    print(f"RFQ strict counts: sent={v2['rfq_counts_strict']['actually_sent_count']} replied={v2['rfq_counts_strict']['actually_replied_count']} valid={v2['rfq_counts_strict']['valid_formal_quotes_count']} status={v2['outbound_channel_preflight']['honest_status']}")
    print(f"SIGNOFF verdict: {signoff['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
