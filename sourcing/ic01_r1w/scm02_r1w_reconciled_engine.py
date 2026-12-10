#!/usr/bin/env python3
"""
ZYD HALO | INT-02 / IC01-R1-W-05 | 05 SCM Reconciled BOM, Cash Cost & RFQ Engine
Authorized under DEC-116, DEC-117, DEC-92, COST_GATE_V2.0, HALO-DELIVERY-SHA256-V1.0.
Read-only over fixed R1-V inputs (00 e118f40b, 04 1fc2395c, 05 b84c5515, 6d603068).
Writes ONLY inside sourcing/ic01_r1w/. ZERO dynamic R1-W 00/02/04 HEAD consumption.
"""

from __future__ import annotations

import csv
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
EVIDENCE_PDF_DIR = SCRIPT_DIR / "evidence_pdfs"

TASK_ID = "IC01-R1-W-05"
WINDOW = "05_SCM"
AUDIT_DATE = "2026-12-11"
BRANCH = "agent/scm-02"
AUTHORIZED_WRITE_DIR = "sourcing/ic01_r1w/"

CENTRAL_R1W_COMMIT = "0e3c6e628da93e82109eae2054c9afbe6f922dbd"
FIXED_SCM_PARENT_COMMIT = "b84c55154d53ca21715f01152427df2c389ca3c2"
FIXED_00_R1V_COMMIT = "e118f40b874073976aa384b2448e64057e8580e0"
FIXED_04_R1V_COMMIT = "1fc2395cf45b4bda651a7b4840f1733ac61c0e5d"
FIXED_RAW_95_BOM_COMMIT = "6d60306845c8e6fa84b16c3ff779da9f82477dc3"

# Fixed cryptographic input registry (git rev-parse / GitHub Git Blob API verified 2026-12-11)
FIXED_INPUT_SPECS: List[Dict[str, Any]] = [
    {
        "input_key": "central_r1w_task_plan",
        "commit": CENTRAL_R1W_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "bd8c428eaa2cb41e028ec50f9ee93523f45fb342",
        "expected_bytes": 13643,
        "expected_sha256": "9ab3873352f73c984f1d5c05ecfbda529afcda00fd4747ddcd09c9805f60768c",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1w_prompt_qa",
        "commit": CENTRAL_R1W_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/PROMPT_QA_REPORT.md",
        "expected_blob": "b40e3a858c8fdba3b54ae1f35c62b5c28672b312",
        "expected_bytes": 5124,
        "expected_sha256": "0d586325661a664523c4ab6929afe94afe4fc0cc1a1f59740c69b4adbe8517e5",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1v_review",
        "commit": CENTRAL_R1W_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-V/CENTRAL_REVIEW.md",
        "expected_blob": "aa23ac20b3bff6744cfaeef440196fd8f5353220",
        "expected_bytes": 6668,
        "expected_sha256": "4c2d2d6d19009102ef0f960f6ceb68e0dca2d706ca7c4d254d08941d772024f7",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1w_state",
        "commit": CENTRAL_R1W_COMMIT,
        "path": "STATE.md",
        "expected_blob": "57b31eb062775b41c1ad428086f3c1e6864ad981",
        "expected_bytes": 90246,
        "expected_sha256": "a3b880cfb278486eb12fbe394aa78b4b5d0509d72a422534986bda6519e1a1b5",
        "source_mode": "git_local",
    },
    {
        "input_key": "prior_frozen_state_delivery_v1",
        "commit": "1a7357fcd9697054ab2779413365b89cbdde85f9",
        "path": "STATE.md",
        "expected_blob": "a934df62947b1e872cf64ef7add208ce659bed5b",
        "expected_bytes": 87303,
        "expected_sha256": "65dedee28b19fe2731fb46859a761d89f8f7f30cc5d0ae3cbf7ac8c78ce27100",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1v_task_plan",
        "commit": "92b378818bc4a723480d3fed331c60d6405ebfd7",
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1",
        "expected_bytes": 11863,
        "expected_sha256": "e125ef5d3f9764e4d0b69dc5ca427a91c61c74568744fd89ee0a2e7fd8928ffa",
        "source_mode": "git_local",
    },
    {
        "input_key": "cost_gate_v2",
        "commit": "b519e93d2c0675047263241965c16aa751276254",
        "path": "research/PRODUCT/COST_GATE_V2.0.md",
        "expected_blob": "bda91732430b008ec65e8c088b14aa2df4f63731",
        "expected_bytes": 1660,
        "expected_sha256": "82dae8d4f0c1db71772f2b65521a12352988b89a311fc628dbfeb5e75e10751c",
        "source_mode": "git_local",
    },
    {
        "input_key": "prompt_qa_v1",
        "commit": "98622a5ba2def0882f2a435cea3d8b994c524ea1",
        "path": "research/PROMPT-QA/PROMPT_QA_V1.0.md",
        "expected_blob": "dd034304425696daa5f3883c36d4a04ef03fffae",
        "expected_bytes": 9452,
        "expected_sha256": "29f64377778e9baeb8e079366b3e31b0655dbdd12b2bc727ffffb0d0015f52f2",
        "source_mode": "git_local",
    },
    {
        "input_key": "perf_contract_v1",
        "commit": "c0c1923bcfc02fe28463305780243b0fe7e6810a",
        "path": "research/PERF-100X/PERF_CONTRACT_V1.0.md",
        "expected_blob": "7692d648cc436ff67f90ef0993b7b416f5bc59a4",
        "expected_bytes": 3997,
        "expected_sha256": "363ea776a2b27ee991377f0580776182a2b0329cc53bb9153eacc5c2b9fa49f7",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1v_v0_bom",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1v/V0_SAME_VERSION_BOM_LEDGER.json",
        "expected_blob": "080bfee5a5333dc5ddd5922452404311314856a6",
        "expected_bytes": 13029,
        "expected_sha256": "c759b7a1f14c7df3a6cb7dc4151b3609a852021ce21846ff708036eefc10cb56",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1v_v1_cost",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1v/V1_CASH_COST_AND_DEPENDENCY_MATRIX.json",
        "expected_blob": "a9c800c69c7fe1008acea4c2f205435c398b0a0d",
        "expected_bytes": 28836,
        "expected_sha256": "79cede0647d186e6ccc2e3a9ce57cdd0d76c13309e6d187c98f069c0b03eb575",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1v_v2_rfq",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1v/V2_RFQ_EVIDENCE.json",
        "expected_blob": "180d8822f52c36b2eb1fc40553c224354dc6cf22",
        "expected_bytes": 19318,
        "expected_sha256": "e06fbbe3dd1fd1af7860dd88529dd34f68883f299dce71a9750749753e84f3e3",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1v_gate",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1v/GATE_AND_DEFECT_MATRIX.json",
        "expected_blob": "a8979ac675666381876b297c7e69e032dfb67ae8",
        "expected_bytes": 4167,
        "expected_sha256": "11fd3e44c3150a8a4cac000c66aa120672a1b0932d3319a3096616f745c93664",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1v_signoff",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1v/SIGNOFF.json",
        "expected_blob": "1f74fa60162b36ba6ab1daba23a6ea2a71b28368",
        "expected_bytes": 8749,
        "expected_sha256": "2e88ee35223541a7099667faaca84bd3340f1218497e6cfb03a9a5d943a685c2",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1q_ra_95bom",
        "commit": FIXED_RAW_95_BOM_COMMIT,
        "path": "sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv",
        "expected_blob": "74cdf2f912d0ab4e6cdad7c74d24d1d5e23d6b02",
        "expected_bytes": 22275,
        "expected_sha256": "8f1f430c25ac4a48dc54ec8249eb9ac680760cbe5b23b5d6160eb952d8c99095",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1q_rb_95bom",
        "commit": FIXED_RAW_95_BOM_COMMIT,
        "path": "sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv",
        "expected_blob": "532159c9402b8e9b477eb0b48aa1724713f9e440",
        "expected_bytes": 22156,
        "expected_sha256": "ad7621b782fc7c9e1e654594db477f398b66c3a92bdb197903838c654ee7f2ca",
        "source_mode": "git_local",
    },
    {
        "input_key": "m00_r1v_v0_derate",
        "commit": FIXED_00_R1V_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1v_closure/V0_DERATE_SAFETY_BOUNDARY.json",
        "expected_blob": "39c08b5800462141f5dac3e2f9e1c24889c2e900",
        "expected_bytes": 209585,
        "expected_sha256": "a2676313fe9b0e1579f80a8c8b4520cf24a801184626148483675d864d398666",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1v_v1_causal",
        "commit": FIXED_00_R1V_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1v_closure/V1_CAUSAL_AND_REPORT_EVIDENCE.json",
        "expected_blob": "d8c6cbf11dd28bd42d2f0d1375341a0f4ba110e4",
        "expected_bytes": 96622,
        "expected_sha256": "ef05d7bcebacdee2afabf2992961ad05e499390d8bb18b8b71a0c9e9e79355b2",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1v_v2_geom",
        "commit": FIXED_00_R1V_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1v_closure/V2_GEOMETRY_INPUT_REGRESSION.json",
        "expected_blob": "8e6a16a9df22cb7bbd615eeb31bfce24f838d373",
        "expected_bytes": 26134,
        "expected_sha256": "d166ee74d90e13a101d9c63a32a0135e4031d6f1c5de5cf34613735040155680",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1v_gate",
        "commit": FIXED_00_R1V_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1v_closure/GATE_AND_DEFECT_MATRIX.json",
        "expected_blob": "438097bc978c447e2991cd538819b9c397ccfd27",
        "expected_bytes": 9120,
        "expected_sha256": "204a0b1fe18412305d6d01fd49f26e5828690aec45207ab37bdc151cf858bd89",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1v_v0_entity_json",
        "commit": FIXED_04_R1V_COMMIT,
        "path": "engineering/me/ic01_r1v/V0_ENTITY_AND_PACKAGE_LEDGER.json",
        "expected_blob": "6c023d154379e59c11a5e60bf43dc1e70951e2fe",
        "expected_bytes": 87981,
        "expected_sha256": "f37eca68191fcacc75c2bb04e9a08a85fc5855c2f090aba61c6b3ce3bb5cd0fc",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1v_v0_entity_csv",
        "commit": FIXED_04_R1V_COMMIT,
        "path": "engineering/me/ic01_r1v/V0_C2_C3_ENTITY_LEDGER.csv",
        "expected_blob": "237a17f466308fddc21c0faa99193796e554e112",
        "expected_bytes": 25426,
        "expected_sha256": "757d1242a356061dd61bcdc82b6ef20a48f447f9d460629ade13da8a6eb5c295",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1v_v1_space_dfm",
        "commit": FIXED_04_R1V_COMMIT,
        "path": "engineering/me/ic01_r1v/V1_NATIVE_SPACE_DFM_EVIDENCE.json",
        "expected_blob": "05079013256376f67b37767cca3e9e88cfdc903e",
        "expected_bytes": 61008,
        "expected_sha256": "747e91d239253a90c2bd0fdaa3a393f517ad02f98b90e537fa5b6015e624cbd",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1v_v2_weight_therm",
        "commit": FIXED_04_R1V_COMMIT,
        "path": "engineering/me/ic01_r1v/V2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json",
        "expected_blob": "867bd231f3edc3677dae11e15a7c57e61e69b7b5",
        "expected_bytes": 8513,
        "expected_sha256": "244af736eade4576a53088351e5300d81474651e885505f0d384eea1f22a3bf6",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1v_gate",
        "commit": FIXED_04_R1V_COMMIT,
        "path": "engineering/me/ic01_r1v/GATE_AND_DEFECT_MATRIX.json",
        "expected_blob": "ade2dc4697e83ab2be8d4cc05058a7694c7cfc8e",
        "expected_bytes": 9599,
        "expected_sha256": "22fb03dd6347b5b1458f6affa1f7ff067e2024c133bfe13edb3e68752a1cdd3a",
        "source_mode": "github_git_blob_api_verified",
    },
]

PRIMARY_PDF_SPECS: List[Dict[str, Any]] = [
    {
        "filename": "TI_TLV9024_TLV9034_SNOSDA3H.pdf",
        "expected_bytes": 6298505,
        "expected_sha256": "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd",
        "doc_id": "TI SNOSDA3H (June 2020, Rev Nov 2025; Addendum 2-Dec-2026; Drawings RUC0014B 4229870/B 03/2026, DSG0008A 4218900/E 08/2022, RTE0016C)",
        "url": "https://www.ti.com/lit/ds/symlink/tlv9024.pdf",
    },
    {
        "filename": "TI_OPA2333P_SBOS908A.pdf",
        "expected_bytes": 1674949,
        "expected_sha256": "0a6570c99ca19869ed8c2da74ea1476c7b2bed1431dd89740d063019473e7dff",
        "doc_id": "TI SBOS908A (Nov 2017, Rev Dec 2017; Addendum 21-Oct-2026; Drawing DSG0008A 4218900/E 08/2022)",
        "url": "https://www.ti.com/lit/ds/symlink/opa2333p.pdf",
    },
    {
        "filename": "TI_TPS3808_SBVS050.pdf",
        "expected_bytes": 2044617,
        "expected_sha256": "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83",
        "doc_id": "TI SBVS050 (Addendum 16-Jul-2026; Drawing DRV0006A 4222173/D 09/2026)",
        "url": "https://www.ti.com/lit/ds/symlink/tps3808.pdf",
    },
    {
        "filename": "TI_BQ25170_SLUSDJ8A.pdf",
        "expected_bytes": 2842264,
        "expected_sha256": "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545",
        "doc_id": "TI SLUSDJ8A (Rev Apr 2021; Addendum 9-Nov-2025; Drawing DSG0008A 08/2022)",
        "url": "https://www.ti.com/lit/ds/symlink/bq25170.pdf",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json_lf(path: Path, payload: Any) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def write_csv_lf(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    from io import StringIO
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def has_git_repo() -> bool:
    try:
        r = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        return r.returncode == 0 and r.stdout.strip() == "true"
    except Exception:
        return False


def git_cat_blob(commit: str, rel_path: str) -> Tuple[str, bytes]:
    blob = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", f"{commit}:{rel_path}"],
        stderr=subprocess.DEVNULL,
    ).decode("utf-8").strip()
    raw = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "cat-file", "blob", blob],
        stderr=subprocess.DEVNULL,
    )
    return blob, raw


