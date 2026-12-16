#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-J-06) — Native Windows 11 NTFS v3.2.6 Durability & Platform-Block Probe
=================================================================================================
Scope: `LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS` (native Windows 11 NTFS Python without KiCad).
Verifies on `os.name == "nt"`:
  - SEC-J12A: Production mode ALWAYS blocks (`EXIT_BLOCKED=3`, `REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED`)
    across ReplayLedger, append_external_checkpoint_record, load_and_verify_external_checkpoint, and
    recover_external_checkpoint_durability because Windows lacks POSIX dir_fd fsync & flock semantics.
    Isolated Windows mode honestly marks `platform_dir_fsync_supported=False`, protects `*.durability.json`
    basenames on NTFS, fails closed on regular-file fsync/replace EIO, and blocks reads when proof is pending/missing.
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


def _expect_err(fn) -> Tuple[Optional[str], Optional[int]]:
    try:
        fn()
        return None, None
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code


def main() -> int:
    assert os.name == "nt", "Must run on native Windows NTFS."
    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v326_ntfs_") as td:
        tdp = Path(td)
        l_dir = tdp / "led_domain"
        c_dir = tdp / "cp_domain"
        l_dir.mkdir(parents=True)
        c_dir.mkdir(parents=True)
        led = l_dir / "replay_ledger.json"
        cp = c_dir / "ledger_checkpoint.jsonl"

        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-WJ01", "nonce_wj01_000001", "1" * 64, "apply_patch", "a" * 64, "tx_wj1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_sha1 = sha(cp)
        cp_proof = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8"))

        # 1. Production mode STRICTLY BLOCKED (rc=3) on Windows — never weakens sync semantics!
        prod_blocks = {
            "ledger_load": list(_expect_err(lambda: htc.ReplayLedger(led, isolated_test_mode=False).validate_and_load())),
            "cp_seal": list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=False))),
            "cp_load": list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp, isolated_test_mode=False))),
            "cp_recover": list(_expect_err(lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=False))),
        }

        # 2. Protected *.durability.json basenames rejected case-insensitively on NTFS
        aux_blocks = {}
        for nm in ("replay_ledger.json.durability.json", "LEDGER_CHECKPOINT.JSONL.DURABILITY.JSON", "custom.DURABILITY.json"):
            ok_a, err_a, _ = htc.validate_auxiliary_output_path(tdp / "out_dir" / nm)
            aux_blocks[nm] = [ok_a, err_a]

        # 3. Simulated PENDING_REPLACE_AND_DIR_FSYNC proof blocks reads & deleted proof blocks reads
        cp_proof_p = htc.durability_proof_path_for(cp)
        orig_proof_bytes = cp_proof_p.read_bytes()
        pend_doc = dict(cp_proof)
        pend_doc["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
        cp_proof_p.write_bytes((json.dumps(pend_doc, indent=2) + "\n").encode("utf-8"))
        pending_load_err = list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp)))
        cp_proof_p.unlink()
        missing_proof_err = list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp)))
        cp_proof_p.write_bytes(orig_proof_bytes)

        # 4. File fsync EIO & os.replace EIO fail closed with 0-byte change on Windows
        rl.record_consumed("TEST-CAP-WJ02", "nonce_wj02_000001", "2" * 64, "apply_patch", "a" * 64, "tx_wj2")
        real_fsync, real_replace = os.fsync, os.replace
        os.fsync = lambda _fd: (_ for _ in ()).throw(OSError(errno.EIO, "win_fsync_eio"))  # type: ignore[assignment]
        try:
            win_fsync_err = list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        os.replace = lambda s, d, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "win_replace_eio")) if str(d).endswith(cp.name) else real_replace(s, d, *a, **k)  # type: ignore[assignment]
        try:
            win_replace_err = list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)))
        finally:
            os.replace = real_replace  # type: ignore[assignment]

        passed = (
            all(v == ["REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED", 3] for v in prod_blocks.values())
            and all(v == [False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"] for v in aux_blocks.values())
            and cp_proof["platform_dir_fsync_supported"] is False
            and cp_proof["dir_fsync_confirmed"] is False
            and cp_proof.get("isolated_windows_file_fsync_only") is True
            and pending_load_err == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and missing_proof_err == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and win_fsync_err == ["REPLAY_CHECKPOINT_PERSISTENCE_FAILED", 1]
            and win_replace_err == ["REPLAY_CHECKPOINT_PERSISTENCE_FAILED", 1]
            and sha(cp) == cp_sha1
        )
        results.append({
            "test_id": "SEC-J12A_WINDOWS_NTFS_PROD_DURABILITY_BLOCK_AND_ISOLATED_PROBES",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "prod_blocks": prod_blocks,
                "protected_durability_basenames": aux_blocks,
                "honest_windows_proof_flags": {
                    "platform_dir_fsync_supported": cp_proof["platform_dir_fsync_supported"],
                    "dir_fsync_confirmed": cp_proof["dir_fsync_confirmed"],
                    "isolated_windows_file_fsync_only": cp_proof.get("isolated_windows_file_fsync_only"),
                },
                "pending_proof_load_err": pending_load_err,
                "missing_proof_load_err": missing_proof_err,
                "win_fsync_err": win_fsync_err,
                "win_replace_err": win_replace_err,
            },
            "passed": passed,
            "verdict": "PASS" if passed else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    report = {
        "suite": "EDA-03_IC01_R1_J_WindowsNTFSV326Matrix",
        "task_id": "IC01-R1-J-06",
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
    (ev_dir / "V326_WINDOWS_NTFS_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']} | {r['probe_scope']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v326_windows_ntfs": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if passed_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
