#!/usr/bin/env python3
"""
HALO-SAFETY-ICD-01 (IC01-CONV-04) Standalone Unpack-Safe Verifier.

Strictly implements CONV03-GPT-01 separation:
  1. --mode readonly (default):
     Strictly read-only verification of MANIFEST.json, SHA256SUMS.txt, zero unlisted
     files, standing governance invariants, and pre/post SHA-256 archive immutability.
     NEVER writes a single byte inside safety_icd_01/.
  2. --mode revalidate --out-dir <external_dir>:
     Runs live candidate validator tests (scripts/test_safety_icd_01_candidates.py),
     writing fresh results strictly into <external_dir> (rejects any path inside
     safety_icd_01/), and proves 100% of archived file hashes remain bit-exact unchanged.
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from candidate_validators import (
    _is_path_inside,
    run_isolated_revalidation,
    verify_archive_readonly,
)


def _check_invariants(root: Path) -> list[str]:
    errs: list[str] = []
    sc = json.loads((root / "SAFETY_CONTRACT_DRAFT.json").read_text(encoding="utf-8"))
    ve = json.loads((root / "VENDOR_EVIDENCE.json").read_text(encoding="utf-8"))
    icd = json.loads((root / "SYSTEM_ICD.json").read_text(encoding="utf-8"))
    eda = json.loads((root / "EDA_KNOWLEDGE_REVIEW.json").read_text(encoding="utf-8"))
    vr = json.loads((root / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
    so = json.loads((root / "SIGNOFF.json").read_text(encoding="utf-8"))

    if sc.get("status") != "DRAFT_WAIT_APPROVAL":
        errs.append("SAFETY_CONTRACT_DRAFT status must be DRAFT_WAIT_APPROVAL")
    if sc["governance_invariants"].get("historical_z1_16_of_16_fail_retained") is not True:
        errs.append("Historical 16/16 Z1 FAIL must be retained")
    if ve["governance"].get("zero_rfq_sent") is not True:
        errs.append("VENDOR_EVIDENCE must confirm zero_rfq_sent=True")
    if not str(icd["icd_01_bilateral_pogo_end_to_end"].get("overall_status", "")).startswith("UNKNOWN"):
        errs.append("SYSTEM_ICD Pogo status must remain UNKNOWN")
    if icd["icd_04_four_branch_current_observability"]["linear_algebra_proof"].get("rank_A") != 2:
        errs.append("SYSTEM_ICD 2-side matrix rank must equal 2")
    if eda["external_reference_pinned"]["isolation_compliance"].get("third_party_scripts_executed") is not False:
        errs.append("EDA_KNOWLEDGE_REVIEW must keep third_party_scripts_executed=False")
    if not vr.get("all_pass") or vr.get("failed") != 0:
        errs.append("VALIDATION_RESULTS.json must have all_pass=True and failed=0")
    if so["standing_governance_unchanged"].get("a0_wbs_progress") != "38/100 (unchanged)":
        errs.append("SIGNOFF WBS progress invariant violated")
    return errs


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify HALO-SAFETY-ICD-01 delivery (read-only or output-isolated revalidation).")
    parser.add_argument("--mode", choices=["readonly", "revalidate"], default="readonly")
    parser.add_argument("--out-dir", type=str, default=None, help="External directory for --mode revalidate (must be outside archive).")
    args = parser.parse_args()

    ro = verify_archive_readonly(ROOT)
    inv_errs = _check_invariants(ROOT)
    all_errs = list(ro["errors"]) + inv_errs

    if args.mode == "readonly":
        if all_errs:
            print("READONLY VERIFY FAILED:")
            for e in all_errs:
                print("  -", e)
            raise SystemExit(1)
        vr = json.loads((ROOT / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
        so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
        print(
            f"HALO-SAFETY-ICD-01 READONLY VERIFY PASS | manifest_files={ro['manifest_files']} | "
            f"sha256sums={ro['sha256sums_entries']} | archive_hashes_unchanged={ro['archive_hashes_unchanged']} | "
            f"archived_tests={vr['passed']}/{vr['total_tests']} | verdict={so['verdict']}"
        )
        return

    # Mode: revalidate (strictly output-isolated)
    out_dir = Path(args.out_dir).resolve() if args.out_dir else Path(tempfile.mkdtemp(prefix="halo_conv04_ext_reval_"))
    if _is_path_inside(out_dir, ROOT):
        raise SystemExit(f"CONV03-GPT-01 REJECTED: --out-dir ({out_dir}) MUST NOT be inside archive ({ROOT}).")

    def _run_live_subprocess(arch_root: Path) -> dict:
        fresh_val = out_dir / "LIVE_CANDIDATE_TESTS.json"
        cmd = [sys.executable, str(arch_root / "scripts" / "test_safety_icd_01_candidates.py"), "--output", str(fresh_val)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        payload = json.loads(fresh_val.read_text(encoding="utf-8")) if fresh_val.exists() else {}
        return {
            "command": cmd,
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "passed": payload.get("passed", 0),
            "total_tests": payload.get("total_tests", 0),
            "all_pass": payload.get("all_pass", False),
            "pass": (proc.returncode == 0 and payload.get("all_pass") is True),
        }

    rep = run_isolated_revalidation(ROOT, out_dir, _run_live_subprocess)
    if all_errs or not rep["pass"]:
        print("ISOLATED REVALIDATION FAILED:", all_errs, rep.get("verdict"))
        raise SystemExit(1)

    print(
        f"HALO-SAFETY-ICD-01 ISOLATED REVALIDATE PASS | live_tests={rep['live_revalidation_result']['passed']}/"
        f"{rep['live_revalidation_result']['total_tests']} | archive_hashes_unchanged={rep['archive_hashes_unchanged']} | "
        f"report={rep['written_report_path']}"
    )


if __name__ == "__main__":
    main()