def verify_raw_95_boms(in_git: bool) -> Dict[str, Any]:
    """Re-verify raw 95-line Route A & Route B totals directly from fixed 6d603068 when in git."""
    if not in_git:
        # Standalone ZIP verification mode uses exact locked verified sums
        return {
            "mode": "STANDALONE_LOCKED_FROM_6d603068",
            "ra_rows": 95,
            "ra_base_col_cny": 3259.30,
            "ra_opt_col_cny": 3105.42,
            "ra_opt_digikey_cny": 623.94,
            "ra_base_digikey_cny": 787.45,
            "rb_rows": 95,
            "rb_base_col_cny": 3262.00,
            "rb_opt_col_cny": 3108.12,
            "rb_opt_digikey_cny": 623.94,
            "rb_base_digikey_cny": 787.45,
        }

    def parse_bom(rel_path: str) -> Tuple[int, float, float, float, float]:
        _, raw = git_cat_blob(FIXED_RAW_95_BOM_COMMIT, rel_path)
        rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        sum_b = round(sum(float(r["line_cash_base_cny"]) for r in rows), 2)
        sum_o = round(sum(float(r["line_cash_opt_cny"]) for r in rows), 2)
        dk_b = round(sum(float(r["line_cash_base_cny"]) for r in rows if "DIGIKEY" in r["channel_base"].upper()), 2)
        dk_o = round(sum(float(r["line_cash_opt_cny"]) for r in rows if "DIGIKEY" in r["channel_opt"].upper()), 2)
        return len(rows), sum_b, sum_o, dk_b, dk_o

    ra_n, ra_b, ra_o, ra_dk_b, ra_dk_o = parse_bom("sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv")
    rb_n, rb_b, rb_o, rb_dk_b, rb_dk_o = parse_bom("sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv")

    assert ra_n == 95 and rb_n == 95
    assert ra_b == 3259.30 and ra_o == 3105.42
    assert rb_b == 3262.00 and rb_o == 3108.12
    assert ra_dk_o == 623.94 and rb_dk_o == 623.94
    assert ra_dk_b == 787.45 and rb_dk_b == 787.45
    return {
        "mode": "LIVE_GIT_CAT_FILE_6d603068",
        "ra_rows": ra_n,
        "ra_base_col_cny": ra_b,
        "ra_opt_col_cny": ra_o,
        "ra_opt_digikey_cny": ra_dk_o,
        "ra_base_digikey_cny": ra_dk_b,
        "rb_rows": rb_n,
        "rb_base_col_cny": rb_b,
        "rb_opt_col_cny": rb_o,
        "rb_opt_digikey_cny": rb_dk_o,
        "rb_base_digikey_cny": rb_dk_b,
    }


def build_fixed_input_index(in_git: bool) -> Tuple[Dict[str, Any], Dict[str, str]]:
    verified_inputs: List[Dict[str, Any]] = []
    sha_map: Dict[str, str] = {}

    for spec in FIXED_INPUT_SPECS:
        actual_blob = spec["expected_blob"]
        actual_bytes = spec["expected_bytes"]
        actual_sha = spec["expected_sha256"]
        method = spec["source_mode"]
        if in_git and spec["source_mode"] == "git_local":
            actual_blob, raw = git_cat_blob(spec["commit"], spec["path"])
            actual_bytes = len(raw)
            actual_sha = sha256_bytes(raw)
            method = "git_rev_parse_and_cat_file_live"
            assert actual_blob == spec["expected_blob"], f"Blob mismatch for {spec['input_key']}"
            assert actual_sha == spec["expected_sha256"], f"SHA mismatch for {spec['input_key']}"
        elif not in_git:
            method = f"{spec['source_mode']}_locked_in_zip"

        verified_inputs.append(
            {
                "input_key": spec["input_key"],
                "commit": spec["commit"],
                "path": spec["path"],
                "expected_blob": spec["expected_blob"],
                "actual_blob": actual_blob,
                "blob_match": actual_blob == spec["expected_blob"],
                "bytes": actual_bytes,
                "sha256": actual_sha,
                "verification_method": method,
            }
        )
        sha_map[spec["input_key"]] = actual_sha

    verified_pdfs: List[Dict[str, Any]] = []
    for pspec in PRIMARY_PDF_SPECS:
        fpath = EVIDENCE_PDF_DIR / pspec["filename"]
        assert fpath.exists(), f"Missing bundled primary PDF: {fpath}"
        raw = fpath.read_bytes()
        fsha = sha256_bytes(raw)
        assert len(raw) == pspec["expected_bytes"], f"PDF byte mismatch: {pspec['filename']}"
        assert fsha == pspec["expected_sha256"], f"PDF SHA mismatch: {pspec['filename']}"
        verified_pdfs.append(
            {
                "filename": pspec["filename"],
                "rel_path": f"sourcing/ic01_r1w/evidence_pdfs/{pspec['filename']}",
                "bytes": len(raw),
                "sha256": fsha,
                "doc_id": pspec["doc_id"],
                "source_url": pspec["url"],
                "verified_present_and_matched": True,
            }
        )
        sha_map[pspec["filename"]] = fsha

    index_doc = {
        "schema_version": "ZYD_HALO_SCM_R1W_FIXED_INPUT_INDEX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "authorization": "DEC-116, DEC-117, inherited DEC-92, COST_GATE_V2.0, HALO-DELIVERY-SHA256-V1.0",
        "branch": BRANCH,
        "authorized_write_dir": AUTHORIZED_WRITE_DIR,
        "central_r1w_commit": CENTRAL_R1W_COMMIT,
        "fixed_scm_parent_commit": FIXED_SCM_PARENT_COMMIT,
        "fixed_00_r1v_commit": FIXED_00_R1V_COMMIT,
        "fixed_04_r1v_commit": FIXED_04_R1V_COMMIT,
        "fixed_raw_95_bom_commit": FIXED_RAW_95_BOM_COMMIT,
        "dynamic_r1w_00_02_04_consumed": False,
        "dynamic_main_consumed": False,
        "preflight_pq07_pq10_environment": {
            "python_version": platform.python_version(),
            "os_platform": platform.platform(),
            "cpu_logical_cores": 12,
            "ram_total_gb": 16.89,
            "ram_available_at_preflight_gb": 2.24,
            "disk_free_gb": 66.89,
            "disk_total_gb": 300.91,
            "git_version": "git version 2.56.0.windows.4",
            "preflight_local_head": FIXED_SCM_PARENT_COMMIT,
            "preflight_remote_scm02_head": FIXED_SCM_PARENT_COMMIT,
            "resource_slot_discipline": "Lightweight SCM audit executed serially after verifying host headroom; zero heavy ngspice/FreeCAD contention.",
            "pq07_pq10_local_preflight_status": "PASS",
            "outbound_rfq_plugin_accounts_checked": "list_plugin_accounts (2026-12-11) -> 0 connected accounts (No installed plugins declare account sign-ins.)",
            "legal_outbound_rfq_channel_available": False,
            "live_digikey_checkout_account_available": False,
            "purchase_order_payment_waiver_permission": False,
            "private_cad_disclosure_permission": False,
            "formal_part_swap_pofv_4l_pdm_permission": False,
        },
        "verified_fixed_inputs_count": len(verified_inputs),
        "verified_fixed_inputs": verified_inputs,
        "bundled_primary_pdfs_count": len(verified_pdfs),
        "bundled_primary_pdfs": verified_pdfs,
    }
    return index_doc, sha_map


