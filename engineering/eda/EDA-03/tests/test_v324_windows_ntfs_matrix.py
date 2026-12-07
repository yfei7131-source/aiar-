#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-H-06) — Native Windows NTFS v3.2.4 Security Matrix (`test_v324_windows_ntfs_matrix.py`).
Must run natively on Windows (`os.name == 'nt'`); returns `NOT_RUN (2)` on non-Windows hosts so POSIX never impersonates NTFS.
Verifies:
  - SEC-H08A [R1G-EDA-LEDGER-01]: Windows production ReplayLedger unconditionally fails closed (`rc=3`,
    `REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED`); corrupt JSON, 0-byte empty file, and unknown schema
    raise `ReplayLedgerError` (NEVER returning `False` or `[]`) with 0-byte raw-evidence preservation.
  - SEC-H08B [DEC-09]: Mixed-case `qa_trust_root.json` & `ledger_checkpoint.jsonl` protected basenames rejected on NTFS,
    `PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED` (`rc=3`), `HALO_QA_TRUST_ROOT` env override blocked, and cross-root public-key
    reuse rejected (`DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN`).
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
for _p in (str(EDA03_ROOT / "tools"), str(EDA03_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import halo_trust_core as htc  # noqa: E402


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def main() -> int:
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        rep_nr = {
            "suite": "EDA-03_IC01_R1_H_WindowsNTFSV324Matrix",
            "engine_version": htc.ENGINE_VERSION,
            "overall_status": "NOT_RUN",
            "exit_code": 2,
            "reason": "Requires native Windows NTFS (os.name == 'nt').",
        }
        print(json.dumps(rep_nr, indent=2))
        return 2

    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v324_ntfs_") as td:
        tdp = Path(td)

        # ------------------------------------------------------------------
        # SEC-H08A: Windows Production Lock Guard + Fail-Closed Anomalous Ledgers
        # ------------------------------------------------------------------
        prod_err: Optional[str] = None
        prod_rc: Optional[int] = None
        try:
            rl_prod = htc.ReplayLedger(tdp / "prod_ledger.json", isolated_test_mode=False)
            rl_prod.is_replayed("TEST-CAP-W1", "nonce_win_prod_0001", "a" * 64)
        except htc.ReplayLedgerError as exc:
            prod_err, prod_rc = exc.failure_code, exc.exit_code

        corrupt_p = tdp / "corrupt_ledger.json"
        corrupt_p.write_bytes(b"{not valid json")
        corrupt_pre = sha(corrupt_p)
        corrupt_code: Optional[str] = None
        try:
            htc.ReplayLedger(corrupt_p, isolated_test_mode=True).is_replayed("TEST-CAP-W2", "nonce_w2", "b" * 64)
        except htc.ReplayLedgerError as exc:
            corrupt_code = exc.failure_code

        empty_p = tdp / "empty_ledger.json"
        empty_p.write_bytes(b"")
        empty_code: Optional[str] = None
        try:
            htc.ReplayLedger(empty_p, isolated_test_mode=True).is_replayed("TEST-CAP-W3", "nonce_w3", "c" * 64)
        except htc.ReplayLedgerError as exc:
            empty_code = exc.failure_code

        unk_p = tdp / "unknown_schema_ledger.json"
        unk_p.write_text('{"schema":"halo_replay_ledger_v999","consumed":[]}\n', encoding="utf-8")
        unk_pre = sha(unk_p)
        unk_code: Optional[str] = None
        try:
            htc.ReplayLedger(unk_p, isolated_test_mode=True).is_replayed("TEST-CAP-W4", "nonce_w4", "d" * 64)
        except htc.ReplayLedgerError as exc:
            unk_code = exc.failure_code

        p1 = (
            prod_err == "REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED" and prod_rc == 3
            and corrupt_code == "REPLAY_LEDGER_CORRUPT_JSON" and sha(corrupt_p) == corrupt_pre
            and empty_code == "REPLAY_LEDGER_EMPTY_FILE"
            and unk_code == "REPLAY_LEDGER_UNKNOWN_SCHEMA" and sha(unk_p) == unk_pre
        )
        results.append({
            "test_id": "SEC-H08A_WINDOWS_NTFS_PROD_LOCK_BLOCK_AND_FAIL_CLOSED_LEDGER",
            "defect_id": "R1G-EDA-LEDGER-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "windows_prod_lock_block": [prod_err, prod_rc],
                "corrupt_json_code": corrupt_code,
                "corrupt_bytes_preserved": sha(corrupt_p) == corrupt_pre,
                "empty_file_code": empty_code,
                "unknown_schema_code": unk_code,
                "unknown_bytes_preserved": sha(unk_p) == unk_pre,
            },
            "passed": p1,
            "verdict": "PASS" if p1 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-H08B: Windows NTFS DEC-09 QA Trust Root Basenames, Env Override & Prod Block
        # ------------------------------------------------------------------
        aux_blocks: Dict[str, Any] = {}
        for nm in ("qa_trust_root.json", "QA_TRUST_ROOT.JSON", "Ledger_Checkpoint.jsonl", "ledger_checkpoint.jsonl"):
            ok_q, err_q, _ = htc.validate_auxiliary_output_path(tdp / "out_dir" / nm)
            aux_blocks[nm] = [ok_q, err_q]

        qtr_win, qerr_win, qrc_win, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=False)

        old_env = os.environ.get("HALO_QA_TRUST_ROOT")
        os.environ["HALO_QA_TRUST_ROOT"] = str(tdp / "evil_qa_root.json")
        try:
            _, env_err, env_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=False)
        finally:
            if old_env is None:
                os.environ.pop("HALO_QA_TRUST_ROOT", None)
            else:
                os.environ["HALO_QA_TRUST_ROOT"] = old_env

        # Cross-root same-public-key reuse rejection on Windows
        import test_crypto_fixtures as tcf
        (tdp / "ca").mkdir(parents=True, exist_ok=True)
        ca = tcf.IsolatedTestAuthority(tdp / "ca")
        m_ctx, _, _, _ = htc.load_pinned_trust_root(isolated_test_mode=True, isolated_test_trust_root=ca.trust_root_path)
        reused_qa_p = tdp / "ca" / "reused_key_qa_root.json"
        reused_doc = json.loads(ca.qa_trust_root_path.read_text(encoding="utf-8"))
        reused_doc["keys"][0]["public_key_b64"] = ca._pub_b64(ca.master_priv)
        reused_qa_p.write_text(json.dumps(reused_doc, indent=2), encoding="utf-8")
        q_reuse, reuse_err, reuse_rc, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=reused_qa_p, master_trust_root=m_ctx
        )

        p2 = (
            all(v == [False, "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"] for v in aux_blocks.values())
            and qtr_win is None and qerr_win == "PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED" and qrc_win == 3
            and env_err == "TRUST_ROOT_ENV_OVERRIDE_PROHIBITED" and env_rc == 1
            and q_reuse is None and reuse_err == "DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN" and reuse_rc == 1
        )
        results.append({
            "test_id": "SEC-H08B_WINDOWS_NTFS_DEC09_QA_ROOT_BASENAMES_ENV_AND_KEY_REUSE",
            "defect_id": "DEC-09",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_NATIVE_WINDOWS_NTFS",
            "actual": {
                "protected_basename_blocks": aux_blocks,
                "prod_qa_root_undeployed": [qerr_win, qrc_win],
                "env_override_block": [env_err, env_rc],
                "same_pubkey_reuse_block": [reuse_err, reuse_rc],
            },
            "passed": p2,
            "verdict": "PASS" if p2 else "FAIL",
        })

    passed = sum(1 for r in results if r["passed"])
    all_ok = passed == len(results)
    report = {
        "suite": "EDA-03_IC01_R1_H_WindowsNTFSV324Matrix",
        "task_id": "IC01-R1-H-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "os_name": os.name,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "bound_source_sha256": {
            "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(EDA03_ROOT / "tools/halo_trust_core.py"),
        },
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if all_ok else "FAIL",
        "exit_code": 0 if all_ok else 1,
        "elapsed_s": round(time.time() - t0, 3),
        "passed_count": passed,
        "total_count": len(results),
        "results": results,
    }
    (ev_dir / "V324_WINDOWS_NTFS_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v324_windows_ntfs": f"{passed}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
