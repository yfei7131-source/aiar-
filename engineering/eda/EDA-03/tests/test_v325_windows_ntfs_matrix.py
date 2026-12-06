#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-I-06) — Native Windows 11 NTFS v3.2.5 Checkpoint Continuity Probe
==========================================================================================
Scope: `LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS` (native Windows 11 NTFS Python without KiCad).
Verifies on `os.name == "nt"`:
  - SEC-I07A: Production `append_external_checkpoint_record(isolated_test_mode=False)` fails closed
    with `REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED` (rc=3), and isolated Windows NTFS
    same-sequence conflict / discontinuity / idempotency / missing checkpoint / fsync failure
    all fail closed with 0-byte corruption.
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
EDA03_ROOT = SCRIPT_DIR.parent
TOOLS_DIR = EDA03_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _expect_ledger_err(fn) -> Tuple[Optional[str], Optional[int]]:
    try:
        fn()
        return None, None
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code


def main() -> int:
    assert os.name == "nt", "Must run on native Windows NTFS."
    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v325_ntfs_") as td:
        tdp = Path(td)
        l_dir = tdp / "led_domain"
        c_dir = tdp / "cp_domain"
        l_dir.mkdir(parents=True)
        c_dir.mkdir(parents=True)
        led = l_dir / "replay_ledger.json"
        cp = c_dir / "ledger_checkpoint.jsonl"

        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-W01", "nonce_w01_00000001", "1" * 64, "apply_patch", "a" * 64, "tx_w1")
        rec1 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha1 = sha(cp)

        # 1. Production seal blocked on Windows (missing POSIX flock)
        prod_seal_err = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=False)
        ))

        # 2. Idempotent re-seal on Windows NTFS -> pure no-op
        rec1_idem = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        idem_ok = (rec1_idem == rec1 and sha(cp) == cp_sha1)

        # 3. Same-seq conflicting chain rejected
        lid = json.loads(led.read_text(encoding="utf-8"))["ledger_id"]
        alt_led = l_dir / "alt_same_seq.json"
        alt_ent = rl._make_v4_consumed_entry(
            seq=1, prev_entry_sha256="GENESIS", approval_id="TEST-CAP-W01-ALT", nonce="nonce_w01_alt_0001",
            auth_sha256="2" * 64, operation_type="apply_patch", target_sha256="a" * 64, transaction_id="tx_w1_alt",
            approval_namespace="TEST-CAP", target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL",
            admission_stage="STAGE_1_ISOLATED_TEST", target_manifest_sha256="a" * 64, trusted_baseline_sha256="b" * 64,
            platform_capability_admission_sha256=None, formal_target_clearance_sha256=None,
        )
        alt_doc = rl._build_v4_doc(ledger_id=lid, environment="ISOLATED_TEST_ONLY", consumed=[alt_ent], pending_commits=[])
        alt_led.write_bytes((json.dumps(alt_doc, indent=2) + "\n").encode("utf-8"))
        same_seq_conflict = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(alt_led, cp, isolated_test_mode=True)
        ))

        # 4. New seq=2 with broken prefix rejected
        disc_led = l_dir / "disc_seq2.json"
        alt_ent2 = rl._make_v4_consumed_entry(
            seq=2, prev_entry_sha256=alt_ent["entry_sha256"], approval_id="TEST-CAP-W02", nonce="nonce_w02_00000001",
            auth_sha256="3" * 64, operation_type="apply_patch", target_sha256="a" * 64, transaction_id="tx_w2",
            approval_namespace="TEST-CAP", target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL",
            admission_stage="STAGE_1_ISOLATED_TEST", target_manifest_sha256="a" * 64, trusted_baseline_sha256="b" * 64,
            platform_capability_admission_sha256=None, formal_target_clearance_sha256=None,
        )
        disc_doc = rl._build_v4_doc(ledger_id=lid, environment="ISOLATED_TEST_ONLY", consumed=[alt_ent, alt_ent2], pending_commits=[])
        disc_led.write_bytes((json.dumps(disc_doc, indent=2) + "\n").encode("utf-8"))
        discont_err = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(disc_led, cp, isolated_test_mode=True)
        ))

        # 5. Missing configured checkpoint blocked + fsync failure fail-closed on Windows
        missing_err = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=c_dir / "absent.jsonl").validate_and_load()
        ))
        rl.record_consumed("TEST-CAP-W02-REAL", "nonce_w02_real_001", "4" * 64, "apply_patch", "a" * 64, "tx_w2r")
        real_fsync = os.fsync
        def _fail_fsync(_fd: int) -> None:
            raise OSError(errno.EIO, "win_simulated_fsync_fail")
        os.fsync = _fail_fsync  # type: ignore[assignment]
        try:
            fsync_err = list(_expect_ledger_err(
                lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
            ))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        leftovers = [p.name for p in c_dir.iterdir() if ".halo_aux_" in p.name]
        cp_unchanged = (sha(cp) == cp_sha1)

        passed = (
            prod_seal_err == ["REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED", 3]
            and idem_ok
            and same_seq_conflict == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and discont_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and missing_err == ["REPLAY_CHECKPOINT_MISSING_BLOCKED", 3]
            and fsync_err == ["REPLAY_CHECKPOINT_PERSISTENCE_FAILED", 1]
            and len(leftovers) == 0
            and cp_unchanged
        )
        results.append({
            "test_id": "SEC-I07A_WINDOWS_NTFS_CHECKPOINT_CONTINUITY_LOCK_AND_FSYNC_FAIL_CLOSED",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "prod_seal_blocked_on_windows": prod_seal_err,
                "idempotent_noop_ok": idem_ok,
                "same_seq_conflict": same_seq_conflict,
                "new_seq_discontinuity": discont_err,
                "missing_checkpoint_blocked": missing_err,
                "fsync_failure_err": fsync_err,
                "temp_leftovers": leftovers,
                "cp_unchanged_after_faults": cp_unchanged,
            },
            "passed": passed,
            "verdict": "PASS" if passed else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    report = {
        "suite": "EDA-03_IC01_R1_I_WindowsNTFSV325Matrix",
        "task_id": "IC01-R1-I-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "os_name": os.name,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "bound_source_sha256": {
            "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(TOOLS_DIR / "halo_trust_core.py"),
        },
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if passed_count == len(results) else "FAIL",
        "exit_code": 0 if passed_count == len(results) else 1,
        "elapsed_s": round(time.time() - t0, 3),
        "passed_count": passed_count,
        "total_count": len(results),
        "results": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "V325_WINDOWS_NTFS_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']} | {r['probe_scope']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v325_windows_ntfs": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
