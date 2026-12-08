#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-M-01 — Q02 & Q04 Independent Persistence, 7-CLI, and Adversarial Audit
========================================================================================
Independently probes HALO EDA Executor v3.2.7 (`374018b7bfbea621a95bfebc5d33f70ca6fcb2b9`)
on isolated copies (ZERO modification to 06 source tree, ZERO production keys/ledger).

Modes:
  - `posix`:   ADV-M01 (all 6 proof-commit steps + fresh subprocess),
               ADV-M02 (stacked faults, Stage-2 rollback, pre-proof upgrade edge case, SHA drift),
               ADV-M03 (mutual-pending, pending_commits + pending checkpoint, concurrent mp recovery,
                        tampered/corrupt/symlink/hardlink/mismatched barrier & proof),
               ADV-M04 (all 7 CLI entrypoints under barrier/SYNC_PENDING/target-mismatch/prod-guard
                        with real KiCad 9.0.9 + static verify-only & 0-ftruncate check).
  - `windows`: ADV-M05 (native Windows 11 NTFS Stage-4 tmp/fsync/replace EIO, Stage-2 stacked EIO,
                        pre-proof upgrade edge case, case-insensitive barrier/proof guard,
                        unconditional Windows production block rc=3).
"""
from __future__ import annotations

import errno
import hashlib
import json
import multiprocessing as mp
import os
import platform
import re
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def expect_rl_err(htc, fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any]]:
    try:
        val = fn()
        return None, 0, {"return": val}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})


def fresh_subprocess_check(tools_dir: Path, code: str) -> Tuple[int, Dict[str, Any]]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(tools_dir)
    cp = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    try:
        data = json.loads(cp.stdout.strip())
    except Exception:
        data = {"raw_stdout": cp.stdout[-400:], "raw_stderr": cp.stderr[-400:]}
    return cp.returncode, data


def _mp_worker_recover(args: Tuple[str, str, str, str]) -> Tuple[str, int, Any]:
    tools_s, mode, led_s, cp_s = args
    if tools_s not in sys.path:
        sys.path.insert(0, tools_s)
    import halo_trust_core as htc  # noqa: E402
    try:
        if mode == "ledger":
            rl = htc.ReplayLedger(Path(led_s), isolated_test_mode=True, checkpoint_path=Path(cp_s))
            r = htc.recover_replay_ledger_crash_state(rl)
            return ("OK", 0, r.get("status"))
        elif mode == "checkpoint":
            r = htc.recover_external_checkpoint_durability(Path(led_s), Path(cp_s), isolated_test_mode=True)
            return ("OK", 0, r.get("status"))
        else:
            rl = htc.ReplayLedger(Path(led_s), isolated_test_mode=True, checkpoint_path=Path(cp_s))
            rl.record_consumed("TEST-MP-1", "nonce_mp_race", "9" * 64, "apply_patch", "a" * 64, f"tx_mp_{os.getpid()}")
            return ("OK", 0, "CONSUMED")
    except htc.ReplayLedgerError as exc:
        return (exc.failure_code, exc.exit_code, None)


def run_posix_suite(repo: Path) -> Dict[str, Any]:
    tools_dir = repo / "engineering/eda/EDA-03/tools"
    tests_dir = repo / "engineering/eda/EDA-03/tests"
    sys.path.insert(0, str(tools_dir))
    sys.path.insert(0, str(tests_dir))
    import halo_trust_core as htc  # noqa: E402
    import halo_patch_engine_v3 as hp3  # noqa: E402
    import pcbnew  # noqa: E402
    import test_crypto_fixtures as tcf  # noqa: E402

    real_open, real_fsync, real_replace, real_unlink = os.open, os.fsync, os.replace, os.unlink
    out: Dict[str, Any] = {
        "mode": "POSIX_WSL2",
        "engine_version": htc.ENGINE_VERSION,
        "python": sys.version.split()[0],
    }

    # =========================================================================
    # ADV-M01: Complete 6-Step Stage-4 Proof-Commit Matrix + Fresh Subprocesses
    # =========================================================================
    m01: Dict[str, Any] = {}
    for step_case in [
        "step1_proof_tmp_open_eio",
        "step2_proof_file_fsync_eio",
        "step3a_barrier_replace_eio",
        "step3b_barrier_dir_fsync_eio",
        "step4_proof_replace_eio",
        "step5_proof_dir_fsync_eio",
        "step6a_barrier_unlink_eio",
        "step6b_post_unlink_dir_fsync_eio",
    ]:
        with tempfile.TemporaryDirectory(prefix=f"adv_m01_{step_case}_") as td:
            tdp = Path(td)
            ld, cd = tdp / "led_dom", tdp / "cp_dom"
            ld.mkdir(); cd.mkdir()
            led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
            rl = htc.ReplayLedger(led, isolated_test_mode=True)
            rl.record_consumed("CAP-M1-1", "nonce_m1_1", "1" * 64, "apply_patch", "a" * 64, "tx_m1_1")
            htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            rl.record_consumed("CAP-M1-2", "nonce_m1_2", "2" * 64, "apply_patch", "a" * 64, "tx_m1_2")

            cd_st = os.stat(str(cd))
            cd_id = (cd_st.st_dev, cd_st.st_ino)
            st_flags = {"stage3_dir_done": False, "dir_fsync_n": 0, "reg_after_s3": 0}

            def _w_open(path, flags, mode=0o777, *, dir_fd=None):
                if step_case == "step1_proof_tmp_open_eio" and st_flags["stage3_dir_done"] and ".durability.json.halo_aux_" in str(path):
                    raise OSError(errno.EIO, "ADV_M01_STEP1_TMP_OPEN_EIO")
                return real_open(path, flags, mode, dir_fd=dir_fd) if dir_fd is not None else real_open(path, flags, mode)

            def _w_fsync(fd: int):
                st = os.fstat(fd)
                if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                    st_flags["dir_fsync_n"] += 1
                    n = st_flags["dir_fsync_n"]
                    # n=1 is Stage 3 (target replace dir_fd fsync); n=2 is Step 3b (barrier); n=3 is Step 5 (proof); n=4 is Step 6b (post-unlink)
                    if n == 1:
                        real_fsync(fd)
                        st_flags["stage3_dir_done"] = True
                        return
                    if step_case == "step3b_barrier_dir_fsync_eio" and n == 2:
                        raise OSError(errno.EIO, "ADV_M01_STEP3B_BARRIER_DIR_FSYNC_EIO")
                    if step_case == "step5_proof_dir_fsync_eio" and n == 3:
                        raise OSError(errno.EIO, "ADV_M01_STEP5_PROOF_DIR_FSYNC_EIO")
                    if step_case == "step6b_post_unlink_dir_fsync_eio" and n == 4:
                        raise OSError(errno.EIO, "ADV_M01_STEP6B_POST_UNLINK_DIR_FSYNC_EIO")
                elif stat.S_ISREG(st.st_mode) and st_flags["stage3_dir_done"]:
                    st_flags["reg_after_s3"] += 1
                    if step_case == "step2_proof_file_fsync_eio" and st_flags["reg_after_s3"] == 1:
                        raise OSError(errno.EIO, "ADV_M01_STEP2_PROOF_FILE_FSYNC_EIO")
                return real_fsync(fd)

            def _w_replace(src, dst, *a, **kw):
                if st_flags["stage3_dir_done"]:
                    if step_case == "step3a_barrier_replace_eio" and str(dst).endswith(".durability.committing"):
                        raise OSError(errno.EIO, "ADV_M01_STEP3A_BARRIER_REPLACE_EIO")
                    if step_case == "step4_proof_replace_eio" and str(dst).endswith(".durability.json"):
                        raise OSError(errno.EIO, "ADV_M01_STEP4_PROOF_REPLACE_EIO")
                return real_replace(src, dst, *a, **kw)

            def _w_unlink(path, *, dir_fd=None):
                if step_case == "step6a_barrier_unlink_eio" and st_flags["stage3_dir_done"] and str(path).endswith(".durability.committing"):
                    raise OSError(errno.EIO, "ADV_M01_STEP6A_BARRIER_UNLINK_EIO")
                return real_unlink(path, dir_fd=dir_fd) if dir_fd is not None else real_unlink(path)

            os.open, os.fsync, os.replace, os.unlink = _w_open, _w_fsync, _w_replace, _w_unlink
            try:
                err, rc, det = expect_rl_err(
                    htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
                )
            finally:
                os.open, os.fsync, os.replace, os.unlink = real_open, real_fsync, real_replace, real_unlink

            proof_p = htc.durability_proof_path_for(cp)
            barrier_p = htc.durability_barrier_path_for(cp)
            proof_sz = proof_p.stat().st_size if proof_p.exists() else -1
            proof_phase = json.loads(proof_p.read_text(encoding="utf-8")).get("phase") if proof_sz > 0 else "0B"
            barrier_exists = barrier_p.exists()

            # Fresh subprocess read BEFORE recovery!
            sub_rc_pre, sub_data_pre = fresh_subprocess_check(
                tools_dir,
                f"import json; from pathlib import Path; import halo_trust_core as h\n"
                f"try:\n  r = h.load_and_verify_external_checkpoint(Path({str(cp)!r}), isolated_test_mode=True)\n"
                f"  print(json.dumps({{'ok': True, 'seq': r[0]['ledger_sequence_number']}}))\n"
                f"except h.ReplayLedgerError as e:\n"
                f"  print(json.dumps({{'ok': False, 'code': e.failure_code, 'rc': e.exit_code, 'state': (e.detail or {{}}).get('durability_state')}}))\n"
            )

            # Locked recovery after fault clears
            rec_err, rec_rc, rec_det = expect_rl_err(
                htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
            )
            sub_rc_post, sub_data_post = fresh_subprocess_check(
                tools_dir,
                f"import json; from pathlib import Path; import halo_trust_core as h\n"
                f"r = h.load_and_verify_external_checkpoint(Path({str(cp)!r}), isolated_test_mode=True)\n"
                f"print(json.dumps({{'ok': True, 'seq': r[0]['ledger_sequence_number'], 'barrier_exists': h.durability_barrier_path_for(Path({str(cp)!r})).exists()}}))\n"
            )
            m01[step_case] = {
                "injected_err": [err, rc, det.get("failure_stage")],
                "proof_bytes": proof_sz,
                "proof_phase_on_disk": proof_phase,
                "barrier_exists_on_disk": barrier_exists,
                "fresh_subproc_pre_recovery": sub_data_pre,
                "recover_rc": rec_rc,
                "recover_status": rec_det.get("return", {}).get("status") if rec_err is None else rec_err,
                "fresh_subproc_post_recovery": sub_data_post,
            }
    out["ADV_M01_6step_proof_commit_matrix"] = m01

    # =========================================================================
    # ADV-M02: Stage-2 Rollback, Stacked Faults & NEW Edge Cases (M02a..M02e)
    # =========================================================================
    m02: Dict[str, Any] = {}

    # M02b: Stage-2 replace EIO + cleanup Step-5 dir_fsync EIO (restored proof visibly DURABLY_COMMITTED, barrier stays!)
    with tempfile.TemporaryDirectory(prefix="adv_m02b_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-M2B-1", "nonce_m2b_1", "1" * 64, "apply_patch", "a" * 64, "tx_m2b_1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha1 = sha256_file(cp)
        rl.record_consumed("CAP-M2B-2", "nonce_m2b_2", "2" * 64, "apply_patch", "a" * 64, "tx_m2b_2")

        cd_st = os.stat(str(cd))
        cd_id = (cd_st.st_dev, cd_st.st_ino)
        st2 = {"rep_tripped": False, "cleanup_dir_n": 0}

        def _rep2b(src, dst, *a, **kw):
            if str(dst).endswith(cp.name):
                st2["rep_tripped"] = True
                raise OSError(errno.EIO, "M02B_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        def _fs2b(fd: int):
            if st2["rep_tripped"]:
                st = os.fstat(fd)
                if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                    st2["cleanup_dir_n"] += 1
                    # cleanup_dir_n=1 is barrier dir_fsync; cleanup_dir_n=2 is Step-5 proof dir_fsync!
                    if st2["cleanup_dir_n"] == 2:
                        raise OSError(errno.EIO, "M02B_CLEANUP_STEP5_DIR_FSYNC_EIO")
            return real_fsync(fd)

        os.replace, os.fsync = _rep2b, _fs2b
        try:
            err2b, rc2b, det2b = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace, os.fsync = real_replace, real_fsync

        proof_phase_pre = json.loads(htc.durability_proof_path_for(cp).read_text()).get("phase")
        barrier_pre = htc.durability_barrier_path_for(cp).exists()
        sub_pre = fresh_subprocess_check(
            tools_dir,
            f"import json; from pathlib import Path; import halo_trust_core as h\n"
            f"try:\n  h.load_and_verify_external_checkpoint(Path({str(cp)!r}), isolated_test_mode=True); print(json.dumps({{'ok': True}}))\n"
            f"except h.ReplayLedgerError as e:\n  print(json.dumps({{'ok': False, 'code': e.failure_code, 'rc': e.exit_code, 'state': (e.detail or {{}}).get('durability_state')}}))\n"
        )[1]
        rec2b_err, rec2b_rc, rec2b_det = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        m02["M02b_stage2_replace_plus_cleanup_step5_dir_fsync_eio"] = {
            "err": [err2b, rc2b, det2b.get("failure_stage")],
            "cp_unchanged": sha256_file(cp) == cp_sha1,
            "proof_phase_visibly_restored": proof_phase_pre,
            "barrier_kept_on_disk_pre_recovery": barrier_pre,
            "barrier_cleared_post_recovery": not htc.durability_barrier_path_for(cp).exists(),
            "fresh_subproc_blocked_by_barrier": sub_pre,
            "recover_rc": rec2b_rc,
            "recover_sync_status": rec2b_det.get("return", {}).get("sync_status") if rec2b_err is None else None,
        }

    # M02c (NEW EDGE CASE!): Stage-2 os.replace EIO when old_sha != None AND prev_proof_raw == None
    # (simulating upgrading an existing isolated v3.2.5 file that has no .durability.json yet!)
    with tempfile.TemporaryDirectory(prefix="adv_m02c_") as td:
        tdp = Path(td)
        ld = tdp / "led_dom"
        ld.mkdir()
        led = ld / "replay_ledger.json"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-M2C-1", "nonce_m2c_1", "1" * 64, "apply_patch", "a" * 64, "tx_m2c_1")
        # Simulate pre-v3.2.6 isolated ledger without durability_proof_required / without .durability.json
        doc_raw = json.loads(led.read_text(encoding="utf-8"))
        doc_raw.pop("durability_proof_required", None)
        led.write_text(json.dumps(doc_raw, indent=2) + "\n", encoding="utf-8")
        htc.durability_proof_path_for(led).unlink()
        led_sha_pre = sha256_file(led)
        assert rl.is_replayed("CAP-M2C-1", "nonce_m2c_1", "1" * 64) is True

        def _rep2c(src, dst, *a, **kw):
            if str(dst).endswith(led.name):
                raise OSError(errno.EIO, "M02C_PRE_PROOF_UPGRADE_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _rep2c
        try:
            err2c, rc2c, det2c = expect_rl_err(
                htc, lambda: rl.record_consumed("CAP-M2C-2", "nonce_m2c_2", "2" * 64, "apply_patch", "a" * 64, "tx_m2c_2")
            )
        finally:
            os.replace = real_replace

        proof_left = htc.durability_proof_path_for(led).exists()
        proof_phase_left = json.loads(htc.durability_proof_path_for(led).read_text()).get("phase") if proof_left else None
        next_read_err, next_read_rc, next_read_det = expect_rl_err(htc, lambda: rl.validate_and_load())
        rec2c_err, rec2c_rc, rec2c_det = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl))
        m02["M02c_pre_proof_upgrade_stage2_replace_eio_NEW_EDGE"] = {
            "err": [err2c, rc2c, det2c.get("failure_stage")],
            "reported_proof_state_uncertain": det2c.get("proof_state_uncertain"),
            "reported_recovery_required": det2c.get("recovery_required"),
            "target_unchanged": sha256_file(led) == led_sha_pre,
            "dangling_pending_proof_left_on_disk": proof_left,
            "dangling_proof_phase": proof_phase_left,
            "subsequent_read_blocked_despite_recovery_required_false": [next_read_err, next_read_rc, next_read_det.get("durability_state")],
            "recoverable_via_official_recovery_api": [rec2c_err, rec2c_rc, rec2c_det.get("return", {}).get("status") if rec2c_err is None else None],
            "reproduced_metadata_misreport_fail_closed": (
                det2c.get("recovery_required") is False and proof_left and next_read_rc == 3 and rec2c_rc == 0
            ),
        }

    # M02d: First-time creation (old_sha is None) Stage-2 os.replace EIO + cleanup dir_fsync EIO
    with tempfile.TemporaryDirectory(prefix="adv_m02d_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-M2D-1", "nonce_m2d_1", "1" * 64, "apply_patch", "a" * 64, "tx_m2d_1")
        tripped = [False]

        def _rep2d(src, dst, *a, **kw):
            if str(dst).endswith(cp.name):
                tripped[0] = True
                raise OSError(errno.EIO, "M02D_FIRST_CREATE_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        def _fs2d(fd: int):
            if tripped[0]:
                raise OSError(errno.EIO, "M02D_CLEANUP_DIR_FSYNC_EIO")
            return real_fsync(fd)

        os.replace, os.fsync = _rep2d, _fs2d
        try:
            err2d, rc2d, det2d = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace, os.fsync = real_replace, real_fsync
        m02["M02d_first_create_replace_plus_cleanup_eio"] = {
            "err": [err2d, rc2d, det2d.get("failure_stage")],
            "proof_state_uncertain": det2d.get("proof_state_uncertain"),
            "cp_exists": cp.exists(),
            "proof_exists": htc.durability_proof_path_for(cp).exists(),
        }

    # M02e: Live target SHA drift during Stage-2 rollback -> MUST refuse restore and raise uncertain!
    with tempfile.TemporaryDirectory(prefix="adv_m02e_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-M2E-1", "nonce_m2e_1", "1" * 64, "apply_patch", "a" * 64, "tx_m2e_1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("CAP-M2E-2", "nonce_m2e_2", "2" * 64, "apply_patch", "a" * 64, "tx_m2e_2")

        def _rep2e_mutate_and_fail(src, dst, *a, **kw):
            if str(dst).endswith(cp.name):
                cp.write_bytes(cp.read_bytes() + b"TAMPERED\n")
                raise OSError(errno.EIO, "M02E_DRIFT_AND_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _rep2e_mutate_and_fail
        try:
            err2e, rc2e, det2e = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace = real_replace
        m02["M02e_live_sha_drift_during_rollback_refused"] = {
            "err": [err2e, rc2e, det2e.get("failure_stage")],
            "drift_detected_in_error": "LIVE_TARGET_SHA_DRIFT_ON_ROLLBACK" in str(det2e.get("error", "")),
            "proof_not_restored_to_durably_committed": json.loads(htc.durability_proof_path_for(cp).read_text()).get("phase") != "DURABLY_COMMITTED",
        }
    out["ADV_M02_rollback_and_stacked_faults"] = m02

    # =========================================================================
    # ADV-M03: Mutual-Pending, Pending-Commits + Pending-CP, MP Concurrency, Tampered Barrier/Proof
    # =========================================================================
    m03: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="adv_m03_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-M3-1", "nonce_m3_1", "1" * 64, "apply_patch", "a" * 64, "tx_m3_1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

        # Create mutual-pending with unresolved pending_commit in ledger AND pending checkpoint!
        rl_cp = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
        tgt_f = tdp / "target.txt"
        tgt_f.write_bytes(b"PRE_STATE")
        pre_h = sha256_file(tgt_f)
        post_bytes = b"POST_STATE"
        post_h = sha256_bytes(post_bytes)
        j_path = tdp / "journals/tx_m3_pend.json"
        j_path.parent.mkdir()
        rl_cp.reserve_for_commit(
            approval_id="CAP-M3-2",
            nonce="nonce_m3_2",
            auth_sha256="2" * 64,
            operation_type="apply_patch",
            target_sha256=pre_h,
            transaction_id="tx_m3_pend",
            journal_path=j_path,
            expected_files_pre_sha256={str(tgt_f): pre_h},
            expected_files_post_sha256={str(tgt_f): post_h},
            approval_namespace=htc.NAMESPACE_TEST_CAP,
            target_class=htc.TARGET_CLASS_CONTROLLED_TEST,
            admission_stage="STAGE_1_ISOLATED_TEST",
        )
        # Simulate target commit succeeded before crash + BOTH proofs degraded to PENDING!
        tgt_f.write_bytes(post_bytes)
        for p in (led, cp):
            pp = htc.durability_proof_path_for(p)
            d = json.loads(pp.read_text(encoding="utf-8"))
            d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
            d["dir_fsync_confirmed"] = False
            pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")

        # 1) Checkpoint recovery MUST block because ledger has pending_commits!
        cp_rec_blocked = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
        # 2) Ledger recovery resolves BOTH ledger durability AND pending_commits -> promotes to seq=2!
        led_rec_err, led_rec_rc, led_rec_det = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl_cp))
        led_rec_ret = led_rec_det.get("return", {}) if led_rec_err is None else {}
        # 3) Next consume STILL blocked because checkpoint is both pending durability and behind seq!
        consume_blocked = list(expect_rl_err(htc, lambda: rl_cp.record_consumed("CAP-M3-3", "nonce_m3_3", "3" * 64, "apply_patch", "a" * 64, "tx_m3_3"))[:2])
        # 4) Now checkpoint durability recovery succeeds and reports SYNC_PENDING!
        cp_rec_ok_err, cp_rec_ok_rc, cp_rec_ok_det = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        cp_rec_ok_ret = cp_rec_ok_det.get("return", {}) if cp_rec_ok_err is None else {}
        # 5) Repeat recovery idempotency check!
        cp_rec_repeat_err, cp_rec_repeat_rc, cp_rec_repeat_det = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        # 6) Seal seq=2 -> now synced!
        sealed = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        # 7) Concurrent multiprocessing recovery & consume race!
        ctx = mp.get_context("spawn")
        with ctx.Pool(4) as pool:
            mp_res = pool.map(_mp_worker_recover, [
                (str(tools_dir), "ledger", str(led), str(cp)),
                (str(tools_dir), "checkpoint", str(led), str(cp)),
                (str(tools_dir), "consume", str(led), str(cp)),
                (str(tools_dir), "consume", str(led), str(cp)),
            ])
        consume_wins = sum(1 for r in mp_res if r == ("OK", 0, "CONSUMED"))

        m03["mutual_pending_with_pending_commits_and_mp_race"] = {
            "cp_recover_blocked_on_pending_commits": cp_rec_blocked,
            "ledger_recover_rc": led_rec_rc,
            "ledger_recover_return": led_rec_ret,
            "note_cp_dur_flag_present_in_pending_commit_branch": ("checkpoint_durability_recovery_required" in led_rec_ret),
            "consume_blocked_before_cp_seal": consume_blocked,
            "cp_recover_after_ledger_rc": cp_rec_ok_rc,
            "cp_recover_after_ledger_sync_status": cp_rec_ok_ret.get("sync_status"),
            "cp_recover_repeat_status": cp_rec_repeat_det.get("return", {}).get("status") if cp_rec_repeat_err is None else cp_rec_repeat_err,
            "sealed_seq": sealed.get("ledger_sequence_number"),
            "mp_concurrent_results": mp_res,
            "mp_exact_single_consume_winner": (consume_wins == 1),
        }

        # Tampered / corrupt / symlink / hardlink / mismatched barrier & proof checks
        tamper_res: Dict[str, Any] = {}
        # a) Corrupt 0B barrier while proof is DURABLY_COMMITTED
        bp = htc.durability_barrier_path_for(cp)
        bp.write_bytes(b"")
        tamper_res["corrupt_0B_barrier"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        bp.unlink()

        # b) Symlink barrier
        dummy = tdp / "dummy.json"
        dummy.write_text("{}", encoding="utf-8")
        bp.symlink_to(dummy)
        tamper_res["symlink_barrier"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        bp.unlink()

        # c) Hardlink barrier
        os.link(dummy, bp)
        tamper_res["hardlink_barrier"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        bp.unlink()

        # d) Stale mismatched barrier (valid schema, wrong SHA) -> load fails closed AND recovery MUST refuse!
        stale_b = htc._build_durability_proof_doc(
            target_basename=cp.name, phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
            prev_file_sha256="f" * 64, target_file_sha256="e" * 64, target_bytes=123,
            file_fsync_confirmed=True, dir_fsync_confirmed=True, platform_dir_fsync_supported=True,
        )
        bp.write_text(json.dumps(stale_b, indent=2) + "\n", encoding="utf-8")
        tamper_res["mismatched_barrier_load"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        tamper_res["mismatched_barrier_recover_refused"] = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
        bp.unlink()

        # e) Tampered proof_dir_fsync_confirmed=False on schema_version=1.1.0
        pp = htc.durability_proof_path_for(cp)
        orig_pp = pp.read_bytes()
        d_tam = json.loads(orig_pp.decode("utf-8"))
        d_tam["proof_dir_fsync_confirmed"] = False
        pp.write_text(json.dumps(d_tam, indent=2) + "\n", encoding="utf-8")
        tamper_res["proof_dir_fsync_false_v110"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        pp.write_bytes(orig_pp)

        # f) Old proof + new data mismatch
        orig_cp = cp.read_bytes()
        cp.write_bytes(orig_cp + b"EXTRA\n")
        tamper_res["old_proof_new_data_mismatch"] = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        cp.write_bytes(orig_cp)

        # g) Auxiliary output path guard for .durability.committing
        ok_b, code_b, _ = htc.validate_auxiliary_output_path(tdp / "out" / "ledger_checkpoint.jsonl.durability.committing")
        ok_b2, code_b2, _ = htc.validate_auxiliary_output_path(tdp / "out" / "CUSTOM.DURABILITY.COMMITTING")
        tamper_res["aux_guard_barrier"] = {"exact": [ok_b, code_b], "mixed_case": [ok_b2, code_b2]}

        m03["tamper_and_barrier_attacks"] = tamper_res
    out["ADV_M03_coordination_concurrency_tamper"] = m03

    # =========================================================================
    # ADV-M04: Static Verify-Only + 0-ftruncate + All 7 CLI Entrypoints (KiCad 9.0.9)
    # =========================================================================
    m04: Dict[str, Any] = {}
    sig = json.loads((repo / "engineering/eda/EDA-03/SIGNOFF.json").read_text(encoding="utf-8"))
    priv_hits = {}
    for rel in sig["candidate_v327_runtime_digests"]["governed_runtime_module_sha256"].keys():
        txt = (repo / rel).read_text(encoding="utf-8")
        hits = re.findall(r"\b(Ed25519PrivateKey|load_pem_private_key|private_bytes)\b", txt)
        if hits:
            priv_hits[rel] = hits
    core_txt = (repo / "engineering/eda/EDA-03/tools/halo_trust_core.py").read_text(encoding="utf-8")
    ftruncate_calls = re.findall(r"\bos\.ftruncate\s*\(", core_txt)
    m04["static_audit"] = {
        "private_key_primitives_across_10_modules": priv_hits,
        "os_ftruncate_calls_in_halo_trust_core": len(ftruncate_calls),
        "verify_only_clean": (len(priv_hits) == 0 and len(ftruncate_calls) == 0),
    }

    # Test ALL 7 CLI entrypoints with real KiCad 9.0.9 PCB under active barrier, target-mismatch & formal-path guard!
    r2_zip = repo / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    with tempfile.TemporaryDirectory(prefix="adv_m04_7cli_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(r2_zip, "r") as zf:
            zf.extractall(tdp / "r2")
        hw_root = tdp / "r2/01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        orig_pcb_sha = sha256_file(target_pcb)

        # Build valid additive patch
        b_add = pcbnew.LoadBoard(str(target_pcb))
        z = pcbnew.ZONE(b_add)
        z.SetNet(b_add.FindNet("GND"))
        z.SetLayer(b_add.GetLayerID("In4.Cu"))
        z.SetZoneName("QA_R1M_ADD")
        o = z.Outline(); o.NewOutline()
        for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b_add.Add(z)
        after_p = tdp / "after.kicad_pcb"
        pcbnew.SaveBoard(str(after_p), b_add)
        patch_p = tdp / "valid.json"
        hp3.export_patch_v3(target_pcb, after_p, patch_p, "QA_R1M_TEST", explicit_lib_root=hw_root, snapshot_version="R1M-QA")

        # Setup isolated dual-root + ledger + checkpoint using IsolatedTestAuthority
        ca_dir = tdp / "ca"
        ca_dir.mkdir()
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        led_dir, cp_dir = tdp / "led_dom", tdp / "cp_dom"
        led_dir.mkdir(); cp_dir.mkdir()
        led_p, cp_p = led_dir / "replay_ledger.json", cp_dir / "ledger_checkpoint.jsonl"
        target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"

        eda_root = repo / "engineering/eda"
        V3_CLI = tools_dir / "halo_patch_engine_v3.py"
        V2_CLI = eda_root / "EDA-02/scripts/apply_halo_v2_patch.py"
        PE_CLI = eda_root / "tools/patch_engine.py"
        EXEC_CLI = eda_root / "tools/halo_eda_exec.py"
        SIPI_CLI = tools_dir / "halo_v3_sipi_router.py"
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

        draft_tm_p = ca_dir / "draft_tm.json"
        cp_fm = subprocess.run(
            [sys.executable, str(V3_CLI), "freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
             "--snapshot-version", "R1M-QA", "--target-class", htc.TARGET_CLASS_CONTROLLED_TEST],
            capture_output=True, text=True, env=env, check=True,
        )
        tm_p = ca_dir / "signed_tm.json"
        tm_obj = auth_ca.write_signed_target_manifest(tm_p, json.loads(draft_tm_p.read_text(encoding="utf-8")))
        out_dir = tdp / "cli_out"
        out_dir.mkdir()
        auth_p, tb_p = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "qa_r1m_all7", tm_p, tm_obj,
            approval_id="TEST-CAP-QA-R1M-ALL7",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=out_dir, preserve_raw_approval_id=True,
        )
        # Initialize ledger + checkpoint, then advance ledger to seq=2 (SYNC_PENDING) + active barrier on cp!
        rl = htc.ReplayLedger(led_p, isolated_test_mode=True)
        rl.record_consumed("INIT-1", "nonce_init_1", "1" * 64, "apply_patch", orig_pcb_sha, "tx_init_1")
        htc.append_external_checkpoint_record(led_p, cp_p, isolated_test_mode=True)
        cp_sha_init = sha256_file(cp_p)
        b_doc = htc._build_durability_proof_doc(
            target_basename=cp_p.name, phase="PROOF_COMMIT_DIR_FSYNC_PENDING",
            prev_file_sha256=cp_sha_init, target_file_sha256=cp_sha_init, target_bytes=cp_p.stat().st_size,
            file_fsync_confirmed=True, dir_fsync_confirmed=True, platform_dir_fsync_supported=True,
        )
        htc.durability_barrier_path_for(cp_p).write_text(json.dumps(b_doc, indent=2) + "\n", encoding="utf-8")

        common = [
            "--isolated-test-mode",
            "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(led_p),
            "--replay-checkpoint", str(cp_p),
        ]
        cli_specs = [
            ("1_v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e1.kicad_pcb")] + common),
            ("2_v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e2.kicad_pcb")] + common),
            ("3_pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(patch_p), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p), "--out", str(out_dir / "e3.kicad_pcb")] + common),
            ("4_exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_dir / "e4.kicad_pcb"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
            ("5_exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_dir / "e5.kicad_sch"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
            ("6_exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_dir / "e6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
            ("7_sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_dir / "e7.kicad_pcb"), "--workdir", str(tdp / "wd7"), "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p)] + common),
        ]
        cli_results = {}
        for name, scr, args in cli_specs:
            cp_run = subprocess.run([sys.executable, str(scr)] + args, capture_output=True, text=True, env=env)
            cli_results[name] = {
                "rc": cp_run.returncode,
                "blocked_nonzero": cp_run.returncode != 0,
                "stdout_snippet": cp_run.stdout.strip()[-250:],
            }

        # Also test formal path rejection WITHOUT --isolated-test-mode (in a separate temp dir so tdp stays non-repo!)
        with tempfile.TemporaryDirectory(prefix="adv_m04_formal_") as td_f:
            formal_fake = Path(td_f) / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
            formal_fake.parent.mkdir(parents=True)
            formal_fake.write_bytes(target_pcb.read_bytes())
            formal_sha = sha256_file(formal_fake)
            cp_prod_block = subprocess.run(
                [sys.executable, str(V3_CLI), "apply", "--target", str(formal_fake), "--patch", str(patch_p),
                 "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p),
                 "--out", str(out_dir / "formal_never.kicad_pcb")],
                capture_output=True, text=True, env=env,
            )
            formal_unchanged = (sha256_file(formal_fake) == formal_sha)

        # Recover barrier via official recovery API -> test cross-target mismatch, then valid apply!
        htc.recover_external_checkpoint_durability(led_p, cp_p, isolated_test_mode=True)
        other_pcb = tdp / "other.kicad_pcb"
        other_pcb.write_bytes(target_pcb.read_bytes() + b"\n")
        cp_target_mismatch = subprocess.run(
            [sys.executable, str(V3_CLI), "apply", "--target", str(other_pcb), "--patch", str(patch_p),
             "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p),
             "--out", str(out_dir / "mismatch_never.kicad_pcb")] + common,
            capture_output=True, text=True, env=env,
        )
        cp_valid_apply = subprocess.run(
            [sys.executable, str(V3_CLI), "apply", "--target", str(target_pcb), "--patch", str(patch_p),
             "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p),
             "--out", str(out_dir / "valid_applied.kicad_pcb")] + common,
            capture_output=True, text=True, env=env,
        )

        m04["seven_clis_under_active_barrier"] = cli_results
        m04["all_7_clis_blocked_and_zero_output_written"] = (
            all(v["blocked_nonzero"] for v in cli_results.values())
            and not any((out_dir / f).exists() for f in ("e1.kicad_pcb", "e2.kicad_pcb", "e3.kicad_pcb", "e4.kicad_pcb", "e5.kicad_sch", "e6.kicad_pcb", "e7.kicad_pcb"))
            and sha256_file(target_pcb) == orig_pcb_sha
        )
        m04["production_formal_path_without_isolated_mode"] = {
            "rc": cp_prod_block.returncode,
            "formal_target_unchanged": formal_unchanged,
            "output_absent": not (out_dir / "formal_never.kicad_pcb").exists(),
        }
        m04["cross_target_binding_mismatch"] = {
            "rc": cp_target_mismatch.returncode,
            "output_absent": not (out_dir / "mismatch_never.kicad_pcb").exists(),
        }
        m04["valid_isolated_apply_after_recovery"] = {
            "rc": cp_valid_apply.returncode,
            "output_created": (out_dir / "valid_applied.kicad_pcb").exists(),
            "stdout_snippet": cp_valid_apply.stdout.strip()[-300:],
            "stderr_snippet": cp_valid_apply.stderr.strip()[-200:],
        }
    out["ADV_M04_static_and_7cli_kicad9"] = m04
    return out


def run_windows_suite(repo: Path) -> Dict[str, Any]:
    assert os.name == "nt", "Must run on native Windows NTFS."
    tools_dir = repo / "engineering/eda/EDA-03/tools"
    sys.path.insert(0, str(tools_dir))
    import halo_trust_core as htc  # noqa: E402

    real_open, real_fsync, real_replace = os.open, os.fsync, os.replace
    out: Dict[str, Any] = {
        "mode": "WINDOWS_NATIVE_NTFS",
        "engine_version": htc.ENGINE_VERSION,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
    }

    with tempfile.TemporaryDirectory(prefix="adv_m05_win_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("CAP-W-1", "nonce_w_1", "1" * 64, "apply_patch", "a" * 64, "tx_w_1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

        # 1) Unconditional Windows production rejection across all 5 APIs
        prod_blocks = {
            "ledger_load": list(expect_rl_err(htc, lambda: htc.ReplayLedger(led, isolated_test_mode=False).validate_and_load())[:2]),
            "cp_seal": list(expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=False))[:2]),
            "cp_load": list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=False))[:2]),
            "cp_recover": list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=False))[:2]),
            "ledger_recover": list(expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(htc.ReplayLedger(led, isolated_test_mode=False)))[:2]),
        }
        out["windows_production_blocks"] = prod_blocks
        out["all_windows_production_blocked_rc3"] = all(v[1] == 3 for v in prod_blocks.values())

        # 2) Case-insensitive NTFS guard for BOTH .durability.json and .durability.committing
        aux_guard = {}
        for nm in ("REPLAY_LEDGER.JSON.DURABILITY.JSON", "LEDGER_CHECKPOINT.JSONL.DURABILITY.COMMITTING", "foo.Durability.Committing"):
            ok, code, _ = htc.validate_auxiliary_output_path(tdp / "out" / nm)
            aux_guard[nm] = [ok, code]
        out["windows_case_insensitive_aux_guard"] = aux_guard

        # 3) Stage-4 tmp_write, file_fsync, and replace EIOs on Windows NTFS (each MUST leave PENDING, never DURABLY_COMMITTED, and recover!)
        win_s4 = {}
        for idx, case in enumerate(["tmp_open_eio", "file_fsync_eio", "replace_eio"], start=2):
            rl.record_consumed(f"CAP-W-{idx}", f"nonce_w_{idx}", f"{idx}" * 64, "apply_patch", "a" * 64, f"tx_w_{idx}")
            rep_done = [False]

            def _w_open(path, flags, mode=0o777):
                if case == "tmp_open_eio" and rep_done[0] and ".durability.json.halo_aux_" in str(path):
                    raise OSError(errno.EIO, "WIN_S4_TMP_OPEN_EIO")
                return real_open(path, flags, mode)

            def _w_rep(s, d, *a, **k):
                if case == "replace_eio" and rep_done[0] and str(d).endswith(".durability.json"):
                    raise OSError(errno.EIO, "WIN_S4_PROOF_REPLACE_EIO")
                r = real_replace(s, d, *a, **k)
                if str(d).endswith(cp.name):
                    rep_done[0] = True
                return r

            def _w_fs(fd: int):
                if case == "file_fsync_eio" and rep_done[0]:
                    raise OSError(errno.EIO, "WIN_S4_PROOF_FSYNC_EIO")
                return real_fsync(fd)

            os.open, os.replace, os.fsync = _w_open, _w_rep, _w_fs
            try:
                err, rc, det = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            finally:
                os.open, os.replace, os.fsync = real_open, real_replace, real_fsync

            phase = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8")).get("phase")
            load_pre = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
            rec_err, rec_rc, rec_det = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
            load_post = list(expect_rl_err(htc, lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
            win_s4[case] = {
                "err": [err, rc, det.get("failure_stage")],
                "proof_phase_on_disk": phase,
                "load_pre_recovery": load_pre,
                "recover_rc": rec_rc,
                "recover_status": rec_det.get("return", {}).get("status") if rec_err is None else rec_err,
                "load_post_recovery": load_post,
            }
        out["windows_stage4_matrix"] = win_s4

        # 4) Windows Stage-2 replace EIO + cleanup fsync EIO
        rl.record_consumed("CAP-W-5", "nonce_w_5", "5" * 64, "apply_patch", "a" * 64, "tx_w_5")
        cp_sha_pre = sha256_file(cp)
        tripped = [False]

        def _w_rep2(s, d, *a, **k):
            if str(d).endswith(cp.name):
                tripped[0] = True
                raise OSError(errno.EIO, "WIN_S2_REPLACE_EIO")
            return real_replace(s, d, *a, **k)

        def _w_fs2(fd: int):
            if tripped[0]:
                raise OSError(errno.EIO, "WIN_S2_CLEANUP_FSYNC_EIO")
            return real_fsync(fd)

        os.replace, os.fsync = _w_rep2, _w_fs2
        try:
            err_w2, rc_w2, det_w2 = expect_rl_err(htc, lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace, os.fsync = real_replace, real_fsync
        rec_w2_err, rec_w2_rc, rec_w2_det = expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        out["windows_stage2_stacked_eio"] = {
            "err": [err_w2, rc_w2, det_w2.get("failure_stage")],
            "proof_state_uncertain": det_w2.get("proof_state_uncertain"),
            "cp_unchanged": sha256_file(cp) == cp_sha_pre,
            "recover_rc": rec_w2_rc,
            "recover_state_kind": rec_w2_det.get("return", {}).get("recovered_state_kind") if rec_w2_err is None else None,
        }

        # 5) Windows pre-proof upgrade Stage-2 replace EIO (same M02c probe on Windows!)
        ld2 = tdp / "led_dom2"
        ld2.mkdir()
        led2 = ld2 / "replay_ledger.json"
        rl2 = htc.ReplayLedger(led2, isolated_test_mode=True)
        rl2.record_consumed("CAP-W2-1", "nonce_w2_1", "1" * 64, "apply_patch", "a" * 64, "tx_w2_1")
        doc2 = json.loads(led2.read_text(encoding="utf-8"))
        doc2.pop("durability_proof_required", None)
        led2.write_text(json.dumps(doc2, indent=2) + "\n", encoding="utf-8")
        htc.durability_proof_path_for(led2).unlink()
        os.replace = lambda s, d, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "WIN_M02C")) if str(d).endswith(led2.name) else real_replace(s, d, *a, **k)
        try:
            err_wc, rc_wc, det_wc = expect_rl_err(htc, lambda: rl2.record_consumed("CAP-W2-2", "nonce_w2_2", "2" * 64, "apply_patch", "a" * 64, "tx_w2_2"))
        finally:
            os.replace = real_replace
        proof_left = htc.durability_proof_path_for(led2).exists()
        read_after = list(expect_rl_err(htc, lambda: rl2.validate_and_load())[:2])
        rec_after = list(expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl2))[:2])
        out["windows_M02c_pre_proof_upgrade_stage2_replace_eio"] = {
            "err": [err_wc, rc_wc, det_wc.get("failure_stage")],
            "reported_recovery_required": det_wc.get("recovery_required"),
            "dangling_pending_proof_left": proof_left,
            "read_after_blocked": read_after,
            "recoverable": rec_after,
        }
    return out


def main() -> int:
    mode = sys.argv[1]
    out_path = Path(sys.argv[2])
    t0 = time.time()
    if mode == "posix":
        res = run_posix_suite(Path("/tmp/qa_r1m_work/repo_v327"))
    elif mode == "windows":
        res = run_windows_suite(Path(r"C:\Users\Admin（无密码）\AppData\Local\Temp\zyd_ic01_r1_m_verify\repo_v327"))
    else:
        raise ValueError(mode)
    res["elapsed_s"] = round(time.time() - t0, 2)
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