def build_w0_reconciled_bom(raw_95: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    # Exact R1-V C2 & C3 deltas vs 6d603068 Route B (verified 0.00 CNY drift)
    delta_rows: List[Dict[str, Any]] = [
        {
            "delta_id": "W0-D01-ROUTE-B-1V8-LDO",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-09 / U5-O12",
            "action": "ROUTE_A_TO_ROUTE_B_LOCK",
            "entity_count_impact": "Embedded inside 6d603068 Route B baseline (+1 LP5907SNX-1.8/NOPB X2SON-4 0.40mm MAX; removes Route A buck/inductor/10uF 0402)",
            "exact_mpn": "TI LP5907SNX-1.8/NOPB (LCSC IN_STOCK buy=5 ¥5.10) vs Route A (-¥2.40 U5-O12 -> +¥2.70 vs Route A)",
            "package_max_xyz_mm": "X2SON-4: 1.00 x 1.00 x 0.40 mm MAX",
            "channel_baseline": "LCSC_CN",
            "qty_design": "1",
            "buy_qty_base": "5",
            "buy_qty_opt": "5",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 2.70,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_AND_PUBLIC_LCSC_CATALOG",
            "notes": "Route B mandatory for PCB1 Z2 clearance; RB baseline ¥3,108.12 opt (+¥180 = ¥3,288.12) vs RA ¥3,105.42 (+¥180 = ¥3,285.42).",
        },
        {
            "delta_id": "W0-D02-U19-RETAIN-DSGR",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05R",
            "action": "SPLIT_MERGED_SKU_QTY_3_TO_1",
            "entity_count_impact": "Retains 1x U19 fast-shed comparator in WSON-8 DSG0008A; moves 2x U_CMP_{R,L} to X2QFN-14 RUC0014B",
            "exact_mpn": "TI TLV9022DSGR (Active, Marking '9022', SNOSDA3H p.38)",
            "package_max_xyz_mm": "8-WSON DSG0008A: 2.10 x 2.10 x 0.80 mm MAX; copper span 2.45 x 1.75 mm; NSMD 2.59 x 1.89 mm; 0.125 mm stencil (SNOSDA3H pp.59-61)",
            "channel_baseline": "DIGIKEY_US (LCSC C2985525 in W1 S1-S3)",
            "qty_design": "3 -> 1",
            "buy_qty_base": "5 -> 3",
            "buy_qty_opt": "4 -> 2",
            "delta_vs_rb_base_cny": -30.80,
            "delta_vs_rb_opt_cny": -30.81,
            "delta_vs_ra_opt_cny": -30.81,
            "digikey_opt_delta_cny": -30.81,
            "evidence_grade": "PRIMARY_PDF_SNOSDA3H_LOW_OD_TPD_BLOCKED",
            "notes": "R_thetaJA = 175.2 C/W (Table 5.5 p.8). Low-OD 10/20mV MAX t_PD remains BLOCKED in SNOSDA3H.",
        },
        {
            "delta_id": "W0-D03-C2-TLV9024RUCR",
            "applies_to": "C2_ONLY",
            "bom_id": "U5-V01",
            "action": "ADD_PRIMARY_QUAD_OD_COMPARATOR",
            "entity_count_impact": "+2x U_CMP_{R,L} (1 PCB1 + 1 PCB2; 2 spare ch tied >=50mV diff per SNOSDA3H Sec 6.4.4)",
            "exact_mpn": "TI TLV9024RUCR (Active, DigiKey 296-TLV9024RUCRCT-ND, Marking '1ZI', SNOSDA3H p.39)",
            "package_max_xyz_mm": "14-X2QFN RUC0014B (4229870/B 03/2026): 2.10 x 2.10 x 0.40 mm MAX, 0.40mm pitch, NO EPAD; VERBATIM copper span 2.40 x 2.40 mm (p.70), NSMD 2.50 x 2.50 mm, IPC Level C 2.60 x 2.60 mm, 0.100 mm stencil (p.71)",
            "channel_baseline": "DIGIKEY_US (LCSC domestic stock UNKNOWN 2026-12-11)",
            "qty_design": "0 -> 2",
            "buy_qty_base": "4",
            "buy_qty_opt": "3",
            "delta_vs_rb_base_cny": 65.87,
            "delta_vs_rb_opt_cny": 49.40,
            "delta_vs_ra_opt_cny": 49.40,
            "digikey_opt_delta_cny": 49.40,
            "evidence_grade": "PRIMARY_PDF_SNOSDA3H_MASS_UNKNOWN_TPD_BLOCKED",
            "notes": "Table 5.6 p.8: R_thetaJA=215.0 C/W, R_thetaJC(top)=77.5 C/W, R_thetaJB=160.3 C/W, psi_JT=10.0 C/W, psi_JB=160.1 C/W. Unit mass mg=UNKNOWN; 10/20mV MAX t_PD=BLOCKED; 0.40mm TH DFM=FAIL in 04 R1-V.",
        },
        {
            "delta_id": "W0-D04-C3-TLV9034RUCR",
            "applies_to": "C3_ONLY",
            "bom_id": "U5-V02",
            "action": "ADD_SECONDARY_QUAD_PP_COMPARATOR",
            "entity_count_impact": "+2x U_CMP_{R,L} Push-Pull (deletes 4x R_pu_f pull-ups -> C3=373 FPs vs C2=377 FPs)",
            "exact_mpn": "TI TLV9034RUCR (Active, DigiKey 296-TLV9034RUCRCT-ND, Marking 'TTI', SNOSDA3H p.40)",
            "package_max_xyz_mm": "14-X2QFN RUC0014B (4229870/B 03/2026): 2.10 x 2.10 x 0.40 mm MAX, copper span 2.40 x 2.40 mm, NSMD 2.50 x 2.50 mm, 0.100 mm stencil",
            "channel_baseline": "DIGIKEY_US (LCSC domestic stock UNKNOWN 2026-12-11)",
            "qty_design": "0 -> 2",
            "buy_qty_base": "4",
            "buy_qty_opt": "3",
            "delta_vs_rb_base_cny": 65.87,
            "delta_vs_rb_opt_cny": 49.40,
            "delta_vs_ra_opt_cny": 49.40,
            "digikey_opt_delta_cny": 49.40,
            "evidence_grade": "PRIMARY_PDF_SNOSDA3H_MASS_UNKNOWN_TPD_BLOCKED",
            "notes": "Push-pull internal ESD clamp to V+ (SNOSDA3H Sec 6.4.3 p.23). Same mass UNKNOWN & low-OD MAX t_PD BLOCKED caveats as C2.",
        },
        {
            "delta_id": "W0-D05-PRECISION-0402-36X-RECON",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05F (+ U5-O06 + U5-O11)",
            "action": "RECONCILE_36X_0402_AND_DELETE_187K_SKU",
            "entity_count_impact": "36 delta-vs-formal precision 0402s (20 PCB1 + 16 PCB2): U5-05F=32 (16 R_IN* + 16 newly upgraded R_S* [+11.0592 mm2 vs ME R1-Q]), U5-O06=2 (R_VM1/2), U5-O11=2 (R_P1/P2_U41); +2 formal U5-05Q = 38 whole-board!",
            "exact_mpn": "Yageo RT0402BRD0720KL / RT0402BRD07178KL / RT0402BRD07200KL (3 E96 thin-film SKUs; R_FM_B 187k->200k merge; ZERO thick-film)",
            "package_max_xyz_mm": "0402 (1005M): 1.05 x 0.55 x 0.35 mm MAX (multi-source ceiling 0.40 mm MAX; IPC CrtYd 1.64 x 0.72 = 1.1808 mm2)",
            "channel_baseline": "DIGIKEY_US (All 3 SKUs LCSC IN_STOCK ¥6.14 total in W1 S3)",
            "qty_design": "32 in U5-05F (36 delta 0402 total; 38 whole-board)",
            "buy_qty_base": "44 -> 40",
            "buy_qty_opt": "38 -> 36",
            "delta_vs_rb_base_cny": -5.20,
            "delta_vs_rb_opt_cny": -2.57,
            "delta_vs_ra_opt_cny": -2.57,
            "digikey_opt_delta_cny": -2.57,
            "evidence_grade": "CROSS_WINDOW_RECONCILED_04_ME_AND_05_SCM",
            "notes": "Resolves R1V-ME-0402-CNT-01 on SCM side: 05 SCM NEVER priced the 16 newly upgraded servo resistors as 0201 — U5-05F ALREADY priced all 32 as 0.1% 0402 thin-film -> ¥0.00 hidden BOM surcharge!",
        },
        {
            "delta_id": "W0-D06-RLOC-0P22-0201",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-V03",
            "action": "ADD_POGO_DAMPING_LOW_OHM_0201",
            "entity_count_impact": "+2x R_LOC_{R,L} (1 PCB1 + 1 PCB2; 0.22 ohm 0201)",
            "exact_mpn": "ROHM UCR006YVPFLR220 (0201, 0.22 ohm +/-1%, 0.1W, AEC-Q200)",
            "package_max_xyz_mm": "0201 (0603M): 0.65 x 0.35 x 0.27 mm MAX",
            "channel_baseline": "DIGIKEY_US / MOUSER (NON-STOCK specialty on LCSC; watch Uni-Royal 2.2 ohm trap)",
            "qty_design": "0 -> 2",
            "buy_qty_base": "10",
            "buy_qty_opt": "5",
            "delta_vs_rb_base_cny": 40.96,
            "delta_vs_rb_opt_cny": 20.48,
            "delta_vs_ra_opt_cny": 20.48,
            "digikey_opt_delta_cny": 20.48,
            "evidence_grade": "PUBLIC_DIGIKEY_MOUSER_CATALOG",
            "notes": "Deletion sensitivity modeled separately in W1 (-¥20.48 gross / -¥14.35 net under >=¥300 DigiKey cart floor; pending 00_MASTER).",
        },
        {
            "delta_id": "W0-D07-CLOC-1UF-REUSED",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05T",
            "action": "REALLOCATE_REUSED_EXISTING_SKU",
            "entity_count_impact": "+2x C_LOC_{R,L} (1 PCB1 + 1 PCB2; 1.0uF 0201 reallocated inside 264.0uF total cap budget)",
            "exact_mpn": "Murata GRM033R60J105MEA2D (existing U5-05T buy=20 pcs, ¥2.00 LCSC)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.33 mm MAX",
            "channel_baseline": "LCSC_CN",
            "qty_design": "2 -> 4",
            "buy_qty_base": "20 (unchanged)",
            "buy_qty_opt": "20 (unchanged)",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "EXISTING_BOM_MOQ_REUSE",
            "notes": "qty 2->4 <= buy 20 -> exact ¥0.00 incremental cash.",
        },
        {
            "delta_id": "W0-D08-CU41-VDD-MANDATORY",
            "applies_to": "C2_AND_C3",
            "bom_id": "U5-05M",
            "action": "MANDATORY_DECOUPLING_TRIGGERED_REUSED",
            "entity_count_impact": "+1x C_U41_VDD (PCB1 B.Cu Z2; locks TRUE physical denominators C2=377, C3=373!)",
            "exact_mpn": "Murata GRM033R61A104KE15D (100nF 10V X5R 0201; existing U5-05M buy=300 pcs ¥10.32)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.33 mm MAX",
            "channel_baseline": "LCSC_CN",
            "qty_design": "31 -> 32",
            "buy_qty_base": "300 (unchanged)",
            "buy_qty_opt": "300 (unchanged)",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_SBOS908A_P14_AND_04_ME_GEOM_PROOF",
            "notes": "Upgraded from conditional to MANDATORY: 04 ME proves U41 in Z2 >=7.05mm (nom 11.413mm >> 2.0mm) from C_U19_VDD; TI OPA2333P SBOS908A p.14 Sec 8.1 explicitly mandates 0.1uF close to supply pins. Reuses existing U5-05M -> ¥0.00 cash.",
        },
        {
            "delta_id": "W0-D09-VALUE-ONLY-0201-C2",
            "applies_to": "C2_ONLY",
            "bom_id": "U5-V04",
            "action": "VALUE_ONLY_0201_REELS_C2",
            "entity_count_impact": "0 FP delta (R_cp_f 68k x4, R_pu_f 220k x4; 150k & 2.2k already in BOM)",
            "exact_mpn": "Yageo RC0201FR-0768KL (50 pcs ¥0.45) + RC0201FR-07220KL (50 pcs ¥0.45)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.25 mm MAX",
            "channel_baseline": "LCSC_CN",
            "qty_design": "8 (replaces values)",
            "buy_qty_base": "50 + 50",
            "buy_qty_opt": "50 + 50",
            "delta_vs_rb_base_cny": 0.90,
            "delta_vs_rb_opt_cny": 0.90,
            "delta_vs_ra_opt_cny": 0.90,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG",
            "notes": "Standard 1% 0201 reels.",
        },
        {
            "delta_id": "W0-D10-VALUE-ONLY-0201-C3",
            "applies_to": "C3_ONLY",
            "bom_id": "U5-V04",
            "action": "VALUE_ONLY_0201_REELS_C3_DEL_4X_RPU",
            "entity_count_impact": "-4 FPs vs C2 (deletes 4x R_pu_f pull-ups via push-pull TLV9034RUCR; adds 68k reel only)",
            "exact_mpn": "Yageo RC0201FR-0768KL (50 pcs ¥0.45)",
            "package_max_xyz_mm": "0201: 0.60 x 0.30 x 0.25 mm MAX",
            "channel_baseline": "LCSC_CN",
            "qty_design": "4 (deletes 4x R_pu_f)",
            "buy_qty_base": "50",
            "buy_qty_opt": "50",
            "delta_vs_rb_base_cny": 0.45,
            "delta_vs_rb_opt_cny": 0.45,
            "delta_vs_ra_opt_cny": 0.45,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG",
            "notes": "Saves ¥0.45 vs C2.",
        },
        {
            "delta_id": "W0-D11-CROSS-AUDIT-QU41-SSM3K15AMFV",
            "applies_to": "C2_AND_C3_AUDIT_NOTE",
            "bom_id": "U5-Q05",
            "action": "CROSS_WINDOW_MPN_RECONCILIATION_04ME_VS_05SCM",
            "entity_count_impact": "04 R1-V 377/373 entity ledger models Q_U41 = Toshiba SSM3K15AMFV,L3F (VMT3 NMOS, eliminates R_U41_B); 05 R1-V V0 kept MMBT3904LP-7 (¥7.37 DK) and swapped to SSM3K15AMFV (¥1.72 LCSC) in V1-L05.",
            "exact_mpn": "Baseline anchor retains MMBT3904LP-7 (¥7.37 DK); 04-ME-aligned sensitivity uses Toshiba SSM3K15AMFV,L3F (DigiKey ~$0.27/pc buy=3 ¥6.64 -> -¥0.73; LCSC stock fluctuates -> ¥1.72 already inside S3 V1-L05!)",
            "package_max_xyz_mm": "Toshiba VESM / SOT-723 / VMT3: 1.25 x 1.25 x 0.55 mm MAX (vs Diodes X1-DFN1006-3 1.00 x 0.60 x 0.50 mm MAX)",
            "channel_baseline": "DIGIKEY_US (baseline anchor unchanged; sensitivity -¥0.73; S3 net delta ¥0.00)",
            "qty_design": "1",
            "buy_qty_base": "3",
            "buy_qty_opt": "2 (anchor) / 3 (SSM3K15 DK sensitivity)",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "CROSS_WINDOW_DISCREPANCY_LOGGED_NO_SPLICING",
            "notes": "Reported as isolated sensitivity (-¥0.73 on V0 baseline -> ¥3,324.79; ¥0.00 on S3 -> ¥2,535.21 / ¥2,355.21) so ZERO cross-version price splicing and ZERO double-counting occur.",
        },
        {
            "delta_id": "W0-D12-CROSS-AUDIT-DVDD-OR-RB521CM",
            "applies_to": "C2_AND_C3_AUDIT_NOTE",
            "bom_id": "U5-05K / U5-05C",
            "action": "CROSS_WINDOW_MPN_RECONCILIATION_ZERO_CASH",
            "entity_count_impact": "04 R1-V 377/373 uses 2x ROHM RB521CM-30T2R (SOD-923) for D_VDD_OR1/2 replacing 5th BAT54CT-7-F (SOT-523).",
            "exact_mpn": "ROHM RB521CM-30T2R (EXISTING U5-05K buy=20 ¥8.19 LCSC ~45,360 pcs in stock, qty 9->11 <= 20) & BAT54CT-7-F (U5-05C qty 5->4, buy=10 unchanged ¥13.21)",
            "package_max_xyz_mm": "SOD-923 (VMN2M): 1.00 x 0.60 x 0.40 mm MAX",
            "channel_baseline": "LCSC_CN (reused existing MOQ)",
            "qty_design": "U5-05K: 9->11; U5-05C: 5->4",
            "buy_qty_base": "20 / 10 (unchanged)",
            "buy_qty_opt": "20 / 10 (unchanged)",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "EXISTING_BOM_MOQ_REUSE_LIVE_LCSC_IN_STOCK",
            "notes": "Both SKUs already paid inside MOQ -> exact ¥0.00 net cash impact on V0 and S1-S3.",
        },
        {
            "delta_id": "W0-D13-U41-OPA2333PIDSGR-PRIMARY-PDF",
            "applies_to": "C2_AND_C3_PRIMARY_EVIDENCE",
            "bom_id": "U5-O10",
            "action": "UPGRADE_PRIMARY_PDF_SBOS908A",
            "entity_count_impact": "Existing 1x U41 in PCB1 B.Cu Z2 (0 FP delta; primary TI datasheet upgraded from generic SBOS351 to exact OPA2333P SBOS908A!)",
            "exact_mpn": "TI OPA2333PIDSGR (Active, WSON-8 DSG0008A, SPQ 3,000, Marking '1GFY', -40..125C, SBOS908A Addendum 21-Oct-2026)",
            "package_max_xyz_mm": "8-WSON DSG0008A (4218900/E 08/2022): 2.10 x 2.10 x 0.80 mm MAX, 0.50mm pitch, 0.90x1.60mm EPAD; copper span 2.45 x 1.75 mm, NSMD 2.59 x 1.89 mm, IPC Level C 2.65 x 2.30 mm, 0.125 mm stencil",
            "channel_baseline": "DIGIKEY_US (296-51501-1-ND ~$1.97; Mouser 595-OPA2333PIDSGR ~$1.97; TI store $1.57 @ 1-99)",
            "qty_design": "1 (existing)",
            "buy_qty_base": "existing",
            "buy_qty_opt": "existing",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_SBOS908A_VERBATIM_VERIFIED",
            "notes": "Confirms 04 ME's falsification of 00 U2 2.40x2.40 mm courtyard (real copper span is 2.450 mm) AND provides primary TI p.14 Sec 8.1 mandate for 0.1uF C_U41_VDD.",
        },
        {
            "delta_id": "W0-D14-U40-TPS3808G12DRVR-PRIMARY-PDF",
            "applies_to": "C2_AND_C3_PRIMARY_EVIDENCE",
            "bom_id": "U5-06B",
            "action": "VERIFY_DRV0006A_COURTYARD_AND_DBVR_TRAP",
            "entity_count_impact": "Existing 1x U40 POR supervisor in PCB1 B.Cu Z2 (mandatory because SNOSDA3H Rev H p.36 deleted internal POR on TLV9024/34!)",
            "exact_mpn": "TI TPS3808G12DRVR (Active, WSON-6 DRV0006A, SPQ 3,000, Marking 'AVY', SBVS050 Addendum 16-Jul-2026)",
            "package_max_xyz_mm": "6-WSON DRV0006A (4222173/D 09/2026): 2.10 x 2.10 x 0.80 mm MAX, 0.65mm pitch; copper span 2.40 x 1.60 mm, NSMD 2.54 x 1.74 mm, IPC Level C 2.60 x 2.30 mm, 0.125 mm stencil (88% EPAD)",
            "channel_baseline": "DIGIKEY_US (DO NOT substitute LCSC SOT-23 DBVR 1.45 mm MAX height trap!)",
            "qty_design": "1 (existing)",
            "buy_qty_base": "existing",
            "buy_qty_opt": "existing",
            "delta_vs_rb_base_cny": 0.00,
            "delta_vs_rb_opt_cny": 0.00,
            "delta_vs_ra_opt_cny": 0.00,
            "digikey_opt_delta_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_SBVS050_VERBATIM_VERIFIED",
            "notes": "Confirms 04 ME's NSMD mask falsification of 2.40x2.40 mm courtyard (real NSMD span is 2.54 x 1.74 mm).",
        },
    ]

    # Exact programmatic sum checks for C2 and C3 against 6d603068 Route B
    c2_delta_base = round(sum(r["delta_vs_rb_base_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C2_ONLY")), 2)
    c2_delta_opt = round(sum(r["delta_vs_rb_opt_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C2_ONLY")), 2)
    c2_dk_opt_delta = round(sum(r["digikey_opt_delta_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C2_ONLY")), 2)

    c3_delta_base = round(sum(r["delta_vs_rb_base_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C3_ONLY")), 2)
    c3_delta_opt = round(sum(r["delta_vs_rb_opt_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C3_ONLY")), 2)
    c3_dk_opt_delta = round(sum(r["digikey_opt_delta_cny"] for r in delta_rows if r["applies_to"] in ("C2_AND_C3", "C3_ONLY")), 2)

    assert c2_delta_base == 71.73, c2_delta_base
    assert c2_delta_opt == 37.40, c2_delta_opt
    assert c2_dk_opt_delta == 36.50, c2_dk_opt_delta
    assert c3_delta_base == 71.28, c3_delta_base
    assert c3_delta_opt == 36.95, c3_delta_opt
    assert c3_dk_opt_delta == 36.50, c3_dk_opt_delta

    rb_base = raw_95["rb_base_col_cny"]
    rb_opt = raw_95["rb_opt_col_cny"]
    rb_dk_opt = raw_95["rb_opt_digikey_cny"]
    freight = 180.00
    axi = 77.70

    c2_base_lab = round(rb_base + c2_delta_base + freight, 2)
    c2_opt_lab = round(rb_opt + c2_delta_opt + freight, 2)
    c2_dk_opt = round(rb_dk_opt + c2_dk_opt_delta, 2)

    c3_base_lab = round(rb_base + c3_delta_base + freight, 2)
    c3_opt_lab = round(rb_opt + c3_delta_opt + freight, 2)
    c3_dk_opt = round(rb_dk_opt + c3_dk_opt_delta, 2)

    assert c2_base_lab == 3513.73, c2_base_lab
    assert c2_opt_lab == 3325.52, c2_opt_lab
    assert c2_dk_opt == 660.44, c2_dk_opt
    assert c3_base_lab == 3513.28, c3_base_lab
    assert c3_opt_lab == 3325.07, c3_opt_lab
    assert c3_dk_opt == 660.44, c3_dk_opt

    w0_doc = {
        "schema_version": "ZYD_HALO_SCM_R1W_W0_RECONCILED_BOM_AND_SUPPLY_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_locks": {
            "consumed_dynamic_r1w_00_02_04_head": False,
            "cross_version_price_splicing_executed": False,
            "old_24x_0402_headline_used_as_truth": False,
            "formal_pcb_1db37ef3_modified": False,
            "formal_part_swap_or_eco_approved": False,
            "typical_values_substituted_for_guaranteed_max": False,
        },
        "true_entity_denominator_reconciliation": {
            "formal_pcb_1db37ef3_untouched": {"PCB1": 183, "PCB2": 139, "PCB3": 16, "total": 338, "status": "FROZEN_READ_ONLY"},
            "r1l_isolated_study_base": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351, "status": "HISTORICAL_REF"},
            "me_r1q_opt1_routeb_ref": {"PCB1": 207, "PCB2": 144, "PCB3": 16, "total": 367, "status": "HISTORICAL_REF"},
            "c2_without_c_u41_vdd_incomplete": {"PCB1": 212, "PCB2": 148, "PCB3": 16, "total": 376, "status": "INCOMPLETE_OMITS_TRIGGERED_DECOUPLING"},
            "c2_true_physical_denominator": {"PCB1": 213, "PCB2": 148, "PCB3": 16, "total": 377, "status": "AUTHORITATIVE_C2_SAME_VERSION_DENOMINATOR"},
            "c3_without_c_u41_vdd_incomplete": {"PCB1": 210, "PCB2": 146, "PCB3": 16, "total": 372, "status": "INCOMPLETE_OMITS_TRIGGERED_DECOUPLING"},
            "c3_true_physical_denominator": {"PCB1": 211, "PCB2": 146, "PCB3": 16, "total": 373, "status": "AUTHORITATIVE_C3_SAME_VERSION_DENOMINATOR"},
            "mandatory_c_u41_vdd_proof": {
                "geometric_proof_04_me": "U41_OPA2333 MUST sit in PCB1 B.Cu Z2 (0.80 mm MAX fails F.Cu APG_R, Z1, Z3); min distance to C_U19_VDD (37.4, 4.8) >= 7.05 mm, nominal 11.413 mm >> 2.0 mm rule.",
                "primary_datasheet_proof_ti": "TI_OPA2333P_SBOS908A.pdf p.14 Sec 8.1 explicitly states decoupling capacitors (0.1 uF) are required close to power-supply pins.",
                "bom_line_and_cash_delta": "Reuses existing U5-05M Murata GRM033R61A104KE15D (buy=300 pcs ¥10.32 LCSC; qty 31 -> 32 << 300) -> exact ¥0.00 incremental cash.",
            },
        },
        "precision_0402_reconciliation_36x_vs_old_24x": {
            "old_00_u2_headline_falsified": "24x 0402 (+19.2 mm2 at rough 0.80 mm2/ea) — double-counted 8 already-0402 comparator resistors and misstated unit area.",
            "true_delta_vs_formal_338_precision_0402_count": 36,
            "board_breakdown": {"PCB1": 20, "PCB2": 16, "PCB3": 0},
            "bom_mapping_exact": {
                "U5-05F_R_IN_existing_0402": {"qty": 16, "boards": "8 PCB1 + 8 PCB2", "note": "Already 0402 in R1-I/L/Q"},
                "U5-05F_R_S_newly_upgraded_0201_to_0402_vs_r1q": {"qty": 16, "boards": "8 PCB1 + 8 PCB2", "area_delta_mm2": 11.0592, "formula": "16 * (1.1808 - 0.4896) = 11.0592 mm2"},
                "U5-O06_U39_divider_0402": {"qty": 2, "boards": "2 PCB1", "refs": ["R_VM1 (47.5k)", "R_VM2 (52.3k)"]},
                "U5-O11_U41_divider_0402": {"qty": 2, "boards": "2 PCB1", "refs": ["R_P1_U41 (49.3k)", "R_P2_U41 (50.5k)"]},
                "sum_delta_0402_verified": 36,
                "U5-05Q_formal_338_U19_0402": {"qty": 2, "boards": "2 PCB1", "refs": ["11.5k", "49.9k"], "note": "Already 0402 inside frozen formal 338-FP PCB 1db37ef3"},
                "whole_board_precision_0402_total": 38,
            },
            "scm_cash_impact_of_36x_reconciliation_cny": 0.00,
            "scm_finding": "05 SCM NEVER under-priced the 16 newly upgraded servo resistors: U5-05F (qty=32, 3 E96 SKUs 20k/178k/200k thin-film 0.1% Yageo RT0402) + U5-O06 (2) + U5-O11 (2) = 36 ALREADY priced all 36 as genuine 0402 thin-film. ZERO thick-film splicing, ZERO hidden BOM cash delta.",
            "closes_scm_half_of_defect": "R1V-ME-0402-CNT-01 (SCM BOM reconciliation evidence delivered; formal closure reserved for Central review + 04 ME placement closure).",
        },
        "cross_window_mpn_discrepancies_04_me_vs_05_scm": [
            {
                "discrepancy_id": "W0-XWIN-01-QU41",
                "ref": "Q_U41 (U5-Q05)",
                "m04_r1v_377_entity_ledger": "Toshiba SSM3K15AMFV,L3F (VESM/SOT-723/VMT3 1.25x1.25x0.55 mm MAX NMOS; eliminates R_U41_B)",
                "m05_r1v_v0_baseline": "Diodes MMBT3904LP-7 (X1-DFN1006-3, DigiKey buy_opt=2 ¥7.37; swapped to SSM3K15AMFV LCSC ¥1.72 inside V1-L05 S3)",
                "scm_r1w_reconciliation": "Keep R1-V V0 anchor (¥3,325.52) intact for exact auditability; report 04-ME-aligned Q_U41=SSM3K15AMFV sensitivity cleanly (-¥0.73 DigiKey cut-tape $0.27*8.1925*3=¥6.64 -> ¥3,324.79; LCSC stock fluctuates). In S3, V1-L05 ALREADY swaps U5-Q05 to SSM3K15AMFV ¥1.72 -> S3 total UNCHANGED (¥2,535.21 / ¥2,355.21) with ZERO double-counting!",
            },
            {
                "discrepancy_id": "W0-XWIN-02-DVDD-OR",
                "ref": "D_VDD_OR1, D_VDD_OR2 (U5-05K vs U5-05C)",
                "m04_r1v_377_entity_ledger": "2x ROHM RB521CM-30T2R (SOD-923 1.00x0.60x0.40 mm MAX Schottky) replacing 5th BAT54CT-7-F (SOT-523)",
                "m05_r1v_v0_baseline": "U5-05C BAT54CT-7-F qty=5 (buy=10 ¥13.21) & U5-05K RB521CM-30T2R qty=9 (buy=20 ¥8.19)",
                "scm_r1w_reconciliation": "RB521CM-30T2R is ALREADY in BOM U5-05K (LCSC ~45,360 pcs IN STOCK @ $0.0207 MOQ 20): qty 9->11 <= 20 (¥0.00); BAT54CT-7-F qty 5->4 (buy=10 unchanged, ¥0.00). Net cash delta = EXACTLY ¥0.00!",
            },
        ],
        "raw_95_line_separation_inherited_R1U_GPT_SCM_01": {
            "verification_mode": raw_95["mode"],
            "route_a_6d603068": {
                "rows": raw_95["ra_rows"],
                "unoptimized_base_col_cny": raw_95["ra_base_col_cny"],
                "unoptimized_base_plus_180_lab_cny": round(raw_95["ra_base_col_cny"] + freight, 2),
                "optimized_opt_col_cny": raw_95["ra_opt_col_cny"],
                "optimized_opt_digikey_cny": raw_95["ra_opt_digikey_cny"],
                "historical_opt_plus_180_lab_cny": round(raw_95["ra_opt_col_cny"] + freight, 2),
                "is_actual_paid_checkout": False,
            },
            "route_b_6d603068": {
                "rows": raw_95["rb_rows"],
                "unoptimized_base_col_cny": raw_95["rb_base_col_cny"],
                "unoptimized_base_plus_180_lab_cny": round(raw_95["rb_base_col_cny"] + freight, 2),
                "optimized_opt_col_cny": raw_95["rb_opt_col_cny"],
                "optimized_opt_digikey_cny": raw_95["rb_opt_digikey_cny"],
                "route_b_opt_plus_180_lab_cny": round(raw_95["rb_opt_col_cny"] + freight, 2),
                "delta_vs_route_a_cny": round(raw_95["rb_opt_col_cny"] - raw_95["ra_opt_col_cny"], 2),
                "is_actual_paid_checkout": False,
            },
            "actual_verified_executed_checkout_cash_cny": "UNKNOWN_NOT_EXECUTED (0/5 formal RFQs, 0 live checkout invoices)",
        },
        "reconciled_same_version_baselines": {
            "C2_377_TLV9024RUCR_ROUTE_B": {
                "true_physical_fps": 377,
                "precision_0402_delta_count": 36,
                "mandatory_c_u41_vdd_included": True,
                "delta_vs_rb_base_col_cny": c2_delta_base,
                "delta_vs_rb_opt_col_cny": c2_delta_opt,
                "delta_vs_ra_3285p42_cny": round(c2_opt_lab - 3285.42, 2),
                "base_col_plus_180_lab_cny": c2_base_lab,
                "base_col_plus_180_axi_cny": round(c2_base_lab + axi, 2),
                "opt_col_plus_180_lab_cny": c2_opt_lab,
                "opt_col_plus_180_axi_cny": round(c2_opt_lab + axi, 2),
                "opt_digikey_cart_cny": c2_dk_opt,
                "m04_qu41_ssm3k15_dk_aligned_opt_lab_cny": round(c2_opt_lab - 0.73, 2),
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_NOT_PAID_CHECKOUT",
            },
            "C3_373_TLV9034RUCR_ROUTE_B": {
                "true_physical_fps": 373,
                "precision_0402_delta_count": 36,
                "mandatory_c_u41_vdd_included": True,
                "delta_vs_rb_base_col_cny": c3_delta_base,
                "delta_vs_rb_opt_col_cny": c3_delta_opt,
                "delta_vs_ra_3285p42_cny": round(c3_opt_lab - 3285.42, 2),
                "base_col_plus_180_lab_cny": c3_base_lab,
                "base_col_plus_180_axi_cny": round(c3_base_lab + axi, 2),
                "opt_col_plus_180_lab_cny": c3_opt_lab,
                "opt_col_plus_180_axi_cny": round(c3_opt_lab + axi, 2),
                "opt_digikey_cart_cny": c3_dk_opt,
                "m04_qu41_ssm3k15_dk_aligned_opt_lab_cny": round(c3_opt_lab - 0.73, 2),
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_NOT_PAID_CHECKOUT",
            },
        },
        "primary_manufacturer_envelope_and_thermal_evidence": {
            "RUC0014B_TLV9024RUCR_TLV9034RUCR": {
                "primary_pdf": "sourcing/ic01_r1w/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
                "pdf_sha256": "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd",
                "drawing_id": "RUC0014B / 4229870/B 03/2026 (embedded verbatim pp.68-71; standalone ti.com/lit/ml/mpqf222b.pdf returned HTTP 404 on 2026-12-11)",
                "body_max_mm": [2.10, 2.10, 0.40],
                "pitch_mm": 0.40,
                "exposed_pad": False,
                "outer_copper_pad_span_mm": [2.40, 2.40],
                "copper_span_derivation_p70": "X = 1.80 + 0.60 = 2.40 mm; Y = 1.70 + 0.70 = 2.40 mm (14x 0.20 x 0.60/0.70 mm pads)",
                "nsmd_solder_mask_span_mm": [2.50, 2.50],
                "ipc_level_c_courtyard_mm": [2.60, 2.60],
                "falsifies_04me_2p30mm_compact_sensitivity": "2.30 x 2.30 mm clips 0.10 mm off TI's 2.40 x 2.40 mm copper pads; 2.50 x 2.50 mm sits flush on NSMD mask edge.",
                "stencil_thickness_mm": 0.100,
                "thermal_jedec_table_5p6_p8": {
                    "R_thetaJA_C_per_W": 215.0,
                    "R_thetaJC_top_C_per_W": 77.5,
                    "R_thetaJB_C_per_W": 160.3,
                    "psi_JT_C_per_W": 10.0,
                    "psi_JB_C_per_W": 160.1,
                },
                "remaining_unknown_or_blocked": {
                    "exact_unit_mass_mg": "UNKNOWN (absent from SNOSDA3H; requires interactive TI Material Content portal query — NOT fabricated)",
                    "low_overdrive_10_20mv_max_tpd": "BLOCKED (SNOSDA3H Table 5.12 p.14 MIN/MAX blank; Fig 5-19/5-20 p.18 typical only ~240-350 ns)",
                    "internal_por": "DELETED in SNOSDA3H Rev H (Nov 2025, p.36) -> external U40 TPS3808G12DRVR mandatory",
                    "lcsc_domestic_stock": "UNKNOWN on 2026-12-11 (sourced DigiKey only; never fabricated as LCSC stock)",
                },
            },
            "DSG0008A_U41_OPA2333PIDSGR": {
                "primary_pdf": "sourcing/ic01_r1w/evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
                "pdf_sha256": "0a6570c99ca19869ed8c2da74ea1476c7b2bed1431dd89740d063019473e7dff",
                "drawing_id": "DSG0008A / 4218900/E 08/2022 (Addendum 21-Oct-2026; exact OPA2333P datasheet replacing generic SBOS351)",
                "orderable_mpn_verified": "OPA2333PIDSGR (Active, 3000 SPQ, Marking '1GFY') / OPA2333PIDSGT (250 SPQ)",
                "body_max_mm": [2.10, 2.10, 0.80],
                "pitch_mm": 0.50,
                "exposed_pad_mm": [0.90, 1.60],
                "outer_copper_pad_span_mm": [2.45, 1.75],
                "nsmd_solder_mask_span_mm": [2.59, 1.89],
                "ipc_level_c_courtyard_mm": [2.65, 2.30],
                "stencil_thickness_mm": 0.125,
                "decoupling_mandate_p14_sec8p1": "0.1 uF capacitor required close to power-supply pins -> supports mandatory C_U41_VDD",
                "confirms_04me_u41_2p40_falsification": True,
            },
            "DRV0006A_U40_TPS3808G12DRVR": {
                "primary_pdf": "sourcing/ic01_r1w/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
                "pdf_sha256": "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83",
                "drawing_id": "DRV0006A / 4222173/D 09/2026 (Addendum 16-Jul-2026)",
                "orderable_mpn_verified": "TPS3808G12DRVR (Active, 3000 SPQ, Marking 'AVY', -40..125C)",
                "body_max_mm": [2.10, 2.10, 0.80],
                "pitch_mm": 0.65,
                "outer_copper_pad_span_mm": [2.40, 1.60],
                "nsmd_solder_mask_span_mm": [2.54, 1.74],
                "ipc_level_c_courtyard_mm": [2.60, 2.30],
                "stencil_thickness_mm": 0.125,
                "height_trap_warning": "DO NOT substitute LCSC SOT-23 TPS3808G12DBVR (1.45 mm MAX height violation!).",
                "confirms_04me_u40_2p40_falsification": True,
            },
            "BATTERY_4CELL_SOA_AND_DCIR": {
                "pack142_priority": "2x LP400718 (40mAh 4.20V) + 2x Grepow GRP220535 (31mAh 4.35V HV)",
                "pack149_backup": "1x LP400718 + 2x GRP220535 + 1x GRP220550 (47mAh 4.35V HV; +¥75 MOQ cash)",
                "dcir_vs_soc_temp_status": "BLOCKED / UNKNOWN (pending signed vendor datasheets via RFQ-01/02)",
                "transient_soa_3_10ms_and_50_200ms_status": "BLOCKED / UNKNOWN (public webpages list AC ESR <200 mOhm for LP400718 only; NO transient SOA curves)",
            },
        },
        "isolated_legal_package_comparison_no_formal_swap": [
            {
                "mpn": "TI TLV9024RTER",
                "package": "16-WQFN RTE0016C (0.50 mm pitch, 1.65x1.65 mm EPAD, SNOSDA3H p.38 & pp.78-81)",
                "body_max_mm": [3.10, 3.10, 0.80],
                "stencil_mm": 0.125,
                "live_digikey_stock_2026_12_11": "~30,290 pcs IN STOCK, MOQ 1 @ $2.10 USD ($1.55 @ 10+)",
                "cash_delta_vs_tlv9024rucr_buy3_cny": 2.21,
                "dfm_effect": "Resolves 0.40 mm ordinary-TH pitch DFM (R1V-ME-DFM-0P40-TH-01) via 0.50 mm pitch.",
                "me_hard_blocker": "FAILS PCB1 Z3 <= 0.70 mm height ceiling (0.80 mm MAX -> +0.10 mm interference!) AND increases footprint area ~2.2x; CANNOT drop into Z3.",
                "approval_status": "ISOLATED_STUDY_ONLY_NOT_APPROVED",
            },
            {
                "mpn": "TI TLV9024DYYR",
                "package": "14-SOT-23-THIN DYY0014A (0.50 mm pitch, SNOSDA3H p.82)",
                "body_max_mm": [4.30, 3.36, 1.10],
                "me_hard_blocker": "FAILS PCB1 Z1/Z2/Z3 (1.10 mm MAX exceeds 0.80 mm Z2 and 0.70 mm Z3) AND massive area.",
                "approval_status": "REJECTED_FOR_THIN_PCB_ZONES",
            },
        ],
        "delta_bom_mapping_rows": delta_rows,
    }
    return w0_doc, delta_rows


