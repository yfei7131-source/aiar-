#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-M-01 — Q01 Independent Equivalence Parity Runner
=================================================================
Reproduces R1K-EDA-PROOF-01..04 using the EXACT original R1-K QA stimuli
(`cd3b0286:engineering/qa/ic01_r1k/qa_r1k_eda_v326_independent_audit.py` and
`qa_r1k_windows_ntfs_audit.py`) first against v3.2.6 (`c51f9415`), then
using identical inputs, fault injections, and oracles against v3.2.7 (`374018b7`).
Supports both POSIX (WSL2 ext4) for PROOF-01..03 and native Windows NTFS for PROOF-04.
"""
from __future__ import annotations

import errno
import hashlib
import importlib.util
import json
import os
import platform
import stat
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def load_htc(mod_name: str, repo_root: Path):
    fp = repo_root / "engineering/eda/EDA-03/tools/halo_trust_core.py"
    spec = importlib.util.spec_from_file_location(mod_name, str(fp))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def expect_rl_err(htc_mod, fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any]]:
    try:
        res = fn()
        return None, 0, {"return": res}
    except htc_mod.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})


def make_dir_only_fsync_injector(real_fsync, target_dir: Path, counter: Dict[str, int], active_flag: List[bool]):
    t_st = os.stat(str(target_dir))
    t_id = (t_st.st_dev, t_st.st_ino)

    def _wrapped(fd: int) -> None:
        st = os.fstat(fd)
        if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == t_id:
            counter["dir_fsync_calls"] += 1
            if active_flag[0]:
                counter["dir_fsync_eio"] += 1
                raise OSError(errno.EIO, "QA_INJECTED_DIR_FSYNC_EIO")
        elif stat.S_ISREG(st.st_mode):
            counter["file_fsync_calls"] += 1
        return real_fsync(fd)

    return _wrapped


def run_posix_proof01_to_03(htc_mod, label: str) -> Dict[str, Any]:
    """Runs the EXACT R1-K CE-PROOF-01, CE-PROOF-02, CE-PROOF-03 stimuli against `htc_mod`."""
    real_fsync, real_replace = os.fsync, os.replace
    out: Dict[str, Any] = {"label": label, "engine_version": htc_mod.ENGINE_VERSION}

    # --- PROOF-01: Stage-4 proof_fd fsync EIO (after dir_fd fsync ALREADY succeeded!) ---
    with tempfile.TemporaryDirectory(prefix=f"q01_p1_{label}_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc_mod.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P1-1", "nonce_p1_1", "1" * 64, "apply_patch", "a" * 64, "tx_p1_1")
        htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P1-2", "nonce_p1_2", "2" * 64, "apply_patch", "a" * 64, "tx_p1_2")

        dir_synced = [False]
        cd_st = os.stat(str(cd))
        cd_id = (cd_st.st_dev, cd_st.st_ino)

        def _stage4_cp_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                real_fsync(fd)
                dir_synced[0] = True
                return
            if dir_synced[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "QA_STAGE4_PROOF_FD_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _stage4_cp_eio
        try:
            err_s4, rc_s4, det_s4 = expect_rl_err(
                htc_mod, lambda: htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.fsync = real_fsync

        proof_p = htc_mod.durability_proof_path_for(cp)
        proof_size_after = proof_p.stat().st_size if proof_p.exists() else -1
        proof_phase_after = None
        try:
            proof_phase_after = json.loads(proof_p.read_text(encoding="utf-8")).get("phase")
        except Exception:
            proof_phase_after = "UNPARSEABLE_OR_0B"

        # Before recovery: direct read MUST fail closed (rc=3)
        load_pre_err, load_pre_rc, load_pre_det = expect_rl_err(
            htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp)
        )
        # Fault cleared: run official recovery API
        rec_err, rec_rc, rec_det = expect_rl_err(
            htc_mod, lambda: htc_mod.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        load_post_err, load_post_rc, _ = expect_rl_err(
            htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp)
        )

        # Ledger equivalent
        ld2 = tdp / "led_dom2"
        ld2.mkdir()
        led2 = ld2 / "replay_ledger.json"
        rl2 = htc_mod.ReplayLedger(led2, isolated_test_mode=True)
        rl2.record_consumed("TEST-CAP-L1", "nonce_l1", "1" * 64, "apply_patch", "a" * 64, "tx_l1")
        ld2_st = os.stat(str(ld2))
        ld2_id = (ld2_st.st_dev, ld2_st.st_ino)
        dir2_synced = [False]

        def _stage4_led_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == ld2_id:
                real_fsync(fd)
                dir2_synced[0] = True
                return
            if dir2_synced[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "QA_LED_STAGE4_PROOF_FD_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _stage4_led_eio
        try:
            l_s4_err, l_s4_rc, l_s4_det = expect_rl_err(
                htc_mod, lambda: rl2.record_consumed("TEST-CAP-L2", "nonce_l2", "2" * 64, "apply_patch", "a" * 64, "tx_l2")
            )
        finally:
            os.fsync = real_fsync

        led2_proof_p = htc_mod.durability_proof_path_for(led2)
        led2_proof_size = led2_proof_p.stat().st_size if led2_proof_p.exists() else -1
        l_load_pre_err, l_load_pre_rc, _ = expect_rl_err(htc_mod, lambda: rl2.validate_and_load())
        l_rec_err, l_rec_rc, l_rec_det = expect_rl_err(htc_mod, lambda: htc_mod.recover_replay_ledger_crash_state(rl2))
        l_load_post_err, l_load_post_rc, _ = expect_rl_err(htc_mod, lambda: rl2.validate_and_load())

        out["PROOF_01"] = {
            "checkpoint": {
                "stage4_err": err_s4, "stage4_rc": rc_s4, "failure_stage": det_s4.get("failure_stage"),
                "proof_bytes_after_eio": proof_size_after,
                "proof_phase_after_eio": proof_phase_after,
                "load_before_recovery": [load_pre_err, load_pre_rc, load_pre_det.get("durability_state")],
                "recover_after_clear": [rec_err, rec_rc, rec_det.get("return", {}).get("status") if rec_err is None else rec_det.get("durability_state")],
                "load_after_recovery": [load_post_err, load_post_rc],
            },
            "ledger": {
                "stage4_err": l_s4_err, "stage4_rc": l_s4_rc, "failure_stage": l_s4_det.get("failure_stage"),
                "proof_bytes_after_eio": led2_proof_size,
                "load_before_recovery": [l_load_pre_err, l_load_pre_rc],
                "recover_after_clear": [l_rec_err, l_rec_rc, l_rec_det.get("return", {}).get("status") if l_rec_err is None else l_rec_det.get("durability_state")],
                "load_after_recovery": [l_load_post_err, l_load_post_rc],
            },
            "defect_reproduced_0B_deadlock": (proof_size_after == 0 and rec_rc == 3 and led2_proof_size == 0 and l_rec_rc == 3),
            "remediated_clean_recovery": (
                proof_size_after > 0 and proof_phase_after == "PENDING_REPLACE_AND_DIR_FSYNC"
                and load_pre_rc == 3 and rec_rc == 0 and load_post_rc == 0
                and led2_proof_size > 0 and l_load_pre_rc == 3 and l_rec_rc == 0 and l_load_post_rc == 0
            ),
        }

    # --- PROOF-02: Stage-2 os.replace EIO + stacked cleanup fsync EIO ---
    with tempfile.TemporaryDirectory(prefix=f"q01_p2_{label}_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc_mod.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P2-1", "nonce_p2_1", "1" * 64, "apply_patch", "a" * 64, "tx_p2_1")
        htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha_before = sha256_file(cp)
        rl.record_consumed("TEST-CAP-P2-2", "nonce_p2_2", "2" * 64, "apply_patch", "a" * 64, "tx_p2_2")

        replace_tripped = [False]

        def _rep_trip(src, dst, *a, **kw):
            if str(dst).endswith(cp.name):
                replace_tripped[0] = True
                raise OSError(errno.EIO, "QA_STORAGE_EIO_AT_REPLACE")
            return real_replace(src, dst, *a, **kw)

        def _fsync_after_trip(fd: int):
            if replace_tripped[0]:
                raise OSError(errno.EIO, "QA_STORAGE_EIO_DURING_CLEANUP")
            return real_fsync(fd)

        os.replace, os.fsync = _rep_trip, _fsync_after_trip
        try:
            err_p2, rc_p2, det_p2 = expect_rl_err(
                htc_mod, lambda: htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync

        p2_p = htc_mod.durability_proof_path_for(cp)
        p2_size = p2_p.stat().st_size if p2_p.exists() else -1
        p2_phase = None
        try:
            p2_phase = json.loads(p2_p.read_text(encoding="utf-8")).get("phase")
        except Exception:
            p2_phase = "UNPARSEABLE_OR_0B"
        p2_load_pre = list(expect_rl_err(htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp))[:2])
        p2_rec_err, p2_rec_rc, p2_rec_det = expect_rl_err(
            htc_mod, lambda: htc_mod.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        p2_load_post = list(expect_rl_err(htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp))[:2])

        out["PROOF_02"] = {
            "reported_error": [err_p2, rc_p2, det_p2.get("failure_stage")],
            "proof_state_uncertain": det_p2.get("proof_state_uncertain"),
            "target_cp_unchanged": sha256_file(cp) == cp_sha_before,
            "proof_bytes_after_stacked_eio": p2_size,
            "proof_phase_after_stacked_eio": p2_phase,
            "load_before_recovery": p2_load_pre,
            "recover_after_clear": [p2_rec_err, p2_rec_rc, p2_rec_det.get("return", {}) if p2_rec_err is None else p2_rec_det.get("durability_state")],
            "load_after_recovery": p2_load_post,
            "defect_reproduced_silent_destruction": (err_p2 == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and rc_p2 == 1 and p2_size == 0 and p2_rec_rc == 3),
            "remediated_honest_propagation_and_recovery": (
                err_p2 == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_p2 == 3
                and det_p2.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED"
                and det_p2.get("proof_state_uncertain") is True
                and p2_size > 0 and p2_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
                and p2_load_pre[1] == 3 and p2_rec_rc == 0 and p2_load_post[1] == 0
                and p2_rec_det.get("return", {}).get("recovered_state_kind") == "PRIOR_STATE"
                and p2_rec_det.get("return", {}).get("checkpoint_seal_required") is True
            ),
        }

    # --- PROOF-03: Checkpoint recovery ignores unproven ledger + ledger recovery misreports checkpoint_seal_required ---
    with tempfile.TemporaryDirectory(prefix=f"q01_p3_{label}_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc_mod.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P3-1", "nonce_p3_1", "1" * 64, "apply_patch", "a" * 64, "tx_p3_1")
        htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P3-2", "nonce_p3_2", "2" * 64, "apply_patch", "a" * 64, "tx_p3_2")

        cnt = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, cd, cnt, [True])
        try:
            expect_rl_err(htc_mod, lambda: htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync

        # Degrade ledger proof to PENDING_REPLACE_AND_DIR_FSYNC
        led_proof_p = htc_mod.durability_proof_path_for(led)
        lp_doc = json.loads(led_proof_p.read_text(encoding="utf-8"))
        lp_doc["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
        lp_doc["dir_fsync_confirmed"] = False
        led_proof_p.write_text(json.dumps(lp_doc, indent=2) + "\n", encoding="utf-8")

        app_err, app_rc, _ = expect_rl_err(htc_mod, lambda: htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        rec_err3, rec_rc3, _ = expect_rl_err(htc_mod, lambda: htc_mod.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        cp_phase_after_unproven_led = json.loads(htc_mod.durability_proof_path_for(cp).read_text(encoding="utf-8"))["phase"]

        # Part B: Ledger recovers dir_fd EIO while seq(ledger)=2 > seq(checkpoint)=1 -> check checkpoint_seal_required!
        ld_b, cd_b = tdp / "led_b", tdp / "cp_b"
        ld_b.mkdir(); cd_b.mkdir()
        led_b, cp_b = ld_b / "replay_ledger.json", cd_b / "ledger_checkpoint.jsonl"
        rl_b = htc_mod.ReplayLedger(led_b, isolated_test_mode=True)
        rl_b.record_consumed("TEST-CAP-B1", "nonce_b1", "1" * 64, "apply_patch", "a" * 64, "tx_b1")
        htc_mod.append_external_checkpoint_record(led_b, cp_b, isolated_test_mode=True)
        rl_b_cp = htc_mod.ReplayLedger(led_b, isolated_test_mode=True, checkpoint_path=cp_b)
        cnt_b = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, ld_b, cnt_b, [True])
        try:
            expect_rl_err(htc_mod, lambda: rl_b_cp.record_consumed("TEST-CAP-B2", "nonce_b2", "2" * 64, "apply_patch", "a" * 64, "tx_b2"))
        finally:
            os.fsync = real_fsync
        rec_b_err, rec_b_rc, rec_b_det = expect_rl_err(htc_mod, lambda: htc_mod.recover_replay_ledger_crash_state(rl_b_cp))
        rec_b_ret = rec_b_det.get("return", {}) if rec_b_err is None else {}
        next_consume_err, next_consume_rc, _ = expect_rl_err(
            htc_mod, lambda: rl_b_cp.record_consumed("TEST-CAP-B3", "nonce_b3", "3" * 64, "apply_patch", "a" * 64, "tx_b3")
        )

        out["PROOF_03"] = {
            "partA_append_with_unproven_ledger": [app_err, app_rc],
            "partA_recover_cp_with_unproven_ledger": [rec_err3, rec_rc3],
            "partA_cp_phase_after": cp_phase_after_unproven_led,
            "partB_recover_ledger_rc": rec_b_rc,
            "partB_recover_ledger_return": rec_b_ret,
            "partB_next_consume_blocked_until_seal": [next_consume_err, next_consume_rc],
            "defect_reproduced_bypass_and_false_flag": (
                rec_rc3 == 0 and cp_phase_after_unproven_led == "DURABLY_COMMITTED"
                and rec_b_ret.get("checkpoint_seal_required") is False
            ),
            "remediated_strict_coordination": (
                rec_err3 == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED" and rec_rc3 == 3
                and cp_phase_after_unproven_led == "PENDING_REPLACE_AND_DIR_FSYNC"
                and rec_b_rc == 0
                and rec_b_ret.get("checkpoint_seal_required") is True
                and rec_b_ret.get("sync_status") == "SYNC_PENDING"
                and next_consume_err == "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED" and next_consume_rc == 3
            ),
        }
    return out


def run_windows_proof04(htc_mod, label: str) -> Dict[str, Any]:
    """Runs the EXACT R1-K Windows NTFS PROOF-04 stimulus on native Windows NTFS."""
    assert os.name == "nt", "Must run on native Windows NTFS."
    real_fsync, real_replace = os.fsync, os.replace
    with tempfile.TemporaryDirectory(prefix=f"q01_p4_{label}_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc_mod.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-W1", "nonce_w1", "1" * 64, "apply_patch", "a" * 64, "tx_w1")
        htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-W2", "nonce_w2", "2" * 64, "apply_patch", "a" * 64, "tx_w2")

        replace_done = [False]

        def _win_rep_track(s, d, *a, **k):
            r = real_replace(s, d, *a, **k)
            if str(d).endswith(cp.name):
                replace_done[0] = True
            return r

        def _win_s4_fsync(fd: int):
            if replace_done[0]:
                raise OSError(errno.EIO, "win_stage4_proof_eio")
            return real_fsync(fd)

        os.replace, os.fsync = _win_rep_track, _win_s4_fsync
        try:
            w_s4_err, w_s4_rc, w_s4_det = expect_rl_err(
                htc_mod, lambda: htc_mod.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync

        proof_p = htc_mod.durability_proof_path_for(cp)
        proof_phase = json.loads(proof_p.read_text(encoding="utf-8")).get("phase")
        load_pre = list(expect_rl_err(htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        rec_err, rec_rc, rec_det = expect_rl_err(
            htc_mod, lambda: htc_mod.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        load_post = list(expect_rl_err(htc_mod, lambda: htc_mod.load_and_verify_external_checkpoint(cp, isolated_test_mode=True))[:2])
        prod_err, prod_rc, _ = expect_rl_err(
            htc_mod, lambda: htc_mod.ReplayLedger(led, isolated_test_mode=False).validate_and_load()
        )
        return {
            "label": label,
            "engine_version": htc_mod.ENGINE_VERSION,
            "os_name": os.name,
            "platform": platform.platform(),
            "stage4_err": [w_s4_err, w_s4_rc, w_s4_det.get("failure_stage")],
            "proof_phase_left_on_disk": proof_phase,
            "load_before_recovery": load_pre,
            "recover_after_clear": [rec_err, rec_rc, rec_det.get("return", {}).get("status") if rec_err is None else rec_det.get("error")],
            "load_after_recovery": load_post,
            "windows_production_blocked": [prod_err, prod_rc],
            "defect_reproduced_false_durably_committed": (proof_phase == "DURABLY_COMMITTED" and load_pre[1] == 0),
            "remediated_never_trusts_unflushed_and_recovers": (
                proof_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
                and load_pre[1] == 3
                and rec_rc == 0
                and load_post[1] == 0
                and prod_rc == 3
            ),
        }


def main() -> int:
    mode = sys.argv[1]
    out_path = Path(sys.argv[2])
    t0 = time.time()
    if mode == "posix":
        v326 = load_htc("htc_v326", Path("/tmp/qa_r1m_work/repo_v326"))
        v327 = load_htc("htc_v327", Path("/tmp/qa_r1m_work/repo_v327"))
        res = {
            "mode": "POSIX_WSL2",
            "python": sys.version.split()[0],
            "v326_original": run_posix_proof01_to_03(v326, "v326"),
            "v327_candidate": run_posix_proof01_to_03(v327, "v327"),
            "elapsed_s": round(time.time() - t0, 2),
        }
    elif mode == "windows":
        root = Path(r"C:\Users\Admin（无密码）\AppData\Local\Temp\zyd_ic01_r1_m_verify")
        v326 = load_htc("htc_v326", root / "repo_v326")
        v327 = load_htc("htc_v327", root / "repo_v327")
        res = {
            "mode": "WINDOWS_NATIVE_NTFS",
            "python": sys.version.split()[0],
            "v326_original": run_windows_proof04(v326, "v326"),
            "v327_candidate": run_windows_proof04(v327, "v327"),
            "elapsed_s": round(time.time() - t0, 2),
        }
    else:
        raise ValueError(mode)
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
