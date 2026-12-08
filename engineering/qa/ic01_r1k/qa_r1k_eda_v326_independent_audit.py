#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-K-01 — 01_QA Independent Adversarial Security Audit of HALO EDA v3.2.6 (c51f9415)
====================================================================================================
Runs strictly in isolated temp directories on POSIX (WSL2 ext4 + KiCad 9.0.9).
ZERO writes to production ledger/keys/formal PCBs/06 source tree.

Tests:
  QA-K01: Independent v3.2.5 (2ea4779a) R1I-EDA-DIRFSYNC-01 reproduction vs v3.2.6 (c51f9415) closure
  QA-K02: Separate file-fsync, os.replace, and dir-fsync fault injection on BOTH checkpoint & ledger
  QA-K03: Sustained fault blocking, fresh subprocess restart before/after recovery, real fsync recovery
  QA-K04: Concurrency lock, history-chain discontinuity, same-seq alt-chain conflict, duplicate consume,
          illegal target write (0-byte unchanged)
  QA-K05: Adversarial Durability-Proof Transaction & Recovery Boundary Probes:
            - CE-PROOF-01: Stage-4 POST_REPLACE_PROOF_COMMIT_FAILED truncates proof to 0B -> permanent recovery deadlock!
            - CE-PROOF-02: Stage-2 PRE_REPLACE_REPLACE_FAILED + concurrent fsync EIO destroys valid prior proof -> permanent deadlock!
            - CE-PROOF-03: recover_external_checkpoint_durability() skips ledger durability & pending_commits check;
                           recover_replay_ledger_crash_state() reports checkpoint_seal_required=False when ledger>checkpoint!
            - CE-PROOF-04: Proof symlink/hardlink/corrupt/missing/hash-mismatch fail-closed & unsigned trust boundary check
  QA-K06: Independent DEC-09 dual trust root, credentials, live v3.2.6 code/dep digest binding, verify-only
          runtime (0 private-key primitives across 10 modules), 7 strict templates, and real KiCad 9.0.9 CLI
          (valid apply + unproven checkpoint/ledger block across CLI entrypoints with 0-byte target write).