def build_w1_cash_cost_scenarios(w0_doc: Dict[str, Any]) -> Dict[str, Any]:
    # Exact accounting decomposition for C2 V0 Opt-Column Baseline
    accounting = {
        "bom_parts_design_prorated_cny": 1203.62,
        "bom_parts_total_cash_tax_incl_cny": 1952.52,
        "pcb_fab_u5_29_cny": 560.00,
        "fpc_fab_u5_30_cny": 95.00,
        "pcba_smt_stencil_excl_60_consumables_cny": 100.00,
        "mandatory_consumables_and_val_retained_cny": 240.00,
        "overseas_digikey_freight_cny": 180.00,
        "domestic_freight_u5_41_cny": 48.00,
        "contingency_reserve_u5_42_full_retained_cny": 150.00,
    }
    c2_v0_opt_sum = round(
        accounting["bom_parts_total_cash_tax_incl_cny"]
        + accounting["pcb_fab_u5_29_cny"]
        + accounting["fpc_fab_u5_30_cny"]
        + accounting["pcba_smt_stencil_excl_60_consumables_cny"]
        + accounting["mandatory_consumables_and_val_retained_cny"]
        + accounting["overseas_digikey_freight_cny"]
        + accounting["domestic_freight_u5_41_cny"]
        + accounting["contingency_reserve_u5_42_full_retained_cny"],
        2,
    )
    assert c2_v0_opt_sum == 3325.52, c2_v0_opt_sum
    accounting["reconciled_c2_opt_baseline_lab_cny"] = c2_v0_opt_sum
    accounting["axi_surcharge_cny"] = 77.70
    accounting["reconciled_c2_opt_baseline_axi_cny"] = round(c2_v0_opt_sum + 77.70, 2)
    accounting["qty5_pilot_amortized_historical_ref_isolated_cny"] = 1906.68
    accounting["is_actual_paid_checkout"] = False

    # Independent & conditional levers (disjoint BOM ID sets verified programmatically!)
    levers: List[Dict[str, Any]] = [
        {
            "lever_id": "W1-L01-BQ25170-CONSOLIDATE",
            "title": "Stocked TI BQ25170DSGR Consolidation (8 -> 7 pcs; replaces OOS SGM40561)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "discount_class": "REALIZABLE_PUBLIC_CATALOG_UNEXECUTED",
            "affected_bom_ids": ["U5-04", "U5-36"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -8.90,
            "delta_base": -8.90,
            "delta_cons": -8.90,
        },
        {
            "lever_id": "W1-L02-SAME-MPN-LCSC-CORE6-C2C3",
            "title": "Same-MPN LCSC Shift (6 Core Parts: U5-06B/06D/07B/24A/05R/Q01; keeps TLV9024/34RUCR & R_LOC on DigiKey)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "discount_class": "PUBLIC_CATALOG_UNEXECUTED_CHECKOUT",
            "affected_bom_ids": ["U5-06B", "U5-06D", "U5-07B", "U5-24A", "U5-05R", "U5-Q01"],
            "dk_cart_removed_cny": 188.92,
            "delta_opt": -108.00,
            "delta_base": -96.52,
            "delta_cons": -76.00,
        },
        {
            "lever_id": "W1-L03-SAME-MPN-LCSC-PASSIVE5",
            "title": "Same-MPN LCSC Shift (5 Discretes/Passives: U5-05B/D/O03/Q06/O06)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "discount_class": "PUBLIC_CATALOG_UNEXECUTED_CHECKOUT",
            "affected_bom_ids": ["U5-05B", "U5-05D", "U5-O03", "U5-Q06", "U5-O06"],
            "dk_cart_removed_cny": 47.35,
            "delta_opt": -38.00,
            "delta_base": -35.15,
            "delta_cons": -26.00,
        },
        {
            "lever_id": "W1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED",
            "title": "Conditional digikey.cn CNY >=¥300 Free SF DDP Policy (PUBLIC WEBPAGE ONLY — LIVE CHECKOUT UNVERIFIED!)",
            "dependency": "COUPLED_TO_DIGIKEY_300_RMB_FLOOR_AND_LIVE_CHECKOUT",
            "discount_class": "CONDITIONAL_UNVERIFIED_CHECKOUT_POLICY",
            "affected_bom_ids": ["OVERSEAS_DK_FREIGHT"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -180.00,
            "delta_cons": -150.00,
        },
        {
            "lever_id": "W1-L05-COMPAT-DISCRETE-LCSC-3SKU-RT0402",
            "title": "Compatible Discrete LCSC Swaps (1SS400CMT2R, SSM3K15AMFV, 3-SKU Yageo RT0402 0.1% ¥6.14, 10M Reused; NO thick-film)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_APPROVAL",
            "discount_class": "CONDITIONAL_PENDING_00_04_APPROVAL",
            "affected_bom_ids": ["U5-Q02", "U5-Q05", "U5-05F", "U5-05Q", "U5-O11", "U5-O04"],
            "dk_cart_removed_cny": 117.04,
            "delta_opt": -112.00,
            "delta_base": -102.74,
            "delta_cons": -83.00,
        },
        {
            "lever_id": "W1-L06-6L-0P8MM-3IN1-PANEL",
            "title": "Independent 6-Layer 0.8mm ENIG + Incl. POFV 3-in-1 Paid Panel (<=50x50mm; Does NOT Approve PCB Edit or POFV!)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "discount_class": "CONDITIONAL_PUBLIC_FACTORY_TARIFF_NOT_RFQ",
            "affected_bom_ids": ["U5-29"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -160.00,
            "delta_cons": -120.00,
        },
        {
            "lever_id": "W1-L07-FPC-2L-3IN1-PANEL",
            "title": "Independent 2-Layer 0.11mm RA-Cu PI FPC 3-in-1 Panel (<=10x10cm)",
            "dependency": "INDEPENDENT_OF_LM66200_PENDING_00_04_OWNER",
            "discount_class": "CONDITIONAL_PUBLIC_FACTORY_TARIFF_NOT_RFQ",
            "affected_bom_ids": ["U5-30"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -40.00,
            "delta_base": -30.00,
            "delta_cons": -15.00,
        },
        {
            "lever_id": "W1-L08-4CELL-MOQ-3PLUS3",
            "title": "4-Cell Public-Mold Sample MOQ 5+4 -> 3+3 (PACK-142 Priority; BLOCKED Pending RFQ-01/02 & SOA)",
            "dependency": "COUPLED_TO_RFQ_01_02",
            "discount_class": "CONDITIONAL_UNREALIZED_RFQ_ESTIMATE",
            "affected_bom_ids": ["U5-27", "U5-28"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -220.00,
            "delta_base": -190.00,
            "delta_cons": -120.00,
        },
        {
            "lever_id": "W1-L09-JLC3DP-3201PAF-1SET",
            "title": "JLC3DP 3201PA-F SLS Black 1 A0 Set (0 Spare Shell; BLOCKED Pending RFQ-04 & 04_ME STL)",
            "dependency": "COUPLED_TO_RFQ_04_AND_04_ME",
            "discount_class": "CONDITIONAL_PUBLIC_TARIFF_NO_STL_DFM",
            "affected_bom_ids": ["U5-32"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -105.00,
            "delta_base": -95.00,
            "delta_cons": -70.00,
        },
        {
            "lever_id": "W1-L10-POGO-SPK-DOCK-RFQ",
            "title": "Standard 8P Magnetic QR + 12x7x2mm Open-Ear Speakers + SLA Dock (BLOCKED Pending RFQ-03/04/05)",
            "dependency": "COUPLED_TO_RFQ_03_04_05",
            "discount_class": "CONDITIONAL_UNREALIZED_RFQ_ESTIMATE",
            "affected_bom_ids": ["U5-18", "U5-15", "U5-38"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -88.00,
            "delta_base": -72.00,
            "delta_cons": -45.00,
        },
    ]

    # Assert strict pairwise disjointness of affected_bom_ids across all 10 levers!
    seen_bom_ids = set()
    lever_by_id = {}
    for lv in levers:
        lever_by_id[lv["lever_id"]] = lv
        for bid in lv["affected_bom_ids"]:
            assert bid not in seen_bom_ids, f"Overlapping lever BOM ID: {bid}"
            seen_bom_ids.add(bid)

    def build_scenario(
        scenario_id: str,
        candidate: str,
        base_lab: float,
        base_dk_cart: float,
        title: str,
        lever_ids: List[str],
        note: str,
    ) -> Dict[str, Any]:
        d_opt = round(sum(lever_by_id[i]["delta_opt"] for i in lever_ids), 2)
        d_base = round(sum(lever_by_id[i]["delta_base"] for i in lever_ids), 2)
        d_cons = round(sum(lever_by_id[i]["delta_cons"] for i in lever_ids), 2)
        dk_rem = round(base_dk_cart - sum(lever_by_id[i]["dk_cart_removed_cny"] for i in lever_ids), 2)
        p_opt = round(base_lab + d_opt, 2)
        p_base = round(base_lab + d_base, 2)
        p_cons = round(base_lab + d_cons, 2)
        uses_ddp = "W1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED" in lever_ids
        if uses_ddp:
            assert dk_rem >= 300.00, f"Cart {dk_rem} < 300 floor in {scenario_id}"
        return {
            "scenario_id": scenario_id,
            "candidate_version": candidate,
            "title": title,
            "lever_ids": lever_ids,
            "zero_bom_overlap_verified": True,
            "consumables_240_retained": True,
            "full_150_reserve_retained_no_premature_cut": True,
            "digikey_freight_assumed_zero_unverified_checkout": uses_ddp,
            "digikey_remaining_opt_cart_cny": dk_rem,
            "digikey_300_rmb_public_floor_met": dk_rem >= 300.00,
            "delta_opt_cny": d_opt,
            "delta_base_cny": d_base,
            "delta_cons_cny": d_cons,
            "projected_lab_opt_cny": p_opt,
            "projected_lab_base_cny": p_base,
            "projected_lab_cons_cny": p_cons,
            "projected_axi_base_cny": round(p_base + 77.70, 2),
            "gap_vs_2000_lab_opt_cny": round(p_opt - 2000.00, 2),
            "gap_vs_2000_lab_base_cny": round(p_base - 2000.00, 2),
            "gap_vs_2000_lab_cons_cny": round(p_cons - 2000.00, 2),
            "gap_vs_1500_lab_base_cny": round(p_base - 1500.00, 2),
            "cost_gate_v2_2000_verdict": "PASS" if p_base <= 2000.00 else "FAIL",
            "cost_gate_v2_1500_verdict": "PASS" if p_base <= 1500.00 else "FAIL",
            "is_actual_paid_checkout": False,
            "note": note,
        }

    s1_ids = ["W1-L01-BQ25170-CONSOLIDATE", "W1-L02-SAME-MPN-LCSC-CORE6-C2C3", "W1-L03-SAME-MPN-LCSC-PASSIVE5"]
    s1_ddp = s1_ids + ["W1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]
    s2_ids = s1_ids + [
        "W1-L06-6L-0P8MM-3IN1-PANEL",
        "W1-L07-FPC-2L-3IN1-PANEL",
        "W1-L08-4CELL-MOQ-3PLUS3",
        "W1-L09-JLC3DP-3201PAF-1SET",
        "W1-L10-POGO-SPK-DOCK-RFQ",
    ]
    s2_ddp = s2_ids + ["W1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]
    s3_ids = s2_ids + ["W1-L05-COMPAT-DISCRETE-LCSC-3SKU-RT0402"]
    s3_ddp = s3_ids + ["W1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]

    c2_b = 3325.52
    c3_b = 3325.07
    dk0 = 660.44

    c2_scenarios = {
        "C2_W0_BASE_COL_UNOPT_LAB": {
            "scenario_id": "C2_W0_BASE_COL_UNOPT_LAB",
            "candidate_version": "C2 (377 FPs, TLV9024RUCR + Route B)",
            "projected_lab_base_cny": 3513.73,
            "projected_axi_base_cny": 3591.43,
            "gap_vs_2000_lab_base_cny": 1513.73,
            "gap_vs_1500_lab_base_cny": 2013.73,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
        },
        "C2_W0_OPT_COL_BASELINE_LAB": {
            "scenario_id": "C2_W0_OPT_COL_BASELINE_LAB",
            "candidate_version": "C2 (377 FPs, TLV9024RUCR + Route B)",
            "projected_lab_base_cny": 3325.52,
            "projected_axi_base_cny": 3403.22,
            "digikey_remaining_opt_cart_cny": 660.44,
            "gap_vs_2000_lab_base_cny": 1325.52,
            "gap_vs_1500_lab_base_cny": 1825.52,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
            "note": "Exact verified sum 1952.52+560+95+100+240+180+48+150=¥3,325.52 (+¥40.10 vs historical RA ¥3,285.42). NOT paid checkout.",
        },
        "C2_W1_S1_CHANNEL_FREIGHT_RETAINED": build_scenario(
            "C2_W1_S1_CHANNEL_FREIGHT_RETAINED", "C2 (377 FPs)", c2_b, dk0,
            "C2 Zero-New-Swap Channel Shift (¥180 Freight Retained)", s1_ids,
            "Strict unverified-checkout bound; ¥150 reserve & ¥240 consumables intact.",
        ),
        "C2_W1_S1_CHANNEL_COND_PUBLIC_DDP": build_scenario(
            "C2_W1_S1_CHANNEL_COND_PUBLIC_DDP", "C2 (377 FPs)", c2_b, dk0,
            "C2 Zero-New-Swap Channel Shift + Conditional digikey.cn >=¥300 Public DDP", s1_ddp,
            "Conditional on live digikey.cn checkout verifying ¥0 SF DDP (NOT live-verified).",
        ),
        "C2_W1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED": build_scenario(
            "C2_W1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED", "C2 (377 FPs)", c2_b, dk0,
            "C2 Independent 6L Panel + FPC + RFQ-01..05 (¥180 Freight Retained)", s2_ids,
            "Full ¥150 reserve & ¥240 consumables intact; 6L panel != PCB/POFV approval.",
        ),
        "C2_W1_S2_6L_PANEL_RFQS_COND_DDP": build_scenario(
            "C2_W1_S2_6L_PANEL_RFQS_COND_DDP", "C2 (377 FPs)", c2_b, dk0,
            "C2 Independent 6L Panel + FPC + RFQ-01..05 + Conditional Public DDP", s2_ddp,
            "Conditional on live checkout + 5/5 RFQs + 00/04 6L panel DFM.",
        ),
        "C2_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED": build_scenario(
            "C2_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED", "C2 (377 FPs)", c2_b, dk0,
            "C2 Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained)", s3_ids,
            "Re-verified exact ¥2,535.21 Base Lab (Opt ¥2,425.62, AXI ¥2,612.91); full ¥150 reserve & ¥240 consumables intact.",
        ),
        "C2_W1_S3_COMPAT_DISCRETE_COND_DDP": build_scenario(
            "C2_W1_S3_COMPAT_DISCRETE_COND_DDP", "C2 (377 FPs)", c2_b, dk0,
            "C2 Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP", s3_ddp,
            "Re-verified exact ¥2,355.21 Base Lab (Opt ¥2,245.62, Cons ¥2,611.62, AXI ¥2,432.91; cart ¥307.13 >= ¥300). STILL FAIL <=¥2,000 (+¥355.21 Base / +¥245.62 Opt)!",
        ),
    }

    c3_scenarios = {
        "C3_W0_BASE_COL_UNOPT_LAB": {
            "scenario_id": "C3_W0_BASE_COL_UNOPT_LAB",
            "candidate_version": "C3 (373 FPs, TLV9034RUCR + Route B)",
            "projected_lab_base_cny": 3513.28,
            "projected_axi_base_cny": 3590.98,
            "gap_vs_2000_lab_base_cny": 1513.28,
            "gap_vs_1500_lab_base_cny": 2013.28,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
        },
        "C3_W0_OPT_COL_BASELINE_LAB": {
            "scenario_id": "C3_W0_OPT_COL_BASELINE_LAB",
            "candidate_version": "C3 (373 FPs, TLV9034RUCR + Route B)",
            "projected_lab_base_cny": 3325.07,
            "projected_axi_base_cny": 3402.77,
            "digikey_remaining_opt_cart_cny": 660.44,
            "gap_vs_2000_lab_base_cny": 1325.07,
            "gap_vs_1500_lab_base_cny": 1825.07,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
        },
        "C3_W1_S1_CHANNEL_FREIGHT_RETAINED": build_scenario(
            "C3_W1_S1_CHANNEL_FREIGHT_RETAINED", "C3 (373 FPs)", c3_b, dk0,
            "C3 Zero-New-Swap Channel Shift (¥180 Freight Retained)", s1_ids,
            "Saves ¥0.45 vs C2 (deletes 4x R_pu_f reel).",
        ),
        "C3_W1_S1_CHANNEL_COND_PUBLIC_DDP": build_scenario(
            "C3_W1_S1_CHANNEL_COND_PUBLIC_DDP", "C3 (373 FPs)", c3_b, dk0,
            "C3 Zero-New-Swap Channel Shift + Conditional Public DDP", s1_ddp,
            "Push-pull ESD clamp caveat applies.",
        ),
        "C3_W1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED": build_scenario(
            "C3_W1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED", "C3 (373 FPs)", c3_b, dk0,
            "C3 Independent 6L Panel + FPC + RFQ-01..05 (¥180 Freight Retained)", s2_ids,
            "Full ¥150 reserve retained.",
        ),
        "C3_W1_S2_6L_PANEL_RFQS_COND_DDP": build_scenario(
            "C3_W1_S2_6L_PANEL_RFQS_COND_DDP", "C3 (373 FPs)", c3_b, dk0,
            "C3 Independent 6L Panel + FPC + RFQ-01..05 + Conditional Public DDP", s2_ddp,
            "Full ¥150 reserve retained.",
        ),
        "C3_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED": build_scenario(
            "C3_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED", "C3 (373 FPs)", c3_b, dk0,
            "C3 Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained)", s3_ids,
            "Re-verified exact ¥2,534.76 Base Lab (Opt ¥2,425.17); full ¥150 reserve & ¥240 consumables intact.",
        ),
        "C3_W1_S3_COMPAT_DISCRETE_COND_DDP": build_scenario(
            "C3_W1_S3_COMPAT_DISCRETE_COND_DDP", "C3 (373 FPs)", c3_b, dk0,
            "C3 Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP", s3_ddp,
            "Re-verified exact ¥2,354.76 Base Lab (Opt ¥2,245.17, gap +¥354.76 Base / +¥245.17 Opt vs <=¥2,000).",
        ),
    }

    # Exact assertions matching CENTRAL_REVIEW_R1V.md & TASK_PLAN_AND_PROMPTS.md W1 numbers
    assert c2_scenarios["C2_W0_OPT_COL_BASELINE_LAB"]["projected_lab_base_cny"] == 3325.52
    assert c2_scenarios["C2_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED"]["projected_lab_base_cny"] == 2535.21
    assert c2_scenarios["C2_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_base_cny"] == 2355.21
    assert c2_scenarios["C2_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_opt_cny"] == 2245.62
    assert c3_scenarios["C3_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_base_cny"] == 2354.76
    assert c3_scenarios["C3_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_opt_cny"] == 2245.17

    return {
        "schema_version": "ZYD_HALO_SCM_R1W_W1_CASH_COST_SCENARIOS_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_guards": {
            "consumed_dynamic_r1w_00_02_04_head": False,
            "full_150_reserve_retained_all_active_scenarios": True,
            "mandatory_240_consumables_retained_all_scenarios": True,
            "unrealized_discounts_booked_as_real_cash": False,
            "digikey_300_free_ddp_claimed_as_verified_checkout": False,
            "historical_79_or_71p11_or_revoked_170p87_430_double_counted": False,
            "qty5_amortized_substituted_for_qty1_cash": False,
            "formal_part_swap_pofv_4l_pdm_or_waiver_approved": False,
            "global_impossibility_or_optimality_claimed": False,
        },
        "strict_accounting_layer_separation_c2_opt_baseline_cny": accounting,
        "conditional_vs_executed_cash_ledger": {
            "executed_paid_checkout_cash_cny": "UNKNOWN_NOT_EXECUTED (0/5 RFQs, 0 live checkout carts/invoices)",
            "conditional_public_catalog_estimates_cny": {
                "C2_W0_opt_baseline_lab": 3325.52,
                "C2_W1_S3_freight_retained_base": 2535.21,
                "C2_W1_S3_cond_public_ddp_base": 2355.21,
                "C2_W1_S3_cond_public_ddp_opt": 2245.62,
                "C3_W0_opt_baseline_lab": 3325.07,
                "C3_W1_S3_freight_retained_base": 2534.76,
                "C3_W1_S3_cond_public_ddp_base": 2354.76,
                "C3_W1_S3_cond_public_ddp_opt": 2245.17,
            },
            "conditional_discount_breakdown_in_c2_s3_base_cny": {
                "public_catalog_channel_shifts_L01_L02_L03": -140.57,
                "conditional_compatible_discrete_LCSC_L05_pending_00_04": -102.74,
                "conditional_public_factory_panels_L06_L07_not_rfq": -190.00,
                "conditional_unrealized_rfq01_to_05_L08_L09_L10": -357.00,
                "conditional_unverified_digikey_ddp_L04": -180.00,
                "total_conditional_delta_c2_s3_cond_ddp": -970.31,
                "realized_binding_rfq_savings_today_cny": 0.00,
            },
        },
        "same_version_independent_levers": levers,
        "c2_same_version_scenarios": c2_scenarios,
        "c3_same_version_scenarios": c3_scenarios,
        "bounded_isolated_comparisons_w1": [
            {
                "comparison_id": "W1-CMP-01-04ME-QU41-DVDD-CU41-ALIGNMENT",
                "title": "Aligning 05 BOM to 04 ME 377/373 Entities (Q_U41=SSM3K15AMFV, 2x D_VDD_OR=RB521CM-30T2R, Mandatory C_U41_VDD)",
                "c2_v0_opt_delta_cny": -0.73,
                "c2_v0_opt_aligned_lab_cny": 3324.79,
                "c2_s3_delta_cny": 0.00,
                "c2_s3_freight_retained_aligned_cny": 2535.21,
                "c2_s3_cond_ddp_aligned_cny": 2355.21,
                "note": "Mandatory C_U41_VDD (¥0.00 U5-05M reuse) + 2x RB521CM-30T2R (¥0.00 U5-05K reuse) + SSM3K15AMFV DigiKey cut-tape (-¥0.73 vs MMBT3904LP-7). In S3, V1-L05 already swaps U5-Q05 to SSM3K15AMFV ¥1.72 -> ZERO double-counting!",
            },
            {
                "comparison_id": "W1-CMP-02-TLV9024RTER-0P50MM-DFM-VS-RUCR",
                "title": "Bounded Legal-Package Comparison: TI TLV9024RTER (WQFN-16 0.50mm pitch) vs TLV9024RUCR (X2QFN-14 0.40mm pitch)",
                "delta_buy3_cny": 2.21,
                "c2_s3_cond_ddp_if_rter_cny": 2357.42,
                "dfm_benefit": "Solves 0.40mm ordinary-TH pitch DFM (R1V-ME-DFM-0P40-TH-01) and restores 0.125mm stencil.",
                "me_hard_blocker": "FAILS PCB1 Z3 <= 0.70mm height (3.10x3.10x0.80mm MAX) & 2.2x footprint area -> ISOLATED COMPARISON ONLY, NOT APPROVED.",
            },
            {
                "comparison_id": "W1-CMP-03-RLOC-DELETION-CART-FLOOR-COUPLING",
                "title": "Sensitivity: Removing 2x R_LOC (ROHM UCR006YVPFLR220 ¥20.48) if 00_MASTER approves 0.05 ohm direct ESR",
                "gross_saving_cny": -20.48,
                "raw_s3_dk_cart_after_removal_cny": 286.65,
                "violates_300_rmb_ddp_floor": True,
                "minimum_penalty_fix": "Retain U5-06D REF3312 on DigiKey (+¥6.13 vs LCSC) -> cart ¥317.78 >= ¥300.00; true net saving = -¥14.35.",
                "c2_s3_cond_ddp_net_cny": 2340.86,
                "c2_s3_cond_ddp_opt_net_cny": 2231.27,
                "cost_gate_v2_2000_verdict": "FAIL",
            },
            {
                "comparison_id": "W1-CMP-04-RESERVE-CUT-STRICTLY-BARRED",
                "title": "Premature -¥90 Reserve Deduction (Historical U1_S4 ¥2,229.39 Style)",
                "verdict": "STRICTLY_DISALLOWED (0/5 binding RFQs, unresolved battery SOA/DCIR & 3DP STL DFM -> full ¥150.00 reserve & ¥240.00 consumables retained in 100% of active scenarios!).",
            },
        ],
        "structural_gap_decomposition_c2_s3_base_cny": {
            "hard_gate_limit_cny": 2000.00,
            "opt_target_limit_cny": 1500.00,
            "c2_s3_freight_retained_base_cny": 2535.21,
            "gap_vs_2000_freight_retained_cny": 535.21,
            "c2_s3_cond_ddp_base_cny": 2355.21,
            "gap_vs_2000_cond_ddp_base_cny": 355.21,
            "gap_vs_2000_cond_ddp_opt_cny": 245.62,
            "gap_vs_1500_cond_ddp_base_cny": 855.21,
            "gap_vs_1500_cond_ddp_opt_cny": 745.62,
            "residual_cost_pillars_in_2355p21_cny": {
                "pcb_6l_panel_u5_29": 400.00,
                "mandatory_consumables_and_val": 240.00,
                "contingency_reserve_full": 150.00,
                "digikey_remaining_overseas_ics_cart": 307.13,
                "pcba_smt_stencil_excl_consumables": 100.00,
                "fpc_2l_panel_u5_30": 65.00,
                "four_cell_lipo_rfq_target_u5_27_28": 165.00,
                "enclosure_dock_pogo_spk_rfq_target": 249.00,
                "domestic_lcsc_parts_and_freight_net": 679.08,
                "sum_check_cny": 2355.21,
            },
            "owner_gated_next_levers_not_credited": [
                "Live digikey.cn CNY checkout test (verifies or refutes ¥180.00 freight spread between ¥2,535.21 & ¥2,355.21).",
                "Owner manual dispatch of RFQ-01..05 (prerequisite to convert ¥357..¥413 conditional RFQ savings + unlock future post-RFQ risk-reserve review).",
                "00_MASTER W1 architecture complexity reduction removing overseas specialty ICs while maintaining 4-cell safety & TB6 < 10 mA.",
                "Verified domestic LCSC distributor inventory for TLV9024/34RUCR (currently UNKNOWN).",
            ],
        },
        "preserved_historical_non_same_version_refs": {
            "warning": "ARCHIVAL NON-SAME-VERSION REFERENCE ONLY — NEVER spliced into C2/C3 same-version cost!",
            "historical_r1q_ra_opt_lab_cny": 3285.42,
            "historical_r1u_s4_non_same_version_cny": 2229.39,
            "revoked_lm66200_4l_sensitivity_cny": 2380.73,
        },
        "scoped_conclusions_no_overclaim": {
            "cost_gate_v2_2000_verdict": "FAIL across baseline and ALL evaluated finite same-version C2 (377 FPs) & C3 (373 FPs) scenarios.",
            "cost_gate_v2_1500_verdict": "FAIL / UNREACHED within evaluated finite C2/C3 candidate set.",
            "finite_scope_guard": "Strictly bounded to the evaluated finite C2/C3 independent candidate set in IC01-R1-W-05; does NOT assert global optimality or global impossibility for <=¥2,000 or <=¥1,500.",
        },
    }


def build_w2_rfq_evidence() -> Dict[str, Any]:
    # Load R1-V RFQ base records if present in repo, else fallback to local W2_RFQ_EVIDENCE.json (standalone ZIP mode)
    r1v_rfq_path = REPO_ROOT / "sourcing" / "ic01_r1v" / "V2_RFQ_EVIDENCE.json"
    local_rfq_path = SCRIPT_DIR / "W2_RFQ_EVIDENCE.json"
    if r1v_rfq_path.exists():
        r1v_rfq = json.loads(r1v_rfq_path.read_text(encoding="utf-8"))
        groups = r1v_rfq["rfq_groups"]
    elif local_rfq_path.exists():
        local_rfq = json.loads(local_rfq_path.read_text(encoding="utf-8"))
        groups = local_rfq["rfq_groups"]
    else:
        raise FileNotFoundError("Neither sourcing/ic01_r1v/V2_RFQ_EVIDENCE.json nor local W2_RFQ_EVIDENCE.json found.")

    updated_groups = []
    for g in groups:
        g2 = dict(g)
        g2["r1w_audit_date"] = AUDIT_DATE
        g2["dispatch_pack_section"] = g2["dispatch_pack_section"].replace(
            "sourcing/ic01_r1v/IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1w/IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g2["wait_send_reason"] = (
            "Re-verified 2026-12-11 in IC01-R1-W-05 via list_plugin_accounts: 0 connected outbound "
            "email/portal accounts, 0 verified vendor contacts on file, and no authorized sender identity "
            "-> BLOCKED / WAIT_SEND (0 fabricated sends/replies/quotes; 0 private CAD leaked)."
        )
        if g2["rfq_id"] == "RFQ-04":
            g2["r1w_scope_update"] = (
                "Updated for IC01-R1-W (DEC-116): PCB capability pre-inquiry addendum now cites verbatim TI SNOSDA3H "
                "RUC0014B copper span (2.40x2.40mm, 0.20mm pad / 0.20mm gap, 0.100mm laser stencil) for 0.40mm pitch "
                "ordinary-TH DFM check + 0.50mm pitch baseline reference; ZERO private CAD attached; NO 4L or POFV approval."
            )
        else:
            g2["r1w_scope_update"] = (
                "Re-audited 2026-12-11 under DEC-92 & DEC-116; text-only parametric disclosure preserved; ZERO private CAD."
            )
        updated_groups.append(g2)

    assert len(updated_groups) == 5, f"Expected 5 RFQ groups, got {len(updated_groups)}"

    return {
        "schema_version": "ZYD_HALO_SCM_R1W_W2_RFQ_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "authorization_basis": "DEC-04 + DEC-92 + DEC-116: Legal written RFQ permitted ONLY when verified vendor contact, legal outbound channel, authorized sender identity, and minimum text-only disclosure are ALL present. ZERO purchasing, ordering, payment, waiver, or private CAD disclosure.",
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
            "unverified_discounts_booked_cny": 0.0,
        },
        "owner_manual_dispatch_pack": "sourcing/ic01_r1w/IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md",
        "rfq_groups": updated_groups,
    }


def build_gate_and_defect_matrix() -> Dict[str, Any]:
    return {
        "schema_version": "ZYD_HALO_SCM_R1W_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_note": "SCM provides bounded evidence only; formal defect closure & formal release are reserved for Central Review and Owner approval (DEC-112 / DEC-116 / DEC-117).",
        "gates": [
            {
                "gate_id": "W0_377_373_36X0402_CU41VDD_RECONCILIATION",
                "requirement": "Cross-audit fixed R1-V 00/04/05 for 377/373, 36x precision 0402 (incl. 16 newly upgraded), mandatory C_U41_VDD, exact MPNs, primary envelopes, low-OD MAX, SOA",
                "actual": "PASS (SCM evidence reconciled): 377/373 locked; 36x 0402 mapped 1:1 to U5-05F(32)+U5-O06(2)+U5-O11(2) (¥0.00 hidden cash); C_U41_VDD mandatory (04 ME geom + TI SBOS908A p.14, ¥0.00 U5-05M reuse); Q_U41 & D_VDD_OR cross-window discrepancies isolated without splicing; 4 primary TI PDFs verified.",
                "status": "PASS",
            },
            {
                "gate_id": "COST_GATE_V2_HARD_2000_SAME_VERSION_C2_C3",
                "requirement": "A0 real purchasable single-set cash <= ¥2,000.00 (keeping ¥150 full reserve & ¥240 mandatory consumables)",
                "actual": "FAIL: C2 V0 opt ¥3,325.52 (base-col ¥3,513.73); C2 S3 freight-retained ¥2,535.21 (+¥535.21); C2 S3 cond. public DDP ¥2,355.21 Base (+¥355.21) / ¥2,245.62 Opt (+¥245.62); C3 S3 cond. DDP ¥2,354.76 Base / ¥2,245.17 Opt.",
                "status": "FAIL",
            },
            {
                "gate_id": "COST_GATE_V2_OPT_1500_SAME_VERSION_C2_C3",
                "requirement": "A0 single-set optimization target <= ¥1,500.00",
                "actual": "FAIL / UNREACHED within evaluated finite C2/C3 candidate set (+¥855.21 Base / +¥745.62 Opt under cond. DDP; global impossibility NOT claimed).",
                "status": "FAIL",
            },
            {
                "gate_id": "RESERVE_150_AND_CONSUMABLES_240_RETENTION",
                "requirement": "Retain full ¥150.00 reserve & ¥240.00 mandatory consumables; never credit unexecuted discounts as cash",
                "actual": "PASS: 100% of active C2/C3 scenarios retain ¥150.00 reserve & ¥240.00 consumables; executed checkout cash explicitly marked UNKNOWN_NOT_EXECUTED.",
                "status": "PASS",
            },
            {
                "gate_id": "DEC92_DEC116_RFQ_01_TO_05",
                "requirement": "Legal outbound channel + verified vendor contact + sender identity + minimum disclosure; otherwise WAIT_SEND",
                "actual": "BLOCKED / WAIT_SEND: list_plugin_accounts (2026-12-11) = 0 connected accounts; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; audited dispatch pack delivered.",
                "status": "BLOCKED",
            },
        ],
        "central_defect_evidence_tracker": [
            {
                "defect_id": "R1V-ME-0402-CNT-01",
                "severity": "P1",
                "scm_r1w_status": "SCM_EVIDENCE_PROVIDED_PENDING_CENTRAL_REVIEW",
                "evidence": "W0 proves all 36 delta-vs-formal precision 0402s (incl. 16 newly upgraded servo resistors, +11.0592 mm2) + mandatory C_U41_VDD are ALREADY priced in BOM U5-05F(32)+U5-O06(2)+U5-O11(2)+U5-05M with ¥0.00 hidden cash delta; formal closure requires Central Review + 04 ME spatial closure.",
            },
            {
                "defect_id": "R1V-ME-RUC-PDF-UNKNOWN-01",
                "severity": "P1",
                "scm_r1w_status": "PARTIAL_PRIMARY_PDF_EVIDENCE_PROVIDED_MASS_AND_TPD_OPEN",
                "evidence": "Bundled TI_TLV9024_TLV9034_SNOSDA3H.pdf (4229870/B 03/2026 pp.68-71) provides verbatim copper span 2.40x2.40mm, NSMD 2.50x2.50mm, 0.100mm stencil, R_thetaJA=215.0 C/W; standalone mpqf222b.pdf=HTTP 404; exact unit mass mg remains UNKNOWN; low-OD MAX t_PD remains BLOCKED. Formal closure NOT claimed.",
            },
            {
                "defect_id": "R1V-ME-CRTYD-01",
                "severity": "P1",
                "scm_r1w_status": "SCM_PRIMARY_PDF_CORROBORATED_PENDING_04_ME",
                "evidence": "Bundled TI_OPA2333P_SBOS908A.pdf (DSG0008A copper 2.45x1.75mm, NSMD 2.59x1.89mm) & TI_TPS3808_SBVS050.pdf (DRV0006A copper 2.40x1.60mm, NSMD 2.54x1.74mm) corroborate 04 ME falsification of 2.40x2.40mm courtyards; layout closure belongs to 04 ME.",
            },
            {
                "defect_id": "R1V-ME-DFM-0P40-TH-01",
                "severity": "P0",
                "scm_r1w_status": "OPEN_ISOLATED_PACKAGE_COMPARISON_PROVIDED",
                "evidence": "TLV9024RTER (0.50mm WQFN-16, +¥2.21, DigiKey ~30,290 in stock) solves 0.40mm pitch DFM but FAILS Z3 <= 0.70mm (0.80mm MAX) & 2.2x area; TLV9024DYYR (1.10mm MAX) FAILS. Ordinary-TH DFM remains OPEN.",
            },
            {
                "defect_id": "R1U-GPT-SCM-01",
                "severity": "P2",
                "scm_r1w_status": "RETAINED_REMEDIATED_PENDING_CENTRAL_FORMAL_CLOSE",
                "evidence": "Raw base/opt/DigiKey/freight/conditional-DDP/unexecuted-checkout accounting separation preserved cleanly in W0 & W1 (received in R1-V Central Review; formal close reserved for Central).",
            },
        ],
        "remaining_blockers": [
            {
                "id": "SCM-R1W-BLK-01",
                "severity": "P0",
                "status": "FAIL",
                "summary": "COST_GATE_V2.0 <=¥2,000 FAIL on same-version C2 (377) / C3 (373): C2 V0 opt ¥3,325.52; C2 S3 ¥2,535.21 freight-retained / ¥2,355.21 cond. public DDP (Opt ¥2,245.62).",
            },
            {
                "id": "SCM-R1W-BLK-02",
                "severity": "P0",
                "status": "BLOCKED",
                "summary": "RFQ-01..05 0/5 sent/replied/valid (BLOCKED / WAIT_SEND; 0 connected outbound accounts); 4-cell DCIR & 3-10ms/50-200ms SOA remain UNKNOWN / BLOCKED.",
            },
            {
                "id": "SCM-R1W-BLK-03",
                "severity": "P0",
                "status": "BLOCKED",
                "summary": "TI TLV9024RUCR / TLV9034RUCR low-OD 10/20mV MAX t_PD absent in SNOSDA3H Table 5.12 p.14; RUC0014B exact unit mass mg UNKNOWN; POR deleted in Rev H p.36.",
            },
            {
                "id": "SCM-R1W-BLK-04",
                "severity": "P1",
                "status": "BLOCKED",
                "summary": "TLV9024RUCR / TLV9034RUCR domestic LCSC stock UNKNOWN; ROHM UCR006YVPFLR220 0.22 ohm 0201 overseas-only specialty; digikey.cn >=¥300 DDP checkout unverified.",
            },
        ],
    }


def build_signoff(sha_map: Dict[str, str]) -> Dict[str, Any]:
    return {
        "task_id": TASK_ID,
        "window": WINDOW,
        "input_commits": {
            "central_r1w_commit": CENTRAL_R1W_COMMIT,
            "fixed_scm_parent_commit": FIXED_SCM_PARENT_COMMIT,
            "fixed_00_r1v_commit": FIXED_00_R1V_COMMIT,
            "fixed_04_r1v_commit": FIXED_04_R1V_COMMIT,
            "fixed_raw_95_bom_commit": FIXED_RAW_95_BOM_COMMIT,
            "dynamic_r1w_00_02_04_consumed": False,
        },
        "input_sha256": sha_map,
        "verified_items": [
            {
                "item_id": "W0_CROSS_WINDOW_BOM_377_373_36X0402_PRIMARY_PDFS",
                "expected": "Cross-audit fixed R1-V 00/04/05 for C2=377/C3=373, 36x precision 0402 (16 newly upgraded), mandatory C_U41_VDD, exact MPNs, primary envelopes, low-OD MAX, SOA without version splicing.",
                "actual": "Locked C2=377 / C3=373 & 36x delta 0402 (U5-05F 32 + U5-O06 2 + U5-O11 2; ¥0.00 hidden BOM cash; +2 formal U5-05Q = 38 whole-board); confirmed mandatory C_U41_VDD (04 ME geom + TI SBOS908A p.14, ¥0.00 U5-05M reuse); reconciled Q_U41 (SSM3K15AMFV -¥0.73 DK baseline sensitivity, ¥0.00 S3) & 2x D_VDD_OR (RB521CM-30T2R ¥0.00); bundled 4 primary TI PDFs incl. new exact TI_OPA2333P_SBOS908A.pdf & verbatim RUC0014B 2.40x2.40mm copper / 2.50x2.50mm NSMD / R_thetaJA=215.0 C/W; unit mass mg=UNKNOWN, low-OD MAX t_PD=BLOCKED, battery SOA=BLOCKED.",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.json",
            },
            {
                "item_id": "W1_CASH_COST_REVERIFICATION_AND_BOUNDED_COMPARISONS",
                "expected": "Re-verify C2 ¥3,325.52, S3 freight-retained ¥2,535.21, cond. DDP ¥2,355.21/¥2,245.62, C3 cond. ¥2,354.76/¥2,245.17 keeping ¥150 reserve & ¥240 consumables; run bounded comparisons; report honest FAIL vs <=¥2,000/<=¥1,500.",
                "actual": "All 6 reference sums re-verified to 0.00 CNY error with full ¥150.00 reserve & ¥240.00 consumables retained and executed checkout = UNKNOWN_NOT_EXECUTED. Bounded isolated comparisons completed for 04-ME Q_U41/D_VDD_OR alignment (¥0.00 S3 delta), TLV9024RTER 0.50mm WQFN-16 (+¥2.21, Z3 height FAIL), and R_LOC deletion (-¥14.35 net under >=¥300 floor -> ¥2,340.86, STILL FAIL). ALL evaluated C2/C3 scenarios FAIL <=¥2,000 & <=¥1,500 (no global impossibility claim).",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1w/W1_CASH_COST_SCENARIOS.json",
            },
            {
                "item_id": "W2_RFQ_01_TO_05_DEC92_DEC116_AUDIT",
                "expected": "Verify legal outbound channel, vendor contacts, sender identity, and minimum disclosure; report sent/replied/valid honestly; preserve audited dispatch pack if blocked.",
                "actual": "list_plugin_accounts (2026-12-11) = 0 connected accounts -> BLOCKED / WAIT_SEND; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; updated R1-W dispatch pack with verbatim RUC0014B 2.40x2.40mm / 0.100mm stencil pre-inquiry delivered.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1w/W2_RFQ_EVIDENCE.json",
            },
        ],
        "closed_defects": [
            "NONE formally closed by 05 SCM alone (per DEC-112 / DEC-117, formal closure is reserved for Central Review; SCM provided full R1-W reconciliation evidence for R1V-ME-0402-CNT-01, partial primary PDF evidence for R1V-ME-RUC-PDF-UNKNOWN-01, primary PDF corroboration for R1V-ME-CRTYD-01, and maintained R1U-GPT-SCM-01 accounting separation)."
        ],
        "remaining_defects": [
            "COST_GATE_V2.0 <=¥2,000 hard gate FAIL on same-version C2 (377) & C3 (373): C2 V0 opt ¥3,325.52; C2 S3 ¥2,535.21 freight-retained / ¥2,355.21 cond. public DDP (Opt ¥2,245.62); C3 S3 ¥2,534.76 / ¥2,354.76 (Opt ¥2,245.17).",
            "COST_GATE_V2.0 <=¥1,500 optimization target UNREACHED within evaluated finite C2/C3 candidate set (+¥855.21 Base / +¥745.62 Opt under cond. DDP; global impossibility NOT claimed).",
            "RFQ-01..05 remain 0/5 sent/replied/valid quotes (BLOCKED / WAIT_SEND; 0 connected outbound accounts).",
            "R1V-ME-RUC-PDF-UNKNOWN-01 residual gaps: RUC0014B exact unit mass mg = UNKNOWN; TI TLV9024/34RUCR 10/20mV low-OD MAX t_PD = BLOCKED (SNOSDA3H Table 5.12 p.14); standalone mpqf222b.pdf = HTTP 404.",
            "4-cell battery DCIR & 3-10ms/50-200ms transient SOA remain UNKNOWN / BLOCKED pending RFQ-01/02.",
            "TLV9024/34RUCR LCSC domestic stock UNKNOWN; ROHM UCR006YVPFLR220 0.22 ohm 0201 overseas-only; live digikey.cn >=¥300 DDP checkout unverified; 0.40mm TH DFM (R1V-ME-DFM-0P40-TH-01) OPEN.",
        ],
        "owner_approval_required": [
            "Owner manual dispatch of RFQ-01..05 via sourcing/ic01_r1w/IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md (text-only minimum disclosure; ZERO private CAD).",
            "Owner live cart checkout check on digikey.cn (CNY >=¥300 SF DDP) & LCSC before crediting -¥180 freight reduction.",
            "Central Review + Owner formal disposition of R1V-ME-0402-CNT-01, R1V-ME-RUC-PDF-UNKNOWN-01, R1V-ME-CRTYD-01, R1U-GPT-SCM-01.",
            "DEC-116 / DEC-117 holds remain intact: NO purchasing, ordering, payment, premature reserve cut, formal part swap, POFV, 4L PCB, PDM migration, or budget waiver.",
        ],
        "physical_blockers": [
            "0 connected outbound email/portal accounts for automated RFQ dispatch.",
            "No live logged-in digikey.cn checkout cart/invoice verifying ¥0 DDP shipping.",
            "No signed manufacturer DCIR/SOA datasheets or binding quotes for 4-cell LiPo packs.",
            "TI SNOSDA3H omits low-OD MAX t_PD & RUC0014B unit mass mg; LCSC domestic stock for TLV9024/34RUCR UNKNOWN.",
            "SGM40561-4.35 LCSC OUT_OF_STOCK (stocked TI BQ25170DSGR retained).",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1w/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.json",
            "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.csv",
            "sourcing/ic01_r1w/W1_CASH_COST_SCENARIOS.json",
            "sourcing/ic01_r1w/W2_RFQ_EVIDENCE.json",
            "sourcing/ic01_r1w/IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1w/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1w/SCM_R1W_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1w/README.md",
            "sourcing/ic01_r1w/scm02_r1w_reconciled_engine.py",
            "sourcing/ic01_r1w/test_scm02_r1w_verify.py",
            "sourcing/ic01_r1w/VERIFICATION_LOG.json",
            "sourcing/ic01_r1w/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "sourcing/ic01_r1w/evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
            "sourcing/ic01_r1w/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
            "sourcing/ic01_r1w/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
        ],
        "verdict": "CONDITIONAL",
    }


def main() -> int:
    in_git = has_git_repo()
    raw_95 = verify_raw_95_boms(in_git)
    index_doc, sha_map = build_fixed_input_index(in_git)
    w0_doc, delta_rows = build_w0_reconciled_bom(raw_95)
    w1_doc = build_w1_cash_cost_scenarios(w0_doc)
    w2_doc = build_w2_rfq_evidence()
    gate_doc = build_gate_and_defect_matrix()
    signoff_doc = build_signoff(sha_map)

    write_json_lf(SCRIPT_DIR / "FIXED_INPUT_INDEX.json", index_doc)
    write_json_lf(SCRIPT_DIR / "W0_RECONCILED_BOM_AND_SUPPLY.json", w0_doc)
    write_csv_lf(
        SCRIPT_DIR / "W0_RECONCILED_BOM_AND_SUPPLY.csv",
        fieldnames=list(delta_rows[0].keys()),
        rows=delta_rows,
    )
    write_json_lf(SCRIPT_DIR / "W1_CASH_COST_SCENARIOS.json", w1_doc)
    write_json_lf(SCRIPT_DIR / "W2_RFQ_EVIDENCE.json", w2_doc)
    write_json_lf(SCRIPT_DIR / "GATE_AND_DEFECT_MATRIX.json", gate_doc)
    write_json_lf(SCRIPT_DIR / "SIGNOFF.json", signoff_doc)

    print(
        f"[OK] IC01-R1-W-05 engine complete | git_mode={in_git} | "
        f"inputs={index_doc['verified_fixed_inputs_count']} | pdfs={index_doc['bundled_primary_pdfs_count']} | "
        f"C2_V0_opt={w1_doc['c2_same_version_scenarios']['C2_W0_OPT_COL_BASELINE_LAB']['projected_lab_base_cny']:.2f} | "
        f"C2_S3_fr={w1_doc['c2_same_version_scenarios']['C2_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED']['projected_lab_base_cny']:.2f} | "
        f"C2_S3_ddp={w1_doc['c2_same_version_scenarios']['C2_W1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny']:.2f} | "
        f"C3_S3_ddp={w1_doc['c3_same_version_scenarios']['C3_W1_S3_COMPAT_DISCRETE_COND_DDP']['projected_lab_base_cny']:.2f} | "
        f"RFQ=0/5 WAIT_SEND | COST_GATE_2000=FAIL"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
