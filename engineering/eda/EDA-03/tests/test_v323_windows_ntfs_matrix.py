#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-G-06) — Native Windows NTFS v3.2.3 Security Matrix (`test_v323_windows_ntfs_matrix.py`).
Must run natively on Windows (`os.name == 'nt'`); returns `NOT_RUN (2)` on non-Windows hosts so POSIX never impersonates NTFS.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

EDA03_ROOT = Path(__file__).resolve().parent.parent
if str(EDA03_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(EDA03_ROOT / "tools"))
import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def main() -> int:
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        rep_nr = {
            "suite": "EDA-03_IC01_R1_G_WindowsNTFSV323Matrix",
            "engine_version": htc.ENGINE_VERSION,
            "overall_status": "NOT_RUN",
            "exit_code": 2,
            "reason": "Requires native Windows NTFS (os.name == 'nt').",
        }
        print(json.dumps(rep_nr, indent=2))
        return 2

    t0 = time.time()
    results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="eda03_v323_ntfs_") as td:
        tdp = Path(td)
        # 1. Mixed-case NTFS canonical path hash stability + target_class mutual exclusion
        f_repo = tdp / "fake_repo"
        (f_repo / ".git").mkdir(parents=True)
        (f_repo / "engineering" / "master_r5_r6_r3").mkdir(parents=True)
        formal_pcb = f_repo / "engineering" / "master_r5_r6_r3" / "PCB2.kicad_pcb"
        formal_pcb.write_bytes(b"(kicad_pcb_formal)")
        formal_mixed = f_repo / "Engineering" / "MASTER_R5_R6_R3" / "pcb2.KICAD_PCB"
        before_f_sha = sha(formal_pcb)

        sb_dir = tdp / "IsoWorkspace" / "Sub"
        sb_dir.mkdir(parents=True)
        sb_pcb = sb_dir / "TestTarget.kicad_pcb"
        sb_pcb.write_bytes(b"(kicad_pcb_test)")
        sb_mixed = tdp / "ISOWORKSPACE" / "sub" / "testtarget.KICAD_PCB"

        h_sb_1 = htc.canonical_fs_path_sha256(sb_pcb)
        h_sb_2 = htc.canonical_fs_path_sha256(sb_mixed)
        ok_test_on_formal, err_tf, _ = htc.validate_governed_write_target(
            formal_mixed, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )
        ok_formal_on_sb, err_fsb, _ = htc.validate_governed_write_target(
            sb_mixed, isolated_test_mode=False, expected_target_class="FORMAL_SNAP1"
        )
        ok_test_on_sb, err_tsb, _ = htc.validate_governed_write_target(
            sb_mixed, isolated_test_mode=False, expected_target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"
        )
        # Verify mixed-case allowed_output_root_sha256 binding on NTFS
        ok_ob, err_ob, _ = htc.verify_output_path_against_binding(
            sb_mixed, {"allowed_output_root_sha256": htc.canonical_fs_path_sha256(tdp / "isoworkspace")}
        )

        p1 = (
            h_sb_1 == h_sb_2
            and not ok_test_on_formal and err_tf == "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION"
            and not ok_formal_on_sb and err_fsb == "TARGET_CLASS_PATH_MUTUAL_EXCLUSION_VIOLATION"
            and ok_test_on_sb and err_tsb is None
            and ok_ob and err_ob is None
            and sha(formal_pcb) == before_f_sha
        )
        results.append({
            "test_id": "SEC-G07A_WINDOWS_NTFS_CANONICAL_PATH_HASH_AND_CLASS_EXCLUSION",
            "gap_id": "GAP-V322-M04-01",
            "before_sha256": {"formal_pcb": before_f_sha},
            "after_sha256": {"formal_pcb": sha(formal_pcb)},
            "actual": {
                "mixed_case_hash_identical": h_sb_1 == h_sb_2,
                "test_class_on_mixed_formal": [ok_test_on_formal, err_tf],
                "formal_class_on_ntfs_temp": [ok_formal_on_sb, err_fsb],
                "test_class_on_ntfs_sandbox": [ok_test_on_sb, err_tsb],
                "mixed_case_output_root_match": [ok_ob, err_ob],
            },
            "passed": p1,
            "verdict": "PASS" if p1 else "FAIL",
        })

        # 2. Mixed-case QA split credential basenames & production fail-closed rc=3 on Windows NTFS
        qa_checks = {}
        for nm in ("qa_platform_capability_admission.json", "Qa_Formal_Target_Clearance.json", "signoff.json", "manifest.json"):
            ok_q, err_q, _ = htc.validate_auxiliary_output_path(sb_dir / nm)
            qa_checks[nm] = [ok_q, err_q]
        tr_win, err_win, rc_win, _ = htc.load_pinned_trust_root(isolated_test_mode=False)
        p2 = (
            all(v == [False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"] for v in qa_checks.values())
            and tr_win is None and rc_win == 3 and err_win == "PRODUCTION_TRUST_ROOT_UNDEPLOYED"
        )
        results.append({
            "test_id": "SEC-G07B_WINDOWS_NTFS_SPLIT_QA_BASENAMES_AND_PROD_FAIL_CLOSED",
            "gap_id": "GAP-V322-M04-03",
            "actual": {"qa_basename_blocks": qa_checks, "prod_fail_closed": [err_win, rc_win]},
            "passed": p2,
            "verdict": "PASS" if p2 else "FAIL",
        })

    passed = sum(1 for r in results if r["passed"])
    all_pass = passed == len(results)
    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report = {
        "suite": "EDA-03_IC01_R1_G_WindowsNTFSV323Matrix",
        "task_id": "IC01-R1-G-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": ts_utc,
        "os_name": os.name,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "bound_source_sha256": {
            "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(EDA03_ROOT / "tools/halo_trust_core.py"),
        },
        "overall_status": "PASS" if all_pass else "FAIL",
        "exit_code": 0 if all_pass else 1,
        "elapsed_s": round(time.time() - t0, 3),
        "passed_count": passed,
        "total_count": len(results),
        "results": results,
    }
    (ev_dir / "V323_WINDOWS_NTFS_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    log_lines = [
        "=== ZYD HALO EDA-03 (IC01-R1-G-06) Native Windows NTFS v3.2.3 Security Matrix ===",
        f"Timestamp UTC: {ts_utc}",
        f"Platform: {platform.platform()} (os.name={os.name})",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"Engine Version: {htc.ENGINE_VERSION}",
        "Command: python engineering/eda/EDA-03/tests/test_v323_windows_ntfs_matrix.py",
        "-" * 88,
    ]
    for r in results:
        log_lines.append(f"[{r['verdict']}] {r['test_id']} ({r['gap_id']})")
        print(f"[{r['verdict']}] {r['test_id']} ({r['gap_id']})")
    log_lines.append(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v323_windows_ntfs": f"{passed}/{len(results)}",
        "overall_status": report["overall_status"],
    }, indent=2))
    log_lines.extend(["-" * 88, f"ACTUAL_EXIT_CODE={report['exit_code']}"])
    (ev_dir / "V323_WINDOWS_NTFS_MATRIX_LOG.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v323_windows_ntfs": f"{passed}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