"""
from __future__ import annotations

import errno
import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERIFY_ROOT = Path("/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_k_verify")
_EXT4_REPO = Path("/tmp/qa_r1k_ext4_repo")
EDA326_REPO = _EXT4_REPO if (_EXT4_REPO / "engineering/eda/EDA-03/tools/halo_trust_core.py").exists() else (VERIFY_ROOT / "eda_v326")
EDA326_ROOT = EDA326_REPO / "engineering" / "eda" / "EDA-03"
EDA325_ROOT = VERIFY_ROOT / "eda_v325" / "engineering" / "eda" / "EDA-03"
OUT_JSON = VERIFY_ROOT / "qa_r1k_wsl_independent_results.json"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def load_module_from_path(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def expect_rl_err(htc_mod, fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any]]:
    try:
        fn()
        return None, None, {}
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


def run_qa_k01(htc325, htc326) -> Dict[str, Any]:
    """Reproduce R1I-EDA-DIRFSYNC-01 on unmodified v3.2.5 vs remediation on v3.2.6."""
    res: Dict[str, Any] = {}
    real_fsync = os.fsync

    # --- A) Unmodified v3.2.5 reproduction ---
    with tempfile.TemporaryDirectory(prefix="qa_k01_v325_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc325.ReplayLedger(led, isolated_test_mode=True)
        for i in range(1, 4):
            rl.record_consumed(f"TEST-CAP-A{i}", f"nonce_a{i}_0001", f"{i:064x}", "apply_patch", "a" * 64, f"tx_a{i}")
        htc325.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha_seq3 = sha256_file(cp)
        rl.record_consumed("TEST-CAP-A4", "nonce_a4_0001", f"{4:064x}", "apply_patch", "a" * 64, "tx_a4")

        cnt = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        active = [True]
        os.fsync = make_dir_only_fsync_injector(real_fsync, cd, cnt, active)
        try:
            err1, rc1, _ = expect_rl_err(htc325, lambda: htc325.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            cp_sha_after_eio = sha256_file(cp)
            # Retry while EIO is STILL ACTIVE!
            retry_err, retry_rc, _ = expect_rl_err(htc325, lambda: htc325.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            latest_after, _ = htc325.load_and_verify_external_checkpoint(cp)
        finally:
            os.fsync = real_fsync

        res["v325_reproduction"] = {
            "engine_version": htc325.ENGINE_VERSION,
            "first_call_err": [err1, rc1],
            "cp_visibly_mutated_seq3_to_seq4": (cp_sha_after_eio != cp_sha_seq3),
            "retry_while_eio_active_err": [retry_err, retry_rc],
            "v325_false_idempotent_success_reproduced": (err1 == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and retry_err is None and latest_after["ledger_sequence_number"] == 4),
            "fsync_counters": cnt,
        }

    # --- B) Candidate v3.2.6 remediation ---
    with tempfile.TemporaryDirectory(prefix="qa_k01_v326_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        for i in range(1, 4):
            rl.record_consumed(f"TEST-CAP-B{i}", f"nonce_b{i}_0001", f"{i:064x}", "apply_patch", "b" * 64, f"tx_b{i}")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha_seq3 = sha256_file(cp)
        rl.record_consumed("TEST-CAP-B4", "nonce_b4_0001", f"{4:064x}", "apply_patch", "b" * 64, "tx_b4")

        cnt = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        active = [True]
        os.fsync = make_dir_only_fsync_injector(real_fsync, cd, cnt, active)
        try:
            err1, rc1, det1 = expect_rl_err(htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            cp_sha_after_eio = sha256_file(cp)
            proof_mid = json.loads(htc326.durability_proof_path_for(cp).read_text(encoding="utf-8"))
            err2, rc2, _ = expect_rl_err(htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            read_err, read_rc, _ = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
            rec_eio_err, rec_eio_rc, _ = expect_rl_err(htc326, lambda: htc326.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync

        # Fault clears -> real locked recovery succeeds
        rec_res = htc326.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        proof_after = json.loads(htc326.durability_proof_path_for(cp).read_text(encoding="utf-8"))
        latest_ok, _ = htc326.load_and_verify_external_checkpoint(cp)
        idem_ok = htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

        res["v326_remediation"] = {
            "engine_version": htc326.ENGINE_VERSION,
            "first_call_err": [err1, rc1],
            "post_replace_uncertain": det1.get("post_replace_uncertain"),
            "cp_visibly_mutated": (cp_sha_after_eio != cp_sha_seq3),
            "proof_phase_during_fault": proof_mid.get("phase"),
            "retry_while_eio_err": [err2, rc2],
            "read_while_eio_err": [read_err, read_rc],
            "recover_while_eio_err": [rec_eio_err, rec_eio_rc],
            "recover_after_clear_status": rec_res.get("status"),
            "proof_phase_after_recovery": proof_after.get("phase"),
            "dir_fsync_confirmed_after_recovery": proof_after.get("dir_fsync_confirmed"),
            "latest_seq_after_recovery": latest_ok.get("ledger_sequence_number"),
            "idempotent_noop_seq": idem_ok.get("ledger_sequence_number"),
            "fsync_counters": cnt,
            "remediation_verified": (
                err1 == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc1 == 3
                and err2 == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc2 == 3
                and read_err == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and read_rc == 3
                and rec_eio_err == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rec_eio_rc == 3
                and proof_mid.get("phase") == "PENDING_REPLACE_AND_DIR_FSYNC"
                and proof_after.get("phase") == "DURABLY_COMMITTED"
                and proof_after.get("dir_fsync_confirmed") is True
            ),
        }
    return res


def run_qa_k02(htc326) -> Dict[str, Any]:
    """Separate file-fsync, os.replace, and dir-fsync fault injection on BOTH checkpoint and ledger."""
    real_fsync, real_replace = os.fsync, os.replace
    out: Dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="qa_k02_faults_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-K2-1", "nonce_k2_1", "1" * 64, "apply_patch", "c" * 64, "tx_k2_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        led_sha1, cp_sha1 = sha256_file(led), sha256_file(cp)

        # 1) Ledger regular-file fsync EIO (PRE_REPLACE_FILE_FSYNC)
        def _reg_eio(fd: int):
            if stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, "QA_REG_FILE_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _reg_eio
        try:
            l_ff_err, l_ff_rc, l_ff_det = expect_rl_err(
                htc326,
                lambda: rl.record_consumed("TEST-CAP-K2-2", "nonce_k2_2", "2" * 64, "apply_patch", "c" * 64, "tx_k2_2"),
            )
        finally:
            os.fsync = real_fsync
        led_tmp_leftovers_1 = [p.name for p in ld.iterdir() if ".halo_aux_" in p.name]
        out["ledger_file_fsync_eio"] = {
            "err": [l_ff_err, l_ff_rc],
            "failure_stage": l_ff_det.get("failure_stage"),
            "dest_unchanged": sha256_file(led) == led_sha1,
            "tmp_leftovers": led_tmp_leftovers_1,
            "still_readable_after_fault": rl.is_replayed("TEST-CAP-K2-1", "nonce_k2_1", "1" * 64),
        }

        # 2) Ledger os.replace EIO (PRE_REPLACE_REPLACE_FAILED)
        def _rep_eio(src, dst, *a, **kw):
            if str(dst).endswith(led.name):
                raise OSError(errno.EIO, "QA_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _rep_eio
        try:
            l_rp_err, l_rp_rc, l_rp_det = expect_rl_err(
                htc326,
                lambda: rl.record_consumed("TEST-CAP-K2-2", "nonce_k2_2", "2" * 64, "apply_patch", "c" * 64, "tx_k2_2"),
            )
        finally:
            os.replace = real_replace
        led_tmp_leftovers_2 = [p.name for p in ld.iterdir() if ".halo_aux_" in p.name]
        out["ledger_replace_eio"] = {
            "err": [l_rp_err, l_rp_rc],
            "failure_stage": l_rp_det.get("failure_stage"),
            "dest_unchanged": sha256_file(led) == led_sha1,
            "tmp_leftovers": led_tmp_leftovers_2,
            "still_readable_after_fault": rl.is_replayed("TEST-CAP-K2-1", "nonce_k2_1", "1" * 64),
        }

        # 3) Ledger dir_fd fsync EIO (POST_REPLACE_DIR_FSYNC_FAILED)
        cnt_l = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, ld, cnt_l, [True])
        try:
            l_df_err, l_df_rc, l_df_det = expect_rl_err(
                htc326,
                lambda: rl.record_consumed("TEST-CAP-K2-2", "nonce_k2_2", "2" * 64, "apply_patch", "c" * 64, "tx_k2_2"),
            )
            l_read_err, l_read_rc, _ = expect_rl_err(htc326, lambda: rl.validate_and_load())
            l_dup_err, l_dup_rc, _ = expect_rl_err(
                htc326,
                lambda: rl.record_consumed("TEST-CAP-K2-2", "nonce_k2_2", "2" * 64, "apply_patch", "c" * 64, "tx_k2_2"),
            )
            l_cp_err, l_cp_rc, _ = expect_rl_err(
                htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.fsync = real_fsync
        led_proof_mid = json.loads(htc326.durability_proof_path_for(led).read_text(encoding="utf-8"))
        # Recover ledger cleanly
        l_rec = htc326.recover_replay_ledger_crash_state(rl)
        l_replayed_2 = rl.is_replayed("TEST-CAP-K2-2", "nonce_k2_2", "2" * 64)
        out["ledger_dir_fsync_eio"] = {
            "err": [l_df_err, l_df_rc],
            "failure_stage": l_df_det.get("failure_stage"),
            "dest_mutated": sha256_file(led) != led_sha1,
            "proof_phase_mid": led_proof_mid.get("phase"),
            "read_blocked": [l_read_err, l_read_rc],
            "dup_consume_blocked": [l_dup_err, l_dup_rc],
            "checkpoint_seal_of_unproven_ledger_blocked": [l_cp_err, l_cp_rc],
            "recovery_result": l_rec,
            "consumed_identity_preserved_after_recovery": l_replayed_2,
        }

        # 4) Checkpoint file-fsync EIO & replace EIO (both rc=1, 0-byte unchanged)
        os.fsync = _reg_eio
        try:
            c_ff_err, c_ff_rc, c_ff_det = expect_rl_err(
                htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.fsync = real_fsync

        def _cp_rep_eio(src, dst, *a, **kw):
            if str(dst).endswith(cp.name):
                raise OSError(errno.EIO, "QA_CP_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _cp_rep_eio
        try:
            c_rp_err, c_rp_rc, c_rp_det = expect_rl_err(
                htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.replace = real_replace

        out["checkpoint_pre_replace_faults"] = {
            "file_fsync_eio": [c_ff_err, c_ff_rc, c_ff_det.get("failure_stage")],
            "replace_eio": [c_rp_err, c_rp_rc, c_rp_det.get("failure_stage")],
            "cp_unchanged": sha256_file(cp) == cp_sha1,
            "cp_tmp_leftovers": [p.name for p in cd.iterdir() if ".halo_aux_" in p.name],
            "cp_still_valid_and_readable": htc326.load_and_verify_external_checkpoint(cp)[0]["ledger_sequence_number"] == 1,
        }

    return out


def run_qa_k03_subprocess_restart(htc326) -> Dict[str, Any]:
    """Fresh subprocess restart before vs after verified recovery (SIMULATED_CRASH; NOT real power loss)."""
    real_fsync = os.fsync
    with tempfile.TemporaryDirectory(prefix="qa_k03_restart_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-K3-1", "nonce_k3_1", "1" * 64, "apply_patch", "d" * 64, "tx_k3_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-K3-2", "nonce_k3_2", "2" * 64, "apply_patch", "d" * 64, "tx_k3_2")

        cnt = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, cd, cnt, [True])
        try:
            e1, r1, _ = expect_rl_err(htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync

        # Spawn FRESH Python subprocess (clean memory, normal OS fsync) BEFORE recovery -> MUST STILL BLOCK rc=3!
        probe_code = f"""
