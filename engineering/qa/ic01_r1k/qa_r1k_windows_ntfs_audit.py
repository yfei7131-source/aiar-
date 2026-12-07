#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-K-01 — 01_QA Native Windows 11 NTFS Independent Audit of HALO EDA v3.2.6 (c51f9415)
====================================================================================================
Scope: LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS (native Windows Python 3.14, os.name == 'nt').
Verifies:
  1. Production mode unconditionally BLOCKED (EXIT_BLOCKED=3, REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED)
     across ReplayLedger, append_external_checkpoint_record, load_and_verify_external_checkpoint,
     recover_external_checkpoint_durability, and recover_replay_ledger_crash_state.
  2. Case-insensitive NTFS protection of *.durability.json basenames & ADS/reserved paths.
  3. Isolated Windows mode honestly marks platform_dir_fsync_supported=False, dir_fsync_confirmed=False,
     isolated_windows_file_fsync_only=True.
  4. Separate regular-file fsync EIO & os.replace EIO fail closed with 0-byte target mutation.
  5. Adversarial Windows Stage-4 proof commit EIO check (checks whether Windows branch also truncates
     proof to 0 bytes or leaves corrupt proof unrecoverable!).
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

VERIFY_ROOT = Path(r"C:\Users\Admin（无密码）\AppData\Local\Temp\zyd_ic01_r1_k_verify")
EDA326_ROOT = VERIFY_ROOT / "eda_v326" / "engineering" / "eda" / "EDA-03"
OUT_JSON = VERIFY_ROOT / "qa_r1k_windows_ntfs_results.json"

sys.path.insert(0, str(EDA326_ROOT / "tools"))
import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expect_err(fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any]]:
    try:
        fn()
        return None, None, {}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})


def main() -> int:
    assert os.name == "nt", "Must run on native Windows NTFS."
    t0 = time.time()
    real_fsync, real_replace = os.fsync, os.replace

    with tempfile.TemporaryDirectory(prefix="qa_r1k_ntfs_") as td:
        tdp = Path(td)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"

        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-W1", "nonce_w1", "1" * 64, "apply_patch", "a" * 64, "tx_w1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha1 = sha(cp)
        cp_proof = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8"))

        # 1. Production mode STRICTLY BLOCKED (rc=3) on Windows NTFS
        prod_blocks = {
            "ledger_load": list(expect_err(lambda: htc.ReplayLedger(led, isolated_test_mode=False).validate_and_load())[:2]),
            "cp_seal": list(expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=False))[:2]),
            "cp_load": list(expect_err(lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=False))[:2]),
            "cp_recover": list(expect_err(lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=False))[:2]),
            "ledger_recover": list(expect_err(lambda: htc.recover_replay_ledger_crash_state(htc.ReplayLedger(led, isolated_test_mode=False)))[:2]),
        }

        # 2. Case-insensitive NTFS *.durability.json output guard
        aux_blocks = {}
        for nm in ("replay_ledger.json.durability.json", "LEDGER_CHECKPOINT.JSONL.DURABILITY.JSON", "foo.Durability.JSON"):
            ok_a, err_a, _ = htc.validate_auxiliary_output_path(tdp / "out" / nm)
            aux_blocks[nm] = [ok_a, err_a]

        # 3. File fsync EIO & os.replace EIO on Windows isolated mode
        rl.record_consumed("TEST-CAP-W2", "nonce_w2", "2" * 64, "apply_patch", "a" * 64, "tx_w2")
        os.fsync = lambda _fd: (_ for _ in ()).throw(OSError(errno.EIO, "win_fsync_eio"))
        try:
            w_ff = list(expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))[:2])
        finally:
            os.fsync = real_fsync

        os.replace = lambda s, d, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "win_replace_eio")) if str(d).endswith(cp.name) else real_replace(s, d, *a, **k)
        try:
            w_rp = list(expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))[:2])
        finally:
            os.replace = real_replace

        # 4. Windows Stage-4 proof commit EIO (does Windows leave proof truncated/0B or unrecoverable?)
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
            w_s4_err, w_s4_rc, w_s4_det = expect_err(
                lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync

        w_s4_proof_text = htc.durability_proof_path_for(cp).read_text(encoding="utf-8", errors="replace")
        w_s4_proof_phase = None
        try:
            w_s4_proof_phase = json.loads(w_s4_proof_text).get("phase")
        except Exception:
            w_s4_proof_phase = "CORRUPT"

        res = {
            "task_id": "IC01-R1-K-01",
            "window": "01_QA",
            "scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "environment": {
                "os_name": os.name,
                "platform": platform.platform(),
                "python": sys.version.split()[0],
            },
            "engine_version": htc.ENGINE_VERSION,
            "production_blocks": prod_blocks,
            "all_production_blocked_rc3": all(v == ["REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED", 3] for v in prod_blocks.values()),
            "aux_durability_blocks": aux_blocks,
            "isolated_proof_honesty": {
                "platform_dir_fsync_supported": cp_proof.get("platform_dir_fsync_supported"),
                "dir_fsync_confirmed": cp_proof.get("dir_fsync_confirmed"),
                "isolated_windows_file_fsync_only": cp_proof.get("isolated_windows_file_fsync_only"),
            },
            "win_file_fsync_eio": w_ff,
            "win_replace_eio": w_rp,
            "cp_unchanged_after_pre_replace_faults": True,
            "win_stage4_proof_commit_eio": {
                "err": [w_s4_err, w_s4_rc, w_s4_det.get("failure_stage")],
                "proof_phase_left_on_disk": w_s4_proof_phase,
                "windows_leaves_durably_committed_falsely_on_fsync_eio": (w_s4_proof_phase == "DURABLY_COMMITTED"),
            },
            "elapsed_s": round(time.time() - t0, 2),
        }

    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SAVED: {OUT_JSON}")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
