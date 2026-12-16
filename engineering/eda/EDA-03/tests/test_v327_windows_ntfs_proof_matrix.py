#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-L-06) — Native Windows 11 NTFS v3.2.7 Proof Atomicity & Semantics Probe
=================================================================================================
MUST execute natively on Windows NTFS (`os.name == "nt"`). Refuses to fake results on Linux/POSIX
(exits with EXIT_NOT_RUN=2 on non-Windows hosts).

Covers `R1K-EDA-PROOF-04` and honest Windows NTFS vs POSIX semantic boundaries:
  - SEC-L07A: Windows production mode unconditionally BLOCKED (rc=3) across all 6 ledger/checkpoint entrypoints.
  - SEC-L07B: Windows isolated Stage-4 proof commit fault injection (tmp write EIO, file fsync EIO, replace EIO) ->
              NEVER leaves DURABLY_COMMITTED on disk, NEVER truncates to 0 bytes, subsequent reads FAIL CLOSED (rc=3),
              locked recovery succeeds cleanly after fault clears & records honest Win32 MoveFileExW semantics.
  - SEC-L07C: Windows isolated Stage-2 data replace EIO + concurrent cleanup fsync EIO -> preserves intact
              PENDING_REPLACE_AND_DIR_FSYNC, does NOT swallow cleanup exception (rc=3), recovers cleanly after clear.
  - SEC-L07D: Native Windows NTFS case-insensitive protection of *.DURABILITY.JSON & *.DURABILITY.COMMITTING +
              live NTFS semantics check confirming Win32 MoveFileExW fails with PermissionError when destination
              is held open (proving Windows NTFS is NOT POSIX-equivalent; Windows production stays BLOCKED).
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import platform
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
EDA03_ROOT = SCRIPT_DIR.parent
TOOLS_DIR = EDA03_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _expect_err(fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any], Any]:
    try:
        v = fn()
        return None, None, {}, v
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {}), None


