#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-E) — Native Windows NTFS Filesystem Security Suite (`test_v322_windows_ntfs_security.py`, v3.2.2).

MUST execute natively on Windows (`os.name == 'nt'`) on an isolated synthetic directory under
`tempfile.gettempdir()` (NEVER touches real MASTER, real repo, or production trust root).
If invoked on non-Windows OS, exits with code 3 (`BLOCKED`) rather than pretending POSIX tests
substitute for native Windows NTFS verification!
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

TESTS_DIR = Path(__file__).resolve().parent
EDA03_ROOT = TESTS_DIR.parent
TOOLS_DIR = EDA03_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def main() -> int:
    t0 = time.time()
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)

    if os.name != "nt":
        rep = {
            "suite": "EDA-03_IC01_R1_E_NativeWindowsNTFSSecuritySuite",
            "engine_version": htc.ENGINE_VERSION,
            "os_name": os.name,
            "overall_status": "BLOCKED",
            "exit_code": 3,
            "reason": "Native Windows NTFS host (`os.name == 'nt'`) required; refusing to substitute POSIX execution.",
        }
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 3

    results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="eda03_v322_win_ntfs_") as td:
        tdp = Path(td)
        # Isolated synthetic repo & sibling worktree on real Windows NTFS (%TEMP%)
        w_repo = tdp / "iso_win_repo"
        (w_repo / ".git").mkdir(parents=True)
        (w_repo / "contracts").mkdir()
        w_bl = w_repo / "contracts" / "BASELINE_LOCK.json"
        w_bl.write_text('{"win_ntfs_sentinel":true}\n', encoding="utf-8")
        w_bl_sha = sha(w_bl)

        w_m_pcb = w_repo / "engineering" / "master_r5_r6_r3" / "eco_staging_candidate" / "kicad_project" / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        w_m_pcb.parent.mkdir(parents=True)
        w_m_pcb.write_text("(kicad_pcb)\n", encoding="utf-8")
        w_m_sha = sha(w_m_pcb)

        w_ed_bl = w_repo / "engineering" / "eda" / "EDA-02" / "baseline_locked" / "BASELINE_SNAPSHOT.json"
        w_ed_bl.parent.mkdir(parents=True)
        w_ed_bl.write_text('{"locked":true}\n', encoding="utf-8")
        w_ed_bl_sha = sha(w_ed_bl)

        w_sib = tdp / "sibling_master_worktree"
        w_sib.mkdir()
        (w_sib / ".git").write_text("gitdir: C:\\synthetic_gitdir\n", encoding="utf-8")
        (w_sib / "contracts").mkdir()
        w_sib_bl = w_sib / "contracts" / "BASELINE_LOCK.json"
        w_sib_bl.write_text('{"sibling_win_sentinel":true}\n', encoding="utf-8")
        w_sib_sha = sha(w_sib_bl)

        # Real Windows NTFS non-repo scratch sandbox
        w_scratch = tdp / "win_scratch_sandbox"
        w_scratch.mkdir()
        w_tmp_upper_bl = w_scratch / "BASELINE_LOCK.json"
        w_tmp_upper_bl.write_text('{"tmp_upper_sentinel":true}\n', encoding="utf-8")
        w_tmp_upper_sha = sha(w_tmp_upper_bl)
        w_tmp_mtr = w_scratch / "Master_Trust_Root.json"
        w_tmp_mtr.write_text('{"tmp_mtr_sentinel":true}\n', encoding="utf-8")
        w_tmp_mtr_sha = sha(w_tmp_mtr)

        # SEC-E05A: Windows NTFS mixed-case formal path classification & worktree containment
        mc_master = w_repo / "Engineering" / "Master_R5_R6_R3" / "eco_staging_candidate" / "kicad_project" / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        mc_contracts = w_repo / "CONTRACTS" / "baseline_lock.json"
        mc_eda_locked = w_repo / "Engineering" / "EDA" / "EDA-02" / "BASELINE_LOCKED" / "BASELINE_SNAPSHOT.json"
        mc_sib_con = w_sib / "CONTRACTS" / "baseline_lock.json"

        ci_det = htc.is_path_on_case_insensitive_fs(w_scratch)
        same_mas = os.path.samefile(str(w_m_pcb), str(mc_master))
        same_con = os.path.samefile(str(w_bl), str(mc_contracts))
        fp_mas = htc.is_formal_protected_path(mc_master)
        fp_con = htc.is_formal_protected_path(mc_contracts)
        fp_edl = htc.is_formal_protected_path(mc_eda_locked)
        fp_sib = htc.is_formal_protected_path(mc_sib_con)

        # Worktree containment with mixed-case path & drive letter
        mc_repo_root = tdp / "ISO_WIN_REPO"
        same_wt = htc._same_fs_path(w_repo, mc_repo_root)
        ok_wt_rel, _ = htc._is_relative_to_fs(mc_eda_locked, w_repo / "engineering" / "eda")
        ok_sb_wt, err_sb_wt, _ = htc.validate_isolated_sandbox_path(w_repo / "Engineering" / "EDA" / "x.kicad_pcb")
        ok_sb_legit, err_sb_legit, _ = htc.validate_isolated_sandbox_path(w_scratch / "legit_pcb.kicad_pcb")

        ok_5a = (
            ci_det is True and same_mas and same_con
            and fp_mas and fp_con and fp_edl and fp_sib
            and same_wt and ok_wt_rel
            and (not ok_sb_wt) and err_sb_wt == "ISOLATED_TEST_MODE_INSIDE_GIT_WORKTREE_FORBIDDEN"
            and ok_sb_legit and err_sb_legit is None
        )
        results.append({
            "test_id": "SEC-E05A_WINDOWS_NTFS_MIXED_CASE_FORMAL_PATHS_AND_WORKTREE",
            "defect_id": "V321-FS-01",
            "group": "B_filesystem_windows_ntfs",
            "os_name": os.name,
            "tool_version": htc.ENGINE_VERSION,
            "expected": "Native Windows NTFS ci=True; all mixed-case formal/sibling paths protected; mixed-case worktree containment accurate; isolated temp sandbox allowed",
            "actual": {
                "ci_detected": ci_det,
                "samefile_master": same_mas,
                "samefile_contracts": same_con,
                "fp_master": fp_mas,
                "fp_contracts": fp_con,
                "fp_eda_locked": fp_edl,
                "fp_sibling_contracts": fp_sib,
                "same_wt_mixed_case": same_wt,
                "rel_eda_mixed_case": ok_wt_rel,
                "sandbox_blocks_worktree_eda": [ok_sb_wt, err_sb_wt],
                "sandbox_allows_temp_copy": [ok_sb_legit, err_sb_legit],
            },
            "passed": ok_5a,
            "verdict": "PASS" if ok_5a else "FAIL",
        })

        # SEC-E05B: Windows NTFS case-insensitive protected auxiliary basenames + legit write + prod fail-closed
        # Notice on NTFS `w_scratch / "baseline_lock.json"` aliases `w_scratch / "BASELINE_LOCK.json"`!
        aux_upper = htc.validate_auxiliary_output_path(w_scratch / "BASELINE_LOCK.json")
        aux_lower = htc.validate_auxiliary_output_path(w_scratch / "baseline_lock.json")
        aux_mtr = htc.validate_auxiliary_output_path(w_scratch / "Master_Trust_Root.json")
        aux_sha = htc.validate_auxiliary_output_path(w_scratch / "sha256sums.txt")
        aux_qa = htc.validate_auxiliary_output_path(w_scratch / "Qa_Admission.json")
        aux_formal = htc.validate_auxiliary_output_path(mc_contracts)

        safe_write_blocked = True
        for bad_target in (w_scratch / "baseline_lock.json", w_scratch / "Master_Trust_Root.json", mc_contracts, mc_sib_con):
            try:
                htc.safe_write_auxiliary_file(bad_target, '{"overwritten":true}\n', purpose="win_ntfs_neg_probe")
                safe_write_blocked = False
            except PermissionError:
                pass

        # Legitimate Windows NTFS auxiliary write in %TEMP%
        legit_win_out = w_scratch / "valid_win_report.json"
        htc.safe_write_auxiliary_file(legit_win_out, '{"win_legit":true}\n', purpose="win_ntfs_pos_probe")
        legit_written = legit_win_out.exists() and "win_legit" in legit_win_out.read_text(encoding="utf-8")

        # Production fail-closed on Windows
        _, prod_err, prod_rc, _ = htc.load_pinned_trust_root(isolated_test_mode=False)

        ok_5b = (
            aux_upper[:2] == (False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN")
            and aux_lower[:2] == (False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN")
            and aux_mtr[:2] == (False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN")
            and aux_sha[:2] == (False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN")
            and aux_qa[:2] == (False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN")
            and aux_formal[:2] == (False, "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN")
            and safe_write_blocked
            and legit_written
            and prod_rc == 3 and prod_err == "PRODUCTION_TRUST_ROOT_UNDEPLOYED"
            and sha(w_bl) == w_bl_sha
            and sha(w_m_pcb) == w_m_sha
            and sha(w_ed_bl) == w_ed_bl_sha
            and sha(w_sib_bl) == w_sib_sha
            and sha(w_tmp_upper_bl) == w_tmp_upper_sha
            and sha(w_tmp_mtr) == w_tmp_mtr_sha
        )
        results.append({
            "test_id": "SEC-E05B_WINDOWS_NTFS_PROTECTED_BASENAMES_LEGIT_WRITE_AND_PROD_FAIL_CLOSED",
            "defect_id": "V321-FS-01",
            "group": "B_filesystem_windows_ntfs",
            "os_name": os.name,
            "tool_version": htc.ENGINE_VERSION,
            "before_sha256": {
                "contracts_bl": w_bl_sha, "master_pcb": w_m_sha, "eda_locked": w_ed_bl_sha,
                "sibling_bl": w_sib_sha, "tmp_baseline_lock": w_tmp_upper_sha, "tmp_master_trust_root": w_tmp_mtr_sha,
            },
            "after_sha256": {
                "contracts_bl": sha(w_bl), "master_pcb": sha(w_m_pcb), "eda_locked": sha(w_ed_bl),
                "sibling_bl": sha(w_sib_bl), "tmp_baseline_lock": sha(w_tmp_upper_bl), "tmp_master_trust_root": sha(w_tmp_mtr),
            },
            "expected": "All case variants of protected basenames blocked on Windows NTFS with 0-byte drift; legitimate report write succeeds; prod mode fails closed rc=3",
            "actual": {
                "aux_UPPER_BASELINE_LOCK": list(aux_upper[:2]),
                "aux_lower_baseline_lock": list(aux_lower[:2]),
                "aux_Master_Trust_Root": list(aux_mtr[:2]),
                "aux_sha256sums_lower": list(aux_sha[:2]),
                "aux_Qa_Admission": list(aux_qa[:2]),
                "aux_formal_CONTRACTS": list(aux_formal[:2]),
                "safe_write_all_4_blocked": safe_write_blocked,
                "legit_win_write_ok": legit_written,
                "win_prod_fail_closed": [prod_err, prod_rc],
            },
            "passed": ok_5b,
            "verdict": "PASS" if ok_5b else "FAIL",
        })

    passed = sum(1 for r in results if r["passed"])
    all_pass = passed == len(results)
    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report = {
        "suite": "EDA-03_IC01_R1_E_NativeWindowsNTFSSecuritySuite",
        "engine_version": htc.ENGINE_VERSION,
        "bound_source_sha256": {
            "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(EDA03_ROOT / "tools/halo_trust_core.py"),
            "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py": sha(EDA03_ROOT / "tools/halo_patch_engine_v3.py"),
            "engineering/eda/EDA-02/scripts/halo_v2_hybrid_router.py": sha(EDA03_ROOT.parent / "EDA-02/scripts/halo_v2_hybrid_router.py"),
        },
        "timestamp_utc": ts_utc,
        "os_name": os.name,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "execution_mode": "NATIVE_WINDOWS_NTFS_ISOLATED_TEMP_SANDBOX",
        "production_trust_root_deployed": False,
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if all_pass else "FAIL",
        "exit_code": 0 if all_pass else 1,
        "elapsed_s": round(time.time() - t0, 3),
        "passed_count": passed,
        "total_count": len(results),
        "results": results,
    }
    (ev_dir / "V322_WINDOWS_NTFS_SECURITY_TESTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    log_lines = [
        "=== ZYD HALO EDA-03 (IC01-R1-E) Native Windows NTFS Security Suite (v3.2.2) ===",
        f"Timestamp UTC: {ts_utc}",
        f"Platform: {platform.platform()} (os.name={os.name})",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"Engine Version: {htc.ENGINE_VERSION}",
        "Command: python engineering/eda/EDA-03/tests/test_v322_windows_ntfs_security.py",
        "-" * 88,
    ]
    for r in results:
        log_lines.append(f"[{r['verdict']}] {r['test_id']} (defect={r['defect_id']})")
        print(f"[{r['verdict']}] {r['test_id']} (defect={r['defect_id']})")
    log_lines.append(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "windows_ntfs_security": f"{passed}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    log_lines.extend(["-" * 88, f"ACTUAL_EXIT_CODE={report['exit_code']}"])
    (ev_dir / "V322_WINDOWS_NTFS_SECURITY_LOG.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "windows_ntfs_security": f"{passed}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
