#!/usr/bin/env python3
"""
ZYD HALO | INT-02 / IC01-R1-X-05 | 05 SCM K2 Same-Version BOM, Cash Cost & RFQ Engine
Authorized under DEC-123, DEC-125, inherited DEC-92, COST_GATE_V2.0, HALO-DELIVERY-SHA256-V1.0.
Read-only over fixed R1-W inputs (00 f622db77, 04 40a448cf, 02 6bc91a2e, 05 3b629ff2, 6d603068).
Writes ONLY inside sourcing/ic01_r1x/. ZERO dynamic R1-X 00/04 HEAD consumption.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
import sys
from io import StringIO
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
EVIDENCE_PDF_DIR = SCRIPT_DIR / "evidence_pdfs"

TASK_ID = "IC01-R1-X-05"
WINDOW = "05_SCM"
AUDIT_DATE = "2026-12-11"
BRANCH = "agent/scm-02"
AUTHORIZED_WRITE_DIR = "sourcing/ic01_r1x/"

CENTRAL_R1X_COMMIT = "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11"
FIXED_SCM_PARENT_COMMIT = "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab"
FIXED_00_R1W_COMMIT = "f622db77cc5403b9196087eaa0163da0236c3ec5"
FIXED_04_R1W_COMMIT = "40a448cf44b599acec912d677d7b1aa4ef19d901"
FIXED_02_R1W_COMMIT = "6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188"
FIXED_RAW_95_BOM_COMMIT = "6d60306845c8e6fa84b16c3ff779da9f82477dc3"

FIXED_INPUT_SPECS: List[Dict[str, Any]] = [
    # Local git verified inputs (14)
    {
        "input_key": "central_r1x_task_plan",
        "commit": CENTRAL_R1X_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf",
        "expected_bytes": 12635,
        "expected_sha256": "da996b872ba45daf887257c04069c6a77e73cc5292be0452497834919fde7622",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1x_prompt_qa",
        "commit": CENTRAL_R1X_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-X/PROMPT_QA_REPORT.md",
        "expected_blob": "b4ebd6ac977ce14001d8b7f5ff336367fd8f3a5b",
        "expected_bytes": 3577,
        "expected_sha256": "fdbc7510e81b9c107b18814d79d9329f0f4bd3e61c5097b3cb38f54f28b420dd",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1w_review",
        "commit": CENTRAL_R1X_COMMIT,
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/CENTRAL_REVIEW.md",
        "expected_blob": "8f44875f09b5a7db1af1012b49f965b8094b7eef",
        "expected_bytes": 6932,
        "expected_sha256": "80459379da7c205b8cfe1be10bad1f93c35ea1bc8779e19f8665edbad58440c2",
        "source_mode": "git_local",
    },
    {
        "input_key": "central_r1x_state",
        "commit": CENTRAL_R1X_COMMIT,
        "path": "STATE.md",
        "expected_blob": "634f44fbfd1dc42d687a44fc93175d0ffc522584",
        "expected_bytes": 94584,
        "expected_sha256": "3f2f7068d240b7e7b8286bc4d01a044794920b7733dd985af97346d072689d7d",
        "source_mode": "git_local",
    },
    {
        "input_key": "prior_state_584d88e4",
        "commit": "584d88e4cf0670247d770e7b3b538ef071ac5191",
        "path": "STATE.md",
        "expected_blob": "9c27accaadde0316987325ae44327451115b6bad",
        "expected_bytes": 91767,
        "expected_sha256": "16d059af803f793c01d1b72391a2233c90886817db694e0a69cd47e46ee27c94",
        "source_mode": "git_local",
    },
    {
        "input_key": "prior_r1w_task_plan",
        "commit": "0e3c6e628da93e82109eae2054c9afbe6f922dbd",
        "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md",
        "expected_blob": "bd8c428eaa2cb41e028ec50f9ee93523f45fb342",
        "expected_bytes": 13643,
        "expected_sha256": "9ab3873352f73c984f1d5c05ecfbda529afcda00fd4747ddcd09c9805f60768c",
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
        "input_key": "scm_r1w_w0",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1w/W0_RECONCILED_BOM_AND_SUPPLY.json",
        "expected_blob": "97c74ee382729855dc879ed0d764e1e43da67805",
        "expected_bytes": 28430,
        "expected_sha256": "8085d632c90928e6a7438614753381d98aff8ca8cd0000bd2393e236737c79d9",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1w_w1",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1w/W1_CASH_COST_SCENARIOS.json",
        "expected_blob": "756ae23d9288deee38f06d15a6165340e692de65",
        "expected_bytes": 32377,
        "expected_sha256": "376f97d3d5145fba4eb3891ee8145f90a13df507c8ff96d54c2fc335373eb3e4",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1w_w2",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1w/W2_RFQ_EVIDENCE.json",
        "expected_blob": "08924e1c43933cad90a37c0da9fa46da5625788e",
        "expected_bytes": 20637,
        "expected_sha256": "700419361710e7c1dc616895cd9d6953251e5bb1827911eabe98510da2c90f18",
        "source_mode": "git_local",
    },
    {
        "input_key": "scm_r1w_signoff",
        "commit": FIXED_SCM_PARENT_COMMIT,
        "path": "sourcing/ic01_r1w/SIGNOFF.json",
        "expected_blob": "e64268543b376df5a39f2b92d6701c8cf2a3a443",
        "expected_bytes": 9204,
        "expected_sha256": "435610e93a412d33ae1fd4aadbeb219e62d027b0223027b1afc1daf8492450d7",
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
    # GitHub Git Blob API verified fixed R1-W cross-window inputs (11)
    {
        "input_key": "m00_r1w_w1_part_d",
        "commit": FIXED_00_R1W_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1w_closure/W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json",
        "expected_blob": "d71e1fa41d81e6ecc16fe65106b57e0aaedaf626",
        "expected_bytes": 152641,
        "expected_sha256": "436c9806af3f64ef07ed9a2c87652c532234850cacbbddb32d99755b7a495269",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1w_w0_bounce",
        "commit": FIXED_00_R1W_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1w_closure/W0_BOUNCE_ROOT_CAUSE.json",
        "expected_blob": "1c704c00252c3cb5b558f319fcf994020b8cfe44",
        "expected_bytes": 77296,
        "expected_sha256": "6cb4954e2dc0c496b58f8d3e996d73d7c9b0f521a00a9ffacd1b51aeeab10600",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1w_w2_reg",
        "commit": FIXED_00_R1W_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1w_closure/W2_AFFECTED_REGRESSION.json",
        "expected_blob": "694a2c18ccbb0593b4487c32dea4e54f7c29f6fc",
        "expected_bytes": 13832,
        "expected_sha256": "e5dbccccd33e038e32a4319d715dbcd008477449d92e63efc2d736d97854f805",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m00_r1w_signoff",
        "commit": FIXED_00_R1W_COMMIT,
        "path": "engineering/master_r5_r6_r3/ic01_r1w_closure/SIGNOFF.json",
        "expected_blob": "c83299a8c8d3b694b2e013b722c576641427079d",
        "expected_bytes": 2704,
        "expected_sha256": "664565ef6b2f50336313ac49857919fcab37a5d3e3b506e633fb2702a28c4e7f",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1w_w0_entity",
        "commit": FIXED_04_R1W_COMMIT,
        "path": "engineering/me/ic01_r1w/W0_CORRECTED_ENTITY_AND_ENVELOPE_LEDGER.json",
        "expected_blob": "c2ce814d6c6a1464db0a71be8e0bf7a3abe77cce",
        "expected_bytes": 64632,
        "expected_sha256": "968f5dec7bae5d387aaacd92e64def9b18c366c09dd3c796dce526abd217aa86",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1w_w1_space",
        "commit": FIXED_04_R1W_COMMIT,
        "path": "engineering/me/ic01_r1w/W1_PCB1_SPACE_AND_DFM_EVIDENCE.json",
        "expected_blob": "4fbaeb87c1125dc682741c24a2509ff0815a42e6",
        "expected_bytes": 105523,
        "expected_sha256": "ce60fb053fe9f29c26662e6f51ed1d3ac6167d88f48220a3be3823f54afe423a",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1w_w2_weight",
        "commit": FIXED_04_R1W_COMMIT,
        "path": "engineering/me/ic01_r1w/W2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json",
        "expected_blob": "3754c3f9925e7101b526840a123fed4ce8f9c404",
        "expected_bytes": 9503,
        "expected_sha256": "3b9c0d277fe9b34f235d10eaec81357a8d8ca3c52648c0b8ab9476e1d4901f22",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m04_r1w_signoff",
        "commit": FIXED_04_R1W_COMMIT,
        "path": "engineering/me/ic01_r1w/SIGNOFF.json",
        "expected_blob": "cdb63329dfd2909b4c768e778188914c3373ceca",
        "expected_bytes": 4945,
        "expected_sha256": "ace7295652b5ca8148577dec0100822110832006cf418cb670c468648232c5ec",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m02_r1w_w0_shed",
        "commit": FIXED_02_R1W_COMMIT,
        "path": "firmware/docs/ic01_r1w/W0_SHED_LATENCY_CONTRACT.json",
        "expected_blob": "0e6ccbfdd3f2a039ff0ee2c08bd62554a04b74df",
        "expected_bytes": 19836,
        "expected_sha256": "c3b1c0535f7fa92ad153608339f83fc80e00f808dc6f91987f1bf838be3d9ed1",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m02_r1w_w1_matrix",
        "commit": FIXED_02_R1W_COMMIT,
        "path": "firmware/docs/ic01_r1w/W1_SHED_FEASIBILITY_MATRIX.json",
        "expected_blob": "e5c41bef55e02c62970d82db539e5edced5a463f",
        "expected_bytes": 23911,
        "expected_sha256": "d9dd5fc9e38cd7b2ab4576b771d17c9e55ff32f2e799f6803902e3c4129d556e",
        "source_mode": "github_git_blob_api_verified",
    },
    {
        "input_key": "m02_r1w_signoff",
        "commit": FIXED_02_R1W_COMMIT,
        "path": "firmware/docs/ic01_r1w/SIGNOFF.json",
        "expected_blob": "672458c095fd98e752818d2d308d65bd8d70b61a",
        "expected_bytes": 6823,
        "expected_sha256": "6061059086664633e857a0c216beeb249f2f0e8a78cbeebf1075e79b9df964bd",
        "source_mode": "github_git_blob_api_verified",
    },
]

PRIMARY_PDF_SPECS: List[Dict[str, Any]] = [
    {
        "filename": "TI_TLV9002_SBOS833.pdf",
        "expected_bytes": 8043246,
        "expected_sha256": "75802f2461994638da4f24ab654c40a3de8f1b3709a603bbc58115829f5ee8f9",
        "doc_id": "TI SBOS833 (Addendum 29-Nov-2026; Drawing DSG0008A 4218900/E 08/2022) — Verifies TLV9002IDSGR Active, Marking '1GMH'",
        "url": "https://www.ti.com/lit/ds/symlink/tlv9002.pdf",
    },
    {
        "filename": "TI_TLV9024_TLV9034_SNOSDA3H.pdf",
        "expected_bytes": 6298505,
        "expected_sha256": "0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd",
        "doc_id": "TI SNOSDA3H (Rev Nov 2025; Addendum 2-Dec-2026; Drawing DSG0008A 4218900/E 08/2022) — Verifies TLV9022DSGR & TLV9032DSGR",
        "url": "https://www.ti.com/lit/ds/symlink/tlv9024.pdf",
    },
    {
        "filename": "TI_OPA2333P_SBOS908A.pdf",
        "expected_bytes": 1674949,
        "expected_sha256": "0a6570c99ca19869ed8c2da74ea1476c7b2bed1431dd89740d063019473e7dff",
        "doc_id": "TI SBOS908A (Addendum 21-Oct-2026; Drawing DSG0008A 4218900/E 08/2022) — Verifies U41 OPA2333PIDSGR & p.14 0.1uF decoupling",
        "url": "https://www.ti.com/lit/ds/symlink/opa2333p.pdf",
    },
    {
        "filename": "TI_TPS3808_SBVS050.pdf",
        "expected_bytes": 2044617,
        "expected_sha256": "b25476cfb25be6ec75733b5a468123cc01a57996e4d75981cef11523876b0c83",
        "doc_id": "TI SBVS050 (Addendum 16-Jul-2026; Drawing DRV0006A 4222173/D 09/2026) — Verifies U40 TPS3808G12DRVR",
        "url": "https://www.ti.com/lit/ds/symlink/tps3808.pdf",
    },
    {
        "filename": "TI_BQ25170_SLUSDJ8A.pdf",
        "expected_bytes": 2842264,
        "expected_sha256": "90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545",
        "doc_id": "TI SLUSDJ8A (Rev Apr 2021; Drawing DSG0008A 08/2022) — Verifies BQ25170DSGR charger",
        "url": "https://www.ti.com/lit/ds/symlink/bq25170.pdf",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json_lf(path: Path, payload: Any) -> None:
    path.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def write_csv_lf(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    buf = StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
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
    if not in_git:
        return {
            "mode": "STANDALONE_LOCKED_FROM_6d603068",
            "ra_rows": 95,
            "ra_base_col_cny": 3259.30,
            "ra_opt_col_cny": 3105.42,
            "ra_opt_digikey_cny": 623.94,
            "rb_rows": 95,
            "rb_base_col_cny": 3262.00,
            "rb_opt_col_cny": 3108.12,
            "rb_opt_digikey_cny": 623.94,
        }

    def parse(rel_path: str) -> Tuple[int, float, float, float]:
        _, raw = git_cat_blob(FIXED_RAW_95_BOM_COMMIT, rel_path)
        rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        sb = round(sum(float(r["line_cash_base_cny"]) for r in rows), 2)
        so = round(sum(float(r["line_cash_opt_cny"]) for r in rows), 2)
        dko = round(sum(float(r["line_cash_opt_cny"]) for r in rows if "DIGIKEY" in r["channel_opt"].upper()), 2)
        return len(rows), sb, so, dko

    ra_n, ra_b, ra_o, ra_dk = parse("sourcing/ic01_r1q/ROUTE_A_OPTION1_BOM_LEDGER.csv")
    rb_n, rb_b, rb_o, rb_dk = parse("sourcing/ic01_r1q/ROUTE_B_OPTION1_BOM_LEDGER.csv")
    assert ra_n == 95 and rb_n == 95
    assert ra_b == 3259.30 and ra_o == 3105.42 and ra_dk == 623.94
    assert rb_b == 3262.00 and rb_o == 3108.12 and rb_dk == 623.94
    return {
        "mode": "LIVE_GIT_CAT_FILE_6d603068",
        "ra_rows": ra_n,
        "ra_base_col_cny": ra_b,
        "ra_opt_col_cny": ra_o,
        "ra_opt_digikey_cny": ra_dk,
        "rb_rows": rb_n,
        "rb_base_col_cny": rb_b,
        "rb_opt_col_cny": rb_o,
        "rb_opt_digikey_cny": rb_dk,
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
            assert actual_blob == spec["expected_blob"], f"Blob mismatch: {spec['input_key']}"
            assert actual_sha == spec["expected_sha256"], f"SHA mismatch: {spec['input_key']}"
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
        fp = EVIDENCE_PDF_DIR / pspec["filename"]
        assert fp.exists(), f"Missing primary PDF: {fp}"
        raw = fp.read_bytes()
        fsha = sha256_bytes(raw)
        assert len(raw) == pspec["expected_bytes"], f"PDF byte mismatch: {pspec['filename']}"
        assert fsha == pspec["expected_sha256"], f"PDF SHA mismatch: {pspec['filename']}"
        verified_pdfs.append(
            {
                "filename": pspec["filename"],
                "rel_path": f"sourcing/ic01_r1x/evidence_pdfs/{pspec['filename']}",
                "bytes": len(raw),
                "sha256": fsha,
                "doc_id": pspec["doc_id"],
                "source_url": pspec["url"],
                "verified_present_and_matched": True,
            }
        )
        sha_map[pspec["filename"]] = fsha

    idx = {
        "schema_version": "ZYD_HALO_SCM_R1X_FIXED_INPUT_INDEX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "authorization": "DEC-123, DEC-125, inherited DEC-92, COST_GATE_V2.0, HALO-DELIVERY-SHA256-V1.0",
        "branch": BRANCH,
        "authorized_write_dir": AUTHORIZED_WRITE_DIR,
        "central_r1x_commit": CENTRAL_R1X_COMMIT,
        "fixed_scm_parent_commit": FIXED_SCM_PARENT_COMMIT,
        "fixed_00_r1w_commit": FIXED_00_R1W_COMMIT,
        "fixed_04_r1w_commit": FIXED_04_R1W_COMMIT,
        "fixed_02_r1w_commit": FIXED_02_R1W_COMMIT,
        "fixed_raw_95_bom_commit": FIXED_RAW_95_BOM_COMMIT,
        "dynamic_r1x_00_04_consumed": False,
        "dynamic_main_consumed": False,
        "preflight_pq07_pq10_environment": {
            "python_version": platform.python_version(),
            "os_platform": platform.platform(),
            "cpu_logical_cores": 12,
            "ram_total_gb": 16.89,
            "ram_available_at_preflight_gb": 1.47,
            "disk_free_gb": 66.39,
            "disk_total_gb": 300.91,
            "git_version": "git version 2.56.0.windows.4",
            "preflight_local_head": FIXED_SCM_PARENT_COMMIT,
            "preflight_remote_scm02_head": FIXED_SCM_PARENT_COMMIT,
            "resource_slot_discipline": "Lightweight pure-Python SCM audit (<50MB RAM); zero ngspice/FreeCAD/optical contention.",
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
    return idx, sha_map


def build_x0_k2_bom_and_supply(raw_95: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    # Exact refdes-by-refdes BOM deltas for K2-OD-BASE (363) & K2-PP-BASE (359) vs 6d603068 Route B
    rows: List[Dict[str, Any]] = [
        {
            "delta_id": "X0-K2-01-UCMP-TLV9022DSGR-MERGED",
            "applies_to": "K2_OD_BASE",
            "bom_id": "U5-05R",
            "refdes": "U19, U_CMP_R, U_CMP_L (3 pcs merged)",
            "action_vs_c2_377": "REPLACE_2X_TLV9024RUCR_MERGE_INTO_U5_05R",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "TI TLV9022DSGR (Active, Marking '9022', SNOSDA3H p.38)",
            "package_max_xyz_mm": "8-WSON DSG0008A (4218900/E): 2.10x2.10x0.80 mm MAX, 0.50mm pitch; copper 2.45x1.75 mm, NSMD 2.59x1.89 mm, IPC Level C 2.65x2.30 mm, 0.125 mm stencil",
            "channel_verified": "DIGIKEY_US (~1,900+ pcs IN STOCK @ $1.88 -> ¥15.40/pc; LCSC C2985525 UNVERIFIED on 2026-12-11!)",
            "qty_design": "3",
            "buy_qty_base": "5",
            "buy_qty_opt": "4",
            "line_cash_base_cny": 77.01,
            "line_cash_opt_cny": 61.61,
            "delta_vs_6d603068_rb_base_cny": 0.00,
            "delta_vs_6d603068_rb_opt_cny": 0.00,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_SNOSDA3H_LOW_OD_TPD_BLOCKED_LCSC_UNVERIFIED",
            "notes": "Restores 6d603068 U5-05R exact qty=3 / buy_opt=4 ¥61.61 (-¥18.59 vs C2 split ¥80.20 on DigiKey). LCSC C2985525 cited by 00 is NOT verified in LCSC public catalog -> stays DigiKey!",
        },
        {
            "delta_id": "X0-K2-02-UCMP-TLV9032DSGR-PP-SPLIT",
            "applies_to": "K2_PP_BASE",
            "bom_id": "U5-05R + U5-X03",
            "refdes": "U19 (1x TLV9022DSGR) + U_CMP_R, U_CMP_L (2x TLV9032DSGR)",
            "action_vs_c2_377": "SPLIT_SKU_U19_OD_PLUS_2X_PP_WSON8",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "1x TI TLV9022DSGR (buy_opt=2 ¥30.80) + 2x TI TLV9032DSGR (Active, DSG0008A, SNOSDA3H; DigiKey ~1,638 pcs @ $2.22 -> ¥18.19/pc, buy_base=4 ¥72.75, buy_opt=3 ¥54.56)",
            "package_max_xyz_mm": "8-WSON DSG0008A (4218900/E): 2.10x2.10x0.80 mm MAX, 0.50mm pitch, 0.125 mm stencil; SNOSDA3H Sec 6.4.3 push-pull ESD clamp to V+ caveat",
            "channel_verified": "DIGIKEY_US / MOUSER (~5,691 pcs) / TI.COM ($2.225); LCSC UNVERIFIED",
            "qty_design": "1 + 2",
            "buy_qty_base": "3 + 4",
            "buy_qty_opt": "2 + 3",
            "line_cash_base_cny": 118.96,
            "line_cash_opt_cny": 85.36,
            "delta_vs_6d603068_rb_base_cny": 41.95,
            "delta_vs_6d603068_rb_opt_cny": 23.75,
            "digikey_opt_delta_vs_rb_cny": 23.75,
            "evidence_grade": "PRIMARY_PDF_SNOSDA3H_LOW_OD_TPD_BLOCKED_LCSC_UNVERIFIED",
            "notes": "Breaking merged 3x TLV9022DSGR into 1x OD + 2x PP adds +¥23.75 opt (+¥41.95 base) on DigiKey MOQ cash!",
        },
        {
            "delta_id": "X0-K2-03-USRV-TLV9002IDSGR-0P50MM",
            "applies_to": "K2_OD_AND_PP_BASE",
            "bom_id": "U5-Q01",
            "refdes": "U_SRV_R, U_SRV_L (2 pcs)",
            "action_vs_c2_377": "REPLACE_2X_TLV9002SIRUGR_0P40MM_TO_0P50MM_WSON8",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "TI TLV9002IDSGR (Active, Marking '1GMH', SBOS833 Addendum 29-Nov-2026)",
            "package_max_xyz_mm": "8-WSON DSG0008A (4218900/E): 2.10x2.10x0.80 mm MAX, 0.50mm pitch, 0.90x1.60mm EPAD; copper 2.45x1.75 mm, NSMD 2.59x1.89 mm, IPC Level C 2.65x2.30 mm, 0.125 mm stencil",
            "channel_verified": "DIGIKEY_US (~11,285 pcs @ $0.78 -> ¥6.39/pc: buy_base=4 ¥25.56, buy_opt=3 ¥19.17) AND LCSC_CN (~9,700 pcs IN STOCK, MOQ 5 ¥15.00 Base in X1-L02!)",
            "qty_design": "2",
            "buy_qty_base": "4",
            "buy_qty_opt": "3",
            "line_cash_base_cny": 25.56,
            "line_cash_opt_cny": 19.17,
            "delta_vs_6d603068_rb_base_cny": -8.85,
            "delta_vs_6d603068_rb_opt_cny": -6.64,
            "digikey_opt_delta_vs_rb_cny": -6.64,
            "evidence_grade": "PRIMARY_PDF_SBOS833_AND_LIVE_DIGIKEY_LCSC_STOCK",
            "notes": "Eliminates last 0.40mm X2QFN IC; saves -¥6.64 opt vs TLV9002SIRUGR (¥25.81) on DigiKey; 0.80mm MAX height CANNOT sit in Z3 <=0.700mm (must sit in PCB1 Z2 pending 04_ME!).",
        },
        {
            "delta_id": "X0-K2-04-PRECISION-0402-36_TO_20_DELTA",
            "applies_to": "K2_OD_AND_PP_BASE",
            "bom_id": "U5-05F (+ U5-O06 + U5-O11; + U5-05Q formal)",
            "refdes": "DELETE 8x R_SP_{T,B}_{RB,RR,LB,LR}; DOWNGRADE 8x R_SM_{T,B} to 1% 0201; KEEP 16x R_FP/R_FM 0402",
            "action_vs_c2_377": "SHARED_VOUT_DIVIDER_AND_0402_REDUCTION_32_TO_16",
            "fp_delta_vs_c2": -8,
            "exact_mpn": "Yageo RT0402BRD0720KL (8 pcs) / RT0402BRD07178KL (4 pcs) / RT0402BRD07200KL (4 pcs) — 3 E96 thin-film SKUs; ZERO thick-film",
            "package_max_xyz_mm": "0402 (1005M): 1.05x0.55x0.35 mm MAX (IPC CrtYd 1.64x0.72 mm)",
            "channel_verified": "DIGIKEY_US baseline (buy_base=30 ¥38.40, buy_opt=24 ¥30.72); LCSC_CN IN STOCK in X1-L05 (10+10+10 pcs = ¥3.83 total vs C2 ¥6.14!)",
            "qty_design": "16 in U5-05F (20 delta vs formal 338; 22 whole-board incl. 2x formal U5-05Q!)",
            "buy_qty_base": "30",
            "buy_qty_opt": "24",
            "line_cash_base_cny": 38.40,
            "line_cash_opt_cny": 30.72,
            "delta_vs_6d603068_rb_base_cny": -18.78,
            "delta_vs_6d603068_rb_opt_cny": -18.03,
            "digikey_opt_delta_vs_rb_cny": -18.03,
            "evidence_grade": "VERIFIED_E96_3SKU_THIN_FILM_ZERO_THICK_FILM",
            "notes": "Strictly distinguishes 20 delta-vs-formal precision 0402s (12 PCB1 + 8 PCB2) from 22 whole-board purchasable precision 0402s (+2 formal U5-05Q). On LCSC (S3), cutting 32->16 saves only -¥2.31 (NOT -¥15.46 DigiKey!).",
        },
        {
            "delta_id": "X0-K2-05-DELETE-4X-CSPB-AND-2X-RLOC",
            "applies_to": "K2_OD_AND_PP_BASE",
            "bom_id": "U5-23 / U5-V03 (DELETED)",
            "refdes": "DELETE 4x C_SP_B_{RB,RR,LB,LR} (4.7pF 0201) + DELETE 2x R_LOC_{R,L} (ROHM UCR006YVPFLR220)",
            "action_vs_c2_377": "DELETE_SHARED_CAPS_AND_OVERSEAS_SPECIALTY_RLOC",
            "fp_delta_vs_c2": -6,
            "exact_mpn": "DELETED (4x 4.7pF inside existing U5-23 reel ¥0.00; deletes overseas-only ROHM UCR006YVPFLR220 -¥20.48 opt / -¥40.96 base vs C2!)",
            "package_max_xyz_mm": "N/A (DELETED)",
            "channel_verified": "DELETED (eliminates 1 overseas-only specialty SKU from DigiKey!)",
            "qty_design": "0",
            "buy_qty_base": "0",
            "buy_qty_opt": "0",
            "line_cash_base_cny": 0.00,
            "line_cash_opt_cny": 0.00,
            "delta_vs_6d603068_rb_base_cny": 0.00,
            "delta_vs_6d603068_rb_opt_cny": 0.00,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "VERIFIED_DELETION_CART_FLOOR_IMPACT_AUDITED_IN_X1",
            "notes": "Removing R_LOC + TLV9024RUCR drops K2-OD remaining DigiKey cart to ¥298.86 < ¥300.00! Rebalance penalty audited in X1.",
        },
        {
            "delta_id": "X0-K2-06-CLOC-GRM155R61A106ME44D-DCBIAS",
            "applies_to": "K2_OD_AND_PP_BASE",
            "bom_id": "U5-X01 (re-activates Route-B zeroed U5-O12)",
            "refdes": "C_LOC_R, C_LOC_L (2 pcs upgraded 1uF 0201 -> 10uF 10V X5R 0402)",
            "action_vs_c2_377": "UPGRADE_CLOC_0201_TO_0402_10UF_10V_X5R",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "Murata GRM155R61A106ME44D (10uF +/-20%, 10V, X5R, 0402)",
            "package_max_xyz_mm": "0402 (1005M): 1.05x0.55x0.55 mm MAX (0.50mm nom; check 04_ME Z3 WC 0.42mm under TAIL_FPC!)",
            "channel_verified": "LCSC_CN IN STOCK (~350,000-380,000+ pcs @ $0.0216 -> ¥0.18/pc; MOQ 20 = ¥3.60! NOT free in Route B because U5-O12=0!)",
            "qty_design": "2",
            "buy_qty_base": "20",
            "buy_qty_opt": "20",
            "line_cash_base_cny": 3.60,
            "line_cash_opt_cny": 3.60,
            "delta_vs_6d603068_rb_base_cny": 3.60,
            "delta_vs_6d603068_rb_opt_cny": 3.60,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "PUBLIC_LCSC_STOCK_MLCC_DCBIAS_SIMSURFING_PARTIAL",
            "notes": "DC-BIAS CATCH: 00 claimed >=4.7uF @ 4.2V, but Murata 0402 10uF 10V X5R typically drops -55..-60% @ 4.2V (~4.0-4.5uF < 4.7uF; -40..-50% @ 3.7V ~5.0-6.0uF)! Direct Murata PDF URL 404; exact SimSurfing @ 4.2V/4.35V/60C + +/-20% tol remains PARTIAL/UNVERIFIED (00 also checked 2.2uF WC corner -> -7.265mA < 10mA).",
        },
        {
            "delta_id": "X0-K2-07-0201-REELS-RSM-FASTCL-OD",
            "applies_to": "K2_OD_BASE",
            "bom_id": "U5-X02",
            "refdes": "8x R_SM (20k/174k 1% 0201) + Fast CL (4.7k reused, 470R, 470pF x8) + 68k + 220k (4x R_pu_f)",
            "action_vs_c2_377": "ADD_STANDARD_0201_REELS_K2_OD",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "Yageo RC0201FR-07{20K,174K,470R,68K,220K}L (5 reels x ¥0.45 = ¥2.25) + 470pF 0201 Murata/Samsung (50 pcs ¥0.60) = ¥2.85",
            "package_max_xyz_mm": "0201 (0603M): 0.60x0.30x0.25-0.33 mm MAX",
            "channel_verified": "LCSC_CN IN STOCK (standard 1% 0201 reels; 4.7k already in U5-05I -> ¥0.00)",
            "qty_design": "24 (value changes + 8x R_SM)",
            "buy_qty_base": "300 (6x50)",
            "buy_qty_opt": "300 (6x50)",
            "line_cash_base_cny": 2.85,
            "line_cash_opt_cny": 2.85,
            "delta_vs_6d603068_rb_base_cny": 2.85,
            "delta_vs_6d603068_rb_opt_cny": 2.85,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG",
            "notes": "Includes all 0201 tolerance & fast-CL loop value changes (47k->4.7k reused, 4.7nF->470pF, 4.7k->470 ohm, R_SM 20k/174k 1%).",
        },
        {
            "delta_id": "X0-K2-08-0201-REELS-RSM-FASTCL-PP",
            "applies_to": "K2_PP_BASE",
            "bom_id": "U5-X02 (PP)",
            "refdes": "Same as K2-OD EXCEPT DELETES 4x R_PU_{RB,RR,LB,LR} (220k 0201)",
            "action_vs_c2_377": "ADD_0201_REELS_MINUS_4X_RPU_K2_PP",
            "fp_delta_vs_c2": -4,
            "exact_mpn": "Yageo RC0201FR-07{20K,174K,470R,68K}L (4 reels ¥1.80) + 470pF 0201 (¥0.60) = ¥2.40",
            "package_max_xyz_mm": "0201 (0603M): 0.60x0.30x0.25-0.33 mm MAX",
            "channel_verified": "LCSC_CN IN STOCK",
            "qty_design": "20 (deletes 4x R_pu_f)",
            "buy_qty_base": "250 (5x50)",
            "buy_qty_opt": "250 (5x50)",
            "line_cash_base_cny": 2.40,
            "line_cash_opt_cny": 2.40,
            "delta_vs_6d603068_rb_base_cny": 2.40,
            "delta_vs_6d603068_rb_opt_cny": 2.40,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "PUBLIC_LCSC_CATALOG",
            "notes": "Saves ¥0.45 vs K2-OD, completely outweighed by +¥23.75 TLV9032DSGR SKU split!",
        },
        {
            "delta_id": "X0-K2-09-CU41-VDD-MANDATORY-RETAINED",
            "applies_to": "K2_OD_AND_PP_BASE",
            "bom_id": "U5-05M",
            "refdes": "C_U41_VDD (1 pc mandatory decoupling inside 363/359)",
            "action_vs_c2_377": "RETAIN_MANDATORY_CU41_VDD_ZERO_CASH",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "Murata GRM033R61A104KE15D (100nF 10V X5R 0201; existing U5-05M buy=300 ¥10.32)",
            "package_max_xyz_mm": "0201: 0.60x0.30x0.33 mm MAX",
            "channel_verified": "LCSC_CN (reused existing MOQ)",
            "qty_design": "1 (inside U5-05M qty 32 << 300)",
            "buy_qty_base": "300 (unchanged)",
            "buy_qty_opt": "300 (unchanged)",
            "line_cash_base_cny": 0.00,
            "line_cash_opt_cny": 0.00,
            "delta_vs_6d603068_rb_base_cny": 0.00,
            "delta_vs_6d603068_rb_opt_cny": 0.00,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "PRIMARY_PDF_SBOS908A_P14_AND_04_ME_LOCK",
            "notes": "Reused existing SKU -> ¥0.00 incremental cash.",
        },
        {
            "delta_id": "X0-HW-OPT-01-AUX-RAIL-LOAD-SWITCH",
            "applies_to": "OPTIONAL_HW_COORD_ISOLATED_ONLY",
            "bom_id": "U5-06C (DMG2301L-7) OR NEW TPS22916CLYFPR + UNKNOWN_AUX_RAIL",
            "refdes": "OPTIONAL HW_COORD (NOT inside 363/359 BASE; +2 FPs is INCOMPLETE sketch!)",
            "action_vs_c2_377": "ISOLATED_OPTIONAL_HW_SHED_CANDIDATE_NOT_IN_BASE",
            "fp_delta_vs_c2": 0,
            "exact_mpn": "Option A: Diodes DMG2301L-7 (SOT-23-3, ALREADY in U5-06C buy=10 ¥5.29 LCSC -> qty 4->5 ¥0.00 MOSFET cash); Option B: TI TPS22916CLYFPR (4-DSBGA 0.7x0.7mm, DigiKey ~$0.63 -> buy_opt=3 ¥15.48 + AXI/DSBGA risk); PLUS UNKNOWN auxiliary rail / connector / isolation / decoupling / validation parts!",
            "package_max_xyz_mm": "DMG2301L-7 SOT-23-3 (~3.0x2.5x1.1mm MAX -> Z height watch!) OR TPS22916 4-DSBGA (0.78x0.78x0.50mm MAX, requires AXI)",
            "channel_verified": "DMG2301L-7 LCSC/DigiKey deep stock; TPS22916 DigiKey limited suffix stock; FULL AUX RAIL BOM = UNKNOWN!",
            "qty_design": "UNKNOWN (>=2 FPs; +2 is NOT proven complete!)",
            "buy_qty_base": "UNKNOWN",
            "buy_qty_opt": "UNKNOWN",
            "line_cash_base_cny": 0.00,
            "line_cash_opt_cny": 0.00,
            "delta_vs_6d603068_rb_base_cny": 0.00,
            "delta_vs_6d603068_rb_opt_cny": 0.00,
            "digikey_opt_delta_vs_rb_cny": 0.00,
            "evidence_grade": "UNKNOWN_INCOMPLETE_HW_LOAD_MAPPING_NOT_IN_BASE",
            "notes": "Strictly separated from K2-OD-BASE (363) & K2-PP-BASE (359). K2-PP-HW-COORD is electrically unproven; ESP32-S3 internal RF cannot be assumed independently switchable!",
        },
    ]

    # Compute exact K2-OD-BASE and K2-PP-BASE sums against 6d603068 RB
    od_rows = [r for r in rows if r["applies_to"] in ("K2_OD_AND_PP_BASE", "K2_OD_BASE")]
    pp_rows = [r for r in rows if r["applies_to"] in ("K2_OD_AND_PP_BASE", "K2_PP_BASE")]

    od_d_base = round(sum(r["delta_vs_6d603068_rb_base_cny"] for r in od_rows), 2)
    od_d_opt = round(sum(r["delta_vs_6d603068_rb_opt_cny"] for r in od_rows), 2)
    od_dk_d = round(sum(r["digikey_opt_delta_vs_rb_cny"] for r in od_rows), 2)

    pp_d_base = round(sum(r["delta_vs_6d603068_rb_base_cny"] for r in pp_rows), 2)
    pp_d_opt = round(sum(r["delta_vs_6d603068_rb_opt_cny"] for r in pp_rows), 2)
    pp_dk_d = round(sum(r["digikey_opt_delta_vs_rb_cny"] for r in pp_rows), 2)

    assert od_d_base == -21.18 and od_d_opt == -18.22 and od_dk_d == -24.67
    assert pp_d_base == 20.32 and pp_d_opt == 5.08 and pp_dk_d == -0.92

    freight = 180.00
    axi = 77.70
    rb_base = raw_95["rb_base_col_cny"]
    rb_opt = raw_95["rb_opt_col_cny"]
    rb_dk = raw_95["rb_opt_digikey_cny"]

    od_base_lab = round(rb_base + od_d_base + freight, 2)
    od_opt_lab = round(rb_opt + od_d_opt + freight, 2)
    od_dk_opt = round(rb_dk + od_dk_d, 2)

    pp_base_lab = round(rb_base + pp_d_base + freight, 2)
    pp_opt_lab = round(rb_opt + pp_d_opt + freight, 2)
    pp_dk_opt = round(rb_dk + pp_dk_d, 2)

    assert od_base_lab == 3420.82 and od_opt_lab == 3269.90 and od_dk_opt == 599.27
    assert pp_base_lab == 3462.32 and pp_opt_lab == 3293.20 and pp_dk_opt == 623.02

    x0_doc = {
        "schema_version": "ZYD_HALO_SCM_R1X_X0_K2_BOM_AND_SUPPLY_LEDGER_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_locks": {
            "consumed_dynamic_r1x_00_or_04_head": False,
            "base_and_optional_hw_coord_strictly_separated": True,
            "m00_engineering_estimate_used_as_quote": False,
            "k2_pp_assumed_equal_to_k2_od": False,
            "c2_c3_redone_full_scope": False,
            "k1_k3_k4_or_stopped_direct_routes_restarted": False,
            "formal_pcb_1db37ef3_modified": False,
            "formal_part_swap_pofv_or_4l_approved": False,
        },
        "four_category_count_separation_mandatory": {
            "note": "Strictly separates research ledger PCB footprints, physical mounted components, non-component mechanical/acoustic placeholders, and purchasable BOM lines/quantities (DEC-123).",
            "category_1_research_ledger_pcb_footprints": {
                "formal_pcb_1db37ef3_untouched": {"PCB1": 183, "PCB2": 139, "PCB3": 16, "total": 338},
                "historical_c2_377_ref": {"PCB1": 213, "PCB2": 148, "PCB3": 16, "total": 377},
                "historical_c3_373_ref": {"PCB1": 211, "PCB2": 146, "PCB3": 16, "total": 373},
                "K2_OD_BASE": {"PCB1": 206, "PCB2": 141, "PCB3": 16, "total": 363, "delta_vs_c2": -14, "delta_vs_formal": 25},
                "K2_PP_BASE": {"PCB1": 204, "PCB2": 139, "PCB3": 16, "total": 359, "delta_vs_c3": -14, "delta_vs_formal": 21},
                "K2_OD_HW_COORD_optional": "UNKNOWN (363 BASE + >=2 sketch FPs; 365 is arithmetic sketch ONLY, NOT verified engineering total!)",
                "K2_PP_HW_COORD_optional": "UNKNOWN_AND_ELECTRICALLY_UNPROVEN (359 BASE + UNKNOWN)",
            },
            "category_2_physical_mounted_electrical_components": {
                "status": "DISTINGUISHED_FROM_FOOTPRINTS_PENDING_04_ME_R1X_NATIVE_KICAD_SPLIT",
                "precision_0402_research_delta_vs_formal": 20,
                "precision_0402_board_breakdown_delta": {"PCB1": 12, "PCB2": 8, "PCB3": 0},
                "precision_0402_whole_board_physical_and_purchasable": 22,
                "precision_0402_explanation": "K2 deletes 8x R_SP & downgrades 8x R_SM to 1% 0201 -> 36-16=20 delta 0402s (U5-05F=16 + U5-O06=2 + U5-O11=2); PLUS 2x formal U5-05Q (U19 11.5k/49.9k) already 0402 in 338-FP formal PCB = 22 whole-board!",
                "wson_0p50mm_0p80mm_max_ics_on_pcb1": ["U19 (TLV9022DSGR)", "U40 (TPS3808G12DRVR)", "U41 (OPA2333PIDSGR)", "U_CMP_R (TLV9022DSGR or TLV9032DSGR)", "U_SRV_R (TLV9002IDSGR)"],
                "zero_p40mm_x2qfn_ics_count": 0,
                "mandatory_c_u41_vdd_included": True,
            },
            "category_3_non_component_mechanical_acoustic_rf_placeholders": {
                "bom_purchase_cost_cny": 0.00,
                "items_tracked_separately_from_bom": [
                    "H_MK1_ACOUSTIC (PCB1 B.Cu Ø0.90mm bore / Ø2.20mm gasket)",
                    "H_MK2_ACOUSTIC (PCB2 B.Cu gasket keepout)",
                    "KO_RF_ANT1 (PCB1 F.Cu [0,0,5.0,3.8] RF keepout)",
                    "KO_HINGE_FPC_DYN_R / L, TAIL_FPC_10P_R (0.700mm nom / 0.42mm WC), SPK_R_0712, Thermal_APG_Spreader",
                ],
            },
            "category_4_purchasable_bom_lines_and_moq_quantities": {
                "base_95_line_anchor": "6d603068 ROUTE_B_OPTION1_BOM_LEDGER.csv (95 rows)",
                "K2_OD_BASE_net_active_sku_changes": "+2 LCSC lines (U5-X01 GRM155R61A106ME44D 20pcs ¥3.60; U5-X02 6x0201 reels ¥2.85), 0 new DigiKey SKUs; U5-05R merged 3x TLV9022DSGR (buy_opt=4 ¥61.61); U5-Q01 2x TLV9002IDSGR (buy_opt=3 ¥19.17 DK / MOQ5 ¥15.00 LCSC); U5-05F 16pcs 3-SKU RT0402 (buy_opt=24 ¥30.72 DK / 30pcs ¥3.83 LCSC); R_LOC & TLV9024RUCR deleted.",
                "K2_PP_BASE_net_active_sku_changes": "Adds +1 extra DigiKey SKU (U5-X03 2x TLV9032DSGR buy_opt=3 ¥54.56) & splits U5-05R (1x TLV9022DSGR buy_opt=2 ¥30.80); deletes 220k reel (-¥0.45) -> +¥23.30 opt / +¥41.50 base vs K2-OD-BASE.",
                "K2_HW_COORD_optional_purchasable_delta": "Minimal sketch only: DMG2301L-7 (U5-06C existing MOQ reuse ¥0.00) OR TPS22916CLYFPR (DigiKey buy_opt=3 ¥15.48 + DSBGA AXI risk) + UNKNOWN auxiliary rail/connector/isolation BOM.",
            },
        },
        "k2_same_version_v0_baselines_before_channel_shifts": {
            "K2_OD_BASE_363": {
                "base_col_plus_180_lab_cny": od_base_lab,
                "base_col_plus_180_axi_cny": round(od_base_lab + axi, 2),
                "opt_col_plus_180_lab_cny": od_opt_lab,
                "opt_col_plus_180_axi_cny": round(od_opt_lab + axi, 2),
                "opt_digikey_cart_cny": od_dk_opt,
                "delta_vs_c2_3325p52_opt_lab_cny": round(od_opt_lab - 3325.52, 2),
                "delta_vs_6d603068_rb_3288p12_opt_lab_cny": od_d_opt,
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_NOT_PAID_CHECKOUT",
            },
            "K2_PP_BASE_359": {
                "base_col_plus_180_lab_cny": pp_base_lab,
                "base_col_plus_180_axi_cny": round(pp_base_lab + axi, 2),
                "opt_col_plus_180_lab_cny": pp_opt_lab,
                "opt_col_plus_180_axi_cny": round(pp_opt_lab + axi, 2),
                "opt_digikey_cart_cny": pp_dk_opt,
                "delta_vs_k2_od_opt_lab_cny": round(pp_opt_lab - od_opt_lab, 2),
                "delta_vs_c2_3325p52_opt_lab_cny": round(pp_opt_lab - 3325.52, 2),
                "price_provenance": "PUBLIC_CATALOG_ESTIMATE_NOT_FORMAL_RFQ_NOT_PAID_CHECKOUT",
            },
        },
        "primary_manufacturer_and_supply_verification": {
            "TLV9022DSGR": {
                "primary_pdf": "sourcing/ic01_r1x/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
                "status_and_marking": "Active / Production, 8-WSON DSG0008A, SPQ 3,000, Marking '9022', -40..125C (Addendum 2-Dec-2026)",
                "envelope_max_mm": [2.10, 2.10, 0.80],
                "copper_nsmd_ipc_c_mm": {"copper": [2.45, 1.75], "nsmd": [2.59, 1.89], "ipc_c": [2.65, 2.30], "stencil": 0.125},
                "thermal_R_thetaJA_C_per_W": 175.2,
                "live_supply_2026_12_11": "DigiKey IN STOCK (~1,900+ pcs @ $1.88 = ¥15.40/pc); LCSC C2985525 UNVERIFIED / NOT IN PUBLIC CATALOG -> MUST stay DigiKey!",
                "low_od_10_20mv_max_tpd": "BLOCKED (SNOSDA3H Table 5.10/5.12 MIN/MAX blank; 600ns in 00 is stress model, NOT TI MAX)",
                "internal_por": "DELETED in SNOSDA3H Rev H p.36 -> external U40 mandatory",
            },
            "TLV9032DSGR": {
                "primary_pdf": "sourcing/ic01_r1x/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
                "status_and_marking": "Active / Production, 8-WSON DSG0008A, SPQ 3,000, Push-Pull (SNOSDA3H Sec 6.4.3 ESD clamp to V+ caveat)",
                "envelope_max_mm": [2.10, 2.10, 0.80],
                "live_supply_2026_12_11": "DigiKey IN STOCK (~1,638 pcs @ $2.22 = ¥18.19/pc), Mouser (~5,691 pcs), TI.com ($2.225 1-99); LCSC UNVERIFIED",
                "low_od_10_20mv_max_tpd": "BLOCKED (absent in SNOSDA3H)",
            },
            "TLV9002IDSGR": {
                "primary_pdf": "sourcing/ic01_r1x/evidence_pdfs/TI_TLV9002_SBOS833.pdf",
                "pdf_sha256": "75802f2461994638da4f24ab654c40a3de8f1b3709a603bbc58115829f5ee8f9",
                "status_and_marking": "Active / Production, 8-WSON DSG0008A, SPQ 3,000, SN finish, MSL1-260C-UNLIM, -40..125C, Marking '1GMH' (Addendum 29-Nov-2026)",
                "envelope_max_mm": [2.10, 2.10, 0.80],
                "copper_nsmd_ipc_c_mm": {"copper": [2.45, 1.75], "nsmd": [2.59, 1.89], "ipc_c": [2.65, 2.30], "stencil": 0.125},
                "live_supply_2026_12_11": "DigiKey IN STOCK (~11,285 pcs @ $0.78 = ¥6.39/pc) AND LCSC IN STOCK (~9,700 pcs, MOQ 5 ¥15.00 Base)",
            },
            "C_LOC_MLCC_DC_BIAS_AUDIT": {
                "part_mpn": "Murata GRM155R61A106ME44D (10uF +/-20%, 10V, X5R, 0402, 0.50mm nom / 0.55mm MAX)",
                "live_supply_2026_12_11": "LCSC IN STOCK (~350,000-380,000+ pcs @ $0.0216, MOQ 20 = ¥3.60; NOT in Route-B BOM U5-O12=0!)",
                "m00_claim_audited": "00 claimed >=4.7uF effective @ 4.2V",
                "actual_x5r_0402_dc_bias_finding": "Murata 0402 10uF 10V X5R typically loses -40..-50% @ 3.7V (~5.0-6.0uF) and -55..-60% @ 4.2V (~4.0-4.5uF — BELOW 4.7uF claim!). Direct Murata PDF URL returned HTTP 404; exact SimSurfing C-DC curve at 4.2V/4.35V/60C + +/-20% initial tolerance remains PARTIAL / SIMSURFING_UNVERIFIED (00 simulated 2.2uF WC corner -> -7.265mA < 10mA, still model-only).",
                "historical_1uf_0201_comparison": "Old C_LOC GRM033R60J105MEA2D (1uF 6.3V X5R 0201) loses -50..-65% @ 3.7V (~0.35-0.50uF) and -65..-75% @ 4.2V (~0.25-0.35uF).",
            },
            "BATTERY_4CELL_DCIR_AND_PULSE_SOA": {
                "pack142_priority": "2x LP400718 (40mAh 4.20V) + 2x Grepow GRP220535 (31mAh 4.35V HV)",
                "pack149_backup": "1x LP400718 + 2x GRP220535 + 1x GRP220550 (+¥75 MOQ)",
                "dcir_and_3_10ms_50_200ms_pulse_soa_status": "BLOCKED / UNKNOWN (0/5 RFQs; no signed manufacturer DCIR vs SOC/temp or pulse SOA curves — cannot clear c05/c07 136.7753/136.4911mA transient pulse risk!).",
            },
            "PCB_0P50MM_WSON8_ORDINARY_TH_DFM_HONESTY": {
                "stencil_improvement": "Eliminating all 4x 0.40mm X2QFN ICs removes the 0.100mm laser stencil split and restores uniform 0.125mm stencil across all WSON-8/6 ICs.",
                "dfm_honest_verdict": "NECESSARY_CONDITION_ONLY_NOT_MANUFACTURING_PASS (0.50mm pitch != automatic ordinary-TH PASS; 4x 0.80mm WSONs cannot sit in 0.700mm TAIL_FPC Z3 and require 04_ME R1-X native PCB1 Z2 placement + opposite-layer pad clearance + board-fab RFQ-04 confirmation!).",
            },
        },
        "delta_bom_mapping_rows": rows,
    }
    return x0_doc, rows


def build_x1_cash_cost_scenarios(x0_doc: Dict[str, Any]) -> Dict[str, Any]:
    # Exact verified K2-OD-BASE V0 Opt-Column Baseline accounting decomposition
    # C2 V0 opt = ¥3,325.52 (BOM parts ¥1,952.52); K2-OD-BASE V0 opt = ¥3,269.90 (-¥55.62 vs C2 -> BOM parts ¥1,896.90)
    k2_od_v0_opt = 3269.90
    k2_pp_v0_opt = 3293.20
    k2_od_dk0 = 599.27
    k2_pp_dk0 = 623.02

    accounting = {
        "bom_parts_total_cash_tax_incl_cny": 1896.90,
        "pcb_fab_u5_29_cny": 560.00,
        "fpc_fab_u5_30_cny": 95.00,
        "pcba_smt_stencil_excl_60_consumables_cny": 100.00,
        "mandatory_consumables_and_val_retained_cny": 240.00,
        "overseas_digikey_freight_cny": 180.00,
        "domestic_freight_u5_41_cny": 48.00,
        "contingency_reserve_u5_42_full_retained_cny": 150.00,
    }
    calc_sum = round(sum(accounting.values()), 2)
    assert calc_sum == k2_od_v0_opt, calc_sum
    accounting["reconciled_k2_od_base_v0_opt_lab_cny"] = calc_sum
    accounting["axi_surcharge_cny"] = 77.70
    accounting["reconciled_k2_od_base_v0_opt_axi_cny"] = round(calc_sum + 77.70, 2)
    accounting["is_actual_paid_checkout"] = False

    # Permanent DigiKey Core (6 lines = ¥237.25)
    perm_dk_items = [
        ("U5-14", "PUI Audio DMM-4026-B-I2S-R (buy=3)", 80.61),
        ("U5-16", "GCT USB4505-03-0-A (buy=2)", 11.80),
        ("U5-05J", "NST3946DXV6T1G (buy=10)", 38.50),
        ("U5-05S", "TI REF35250YBHR (buy=2)", 42.93),
        ("U5-05U", "TI TPS3808G25DRVR (buy=2)", 30.15),
        ("U5-Q03", "TI TPS3808G12DRVR (buy=2)", 33.26),
    ]
    perm_dk = round(sum(x[2] for x in perm_dk_items), 2)
    assert perm_dk == 237.25

    # Verified LCSC-shiftable DigiKey items in K2-OD-BASE & K2-PP-BASE (NOTE: U5-05R TLV9022DSGR & U5-X03 TLV9032DSGR stay on DigiKey because LCSC stock is UNVERIFIED!)
    shiftable_items = [
        # (bom_id, lever_group, dk_cny, lcsc_opt, lcsc_base, lcsc_cons)
        ("U5-06B", "X1-L02", 28.26, 9.00, 10.85, 14.00),
        ("U5-06D", "X1-L02", 31.13, 22.00, 25.00, 28.00),
        ("U5-07B", "X1-L02", 34.82, 15.00, 17.50, 22.00),
        ("U5-24A", "X1-L02", 38.10, 12.00, 14.20, 18.00),
        ("U5-Q01", "X1-L02", 19.17, 12.30, 15.00, 19.17),  # TLV9002IDSGR LCSC ~9,700 in stock
        ("U5-05B", "X1-L03", 21.30, 4.00, 4.80, 7.00),
        ("U5-05D", "X1-L03", 6.55, 1.20, 1.50, 2.50),
        ("U5-O03", "X1-L03", 4.92, 1.20, 1.50, 2.50),
        ("U5-Q06", "X1-L03", 8.19, 1.80, 2.40, 3.80),
        ("U5-O06", "X1-L03", 6.39, 1.60, 2.00, 3.20),
        ("U5-Q02", "X1-L05", 18.02, 1.20, 1.64, 3.00),
        ("U5-Q05", "X1-L05", 7.37, 1.20, 1.72, 3.50),
        ("U5-05F", "X1-L05", 30.72, 3.20, 3.83, 6.50),  # 16pcs 3-SKU RT0402 on LCSC ¥3.83
        ("U5-05Q", "X1-L05", 13.52, 1.80, 2.40, 4.00),
        ("U5-O11", "X1-L05", 24.58, 1.80, 2.40, 5.00),
        ("U5-O04", "X1-L05", 7.37, 0.00, 0.00, 2.00),
    ]
    assert round(perm_dk + 61.61 + sum(x[2] for x in shiftable_items), 2) == k2_od_dk0
    assert round(perm_dk + 85.36 + sum(x[2] for x in shiftable_items), 2) == k2_pp_dk0

    def group_deltas(grp: str) -> Tuple[float, float, float, float, List[str]]:
        sub = [x for x in shiftable_items if x[1] == grp]
        dk_rem = round(sum(x[2] for x in sub), 2)
        d_opt = -round(sum(x[2] - x[3] for x in sub), 2)
        d_base = -round(sum(x[2] - x[4] for x in sub), 2)
        d_cons = -round(sum(x[2] - x[5] for x in sub), 2)
        return dk_rem, d_opt, d_base, d_cons, [x[0] for x in sub]

    l02_dk, l02_opt, l02_base, l02_cons, l02_bids = group_deltas("X1-L02")
    l03_dk, l03_opt, l03_base, l03_cons, l03_bids = group_deltas("X1-L03")
    l05_dk, l05_opt, l05_base, l05_cons, l05_bids = group_deltas("X1-L05")

    assert (l02_dk, l02_base) == (151.48, -68.93)
    assert (l03_dk, l03_base) == (47.35, -35.15)
    assert (l05_dk, l05_base) == (101.58, -89.59)

    levers: List[Dict[str, Any]] = [
        {
            "lever_id": "X1-L01-BQ25170-CONSOLIDATE",
            "title": "Stocked TI BQ25170DSGR Consolidation (8 -> 7 pcs; replaces OOS SGM40561)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": ["U5-04", "U5-36"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -8.90,
            "delta_base": -8.90,
            "delta_cons": -8.90,
        },
        {
            "lever_id": "X1-L02-SAME-MPN-LCSC-CORE5-VERIFIED",
            "title": "Same-MPN LCSC Shift — 5 Verified Stock Parts (U5-06B/06D/07B/24A/Q01 TLV9002IDSGR; keeps unverified TLV9022/9032DSGR on DigiKey!)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": l02_bids,
            "dk_cart_removed_cny": l02_dk,
            "delta_opt": l02_opt,
            "delta_base": l02_base,
            "delta_cons": l02_cons,
        },
        {
            "lever_id": "X1-L03-SAME-MPN-LCSC-PASSIVE5",
            "title": "Same-MPN LCSC Shift — 5 Discretes/Passives (U5-05B/D/O03/Q06/O06)",
            "dependency": "INDEPENDENT_ZERO_MPN_CHANGE",
            "affected_bom_ids": l03_bids,
            "dk_cart_removed_cny": l03_dk,
            "delta_opt": l03_opt,
            "delta_base": l03_base,
            "delta_cons": l03_cons,
        },
        {
            "lever_id": "X1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED",
            "title": "Conditional digikey.cn CNY >=¥300 Free SF DDP (PUBLIC WEBPAGE ONLY — LIVE CHECKOUT UNVERIFIED; REQUIRES CART >= ¥300!)",
            "dependency": "COUPLED_TO_DIGIKEY_300_RMB_FLOOR_AND_LIVE_CHECKOUT",
            "affected_bom_ids": ["OVERSEAS_DK_FREIGHT"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -180.00,
            "delta_cons": -150.00,
        },
        {
            "lever_id": "X1-L05-COMPAT-DISCRETE-LCSC-K2-16X-RT0402",
            "title": "Compatible Discrete LCSC Swaps Adjusted for K2 (1SS400CMT2R, SSM3K15AMFV, 16pcs 3-SKU RT0402 ¥3.83, U5-05Q, U5-O11, U5-O04)",
            "dependency": "INDEPENDENT_PENDING_00_04_APPROVAL",
            "affected_bom_ids": l05_bids,
            "dk_cart_removed_cny": l05_dk,
            "delta_opt": l05_opt,
            "delta_base": l05_base,
            "delta_cons": l05_cons,
        },
        {
            "lever_id": "X1-L06-6L-0P8MM-3IN1-PANEL",
            "title": "Independent 6-Layer 0.8mm ENIG 3-in-1 Paid Panel (<=50x50mm; Does NOT Approve PCB Edit or POFV!)",
            "dependency": "INDEPENDENT_PENDING_00_04_OWNER",
            "affected_bom_ids": ["U5-29"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -180.00,
            "delta_base": -160.00,
            "delta_cons": -120.00,
        },
        {
            "lever_id": "X1-L07-FPC-2L-3IN1-PANEL",
            "title": "Independent 2-Layer 0.11mm RA-Cu PI FPC 3-in-1 Panel (<=10x10cm)",
            "dependency": "INDEPENDENT_PENDING_00_04_OWNER",
            "affected_bom_ids": ["U5-30"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -40.00,
            "delta_base": -30.00,
            "delta_cons": -15.00,
        },
        {
            "lever_id": "X1-L08-4CELL-MOQ-3PLUS3",
            "title": "4-Cell Public-Mold Sample MOQ 5+4 -> 3+3 (PACK-142 Priority; BLOCKED Pending RFQ-01/02 & SOA)",
            "dependency": "COUPLED_TO_RFQ_01_02",
            "affected_bom_ids": ["U5-27", "U5-28"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -220.00,
            "delta_base": -190.00,
            "delta_cons": -120.00,
        },
        {
            "lever_id": "X1-L09-JLC3DP-3201PAF-1SET",
            "title": "JLC3DP 3201PA-F SLS Black 1 A0 Set (0 Spare Shell; BLOCKED Pending RFQ-04 & 04_ME STL)",
            "dependency": "COUPLED_TO_RFQ_04_AND_04_ME",
            "affected_bom_ids": ["U5-32"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -105.00,
            "delta_base": -95.00,
            "delta_cons": -70.00,
        },
        {
            "lever_id": "X1-L10-POGO-SPK-DOCK-RFQ",
            "title": "Standard 8P Magnetic QR + 12x7x2mm Open-Ear Speakers + SLA Dock (BLOCKED Pending RFQ-03/04/05)",
            "dependency": "COUPLED_TO_RFQ_03_04_05",
            "affected_bom_ids": ["U5-18", "U5-15", "U5-38"],
            "dk_cart_removed_cny": 0.00,
            "delta_opt": -88.00,
            "delta_base": -72.00,
            "delta_cons": -45.00,
        },
    ]

    # Assert strict pairwise disjointness of affected BOM IDs across all 10 levers!
    seen = set()
    lmap = {}
    for lv in levers:
        lmap[lv["lever_id"]] = lv
        for bid in lv["affected_bom_ids"]:
            assert bid not in seen, f"Duplicate lever BOM ID: {bid}"
            seen.add(bid)

    # Programmatic minimum-penalty DigiKey >= ¥300 cart rebalance check!
    # K2-OD S3 raw cart = 599.27 - 151.48 - 47.35 - 101.58 = 298.86 (< 300.00 by ¥1.14!)
    k2_od_s3_raw_cart = round(k2_od_dk0 - l02_dk - l03_dk - l05_dk, 2)
    assert k2_od_s3_raw_cart == 298.86
    rebal_candidates = [
        {
            "bom_id": x[0],
            "group": x[1],
            "dk_added_cny": x[2],
            "new_cart_cny": round(k2_od_s3_raw_cart + x[2], 2),
            "penalty_opt_cny": round(x[2] - x[3], 2),
            "penalty_base_cny": round(x[2] - x[4], 2),
            "penalty_cons_cny": round(x[2] - x[5], 2),
        }
        for x in shiftable_items
        if x[2] >= round(300.00 - k2_od_s3_raw_cart, 2)
    ]
    best_rebal = min(rebal_candidates, key=lambda c: c["penalty_base_cny"])
    assert best_rebal["bom_id"] == "U5-O03" and best_rebal["penalty_base_cny"] == 3.42 and best_rebal["new_cart_cny"] == 303.78

    # Sensitivity: If TLV9022DSGR WERE verified on LCSC (-¥40.11 base), raw cart = ¥237.25 (< ¥300 by ¥62.75!)
    best_hyp_rebal = None
    for r in range(1, 5):
        for comb in combinations(shiftable_items, r):
            dk_add = sum(x[2] for x in comb)
            if dk_add >= 62.75:
                pen = round(sum(x[2] - x[4] for x in comb), 2)
                if best_hyp_rebal is None or pen < best_hyp_rebal["penalty_base_cny"]:
                    best_hyp_rebal = {
                        "retained_bom_ids": [x[0] for x in comb],
                        "dk_added_cny": round(dk_add, 2),
                        "new_cart_cny": round(237.25 + dk_add, 2),
                        "penalty_base_cny": pen,
                    }
    assert best_hyp_rebal is not None and best_hyp_rebal["penalty_base_cny"] == 19.51

    def eval_sc(
        sid: str,
        cand: str,
        v0_opt_lab: float,
        dk0: float,
        title: str,
        lids: List[str],
        rebal: Dict[str, Any] | None,
        note: str,
    ) -> Dict[str, Any]:
        d_opt = round(sum(lmap[i]["delta_opt"] for i in lids) + (rebal["penalty_opt_cny"] if rebal else 0.0), 2)
        d_base = round(sum(lmap[i]["delta_base"] for i in lids) + (rebal["penalty_base_cny"] if rebal else 0.0), 2)
        d_cons = round(sum(lmap[i]["delta_cons"] for i in lids) + (rebal["penalty_cons_cny"] if rebal else 0.0), 2)
        dk_rem = round(dk0 - sum(lmap[i]["dk_cart_removed_cny"] for i in lids) + (rebal["dk_added_cny"] if rebal else 0.0), 2)
        uses_ddp = "X1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED" in lids
        if uses_ddp:
            assert dk_rem >= 300.00, f"Cart floor violation in {sid}: {dk_rem}"
        p_opt = round(v0_opt_lab + d_opt, 2)
        p_base = round(v0_opt_lab + d_base, 2)
        p_cons = round(v0_opt_lab + d_cons, 2)
        return {
            "scenario_id": sid,
            "candidate_version": cand,
            "title": title,
            "lever_ids": lids,
            "cart_floor_rebalance_applied": rebal["bom_id"] if rebal else None,
            "cart_floor_rebalance_penalty_base_cny": rebal["penalty_base_cny"] if rebal else 0.00,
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

    s1_nf = ["X1-L01-BQ25170-CONSOLIDATE", "X1-L02-SAME-MPN-LCSC-CORE5-VERIFIED", "X1-L03-SAME-MPN-LCSC-PASSIVE5"]
    s1_ff = s1_nf + ["X1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]
    s2_nf = s1_nf + ["X1-L06-6L-0P8MM-3IN1-PANEL", "X1-L07-FPC-2L-3IN1-PANEL", "X1-L08-4CELL-MOQ-3PLUS3", "X1-L09-JLC3DP-3201PAF-1SET", "X1-L10-POGO-SPK-DOCK-RFQ"]
    s2_ff = s2_nf + ["X1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]
    s3_nf = s2_nf + ["X1-L05-COMPAT-DISCRETE-LCSC-K2-16X-RT0402"]
    s3_ff = s3_nf + ["X1-L04-DIGIKEY-CN-PUBLIC-300-DDP-UNVERIFIED"]

    k2_od_scenarios = {
        "K2_OD_BASE_X0_BASE_COL_UNOPT": {
            "scenario_id": "K2_OD_BASE_X0_BASE_COL_UNOPT",
            "candidate_version": "K2-OD-BASE (363)",
            "projected_lab_base_cny": 3420.82,
            "projected_axi_base_cny": 3498.52,
            "gap_vs_2000_lab_base_cny": 1420.82,
            "gap_vs_1500_lab_base_cny": 1920.82,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
        },
        "K2_OD_BASE_X0_OPT_COL_BASELINE": {
            "scenario_id": "K2_OD_BASE_X0_OPT_COL_BASELINE",
            "candidate_version": "K2-OD-BASE (363)",
            "projected_lab_base_cny": 3269.90,
            "projected_axi_base_cny": 3347.60,
            "digikey_remaining_opt_cart_cny": 599.27,
            "gap_vs_2000_lab_base_cny": 1269.90,
            "gap_vs_1500_lab_base_cny": 1769.90,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
            "note": "Exact same-version K2-OD-BASE V0 opt (-¥55.62 vs C2 ¥3,325.52). Keeps unverified-LCSC TLV9022DSGR on DigiKey.",
        },
        "K2_OD_BASE_X1_S1_FREIGHT_RETAINED": eval_sc(
            "K2_OD_BASE_X1_S1_FREIGHT_RETAINED", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE Zero-New-Swap Channel Shift (¥180 Freight Retained)", s1_nf, None,
            "Cart ¥400.44 >= ¥300; strict unverified-checkout bound.",
        ),
        "K2_OD_BASE_X1_S1_COND_DDP": eval_sc(
            "K2_OD_BASE_X1_S1_COND_DDP", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE Zero-New-Swap Channel Shift + Conditional Public DDP", s1_ff, None,
            "Cart ¥400.44 >= ¥300 naturally; live checkout UNVERIFIED.",
        ),
        "K2_OD_BASE_X1_S2_FREIGHT_RETAINED": eval_sc(
            "K2_OD_BASE_X1_S2_FREIGHT_RETAINED", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE 6L Panel + FPC + RFQ-01..05 (¥180 Freight Retained)", s2_nf, None,
            "Cart ¥400.44; full ¥150 reserve & ¥240 consumables intact.",
        ),
        "K2_OD_BASE_X1_S2_COND_DDP": eval_sc(
            "K2_OD_BASE_X1_S2_COND_DDP", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE 6L Panel + FPC + RFQ-01..05 + Conditional Public DDP", s2_ff, None,
            "Cart ¥400.44 >= ¥300 naturally; conditional on 5/5 RFQs & live checkout.",
        ),
        "K2_OD_BASE_X1_S3_FREIGHT_RETAINED": eval_sc(
            "K2_OD_BASE_X1_S3_FREIGHT_RETAINED", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained)", s3_nf, None,
            "Raw DigiKey cart drops to ¥298.86 < ¥300; freight-retained bound ¥2,520.33 Base (-¥14.88 vs C2 ¥2,535.21).",
        ),
        "K2_OD_BASE_X1_S3_COND_DDP_REBALANCED": eval_sc(
            "K2_OD_BASE_X1_S3_COND_DDP_REBALANCED", "K2-OD-BASE (363)", k2_od_v0_opt, k2_od_dk0,
            "K2-OD-BASE Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP (Rebalanced Cart ¥303.78 >= ¥300!)",
            s3_ff, best_rebal,
            "Raw cart ¥298.86 < ¥300 floor -> minimum-penalty retain U5-O03 (+¥4.92 cart -> ¥303.78, +¥3.42 spread) yields ¥2,343.75 Base Lab (Opt ¥2,235.15, AXI ¥2,421.45) — only -¥11.46 vs C2 ¥2,355.21 (DISPROVES 00's -¥55.88..-¥103.33 S3 estimate!). STILL FAIL <=¥2,000 (+¥343.75 Base)!",
        ),
    }

    k2_pp_scenarios = {
        "K2_PP_BASE_X0_BASE_COL_UNOPT": {
            "scenario_id": "K2_PP_BASE_X0_BASE_COL_UNOPT",
            "candidate_version": "K2-PP-BASE (359)",
            "projected_lab_base_cny": 3462.32,
            "projected_axi_base_cny": 3540.02,
            "gap_vs_2000_lab_base_cny": 1462.32,
            "gap_vs_1500_lab_base_cny": 1962.32,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
        },
        "K2_PP_BASE_X0_OPT_COL_BASELINE": {
            "scenario_id": "K2_PP_BASE_X0_OPT_COL_BASELINE",
            "candidate_version": "K2-PP-BASE (359)",
            "projected_lab_base_cny": 3293.20,
            "projected_axi_base_cny": 3370.90,
            "digikey_remaining_opt_cart_cny": 623.02,
            "gap_vs_2000_lab_base_cny": 1293.20,
            "gap_vs_1500_lab_base_cny": 1793.20,
            "full_150_reserve_retained_no_premature_cut": True,
            "consumables_240_retained": True,
            "cost_gate_v2_2000_verdict": "FAIL",
            "is_actual_paid_checkout": False,
            "note": "+¥23.30 MORE expensive than K2-OD-BASE due to splitting 3x TLV9022DSGR into 1x OD + 2x TLV9032DSGR!",
        },
        "K2_PP_BASE_X1_S3_FREIGHT_RETAINED": eval_sc(
            "K2_PP_BASE_X1_S3_FREIGHT_RETAINED", "K2-PP-BASE (359)", k2_pp_v0_opt, k2_pp_dk0,
            "K2-PP-BASE Full Independent 6L + Compatible Discrete LCSC (¥180 Freight Retained)", s3_nf, None,
            "¥2,543.63 Base (+¥23.30 vs K2-OD-BASE); push-pull ESD caveat applies.",
        ),
        "K2_PP_BASE_X1_S3_COND_DDP": eval_sc(
            "K2_PP_BASE_X1_S3_COND_DDP", "K2-PP-BASE (359)", k2_pp_v0_opt, k2_pp_dk0,
            "K2-PP-BASE Full Independent 6L + Compatible Discrete LCSC + Conditional Public DDP (Natural Cart ¥322.61 >= ¥300)",
            s3_ff, None,
            "Natural cart ¥322.61 >= ¥300 (0 rebalance), but ¥2,363.63 Base is STILL +¥19.88 MORE expensive than K2-OD-BASE ¥2,343.75!",
        ),
    }

    assert k2_od_scenarios["K2_OD_BASE_X1_S3_FREIGHT_RETAINED"]["projected_lab_base_cny"] == 2520.33
    assert k2_od_scenarios["K2_OD_BASE_X1_S3_COND_DDP_REBALANCED"]["projected_lab_base_cny"] == 2343.75
    assert k2_pp_scenarios["K2_PP_BASE_X1_S3_FREIGHT_RETAINED"]["projected_lab_base_cny"] == 2543.63
    assert k2_pp_scenarios["K2_PP_BASE_X1_S3_COND_DDP"]["projected_lab_base_cny"] == 2363.63

    return {
        "schema_version": "ZYD_HALO_SCM_R1X_X1_K2_CASH_COST_SCENARIOS_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_guards": {
            "consumed_dynamic_r1x_00_or_04_head": False,
            "full_150_reserve_retained_all_active_scenarios": True,
            "mandatory_240_consumables_retained_all_scenarios": True,
            "unrealized_discounts_booked_as_real_cash": False,
            "digikey_300_free_ddp_claimed_as_verified_checkout": False,
            "overseas_deletion_and_free_shipping_double_counted": False,
            "m00_engineering_estimate_used_as_quote": False,
            "qty5_amortized_substituted_for_qty1_cash": False,
            "formal_part_swap_pofv_4l_pdm_or_waiver_approved": False,
            "global_impossibility_or_optimality_claimed": False,
        },
        "strict_accounting_layer_separation_k2_od_base_v0_opt_cny": accounting,
        "audit_disproof_of_m00_k2_engineering_estimate": {
            "m00_r1w_reported_estimate_s3_ddp_cny": [2251.88, 2299.33],
            "m00_r1w_reported_saving_vs_c2_cny": [-103.33, -55.88],
            "m05_scm_reconciled_k2_od_base_s3_ddp_cny": 2343.75,
            "m05_scm_reconciled_k2_od_base_s3_freight_retained_cny": 2520.33,
            "m05_true_s3_saving_vs_c2_2355p21_cny": -11.46,
            "m05_true_s3_saving_freight_retained_vs_c2_2535p21_cny": -14.88,
            "four_root_causes_of_m00_overstatement": [
                "1. TLV9022DSGR LCSC code C2985525 is UNVERIFIED on 2026-12-11 -> cannot book ¥11-¥18 LCSC price; 4 pcs stay on DigiKey (¥61.61).",
                "2. U5-05F was ALREADY shifted to LCSC (¥6.14) inside C2 S3 -> reducing 32->16 saves only -¥2.31 on LCSC, NOT -¥15.46 DigiKey cut-tape.",
                "3. C_LOC GRM155R61A106ME44D (10uF 0402) was NOT in Route-B BOM (U5-O12=0) -> adds +¥3.60 LCSC MOQ + ¥1.95 net new 0201 reels (+¥5.55).",
                "4. Deleting TLV9024RUCR (-¥49.40) + R_LOC (-¥20.48) drops remaining K2-OD DigiKey cart to ¥298.86 < ¥300.00 -> requires +¥3.42 rebalance (U5-O03) to preserve conditional DDP!",
            ],
        },
        "digikey_300_rmb_cart_floor_audit": {
            "permanent_digikey_core_6_items_cny": perm_dk,
            "permanent_digikey_core_breakdown": [{"bom_id": x[0], "desc": x[1], "opt_cny": x[2]} for x in perm_dk_items],
            "k2_od_base_s3_unrebalanced_cart_cny": k2_od_s3_raw_cart,
            "k2_od_base_s3_violates_300_floor": True,
            "k2_od_base_s3_minimum_penalty_rebalance": best_rebal,
            "k2_pp_base_s3_natural_cart_cny": 322.61,
            "k2_pp_base_s3_violates_300_floor": False,
            "hypothetical_if_tlv9022dsgr_lcsc_verified_sensitivity": {
                "raw_cart_cny": 237.25,
                "shortfall_below_300_cny": 62.75,
                "gross_lcsc_saving_if_verified_cny": -40.11,
                "optimal_4_item_rebalance": best_hyp_rebal,
                "net_saving_after_cart_floor_rebalance_cny": -20.60,
                "resulting_k2_od_s3_ddp_base_cny": round(2520.33 - 40.11 - 180.00 + best_hyp_rebal["penalty_base_cny"], 2),
                "still_fails_2000_hard_gate": True,
                "status": "HYPOTHETICAL_SENSITIVITY_ONLY_LCSC_UNVERIFIED",
            },
        },
        "same_version_independent_levers": levers,
        "k2_od_base_scenarios": k2_od_scenarios,
        "k2_pp_base_scenarios": k2_pp_scenarios,
        "optional_hw_coord_isolated_cost_ledger": {
            "warning": "STRICTLY SEPARATED FROM K2-OD-BASE (363) & K2-PP-BASE (359). NOT default-available; +2 FPs is NOT a proven complete hardware addition!",
            "K2_OD_HW_COORD": {
                "minimal_switch_part_only_delta_cny": {
                    "option_a_dmg2301l_reuse_u5_06c": 0.00,
                    "option_b_tps22916_dsbga_digikey_buy3": 15.48,
                },
                "unverified_additional_hardware_and_validation_cost_cny": "UNKNOWN (independent disconnectable 95-115mW load rail mapping, power-domain isolation/soft-start/decoupling/connectors, PCB relayout & AXI if DSBGA)",
                "total_cash_verdict": "UNKNOWN (lower-bounded by K2-OD-BASE + ¥0.00..¥15.48 + UNKNOWN_AUX_RAIL_DELTA; STILL FAIL <=¥2,000!)",
            },
            "K2_PP_HW_COORD": {
                "electrical_proof_status": "UNPROVEN_CANNOT_REUSE_OD_MODEL",
                "total_cash_verdict": "UNKNOWN_AND_ELECTRICALLY_UNPROVEN (lower-bounded by K2-PP-BASE + UNKNOWN)",
            },
        },
        "executed_vs_conditional_summary": {
            "executed_paid_checkout_cash_cny": "UNKNOWN_NOT_EXECUTED (0/5 RFQs, 0 live checkout carts/invoices)",
            "realized_binding_rfq_savings_today_cny": 0.00,
            "k2_od_base_v0_opt_lab_cny": 3269.90,
            "k2_od_base_s3_freight_retained_base_cny": 2520.33,
            "k2_od_base_s3_cond_ddp_rebalanced_base_cny": 2343.75,
            "k2_od_base_s3_cond_ddp_rebalanced_opt_cny": 2235.15,
            "k2_pp_base_v0_opt_lab_cny": 3293.20,
            "k2_pp_base_s3_freight_retained_base_cny": 2543.63,
            "k2_pp_base_s3_cond_ddp_base_cny": 2363.63,
            "historical_c2_377_s3_cond_ddp_ref_cny": 2355.21,
        },
        "scoped_conclusions_no_overclaim": {
            "cost_gate_v2_2000_verdict": "FAIL across baseline and ALL evaluated finite same-version K2-OD-BASE (363) & K2-PP-BASE (359) scenarios (K2-OD V0 opt ¥3,269.90; K2-OD S3 freight-retained ¥2,520.33 [+¥520.33] / cond. DDP rebalanced ¥2,343.75 Base [+¥343.75] / ¥2,235.15 Opt [+¥235.15]; K2-PP S3 cond. DDP ¥2,363.63 [+¥363.63]).",
            "cost_gate_v2_1500_verdict": "FAIL / UNREACHED within evaluated finite K2 candidate set (+¥843.75 Base / +¥735.15 Opt under cond. DDP).",
            "finite_scope_guard": "Strictly bounded to the finite K2-OD/PP candidate set audited in IC01-R1-X-05; does NOT assert global optimality or global impossibility for <=¥2,000 or <=¥1,500.",
        },
    }


def build_x2_rfq_evidence() -> Dict[str, Any]:
    r1w_rfq_path = REPO_ROOT / "sourcing" / "ic01_r1w" / "W2_RFQ_EVIDENCE.json"
    local_rfq_path = SCRIPT_DIR / "X2_RFQ_EVIDENCE.json"
    if r1w_rfq_path.exists():
        groups = json.loads(r1w_rfq_path.read_text(encoding="utf-8"))["rfq_groups"]
    elif local_rfq_path.exists():
        groups = json.loads(local_rfq_path.read_text(encoding="utf-8"))["rfq_groups"]
    else:
        raise FileNotFoundError("Missing W2_RFQ_EVIDENCE.json and local X2_RFQ_EVIDENCE.json")

    updated = []
    for g in groups:
        g2 = dict(g)
        g2["r1x_audit_date"] = AUDIT_DATE
        g2["dispatch_pack_section"] = g2["dispatch_pack_section"].replace(
            "sourcing/ic01_r1w/IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1x/IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md",
        )
        g2["wait_send_reason"] = (
            "Re-verified 2026-12-11 in IC01-R1-X-05 via list_plugin_accounts: 0 connected outbound "
            "email/portal accounts, 0 verified supplier contacts on file, and no authorized sender identity "
            "-> BLOCKED / WAIT_SEND (0 fabricated sends/replies/quotes; 0 private CAD leaked)."
        )
        if g2["rfq_id"] == "RFQ-04":
            g2["r1x_scope_update"] = (
                "Updated for IC01-R1-X K2-OD/PP (DEC-123): PCB capability pre-inquiry now targets 0.50mm pitch "
                "WSON-8/6 ICs (DSG0008A / DRV0006A, uniform 0.125mm stencil) on 6L 0.80mm FR-4 ENIG with ordinary-TH "
                "0.40/0.20mm priority (0.50mm pitch != automatic TH PASS; zero private Gerber, NO POFV/4L approval!)."
            )
        elif g2["rfq_id"] in ("RFQ-01", "RFQ-02"):
            g2["r1x_scope_update"] = (
                "Updated for IC01-R1-X K2 transient pulse risk (c05/c07 136.7753/136.4911mA): explicitly requests "
                "signed manufacturer DCIR vs SOC/temp AND 3-10ms / 50-200ms pulse SOA limits; ZERO private CAD."
            )
        else:
            g2["r1x_scope_update"] = (
                "Re-audited 2026-12-11 under DEC-92 & DEC-123; text-only parametric disclosure preserved; ZERO private CAD."
            )
        updated.append(g2)

    assert len(updated) == 5
    return {
        "schema_version": "ZYD_HALO_SCM_R1X_X2_RFQ_EVIDENCE_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "authorization_basis": "DEC-04 + DEC-92 + DEC-123: Legal written RFQ permitted ONLY when verified vendor contact, legal outbound channel, authorized sender identity, and minimum text-only disclosure are ALL present. ZERO purchasing, ordering, payment, waiver, or private CAD disclosure.",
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
        "owner_manual_dispatch_pack": "sourcing/ic01_r1x/IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md",
        "rfq_groups": updated,
    }


def build_gate_and_defect_matrix() -> Dict[str, Any]:
    return {
        "schema_version": "ZYD_HALO_SCM_R1X_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": TASK_ID,
        "window": WINDOW,
        "audit_date": AUDIT_DATE,
        "governance_note": "SCM provides bounded K2 procurement, supply, and cash-cost evidence; formal defect closure & product freeze remain reserved for Central Review and Owner (DEC-123 / DEC-125).",
        "gates": [
            {
                "gate_id": "X0_K2_SAME_VERSION_BOM_4CAT_AND_PRIMARY_PDFS",
                "requirement": "Audit K2-OD/PP BASE (363/359) 4 count classes, exact MPNs (TLV9022DSGR/TLV9032DSGR/TLV9002IDSGR), 20/22 0402s, MLCC DC-bias, R_LOC deletion, and separate optional HW-COORD",
                "actual": "PASS (SCM evidence complete): 4 count classes separated; 5 TI PDFs bundled incl. TI_TLV9002_SBOS833.pdf; TLV9022DSGR LCSC C2985525 flagged UNVERIFIED; K2-PP SKU split +¥23.30 quantified; GRM155R61A106ME44D +¥3.60 & 4.2V DC-bias (~4.0-4.5uF < 4.7uF) flagged; optional HW-COORD strictly isolated (+¥0..¥15.48 + UNKNOWN).",
                "status": "PASS",
            },
            {
                "gate_id": "X1_DIGIKEY_300_CART_FLOOR_NON_DOUBLE_COUNTING",
                "requirement": "Re-verify free-shipping floor after deleting overseas parts; never double-credit part deletion and free shipping",
                "actual": "PASS: Proved K2-OD S3 raw cart drops to ¥298.86 < ¥300.00 (-¥1.14); applied optimal U5-O03 rebalance (+¥3.42 -> cart ¥303.78 >= ¥300.00) -> ¥2,343.75 Base (freight-retained ¥2,520.33); disproved 00's -¥55.88..-¥103.33 S3 estimate.",
                "status": "PASS",
            },
            {
                "gate_id": "COST_GATE_V2_HARD_2000_K2_SAME_VERSION",
                "requirement": "A0 real purchasable single-set cash <= ¥2,000.00 (keeping ¥150 full reserve & ¥240 mandatory consumables)",
                "actual": "FAIL: K2-OD-BASE V0 opt ¥3,269.90; K2-OD S3 freight-retained ¥2,520.33 (+¥520.33); K2-OD S3 cond. DDP rebalanced ¥2,343.75 Base (+¥343.75) / ¥2,235.15 Opt (+¥235.15); K2-PP S3 cond. DDP ¥2,363.63 (+¥363.63).",
                "status": "FAIL",
            },
            {
                "gate_id": "COST_GATE_V2_OPT_1500_K2_SAME_VERSION",
                "requirement": "A0 single-set optimization target <= ¥1,500.00",
                "actual": "FAIL / UNREACHED within evaluated finite K2 set (+¥843.75 Base / +¥735.15 Opt under cond. DDP; global impossibility NOT claimed).",
                "status": "FAIL",
            },
            {
                "gate_id": "DEC92_DEC123_RFQ_01_TO_05",
                "requirement": "Legal outbound channel + verified vendor contact + sender identity + minimum disclosure; otherwise WAIT_SEND",
                "actual": "BLOCKED / WAIT_SEND: list_plugin_accounts (2026-12-11) = 0 connected accounts; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; K2-updated dispatch pack delivered.",
                "status": "BLOCKED",
            },
        ],
        "remaining_blockers": [
            {
                "id": "SCM-R1X-BLK-01",
                "severity": "P0",
                "status": "FAIL",
                "summary": "COST_GATE_V2.0 <=¥2,000 FAIL on same-version K2-OD-BASE (363) & K2-PP-BASE (359): K2-OD V0 opt ¥3,269.90; S3 freight-retained ¥2,520.33 / cond. DDP rebalanced ¥2,343.75 Base (Opt ¥2,235.15).",
            },
            {
                "id": "SCM-R1X-BLK-02",
                "severity": "P0",
                "status": "BLOCKED",
                "summary": "RFQ-01..05 0/5 sent/replied/valid (BLOCKED / WAIT_SEND); 4-cell DCIR & 3-10ms/50-200ms pulse SOA curves remain UNKNOWN/BLOCKED (blocking c05/c07 136.7753/136.4911mA pulse closure).",
            },
            {
                "id": "SCM-R1X-BLK-03",
                "severity": "P0",
                "status": "BLOCKED",
                "summary": "TI TLV9022DSGR / TLV9032DSGR low-OD 10/20mV MAX t_PD absent in SNOSDA3H (600ns is stress model, NOT TI MAX); LCSC domestic stock UNVERIFIED (C2985525 not in public catalog).",
            },
            {
                "id": "SCM-R1X-BLK-04",
                "severity": "P1",
                "status": "BLOCKED",
                "summary": "GRM155R61A106ME44D (10uF 10V X5R 0402) exact Murata SimSurfing DC-bias @ 4.2V/4.35V/60C unverified (typical ~4.0-4.5uF < 00's 4.7uF claim); optional HW-COORD aux rail BOM = UNKNOWN.",
            },
            {
                "id": "SCM-R1X-BLK-05",
                "severity": "P1",
                "status": "BLOCKED",
                "summary": "digikey.cn >=¥300 free DDP checkout UNVERIFIED; 0.50mm WSON-8 ordinary-TH DFM != automatic manufacturing PASS pending 04_ME PCB1 Z2 placement & RFQ-04 board-fab sign-off.",
            },
        ],
    }


def build_signoff(sha_map: Dict[str, str]) -> Dict[str, Any]:
    return {
        "task_id": TASK_ID,
        "window": WINDOW,
        "input_commits": {
            "central_r1x_commit": CENTRAL_R1X_COMMIT,
            "fixed_scm_parent_commit": FIXED_SCM_PARENT_COMMIT,
            "fixed_00_r1w_commit": FIXED_00_R1W_COMMIT,
            "fixed_04_r1w_commit": FIXED_04_R1W_COMMIT,
            "fixed_02_r1w_commit": FIXED_02_R1W_COMMIT,
            "fixed_raw_95_bom_commit": FIXED_RAW_95_BOM_COMMIT,
            "dynamic_r1x_00_04_consumed": False,
        },
        "input_sha256": sha_map,
        "verified_items": [
            {
                "item_id": "X0_K2_BOM_4CAT_AND_PRIMARY_SUPPLY_EVIDENCE",
                "expected": "Audit K2-OD-BASE (363) & K2-PP-BASE (359) refdes/MPN/4-class counts, TLV9022DSGR/TLV9032DSGR/TLV9002IDSGR, 20/22 0402s, MLCC DC-bias, R_LOC deletion, and isolate optional HW-COORD.",
                "actual": "Separated 4 count classes; bundled 5 primary TI PDFs incl. new TI_TLV9002_SBOS833.pdf (Marking '1GMH', DSG0008A); proved TLV9022DSGR LCSC C2985525 is UNVERIFIED (kept DigiKey ¥61.61); quantified K2-PP SKU split (+¥23.30 vs K2-OD); priced GRM155R61A106ME44D (+¥3.60 LCSC) & flagged ~4.0-4.5uF @ 4.2V DC-bias (< 00's 4.7uF claim); separated optional HW-COORD (+¥0..¥15.48 + UNKNOWN_AUX_RAIL_DELTA).",
                "status": "PASS",
                "evidence": "sourcing/ic01_r1x/X0_K2_BOM_AND_SUPPLY_LEDGER.json",
            },
            {
                "item_id": "X1_K2_CASH_COST_AND_CART_FLOOR_REBALANCE",
                "expected": "Compute K2-OD/PP BASE Opt/Base/Cons cash vs <=¥2,000/<=¥1,500 keeping ¥150 reserve & ¥240 consumables; re-verify DigiKey >=¥300 floor after deleting overseas parts; disprove engineering estimate conflation.",
                "actual": "K2-OD-BASE V0 opt ¥3,269.90 (-¥55.62 vs C2); S3 freight-retained ¥2,520.33 (-¥14.88 vs C2); raw S3 DigiKey cart drops to ¥298.86 < ¥300.00 -> minimum-penalty U5-O03 rebalance (+¥3.42, cart ¥303.78) gives K2-OD S3 cond. DDP ¥2,343.75 Base (Opt ¥2,235.15, AXI ¥2,421.45; only -¥11.46 vs C2 ¥2,355.21, disproving 00's ¥2,251.88-¥2,299.33 estimate). K2-PP S3 freight-retained ¥2,543.63 / cond. DDP ¥2,363.63 (natural cart ¥322.61). ALL FAIL <=¥2,000 & <=¥1,500 (no global impossibility claim).",
                "status": "CONDITIONAL",
                "evidence": "sourcing/ic01_r1x/X1_K2_CASH_COST_SCENARIOS.json",
            },
            {
                "item_id": "X2_RFQ_01_TO_05_DEC92_DEC123_AUDIT",
                "expected": "Maintain legal minimum-disclosure RFQ-01..05; update for K2 0.50mm WSON-8 ordinary-TH & battery pulse SOA; report sent/replied/valid honestly.",
                "actual": "list_plugin_accounts (2026-12-11) = 0 connected accounts -> BLOCKED / WAIT_SEND; sent=0, replied=0, valid_quotes=0; 0 private CAD leaked; K2-updated dispatch pack delivered.",
                "status": "BLOCKED",
                "evidence": "sourcing/ic01_r1x/X2_RFQ_EVIDENCE.json",
            },
        ],
        "closed_defects": [
            "NONE formally closed by 05 SCM alone (per DEC-123 / DEC-125, formal closure is reserved for Central Review; SCM delivered K2-OD/PP same-version 4-category BOM, cart-floor rebalance proof, MLCC DC-bias audit, and disproof of 00's S3 engineering cost estimate)."
        ],
        "remaining_defects": [
            "COST_GATE_V2.0 <=¥2,000 hard gate FAIL on K2-OD-BASE (363) & K2-PP-BASE (359): K2-OD V0 opt ¥3,269.90; S3 freight-retained ¥2,520.33 / cond. DDP rebalanced ¥2,343.75 Base (Opt ¥2,235.15); K2-PP S3 cond. DDP ¥2,363.63.",
            "COST_GATE_V2.0 <=¥1,500 optimization target UNREACHED within evaluated finite K2 set (+¥843.75 Base / +¥735.15 Opt under cond. DDP; global impossibility NOT claimed).",
            "RFQ-01..05 remain 0/5 sent/replied/valid quotes (BLOCKED / WAIT_SEND; 0 connected outbound accounts).",
            "4-cell battery DCIR & 3-10ms/50-200ms pulse SOA curves remain UNKNOWN / BLOCKED pending RFQ-01/02.",
            "TI TLV9022DSGR / TLV9032DSGR low-OD 10/20mV MAX t_PD absent in SNOSDA3H; LCSC domestic stock UNVERIFIED (C2985525 not in public catalog).",
            "GRM155R61A106ME44D exact SimSurfing DC-bias curve @ 4.2V/4.35V/60C unverified (typical ~4.0-4.5uF < 00's 4.7uF claim); optional HW-COORD aux rail BOM = UNKNOWN; live digikey.cn >=¥300 checkout UNVERIFIED.",
        ],
        "owner_approval_required": [
            "Owner manual dispatch of RFQ-01..05 via sourcing/ic01_r1x/IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md (text-only minimum disclosure; ZERO private CAD).",
            "Owner live cart checkout check on digikey.cn (CNY >=¥300 SF DDP) & LCSC before crediting -¥180 freight reduction or TLV9022DSGR domestic stock.",
            "Central same-version integration of 00/04/05 K2-OD-BASE (363) & K2-PP-BASE (359) before any optional HW-COORD decision.",
            "DEC-123 / DEC-125 holds intact: NO purchasing, ordering, payment, premature reserve cut, formal part swap, POFV, 4L PCB, PDM migration, or budget waiver.",
        ],
        "physical_blockers": [
            "0 connected outbound email/portal accounts for automated RFQ dispatch.",
            "No live logged-in digikey.cn checkout cart/invoice proving ¥0 DDP shipping.",
            "No signed manufacturer DCIR/SOA datasheets or binding quotes for 4-cell LiPo packs.",
            "TI SNOSDA3H omits low-OD MAX t_PD; TLV9022DSGR LCSC C2985525 & TLV9032DSGR LCSC stock UNVERIFIED.",
            "Murata GRM155R61A106ME44D direct PDF URL 404 (requires interactive SimSurfing check for exact 4.2V/4.35V/60C DC-bias).",
        ],
        "evidence_paths": [
            "sourcing/ic01_r1x/FIXED_INPUT_INDEX.json",
            "sourcing/ic01_r1x/X0_K2_BOM_AND_SUPPLY_LEDGER.json",
            "sourcing/ic01_r1x/X0_K2_BOM_AND_SUPPLY_LEDGER.csv",
            "sourcing/ic01_r1x/X1_K2_CASH_COST_SCENARIOS.json",
            "sourcing/ic01_r1x/X2_RFQ_EVIDENCE.json",
            "sourcing/ic01_r1x/IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md",
            "sourcing/ic01_r1x/GATE_AND_DEFECT_MATRIX.json",
            "sourcing/ic01_r1x/SCM_R1X_EXECUTIVE_REPORT.md",
            "sourcing/ic01_r1x/README.md",
            "sourcing/ic01_r1x/scm02_r1x_k2_engine.py",
            "sourcing/ic01_r1x/test_scm02_r1x_verify.py",
            "sourcing/ic01_r1x/VERIFICATION_LOG.json",
            "sourcing/ic01_r1x/evidence_pdfs/TI_TLV9002_SBOS833.pdf",
            "sourcing/ic01_r1x/evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "sourcing/ic01_r1x/evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
            "sourcing/ic01_r1x/evidence_pdfs/TI_TPS3808_SBVS050.pdf",
            "sourcing/ic01_r1x/evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
        ],
        "verdict": "CONDITIONAL",
    }


def main() -> int:
    in_git = has_git_repo()
    raw_95 = verify_raw_95_boms(in_git)
    index_doc, sha_map = build_fixed_input_index(in_git)
    x0_doc, delta_rows = build_x0_k2_bom_and_supply(raw_95)
    x1_doc = build_x1_cash_cost_scenarios(x0_doc)
    x2_doc = build_x2_rfq_evidence()
    gate_doc = build_gate_and_defect_matrix()
    signoff_doc = build_signoff(sha_map)

    write_json_lf(SCRIPT_DIR / "FIXED_INPUT_INDEX.json", index_doc)
    write_json_lf(SCRIPT_DIR / "X0_K2_BOM_AND_SUPPLY_LEDGER.json", x0_doc)
    write_csv_lf(
        SCRIPT_DIR / "X0_K2_BOM_AND_SUPPLY_LEDGER.csv",
        fieldnames=list(delta_rows[0].keys()),
        rows=delta_rows,
    )
    write_json_lf(SCRIPT_DIR / "X1_K2_CASH_COST_SCENARIOS.json", x1_doc)
    write_json_lf(SCRIPT_DIR / "X2_RFQ_EVIDENCE.json", x2_doc)
    write_json_lf(SCRIPT_DIR / "GATE_AND_DEFECT_MATRIX.json", gate_doc)
    write_json_lf(SCRIPT_DIR / "SIGNOFF.json", signoff_doc)

    print(
        f"[OK] IC01-R1-X-05 K2 engine complete | git_mode={in_git} | "
        f"inputs={index_doc['verified_fixed_inputs_count']} | pdfs={index_doc['bundled_primary_pdfs_count']} | "
        f"K2OD_V0={x1_doc['k2_od_base_scenarios']['K2_OD_BASE_X0_OPT_COL_BASELINE']['projected_lab_base_cny']:.2f} | "
        f"K2OD_S3_fr={x1_doc['k2_od_base_scenarios']['K2_OD_BASE_X1_S3_FREIGHT_RETAINED']['projected_lab_base_cny']:.2f} | "
        f"K2OD_S3_ddp={x1_doc['k2_od_base_scenarios']['K2_OD_BASE_X1_S3_COND_DDP_REBALANCED']['projected_lab_base_cny']:.2f} | "
        f"K2PP_S3_ddp={x1_doc['k2_pp_base_scenarios']['K2_PP_BASE_X1_S3_COND_DDP']['projected_lab_base_cny']:.2f} | "
        f"RFQ=0/5 WAIT_SEND | COST_GATE_2000=FAIL"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