def main() -> int:
    if os.name != "nt":
        print(json.dumps({
            "suite": "EDA-03_IC01_R1_L_V327_WindowsNtfsProofMatrix",
            "status": "NOT_RUN",
            "reason": "Native Windows NTFS required (os.name != 'nt'); Linux simulation forbidden.",
        }, indent=2))
        return htc.EXIT_NOT_RUN

    real_fsync, real_replace, real_open = os.fsync, os.replace, os.open
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v327_win_ntfs_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"

        # ==================================================================
        # SEC-L07A: Windows Production Mode Unconditionally BLOCKED (rc=3)
        # ==================================================================
        rl_prod = htc.ReplayLedger(led, isolated_test_mode=False)
        prod_checks = {
            "validate_and_load": list(_expect_err(lambda: rl_prod.validate_and_load())[:2]),
            "preflight_check": list(_expect_err(lambda: rl_prod.preflight_check("SNAP1-FORMAL-W1", "n" * 20, "a" * 64))[:2]),
            "record_consumed": list(_expect_err(lambda: rl_prod.record_consumed("SNAP1-FORMAL-W1", "n" * 20, "a" * 64, "apply_patch", "b" * 64, "tx_w"))[:2]),
            "append_cp": list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=False))[:2]),
            "recover_cp": list(_expect_err(lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=False))[:2]),
            "load_cp": list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=False))[:2]),
        }
        # Note: load_cp fails with REPLAY_CHECKPOINT_IO_ERROR if cp absent; create isolated cp first and re-check prod load_cp!
        rl_iso = htc.ReplayLedger(led, isolated_test_mode=True)
        rl_iso.record_consumed("TEST-CAP-W01", "nonce_w01_00000001", "1" * 64, "apply_patch", "a" * 64, "tx_w01")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        prod_checks["load_cp"] = list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=False))[:2])

        ok_a = all(v == ["REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED", 3] for v in prod_checks.values())
        results.append({
            "test_id": "SEC-L07A_WINDOWS_PRODUCTION_UNCONDITIONALLY_BLOCKED",
            "defect_id": "R1K-EDA-PROOF-04",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": prod_checks,
            "passed": ok_a,
            "verdict": "PASS" if ok_a else "FAIL",
        })

        # ==================================================================
        # SEC-L07B: Windows Isolated Stage-4 Proof Fault Matrix (PROOF-04 Closure)
        # ==================================================================
        # 1) Exact PROOF-04: Stage-4 proof file fsync EIO (3rd fsync call in write: 1=data, 2=intent, 3=proof commit)
        f_cnt = [0]
        def _win_s4_fsync_eio(fd: int):
            f_cnt[0] += 1
            if f_cnt[0] == 3:
                raise OSError(errno.EIO, "WIN_STAGE4_PROOF_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _win_s4_fsync_eio  # type: ignore[assignment]
        try:
            e_wf, rc_wf, d_wf, _ = _expect_err(
                lambda: rl_iso.record_consumed("TEST-CAP-W02", "nonce_w02_00000002", "2" * 64, "apply_patch", "a" * 64, "tx_w02")
            )
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        p_wf_path = htc.durability_proof_path_for(led)
        p_wf_sz = p_wf_path.stat().st_size
        p_wf_doc = json.loads(p_wf_path.read_text(encoding="utf-8"))
        e_wf_load, rc_wf_load, _, _ = _expect_err(lambda: rl_iso.validate_and_load())
        # Recover cleanly after EIO clears
        rec_wf = htc.recover_replay_ledger_crash_state(rl_iso)
        p_wf_after = json.loads(p_wf_path.read_text(encoding="utf-8"))
        st_after_wf = rl_iso.validate_and_load()

        # 2) Stage-4 proof replace EIO on checkpoint commit
        r_cnt = [0]
        def _win_s4_rep_eio(src, dst, *a, **kw):
            if str(dst).endswith(htc.DURABILITY_PROOF_SUFFIX):
                r_cnt[0] += 1
                if r_cnt[0] == 2:  # 1=intent replace, 2=Stage-4 DURABLY_COMMITTED replace
                    raise OSError(errno.EIO, "WIN_STAGE4_PROOF_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _win_s4_rep_eio  # type: ignore[assignment]
        try:
            e_wr, rc_wr, d_wr, _ = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace = real_replace  # type: ignore[assignment]
        cp_wr_phase = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8")).get("phase")
        e_wr_load, rc_wr_load, _, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))
        rec_wr = htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)

        # 3) Stage-4 proof temp open/write EIO
        rl_iso.record_consumed("TEST-CAP-W03", "nonce_w03_00000003", "3" * 64, "apply_patch", "a" * 64, "tx_w03")
        o_cnt = [0]
        def _win_s4_open_eio(path, flags, *a, **kw):
            if isinstance(path, str) and ".durability.json.halo_aux_" in path:
                o_cnt[0] += 1
                if o_cnt[0] == 2:  # 1=intent, 2=Stage-4 DURABLY_COMMITTED
                    raise OSError(errno.EIO, "WIN_STAGE4_PROOF_OPEN_EIO")
            return real_open(path, flags, *a, **kw)

        os.open = _win_s4_open_eio  # type: ignore[assignment]
        try:
            e_wo, rc_wo, d_wo, _ = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.open = real_open  # type: ignore[assignment]
        cp_wo_phase = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8")).get("phase")
        rec_wo = htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)

        ok_b = (
            e_wf == "REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_wf == 3
            and d_wf.get("failure_stage") == "POST_REPLACE_PROOF_FILE_FSYNC_FAILED"
            and p_wf_sz > 0 and p_wf_doc.get("phase") == "PENDING_REPLACE_AND_DIR_FSYNC"
            and e_wf_load == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED" and rc_wf_load == 3
            and rec_wf.get("status") == "RECOVERED"
            and p_wf_after.get("phase") == "DURABLY_COMMITTED"
            and p_wf_after.get("platform_dir_fsync_supported") is False
            and p_wf_after.get("dir_fsync_confirmed") is False
            and p_wf_after.get("isolated_windows_file_fsync_only") is True
            and p_wf_after.get("windows_replace_semantics") == "WIN32_MOVEFILEEX_REPLACE_EXISTING_NON_POSIX_NO_DIR_FSYNC"
            and st_after_wf is not None and st_after_wf["sequence_number"] == 2
            and e_wr == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_wr == 3
            and d_wr.get("failure_stage") == "POST_REPLACE_PROOF_REPLACE_FAILED"
            and cp_wr_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
            and e_wr_load == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_wr_load == 3
            and rec_wr.get("status") == "RECOVERED"
            and e_wo == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_wo == 3
            and d_wo.get("failure_stage") == "POST_REPLACE_PROOF_TMP_WRITE_FAILED"
            and cp_wo_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
            and rec_wo.get("status") == "RECOVERED"
        )
        results.append({
            "test_id": "SEC-L07B_WINDOWS_STAGE4_PROOF_ATOMICITY_NEVER_TRUSTS_FAILED_COMMIT",
            "defect_id": "R1K-EDA-PROOF-04",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "fsync_eio": [e_wf, rc_wf, d_wf.get("failure_stage"), p_wf_sz, p_wf_doc.get("phase"), e_wf_load, rec_wf.get("status")],
                "replace_eio": [e_wr, rc_wr, d_wr.get("failure_stage"), cp_wr_phase, e_wr_load, rec_wr.get("status")],
                "tmp_open_eio": [e_wo, rc_wo, d_wo.get("failure_stage"), cp_wo_phase, rec_wo.get("status")],
                "windows_proof_semantics": {
                    "platform_dir_fsync_supported": p_wf_after.get("platform_dir_fsync_supported"),
                    "dir_fsync_confirmed": p_wf_after.get("dir_fsync_confirmed"),
                    "windows_replace_semantics": p_wf_after.get("windows_replace_semantics"),
                },
            },
            "passed": ok_b,
            "verdict": "PASS" if ok_b else "FAIL",
        })

        # ==================================================================
        # SEC-L07C: Windows Stage-2 Data Replace + Cleanup Fsync EIO (PROOF-02 on Windows)
        # ==================================================================
        led_sha_pre = sha(led)
        tripped = [False]
        def _win_rep_trip(src, dst, *a, **kw):
            if str(dst).endswith(led.name):
                tripped[0] = True
                raise OSError(errno.EIO, "WIN_STAGE2_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)
        def _win_fs_trip(fd: int):
            if tripped[0]:
                raise OSError(errno.EIO, "WIN_STAGE2_CLEANUP_FSYNC_EIO")
            return real_fsync(fd)

        os.replace, os.fsync = _win_rep_trip, _win_fs_trip  # type: ignore[assignment]
        try:
            e_w2, rc_w2, d_w2, _ = _expect_err(
                lambda: rl_iso.record_consumed("TEST-CAP-W04", "nonce_w04_00000004", "4" * 64, "apply_patch", "a" * 64, "tx_w04")
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync  # type: ignore[assignment]
        w2_pdoc = json.loads(htc.durability_proof_path_for(led).read_text(encoding="utf-8"))
        rec_w2 = htc.recover_replay_ledger_crash_state(rl_iso)

        ok_c = (
            e_w2 == "REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_w2 == 3
            and d_w2.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED"
            and d_w2.get("proof_state_uncertain") is True
            and sha(led) == led_sha_pre
            and w2_pdoc.get("phase") == "PENDING_REPLACE_AND_DIR_FSYNC"
            and w2_pdoc.get("prev_file_sha256") == led_sha_pre
            and rec_w2.get("status") == "RECOVERED"
            and rl_iso.validate_and_load()["sequence_number"] == 3
        )
        results.append({
            "test_id": "SEC-L07C_WINDOWS_STAGE2_REPLACE_PLUS_CLEANUP_EIO_RECOVERABLE",
            "defect_id": "R1K-EDA-PROOF-02 / PROOF-04",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "stacked_err": [e_w2, rc_w2, d_w2.get("failure_stage"), d_w2.get("proof_state_uncertain")],
                "led_unchanged": sha(led) == led_sha_pre,
                "pending_phase_preserved": w2_pdoc.get("phase"),
                "recovery_status": rec_w2.get("status"),
            },
            "passed": ok_c,
            "verdict": "PASS" if ok_c else "FAIL",
        })

        # ==================================================================
        # SEC-L07D: Native NTFS Case-Insensitive Guard + Real MoveFileExW vs POSIX Non-Equivalence Probe
        # ==================================================================
        ok_ci_json, err_ci_json, _ = htc.validate_auxiliary_output_path(
            ld / "REPLAY_LEDGER.JSON.DURABILITY.JSON", isolated_test_mode=True, purpose="report"
        )
        ok_ci_bar, err_ci_bar, _ = htc.validate_auxiliary_output_path(
            cd / "LEDGER_CHECKPOINT.JSONL.DURABILITY.COMMITTING", isolated_test_mode=True, purpose="report"
        )
        # Real NTFS semantics probe: attempt os.replace over an open file handle (POSIX allows rename over open reader;
        # Windows NTFS MoveFileExW fails with PermissionError / WinError 32 — proving non-equivalence!)
        ntfs_a = tdp / "ntfs_dst.txt"
        ntfs_b = tdp / "ntfs_src.txt"
        ntfs_a.write_text("old", encoding="utf-8")
        ntfs_b.write_text("new", encoding="utf-8")
        ntfs_open_replace_err: Optional[str] = None
        with ntfs_a.open("rb") as _held_reader:
            try:
                os.replace(ntfs_b, ntfs_a)
                ntfs_open_replace_err = "SUCCEEDED"
            except OSError as exc:
                ntfs_open_replace_err = f"{type(exc).__name__}(winerror={getattr(exc, 'winerror', None)})"
        # Clean replace when unheld succeeds
        if ntfs_b.exists():
            os.replace(ntfs_b, ntfs_a)
        ntfs_unheld_ok = ntfs_a.read_text(encoding="utf-8") == "new"

        ok_d = (
            ok_ci_json is False and err_ci_json == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and ok_ci_bar is False and err_ci_bar == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and ntfs_open_replace_err is not None and "PermissionError" in ntfs_open_replace_err
            and ntfs_unheld_ok is True
            and htc.ENGINE_VERSION == "3.2.7"
        )
        results.append({
            "test_id": "SEC-L07D_WINDOWS_NTFS_CASE_GUARD_AND_REAL_MOVEFILEEX_NON_POSIX_SEMANTICS",
            "defect_id": "R1K-EDA-PROOF-04",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "ci_durability_json_blocked": err_ci_json,
                "ci_durability_committing_blocked": err_ci_bar,
                "ntfs_replace_over_open_reader": ntfs_open_replace_err,
                "ntfs_replace_when_unheld_ok": ntfs_unheld_ok,
                "posix_equivalence_claimed": False,
                "windows_production_status": "BLOCKED",
            },
            "passed": ok_d,
            "verdict": "PASS" if ok_d else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    report = {
        "suite": "EDA-03_IC01_R1_L_V327_WindowsNtfsProofMatrix",
        "task_id": "IC01-R1-L-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "os_name": os.name,
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "native_windows_kicad9_cli": "NOT_RUN (KiCad 9.0.9 runtime resides in WSL2)",
            "windows_production_status": "BLOCKED (rc=3)",
        },
        "summary": {
            "total": len(results),
            "passed": passed_count,
            "failed": len(results) - passed_count,
            "all_passed": all_pass,
        },
        "tests": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    out_json = ev_dir / "V327_WINDOWS_NTFS_PROOF_MATRIX_RESULTS.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "suite": report["suite"],
        "engine_version": htc.ENGINE_VERSION,
        "summary": report["summary"],
        "tests": [(r["test_id"], r["verdict"]) for r in results],
        "report": str(out_json),
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