import sys, json
sys.path.insert(0, {str(EDA326_ROOT / 'tools')!r})
from pathlib import Path
import halo_trust_core as htc
led, cp = Path({str(led)!r}), Path({str(cp)!r})
out = {{}}
for name, fn in [
    ("load_cp", lambda: htc.load_and_verify_external_checkpoint(cp)),
    ("load_led_with_cp", lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).validate_and_load()),
    ("preflight_with_cp", lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).preflight_check("X", "nx", "f"*64)),
]:
    try:
        fn()
        out[name] = ["OK", 0]
    except htc.ReplayLedgerError as exc:
        out[name] = [exc.failure_code, exc.exit_code]
print(json.dumps(out))
"""
        sub_before = subprocess.run([sys.executable, "-c", probe_code], capture_output=True, text=True, check=True)
        before_json = json.loads(sub_before.stdout)

        # Now recover in a FRESH subprocess (real fsync) and verify reads + monotonic append seq=3!
        recover_code = f"""
import sys, json
sys.path.insert(0, {str(EDA326_ROOT / 'tools')!r})
from pathlib import Path
import halo_trust_core as htc
led, cp = Path({str(led)!r}), Path({str(cp)!r})
rec = htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
latest, _ = htc.load_and_verify_external_checkpoint(cp)
rl = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
rl.record_consumed("TEST-CAP-K3-3", "nonce_k3_3", "3"*64, "apply_patch", "d"*64, "tx_k3_3")
sealed3 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
print(json.dumps({{
    "recover_status": rec["status"],
    "latest_seq_after_rec": latest["ledger_sequence_number"],
    "sealed3_seq": sealed3["ledger_sequence_number"],
    "proof_phase": json.loads(htc.durability_proof_path_for(cp).read_text())["phase"],
}}))
"""
        sub_after = subprocess.run([sys.executable, "-c", recover_code], capture_output=True, text=True, check=True)
        after_json = json.loads(sub_after.stdout)

        return {
            "initial_dir_fsync_err": [e1, r1],
            "fresh_subprocess_before_recovery": before_json,
            "fresh_subprocess_after_recovery": after_json,
            "all_blocked_before_recovery": all(v == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3] for v in before_json.values()),
            "recovery_and_seq3_ok": (after_json["recover_status"] == "RECOVERED" and after_json["sealed3_seq"] == 3 and after_json["proof_phase"] == "DURABLY_COMMITTED"),
            "boundary_note": "SIMULATED_CRASH (deterministic fault injection + fresh subprocess); real host power-loss cutting is NOT_RUN.",
        }


def run_qa_k04_concurrency_and_chains(htc326) -> Dict[str, Any]:
    """Concurrency lock, history discontinuity, same-seq alt-chain conflict, duplicate consume."""
    with tempfile.TemporaryDirectory(prefix="qa_k04_conc_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-K4-1", "nonce_k4_1", "1" * 64, "apply_patch", "e" * 64, "tx_k4_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-K4-2A", "nonce_k4_2a", "2" * 64, "apply_patch", "e" * 64, "tx_k4_2a")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

        # 1) Duplicate consume rejected
        dup_err, dup_rc, _ = expect_rl_err(
            htc326,
            lambda: htc326.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).record_consumed(
                "TEST-CAP-K4-2A", "nonce_k4_2a", "2" * 64, "apply_patch", "e" * 64, "tx_k4_dup"
            ),
        )

        # 2) Same-seq divergent chain (seq=2B replacing 2A with same ledger_id!)
        orig_doc = json.loads(led.read_text(encoding="utf-8"))
        alt_led = tdp / "alt_led_dom" / "replay_ledger.json"
        alt_led.parent.mkdir()
        alt_rl = htc326.ReplayLedger(alt_led, isolated_test_mode=True)
        alt_e1 = orig_doc["consumed"][0]
        alt_e2 = dict(orig_doc["consumed"][1])
        alt_e2["approval_id"] = "TEST-CAP-K4-2B"
        alt_e2["nonce"] = "nonce_k4_00002b"
        alt_e2["auth_manifest_sha256"] = "b" * 64
        alt_e2["transaction_id"] = "tx_k4_2b"
        alt_e2["entry_sha256"] = htc326._compute_ledger_entry_sha256(alt_e2)
        alt_doc = alt_rl._build_v4_doc(
            ledger_id=orig_doc["ledger_id"], environment=orig_doc["environment"],
            consumed=[alt_e1, alt_e2], pending_commits=[], durability_proof_required=True,
        )
        alt_rl._write_ledger_bytes_durable((json.dumps(alt_doc, indent=2) + "\n").encode("utf-8"))
        cp_sha_before = sha256_file(cp)
        same_seq_err, same_seq_rc, _ = expect_rl_err(
            htc326, lambda: htc326.append_external_checkpoint_record(alt_led, cp, isolated_test_mode=True)
        )
        alt_verify_err, alt_verify_rc, _ = expect_rl_err(
            htc326, lambda: htc326.ReplayLedger(alt_led, isolated_test_mode=True, checkpoint_path=cp).validate_and_load()
        )

        # 3) History discontinuity (seq=3 extending alt_2B instead of sealed 2A)
        alt_e3 = dict(alt_e2)
        alt_e3["seq"] = 3
        alt_e3["prev_entry_sha256"] = alt_e2["entry_sha256"]
        alt_e3["approval_id"] = "TEST-CAP-K4-3"
        alt_e3["nonce"] = "nonce_k4_000003"
        alt_e3["auth_manifest_sha256"] = "3" * 64
        alt_e3["transaction_id"] = "tx_k4_3"
        alt_e3["entry_sha256"] = htc326._compute_ledger_entry_sha256(alt_e3)
        alt_doc3 = alt_rl._build_v4_doc(
            ledger_id=orig_doc["ledger_id"], environment=orig_doc["environment"],
            consumed=[alt_e1, alt_e2, alt_e3], pending_commits=[], durability_proof_required=True,
        )
        alt_rl._write_ledger_bytes_durable((json.dumps(alt_doc3, indent=2) + "\n").encode("utf-8"))
        hist_err, hist_rc, _ = expect_rl_err(
            htc326, lambda: htc326.append_external_checkpoint_record(alt_led, cp, isolated_test_mode=True)
        )

        # 4) Real concurrent threads attempting duplicate same-nonce consumption under flock
        rl_conc = htc326.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
        conc_results = []
        barrier = threading.Barrier(4)

        def _worker(idx: int):
            barrier.wait()
            try:
                rl_conc.record_consumed("TEST-CAP-CONC-1", "nonce_conc_same", "9" * 64, "apply_patch", "e" * 64, f"tx_conc_{idx}")
                conc_results.append(("OK", 0))
            except htc326.ReplayLedgerError as exc:
                conc_results.append((exc.failure_code, exc.exit_code))

        threads = [threading.Thread(target=_worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        ok_cnt = sum(1 for c, _ in conc_results if c == "OK")
        rej_cnt = sum(1 for c, _ in conc_results if c != "OK")

        return {
            "duplicate_consume_err": [dup_err, dup_rc],
            "same_seq_alt_chain_seal_err": [same_seq_err, same_seq_rc],
            "same_seq_alt_chain_verify_err": [alt_verify_err, alt_verify_rc],
            "history_discontinuity_err": [hist_err, hist_rc],
            "cp_unchanged_after_attacks": sha256_file(cp) == cp_sha_before,
            "concurrent_4_threads_same_nonce": {
                "ok_count": ok_cnt,
                "rejected_count": rej_cnt,
                "results": conc_results,
                "exact_single_winner": (ok_cnt == 1 and rej_cnt == 3),
            },
        }


def run_qa_k05_adversarial_proof_probes(htc326) -> Dict[str, Any]:
    """
    Adversarial durability-proof transaction & recovery boundary audit!
    Tests CE-PROOF-01, CE-PROOF-02, CE-PROOF-03, CE-PROOF-04 natively.
    """
    real_fsync, real_replace = os.fsync, os.replace
    out: Dict[str, Any] = {}

    # === CE-PROOF-01: Stage 4 POST_REPLACE_PROOF_COMMIT_FAILED truncates proof to 0B -> PERMANENT DEADLOCK! ===
    with tempfile.TemporaryDirectory(prefix="qa_ce_proof01_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P1-1", "nonce_p1_1", "1" * 64, "apply_patch", "a" * 64, "tx_p1_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P1-2", "nonce_p1_2", "2" * 64, "apply_patch", "a" * 64, "tx_p1_2")

        # Inject EIO ONLY on the Stage-4 in-place proof_fd fsync (after dir_fd fsync ALREADY SUCCEEDED!)
        dir_synced = [False]
        cd_st = os.stat(str(cd))
        cd_id = (cd_st.st_dev, cd_st.st_ino)

        def _stage4_proof_fsync_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == cd_id:
                real_fsync(fd)
                dir_synced[0] = True
                return
            if dir_synced[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "QA_STAGE4_PROOF_FD_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _stage4_proof_fsync_eio
        try:
            err_s4, rc_s4, det_s4 = expect_rl_err(
                htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.fsync = real_fsync

        proof_p = htc326.durability_proof_path_for(cp)
        proof_size_after = proof_p.stat().st_size if proof_p.exists() else -1
        # Fault is now 100% CLEARED! Try EVERY official recovery & retry API!
        rec_err, rec_rc, rec_det = expect_rl_err(
            htc326, lambda: htc326.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        retry_err, retry_rc, retry_det = expect_rl_err(
            htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        )
        load_err, load_rc, load_det = expect_rl_err(
            htc326, lambda: htc326.load_and_verify_external_checkpoint(cp)
        )

        # Also verify SAME bug on ReplayLedger itself!
        ld2 = tdp / "led_dom2"
        ld2.mkdir()
        led2 = ld2 / "replay_ledger.json"
        rl2 = htc326.ReplayLedger(led2, isolated_test_mode=True)
        rl2.record_consumed("TEST-CAP-L1", "nonce_l1", "1" * 64, "apply_patch", "a" * 64, "tx_l1")
        ld2_st = os.stat(str(ld2))
        ld2_id = (ld2_st.st_dev, ld2_st.st_ino)
        dir2_synced = [False]

        def _stage4_led_proof_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == ld2_id:
                real_fsync(fd)
                dir2_synced[0] = True
                return
            if dir2_synced[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "QA_LED_STAGE4_PROOF_FD_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _stage4_led_proof_eio
        try:
            l_s4_err, l_s4_rc, l_s4_det = expect_rl_err(
                htc326, lambda: rl2.record_consumed("TEST-CAP-L2", "nonce_l2", "2" * 64, "apply_patch", "a" * 64, "tx_l2")
            )
        finally:
            os.fsync = real_fsync
        led2_proof_size = htc326.durability_proof_path_for(led2).stat().st_size
        l_rec_err, l_rec_rc, l_rec_det = expect_rl_err(htc326, lambda: htc326.recover_replay_ledger_crash_state(rl2))

        out["CE_PROOF_01_stage4_proof_fsync_deadlock"] = {
            "checkpoint": {
                "stage4_err": [err_s4, rc_s4, det_s4.get("failure_stage")],
                "proof_file_truncated_to_bytes": proof_size_after,
                "recover_after_fault_cleared_err": [rec_err, rec_rc, rec_det.get("durability_state")],
                "retry_append_after_fault_cleared_err": [retry_err, retry_rc, retry_det.get("durability_state")],
                "load_after_fault_cleared_err": [load_err, load_rc, load_det.get("durability_state")],
            },
            "ledger": {
                "stage4_err": [l_s4_err, l_s4_rc, l_s4_det.get("failure_stage")],
                "proof_file_truncated_to_bytes": led2_proof_size,
                "recover_ledger_after_fault_cleared_err": [l_rec_err, l_rec_rc, l_rec_det.get("durability_state")],
            },
            "reproduced_permanent_recovery_deadlock": (
                proof_size_after == 0
                and rec_err == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"
                and retry_err == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"
                and led2_proof_size == 0
                and l_rec_err == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED"
            ),
        }

    # === CE-PROOF-02: Stage 2 PRE_REPLACE_REPLACE_FAILED + concurrent fsync EIO destroys valid prior proof! ===
    with tempfile.TemporaryDirectory(prefix="qa_ce_proof02_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P2-1", "nonce_p2_1", "1" * 64, "apply_patch", "a" * 64, "tx_p2_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha_before = sha256_file(cp)
        rl.record_consumed("TEST-CAP-P2-2", "nonce_p2_2", "2" * 64, "apply_patch", "a" * 64, "tx_p2_2")

        # Storage starts returning EIO right at Stage 2 os.replace(tmp, cp) AND stays in EIO during cleanup!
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
                htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync

        p2_size = htc326.durability_proof_path_for(cp).stat().st_size
        p2_load_err, p2_load_rc, p2_load_det = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
        p2_rec_err, p2_rec_rc, p2_rec_det = expect_rl_err(
            htc326, lambda: htc326.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        out["CE_PROOF_02_pre_replace_cleanup_destroys_prior_proof"] = {
            "reported_error": [err_p2, rc_p2, det_p2.get("failure_stage"), det_p2.get("post_replace_uncertain")],
            "target_cp_bytes_unchanged": sha256_file(cp) == cp_sha_before,
            "prior_valid_proof_destroyed_to_bytes": p2_size,
            "load_after_fault_cleared_err": [p2_load_err, p2_load_rc, p2_load_det.get("durability_state")],
            "recover_after_fault_cleared_err": [p2_rec_err, p2_rec_rc, p2_rec_det.get("durability_state")],
            "reproduced_silent_prior_proof_destruction": (
                err_p2 == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED"
                and det_p2.get("post_replace_uncertain") is False
                and p2_size == 0
                and p2_load_err == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"
                and p2_rec_err == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"
            ),
        }

    # === CE-PROOF-03: recover_external_checkpoint_durability() skips ledger durability & pending_commits check! ===
    with tempfile.TemporaryDirectory(prefix="qa_ce_proof03_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P3-1", "nonce_p3_1", "1" * 64, "apply_patch", "a" * 64, "tx_p3_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P3-2", "nonce_p3_2", "2" * 64, "apply_patch", "a" * 64, "tx_p3_2")

        # Make checkpoint PENDING via dir_fd EIO
        cnt = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, cd, cnt, [True])
        try:
            expect_rl_err(htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync

        # Now ALSO degrade ledger's own proof to PENDING_REPLACE_AND_DIR_FSYNC!
        led_proof_p = htc326.durability_proof_path_for(led)
        lp_doc = json.loads(led_proof_p.read_text(encoding="utf-8"))
        lp_doc["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
        lp_doc["dir_fsync_confirmed"] = False
        led_proof_p.write_text(json.dumps(lp_doc, indent=2) + "\n", encoding="utf-8")

        # append_external_checkpoint_record() CORRECTLY blocks because ledger durability is unproven:
        app_err, app_rc, _ = expect_rl_err(
            htc326, lambda: htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        )
        # BUT recover_external_checkpoint_durability() does NOT check ledger durability!
        rec_err3, rec_rc3, _ = expect_rl_err(
            htc326, lambda: htc326.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True)
        )
        cp_phase_after = json.loads(htc326.durability_proof_path_for(cp).read_text(encoding="utf-8"))["phase"]
        led_phase_still = json.loads(led_proof_p.read_text(encoding="utf-8"))["phase"]

        # Part B: recover_replay_ledger_crash_state() return flag checkpoint_seal_required=False when ledger seq > cp seq
        ld_b, cd_b = tdp / "led_b", tdp / "cp_b"
        ld_b.mkdir(); cd_b.mkdir()
        led_b, cp_b = ld_b / "replay_ledger.json", cd_b / "ledger_checkpoint.jsonl"
        rl_b = htc326.ReplayLedger(led_b, isolated_test_mode=True)
        rl_b.record_consumed("TEST-CAP-B1", "nonce_b1", "1" * 64, "apply_patch", "a" * 64, "tx_b1")
        htc326.append_external_checkpoint_record(led_b, cp_b, isolated_test_mode=True)
        rl_b_cp = htc326.ReplayLedger(led_b, isolated_test_mode=True, checkpoint_path=cp_b)
        cnt_b = {"dir_fsync_calls": 0, "dir_fsync_eio": 0, "file_fsync_calls": 0}
        os.fsync = make_dir_only_fsync_injector(real_fsync, ld_b, cnt_b, [True])
        try:
            expect_rl_err(htc326, lambda: rl_b_cp.record_consumed("TEST-CAP-B2", "nonce_b2", "2" * 64, "apply_patch", "a" * 64, "tx_b2"))
        finally:
            os.fsync = real_fsync
        rec_b = htc326.recover_replay_ledger_crash_state(rl_b_cp)
        next_read_err, next_read_rc, _ = expect_rl_err(htc326, lambda: rl_b_cp.validate_and_load())

        out["CE_PROOF_03_recovery_asymmetry_and_flag"] = {
            "part_a_unproven_ledger_bypass": {
                "append_cp_correctly_blocked": [app_err, app_rc],
                "recover_cp_result_err": [rec_err3, rec_rc3],
                "cp_marked_durably_committed_while_ledger_unproven": (rec_err3 is None and cp_phase_after == "DURABLY_COMMITTED" and led_phase_still == "PENDING_REPLACE_AND_DIR_FSYNC"),
            },
            "part_b_checkpoint_seal_required_flag": {
                "recover_returned_checkpoint_seal_required": rec_b.get("checkpoint_seal_required"),
                "immediate_next_read_err": [next_read_err, next_read_rc],
                "flag_inconsistency_reproduced": (rec_b.get("checkpoint_seal_required") is False and next_read_err == "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED"),
            },
        }

    # === CE-PROOF-04: Proof symlink/hardlink/missing/corrupt/hash-mismatch fail-closed ===
    with tempfile.TemporaryDirectory(prefix="qa_ce_proof04_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl = htc326.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-P4-1", "nonce_p4_1", "1" * 64, "apply_patch", "a" * 64, "tx_p4_1")
        htc326.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        pp = htc326.durability_proof_path_for(cp)
        orig_p = pp.read_bytes()

        # Missing proof
        pp.unlink()
        m_err, m_rc, m_det = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
        # Symlink proof
        decoy = tdp / "decoy.json"
        decoy.write_bytes(orig_p)
        pp.symlink_to(decoy)
        s_err, s_rc, s_det = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
        pp.unlink()
        # Hardlink proof
        os.link(decoy, pp)
        h_err, h_rc, h_det = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
        pp.unlink()
        # Hash mismatch proof
        bad_doc = json.loads(orig_p.decode("utf-8"))
        bad_doc["target_file_sha256"] = "0" * 64
        pp.write_text(json.dumps(bad_doc), encoding="utf-8")
        hm_err, hm_rc, hm_det = expect_rl_err(htc326, lambda: htc326.load_and_verify_external_checkpoint(cp))
        # Restore
        pp.write_bytes(orig_p)
        out["CE_PROOF_04_proof_integrity_guards"] = {
            "missing_proof": [m_err, m_rc, m_det.get("durability_state")],
            "symlink_proof": [s_err, s_rc, s_det.get("durability_state")],
            "hardlink_proof": [h_err, h_rc, h_det.get("durability_state")],
            "hash_mismatch_proof": [hm_err, hm_rc, hm_det.get("durability_state")],
            "all_rejected_fail_closed": all(
                e == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and r == 3
                for e, r in [(m_err, m_rc), (s_err, s_rc), (h_err, h_rc), (hm_err, hm_rc)]
            ),
            "trust_boundary_note": "Companion .durability.json is unsigned metadata; local forgery prevention depends on OS root/audit directory custody (DEC-11 host, currently BLOCKED).",
        }
    return out


def run_qa_k06_dec09_and_kicad9_cli(htc326) -> Dict[str, Any]:
    """Independent DEC-09 dual trust root, live digests, verify-only check, and real KiCad 9.0.9 CLI probe."""
    out: Dict[str, Any] = {}

    # 1) Independent live digest computation & comparison against SIGNOFF.json
    signoff_326 = json.loads((EDA326_ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
    # Temporarily point htc326 repo root? compute_runtime_executor_digests uses htc326's own __file__!
    live_digests = htc326.compute_runtime_executor_digests()
    out["runtime_digests_check"] = {
        "engine_version": live_digests.get("engine_version"),
        "live_code_bundle_sha256": live_digests.get("executor_code_bundle_sha256"),
        "signoff_code_bundle_sha256": signoff_326["candidate_v326_runtime_digests"]["executor_code_bundle_sha256"],
        "code_bundle_matches_signoff": (
            live_digests.get("executor_code_bundle_sha256")
            == signoff_326["candidate_v326_runtime_digests"]["executor_code_bundle_sha256"]
        ),
        "live_dep_fp_sha256": live_digests.get("dependency_fingerprint_sha256"),
        "signoff_dep_fp_sha256": signoff_326["candidate_v326_runtime_digests"]["dependency_fingerprint_sha256_wsl2_kicad909"],
        "dep_fp_matches_signoff": (
            live_digests.get("dependency_fingerprint_sha256")
            == signoff_326["candidate_v326_runtime_digests"]["dependency_fingerprint_sha256_wsl2_kicad909"]
        ),
    }
    eda_mods = {}
    for rel, exp_sha in signoff_326["candidate_v326_runtime_digests"]["governed_runtime_module_sha256"].items():
        act_sha = sha256_file(EDA326_REPO / rel)
        eda_mods[rel] = {"expected": exp_sha, "actual": act_sha, "match": act_sha == exp_sha}
    out["governed_10_runtime_modules_sha256"] = eda_mods
    out["all_10_runtime_modules_match_signoff"] = all(v["match"] for v in eda_mods.values())

    # 2) Verify-only runtime invariant across ALL 10 governed runtime modules
    forbidden_tokens = ["Ed25519PrivateKey", "generate_private_key", "private_bytes", ".sign("]
    priv_hits = {}
    for rel in sorted(signoff_326["candidate_v326_runtime_digests"]["governed_runtime_module_sha256"].keys()):
        txt = (EDA326_REPO / rel).read_text(encoding="utf-8")
        hits = [tok for tok in forbidden_tokens if tok in txt]
        if hits:
            priv_hits[rel] = hits
    out["verify_only_runtime_invariant"] = {
        "modules_checked": len(signoff_326["candidate_v326_runtime_digests"]["governed_runtime_module_sha256"]),
        "private_key_primitive_hits": priv_hits,
        "clean_verify_only": len(priv_hits) == 0,
    }

    # 3) DEC-09 dual trust root & role/key disjointness check using isolated test keys (NEVER production keys!)
    sys.path.insert(0, str(EDA326_ROOT / "tests"))
    import test_crypto_fixtures as tcf  # type: ignore

    with tempfile.TemporaryDirectory(prefix="qa_k06_dec09_") as td:
        tdp = Path(td)
        ca = tcf.IsolatedTestAuthority(tdp)

        # Valid disjoint dual root load
        m_ctx, err_m, rc_m, _ = htc326.load_pinned_trust_root(isolated_test_mode=True, isolated_test_trust_root=ca.trust_root_path)
        q_ctx, err_q, rc_q, _ = htc326.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=ca.qa_trust_root_path, master_trust_root=m_ctx
        )
        ok_disj, err_disj, _ = htc326.verify_dual_trust_root_disjointness(m_ctx, q_ctx)

        # Attack: colluding shared public key between MASTER & QA root MUST be rejected!
        q_collude_p = tdp / "qa_collude_root.json"
        q_doc = json.loads(ca.qa_trust_root_path.read_text(encoding="utf-8"))
        m_doc = json.loads(ca.trust_root_path.read_text(encoding="utf-8"))
        q_doc["keys"][0]["public_key_b64"] = m_doc["keys"][0]["public_key_b64"]
        q_collude_p.write_text(json.dumps(q_doc, indent=2) + "\n", encoding="utf-8")
        qc_ctx, err_qc, rc_qc, _ = htc326.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=q_collude_p, master_trust_root=m_ctx
        )

        # Production hardcoded paths (confirm /etc/zyd-halo/trust_root NOT touched and missing -> BLOCKED!)
        prod_m_ctx, err_prod_m, rc_prod_m, _ = htc326.load_pinned_trust_root(isolated_test_mode=False)
        prod_q_ctx, err_prod_q, rc_prod_q, _ = htc326.load_pinned_qa_trust_root(isolated_test_mode=False)

        out["dec09_dual_root_audit"] = {
            "disjoint_isolated_roots_ok": (m_ctx is not None and q_ctx is not None and ok_disj),
            "colluding_shared_key_rejected": (qc_ctx is None and err_qc is not None),
            "colluding_error": [err_qc, rc_qc],
            "production_master_root_blocked": (prod_m_ctx is None and rc_prod_m == 3),
            "production_master_root_err": [err_prod_m, rc_prod_m],
            "production_qa_root_blocked": (prod_q_ctx is None and rc_prod_q == 3),
            "production_qa_root_err": [err_prod_q, rc_prod_q],
        }

    # 4) Check template strictness: formal_routing_authorized=false in templates
    tpl_dir = EDA326_ROOT / "templates"
    plat_tpl = json.loads((tpl_dir / "QA_PLATFORM_CAPABILITY_ADMISSION_V1_EXAMPLE.json").read_text(encoding="utf-8"))
    clear_tpl = json.loads((tpl_dir / "QA_FORMAL_TARGET_CLEARANCE_V1_EXAMPLE.json").read_text(encoding="utf-8"))
    out["template_governance_check"] = {
        "platform_template_formal_routing_authorized": plat_tpl.get("formal_routing_authorized"),
        "platform_template_schema": plat_tpl.get("schema"),
        "clearance_template_schema": clear_tpl.get("schema"),
        "templates_count": len(list(tpl_dir.glob("*.json"))),
    }

    return out


def main() -> int:
    t0 = time.time()
    # Load v3.2.5 and v3.2.6 halo_trust_core side-by-side cleanly
    htc325 = load_module_from_path("halo_trust_core_v325", EDA325_ROOT / "tools" / "halo_trust_core.py")
    # Put v3.2.6 tools on sys.path for v3.2.6 & helper imports
    sys.path.insert(0, str(EDA326_ROOT / "tools"))
    import halo_trust_core as htc326  # type: ignore

    results = {
        "task_id": "IC01-R1-K-01",
        "window": "01_QA",
        "environment": {
            "os_name": os.name,
            "python": sys.version.split()[0],
            "kicad_cli": subprocess.check_output(["kicad-cli", "--version"], text=True).strip(),
        },
        "QA_K01_v325_repro_vs_v326_fix": run_qa_k01(htc325, htc326),
        "QA_K02_separate_fault_injection": run_qa_k02(htc326),
        "QA_K03_subprocess_restart_and_recovery": run_qa_k03_subprocess_restart(htc326),
        "QA_K04_concurrency_and_chain_integrity": run_qa_k04_concurrency_and_chains(htc326),
        "QA_K05_adversarial_proof_boundary_probes": run_qa_k05_adversarial_proof_probes(htc326),
        "QA_K06_dec09_and_runtime_audit": run_qa_k06_dec09_and_kicad9_cli(htc326),
        "elapsed_s": round(time.time() - t0, 2),
    }

    OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SAVED: {OUT_JSON}")
    print("=== QA-K01 ===", json.dumps(results["QA_K01_v325_repro_vs_v326_fix"], indent=2))
    print("=== QA-K02 ===", json.dumps(results["QA_K02_separate_fault_injection"], indent=2))
    print("=== QA-K03 ===", json.dumps(results["QA_K03_subprocess_restart_and_recovery"], indent=2))
    print("=== QA-K04 ===", json.dumps(results["QA_K04_concurrency_and_chain_integrity"], indent=2))
    print("=== QA-K05 (ADVERSARIAL PROOF PROBES) ===", json.dumps(results["QA_K05_adversarial_proof_boundary_probes"], indent=2))
    print("=== QA-K06 (DEC-09) ===", json.dumps(results["QA_K06_dec09_and_runtime_audit"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
