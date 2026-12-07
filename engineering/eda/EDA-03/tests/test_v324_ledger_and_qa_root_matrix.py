#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-H-06) — v3.2.4 Fail-Closed ReplayLedger (`R1G-EDA-LEDGER-01`) &
Independent QA Trust Root (`DEC-09`) Security Matrix (`test_v324_ledger_and_qa_root_matrix.py`).

Runs inside WSL2 Ubuntu 24.04 + KiCad 9.0.9 exclusively on isolated synthetic copies inside OS tempdir
and ephemeral non-production test keys (ZERO writes to real MASTER, `/etc/zyd-halo`, `/var/lib/zyd-halo`,
`/srv/zyd-halo`, or any formal repository tree).

Per IC01-R1-H-06 governance rule, EVERY result explicitly records `probe_scope` distinguishing
`LOW_LEVEL_UNIT_PROBE` vs `END_TO_END_CLI_API_KICAD9` (never conflating low-level probes with production deployment):
  - SEC-H01 [R1G-EDA-LEDGER-01]: Exact Central counterexamples (corrupt JSON, 0-byte empty file, unknown schema,
            malformed record, broken hash chain, duplicate identity, I/O error) -> fail closed, 0-byte drift.
  - SEC-H02 [R1G-EDA-LEDGER-01]: Missing production ledger fail-closed, authorized bootstrap, unauthorized legacy
            migration block (`rc=3`), and authorized `v2 -> v4` migration preserving 100% consumed records.
  - SEC-H03 [R1G-EDA-LEDGER-01]: Independent external checkpoint domain separation (same-dir rejected), rollback /
            truncation / deleted-ledger / uncheckpointed-advance / byte-tamper rejection, cross-class uniqueness.
  - SEC-H04 [R1G-EDA-LEDGER-01]: Multi-process concurrency race (`multiprocessing` + `fcntl.flock`) + deterministic
            post-commit crash recovery (promotes committed grant to `consumed`), pre-commit journal recovery,
            and ambiguous tampered-state conservative lock.
  - SEC-H05 [DEC-09]: Independent `qa_trust_root.json` custody, undeployed prod `rc=3`, env override block,
            symlink/hardlink block, role separation (`00_MASTER` vs `01_QA`), same-Ed25519-pubkey cross-root
            reuse rejection, and cross-signing rejection.
  - SEC-H06 [DEC-09]: Live `executor_code_bundle_sha256` & `dependency_fingerprint_sha256` & dual-root &
            controlled-test-evidence binding on Stage 4/Stage 6 `v1.1.0` QA credentials, legacy `1.0.0` rejection,
            expired/revoked QA key rejection, and zero circular dependency on non-formal controlled tests.
  - SEC-H07 [Unified Entrypoints + Templates + Verify-Only Audit]: All 7 CLI entrypoints unified rejection +
            `halo_v324_execution_audit_v3`, all 7 template strict checks, and 0 private-key code across all 10 runtime modules.
"""
from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TESTS_DIR = Path(__file__).resolve().parent
EDA03_ROOT = TESTS_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA_ROOT.parent.parent

for _p in (str(EDA03_ROOT / "tools"), str(TESTS_DIR), str(EDA_ROOT / "tools"), str(EDA_ROOT / "EDA-02/scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pcbnew  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = EDA03_ROOT / "tools" / "halo_patch_engine_v3.py"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
SIPI_CLI = EDA03_ROOT / "tools" / "halo_v3_sipi_router.py"


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def run_cli(
    script: Path,
    args: List[str],
    extra_env: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=240, env=env)
    out = cp.stdout.strip()
    idx = out.find("{")
    parsed: Dict[str, Any] = {}
    if idx >= 0:
        try:
            parsed = json.loads(out[idx:])
        except Exception:
            parsed = {"raw_stdout": out[-500:]}
    else:
        parsed = {"raw_stdout": out[-500:]}
    return cp.returncode, parsed, cp.stderr.strip(), " ".join(cmd)


def _worker_concurrent_consume(args: Tuple[str, str, str, str, str]) -> Tuple[bool, str]:
    ledger_s, aid, nonce, auth_sha, tsha = args
    try:
        rl = htc.ReplayLedger(Path(ledger_s), isolated_test_mode=True)
        rl.record_consumed(
            approval_id=aid,
            nonce=nonce,
            auth_sha256=auth_sha,
            operation_type="apply_patch",
            target_sha256=tsha,
            transaction_id=f"tx_{nonce[-8:]}",
            approval_namespace="TEST-CAP",
            target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL",
            admission_stage="STAGE_1_ISOLATED_TEST",
        )
        return True, "OK"
    except htc.ReplayLedgerError as exc:
        return False, exc.failure_code
    except Exception as exc:
        return False, f"EXC:{type(exc).__name__}:{exc}"


def _expect_ledger_error(fn) -> Tuple[Optional[str], Optional[int]]:
    try:
        fn()
        return None, 0
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []
    if os.name != "posix":
        print(json.dumps({"overall_status": "NOT_RUN", "exit_code": 2, "reason": "Requires POSIX/WSL2 KiCad 9.0.9"}))
        return 2

    with tempfile.TemporaryDirectory(prefix="eda03_v324_sec_") as td:
        tdp = Path(td)
        hw_root, target_pcb, _ = tcf.unpack_r2_fixture(REPO_ROOT, tdp / "scratch_r2")
        target_sch = target_pcb.with_suffix(".kicad_sch")
        orig_pcb_sha = sha(target_pcb)
        orig_sch_sha = sha(target_sch)
        orig_pro_sha = sha(target_pcb.with_suffix(".kicad_pro"))
        orig_dru_sha = sha(target_pcb.with_suffix(".kicad_dru"))

        ca_dir = tdp / "ca"
        ca_dir.mkdir(parents=True, exist_ok=True)
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        iso_master_ctx, _, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[target_pcb]
        )
        iso_qa_ctx, _, _, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=auth_ca.qa_trust_root_path,
            master_trust_root=iso_master_ctx, target_paths_to_guard=[target_pcb],
        )
        assert iso_master_ctx is not None and iso_qa_ctx is not None

        # Signed target manifest + valid additive patch
        draft_tm_p = ca_dir / "draft_tm.json"
        rc_fm, _, _, _ = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
             "--snapshot-version", "R1H-ISO-TEST", "--target-class", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"],
        )
        assert rc_fm == 0
        draft_tm_obj = json.loads(draft_tm_p.read_text(encoding="utf-8"))
        signed_tm_p = ca_dir / "signed_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, draft_tm_obj)

        b_add = pcbnew.LoadBoard(str(target_pcb))
        z = pcbnew.ZONE(b_add)
        z.SetNet(b_add.FindNet("GND"))
        z.SetLayer(b_add.GetLayerID("In4.Cu"))
        z.SetZoneName("V324_TEST_GND")
        z.SetLocalClearance(pcbnew.FromMM(0.14))
        z.SetMinThickness(pcbnew.FromMM(0.10))
        z.SetAssignedPriority(1)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b_add.Add(z)
        after_tmp = tdp / "after_tmp.kicad_pcb"
        pcbnew.SaveBoard(str(after_tmp), b_add)
        valid_patch = ca_dir / "valid_v324_patch.json"
        hp3.export_patch_v3(
            target_pcb, after_tmp, valid_patch, "V324_ADDITIVE_TEST",
            explicit_lib_root=hw_root, snapshot_version="R1H-ISO-TEST",
        )

        live_m = hp3.build_target_manifest(target_pcb, pcbnew.LoadBoard(str(target_pcb)), hw_root)
        live_hashes = {
            "pcb_sha256": live_m["target_pcb_sha256"],
            "sch_sha256": live_m["target_sch_sha256"],
            "pro_sha256": live_m["target_pro_sha256"],
            "dru_sha256": live_m["target_dru_sha256"],
            "netlist_sha256": live_m["qa_canonical_netlist_sha256"],
            "fp_lib_table_sha256": live_m.get("fp_lib_table_sha256"),
            "footprints_tree_sha256": live_m.get("footprint_libs_digest"),
        }
        tp_sha = htc.canonical_fs_path_sha256(target_pcb)
        tm_sha = sha(signed_tm_p)
        live_digests = htc.compute_runtime_executor_digests()

        # ==================================================================
        # SEC-H01: Central R1G-EDA-LEDGER-01 Counterexamples (Fail-Closed & 0-Byte Evidence Preservation)
        # ==================================================================
        h01_dir = tdp / "h01_ledgers"
        h01_dir.mkdir(parents=True)
        h01_probes: Dict[str, Any] = {}

        # 1a. Corrupted JSON
        l_corrupt = h01_dir / "corrupt.json"
        l_corrupt.write_bytes(b'{"schema": "halo_replay_ledger_v4", TRUNCATED_GARBAGE')
        l_corrupt_pre = sha(l_corrupt)
        h01_probes["corrupt_json_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_corrupt, isolated_test_mode=True).is_replayed("TEST-CAP-1", "n1", "a" * 64)))

        # 1b. 0-byte empty file
        l_empty = h01_dir / "empty.json"
        l_empty.write_bytes(b"")
        h01_probes["empty_file_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_empty, isolated_test_mode=True).is_replayed("TEST-CAP-1", "n1", "a" * 64)))

        # 1c. Unknown schema with empty consumed list (exact Central probe!)
        l_unk = h01_dir / "unknown_schema.json"
        l_unk.write_text('{"schema": "halo_replay_ledger_v99", "consumed": []}\n', encoding="utf-8")
        l_unk_pre = sha(l_unk)
        h01_probes["unknown_schema_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_unk, isolated_test_mode=True).is_replayed("TEST-CAP-1", "n1", "a" * 64)))

        # 1d. Valid v4 wrapper but malformed record schema (invalid SHA & missing fields)
        l_badrec = h01_dir / "bad_record.json"
        bad_ent = {"seq": 1, "prev_entry_sha256": "GENESIS", "approval_id": "", "nonce": "n", "auth_manifest_sha256": "NOT_SHA", "operation_type": "apply_patch", "target_sha256": "a" * 64, "transaction_id": "tx1", "consumed_utc": "2026-12-07T00:00:00Z", "approval_namespace": "TEST-CAP", "target_class": "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", "admission_stage": "STAGE_1_ISOLATED_TEST"}
        bad_ent["entry_sha256"] = htc._compute_ledger_entry_sha256(bad_ent)
        l_badrec.write_text(json.dumps({
            "schema": "halo_replay_ledger_v4", "schema_version": "4.0.0", "ledger_id": "bad1", "environment": "ISOLATED_TEST_ONLY",
            "sequence_number": 1, "chain_tip_sha256": bad_ent["entry_sha256"],
            "ledger_state_sha256": htc._compute_ledger_state_sha256("bad1", "ISOLATED_TEST_ONLY", 1, bad_ent["entry_sha256"], 1),
            "pending_commits": [], "consumed": [bad_ent],
        }), encoding="utf-8")
        h01_probes["invalid_record_schema_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_badrec, isolated_test_mode=True).is_replayed("TEST-CAP-1", "n1", "a" * 64)))

        # 1e. Broken chain hash & duplicate identity inside ledger
        l_valid_base = h01_dir / "valid_base.json"
        rl_vb = htc.ReplayLedger(l_valid_base, isolated_test_mode=True)
        rl_vb.record_consumed("TEST-CAP-VB1", "nonce_vb_000000000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_vb1")
        doc_chain = json.loads(l_valid_base.read_text(encoding="utf-8"))
        doc_chain["consumed"][0]["approval_id"] = "TEST-CAP-TAMPERED"
        l_chain = h01_dir / "broken_chain.json"
        l_chain.write_text(json.dumps(doc_chain), encoding="utf-8")
        h01_probes["broken_chain_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_chain, isolated_test_mode=True).is_replayed("TEST-CAP-X", "n_x", "2" * 64)))

        doc_dup = json.loads(l_valid_base.read_text(encoding="utf-8"))
        e2_dup = copy.deepcopy(doc_dup["consumed"][0])
        e2_dup["seq"] = 2
        e2_dup["prev_entry_sha256"] = doc_dup["consumed"][0]["entry_sha256"]
        e2_dup["approval_id"] = "TEST-CAP-VB2"
        e2_dup["auth_manifest_sha256"] = "2" * 64
        # Deliberately reuse same nonce!
        e2_dup["entry_sha256"] = htc._compute_ledger_entry_sha256(e2_dup)
        doc_dup["consumed"].append(e2_dup)
        doc_dup["sequence_number"] = 2
        doc_dup["chain_tip_sha256"] = e2_dup["entry_sha256"]
        doc_dup["ledger_state_sha256"] = htc._compute_ledger_state_sha256(doc_dup["ledger_id"], "ISOLATED_TEST_ONLY", 2, e2_dup["entry_sha256"], 2)
        l_dup = h01_dir / "dup_id.json"
        l_dup.write_text(json.dumps(doc_dup), encoding="utf-8")
        h01_probes["duplicate_identity_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_dup, isolated_test_mode=True).is_replayed("TEST-CAP-X", "n_x", "3" * 64)))

        # 1f. I/O permission error (chmod 000 on Linux non-root)
        l_io = h01_dir / "unreadable_000.json"
        l_io.write_text("{}", encoding="utf-8")
        os.chmod(l_io, 0o000)
        try:
            if os.geteuid() != 0:
                h01_probes["io_error_unit"] = list(_expect_ledger_error(lambda: htc.ReplayLedger(l_io, isolated_test_mode=True).is_replayed("TEST-CAP-X", "n_x", "3" * 64)))
            else:
                h01_probes["io_error_unit"] = ["SKIPPED_AS_ROOT", 0]
        finally:
            os.chmod(l_io, 0o600)

        # 1g. End-to-End CLI apply against corrupt JSON & unknown schema -> rc=1, 0-byte drift on target & ledger!
        a_h01, tb_h01 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h01", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H01-CLI", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_h01", preserve_raw_approval_id=True,
        )
        out_h01 = tdp / "out_h01" / "never.kicad_pcb"
        rc_1c, rep_1c, _, cmd_1c = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h01), "--trusted-baseline", str(tb_h01),
             "--out", str(out_h01), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(l_corrupt)],
        )
        rc_1u, rep_1u, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h01), "--trusted-baseline", str(tb_h01),
             "--out", str(out_h01), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(l_unk)],
        )
        h01_probes["e2e_cli_corrupt_json"] = [rc_1c, rep_1c.get("failure_code")]
        h01_probes["e2e_cli_unknown_schema"] = [rc_1u, rep_1u.get("failure_code")]

        ok_h01 = (
            h01_probes["corrupt_json_unit"] == ["REPLAY_LEDGER_CORRUPT_JSON", 1]
            and h01_probes["empty_file_unit"] == ["REPLAY_LEDGER_EMPTY_FILE", 1]
            and h01_probes["unknown_schema_unit"] == ["REPLAY_LEDGER_UNKNOWN_SCHEMA", 1]
            and h01_probes["invalid_record_schema_unit"] == ["REPLAY_LEDGER_INVALID_RECORD_SCHEMA", 1]
            and h01_probes["broken_chain_unit"] == ["REPLAY_LEDGER_CHAIN_INTEGRITY_FAILED", 1]
            and h01_probes["duplicate_identity_unit"] == ["REPLAY_LEDGER_DUPLICATE_IDENTITY_CORRUPT", 1]
            and h01_probes["io_error_unit"] in (["REPLAY_LEDGER_IO_ERROR", 1], ["SKIPPED_AS_ROOT", 0])
            and h01_probes["e2e_cli_corrupt_json"] == [1, "REPLAY_LEDGER_CORRUPT_JSON"]
            and h01_probes["e2e_cli_unknown_schema"] == [1, "REPLAY_LEDGER_UNKNOWN_SCHEMA"]
            and sha(l_corrupt) == l_corrupt_pre
            and sha(l_unk) == l_unk_pre
            and not out_h01.exists()
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-H01_LEDGER_FAIL_CLOSED_CORRUPT_EMPTY_UNKNOWN_SCHEMA_CHAIN_DUP_IO",
            "defect_id": "R1G-EDA-LEDGER-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "command": cmd_1c,
            "before_sha256": {"target_pcb": orig_pcb_sha, "corrupt_ledger": l_corrupt_pre, "unknown_ledger": l_unk_pre},
            "after_sha256": {"target_pcb": sha(target_pcb), "corrupt_ledger": sha(l_corrupt), "unknown_ledger": sha(l_unk)},
            "actual": h01_probes,
            "passed": ok_h01,
            "verdict": "PASS" if ok_h01 else "FAIL",
        })

        # ==================================================================
        # SEC-H02: Missing Production Ledger, Authorized Bootstrap, Legacy Migration Block & Authorized Migration
        # ==================================================================
        h02_dir = tdp / "h02_mig"
        h02_dir.mkdir(parents=True)
        h02_sub: Dict[str, Any] = {}

        # Missing production ledger fails closed rc=3
        h02_sub["prod_missing_ledger"] = list(_expect_ledger_error(
            lambda: htc.ReplayLedger(h02_dir / "absent_prod.json", isolated_test_mode=False).validate_and_load()
        ))

        # Authorized bootstrap (isolated fixture) + second overwrite rejected
        boot_l = h02_dir / "bootstrapped_v4.json"
        boot_auth_p = ca_dir / "boot_auth.json"
        auth_ca.write_signed_ledger_bootstrap_auth(boot_auth_p, ledger_path=boot_l, ledger_id="iso_boot_001")
        boot_res = htc.bootstrap_replay_ledger_authorized(boot_l, boot_auth_p, iso_master_ctx)
        h02_sub["bootstrap_ok"] = [boot_res["status"], boot_res["sequence_number"]]
        h02_sub["bootstrap_refuse_overwrite"] = list(_expect_ledger_error(
            lambda: htc.bootstrap_replay_ledger_authorized(boot_l, boot_auth_p, iso_master_ctx)
        ))

        # Legacy v2 ledger: unauthorized write blocked rc=3; authorized migration v2 -> v4 preserves record & blocks replay!
        leg_v2 = h02_dir / "legacy_v2.json"
        leg_v2.write_text(json.dumps({
            "schema": "halo_replay_ledger_v2",
            "consumed": [{
                "approval_id": "MASTER-V2-HIST-901",
                "nonce": "nonce_v2_hist_90100001",
                "auth_manifest_sha256": "9" * 64,
                "operation_type": "apply_patch",
                "target_sha256": orig_pcb_sha,
                "transaction_id": "tx_v2_901",
                "consumed_utc": "2026-12-06T01:00:00Z",
            }],
        }, indent=2), encoding="utf-8")
        h02_sub["unauth_legacy_write_blocked"] = list(_expect_ledger_error(
            lambda: htc.ReplayLedger(leg_v2, isolated_test_mode=True).record_consumed(
                "TEST-CAP-NEW", "nonce_new_902000000", "8" * 64, "apply_patch", orig_pcb_sha, "tx_902"
            )
        ))
        # Even unmigrated legacy ledger STILL detects replay of historical record!
        h02_sub["legacy_still_detects_replay"] = htc.ReplayLedger(leg_v2, isolated_test_mode=True).is_replayed(
            "MASTER-V2-HIST-901", "nonce_diff", "7" * 64
        )
        # Empty legacy ledger rejected fail-closed!
        leg_v2_empty = h02_dir / "legacy_v2_empty.json"
        leg_v2_empty.write_text('{"schema": "halo_replay_ledger_v2", "consumed": []}\n', encoding="utf-8")
        h02_sub["empty_legacy_rejected"] = list(_expect_ledger_error(
            lambda: htc.ReplayLedger(leg_v2_empty, isolated_test_mode=True).is_replayed("TEST-CAP-1", "n1", "7" * 64)
        ))

        # Authorized migration v2 -> v4
        mig_dst = h02_dir / "migrated_v4.json"
        mig_auth_p = ca_dir / "mig_auth_h02.json"
        auth_ca.write_signed_ledger_migration_auth(
            mig_auth_p, source_ledger_path=leg_v2, target_ledger_path=mig_dst,
            source_schema="halo_replay_ledger_v2", source_consumed_count=1,
            target_ledger_id="iso_mig_h02_001", environment="ISOLATED_TEST_ONLY",
        )
        mig_res = htc.migrate_replay_ledger_authorized(leg_v2, mig_dst, mig_auth_p, iso_master_ctx)
        mig_rl = htc.ReplayLedger(mig_dst, isolated_test_mode=True)
        h02_sub["migration_status"] = [mig_res["status"], mig_res["migrated_consumed_count"]]
        h02_sub["post_migration_hist_replay_blocked"] = mig_rl.is_replayed("OTHER", "nonce_v2_hist_90100001", "7" * 64)
        mig_rl.record_consumed("TEST-CAP-POST-MIG", "nonce_post_mig_0001", "6" * 64, "apply_patch", orig_pcb_sha, "tx_pm1")
        mig_doc = json.loads(mig_dst.read_text(encoding="utf-8"))
        h02_sub["post_migration_seq_after_append"] = mig_doc["sequence_number"]

        ok_h02 = (
            h02_sub["prod_missing_ledger"] == ["REPLAY_LEDGER_MISSING_UNINITIALIZED_PRODUCTION", 3]
            and h02_sub["bootstrap_ok"] == ["BOOTSTRAPPED", 0]
            and h02_sub["bootstrap_refuse_overwrite"] == ["REPLAY_LEDGER_ALREADY_EXISTS_REFUSE_OVERWRITE", 1]
            and h02_sub["unauth_legacy_write_blocked"] == ["REPLAY_LEDGER_UNAUTHORIZED_LEGACY_MIGRATION", 3]
            and h02_sub["legacy_still_detects_replay"] is True
            and h02_sub["empty_legacy_rejected"] == ["REPLAY_LEDGER_UNEXPECTED_EMPTY_LEDGER", 1]
            and h02_sub["migration_status"] == ["MIGRATED", 1]
            and h02_sub["post_migration_hist_replay_blocked"] is True
            and h02_sub["post_migration_seq_after_append"] == 2
            and mig_doc["migrated_from"]["source_ledger_sha256"] == sha(leg_v2)
        )
        results.append({
            "test_id": "SEC-H02_PROD_MISSING_BOOTSTRAP_AND_AUTHORIZED_LEGACY_MIGRATION",
            "defect_id": "R1G-EDA-LEDGER-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": h02_sub,
            "passed": ok_h02,
            "verdict": "PASS" if ok_h02 else "FAIL",
        })

        # ==================================================================
        # SEC-H03: Independent External Checkpoint Domain Separation, Anti-Rollback & Truncation
        # ==================================================================
        h03_led_dir = tdp / "h03_ledger_domain"
        h03_cp_dir = tdp / "h03_independent_checkpoint_domain"
        h03_led_dir.mkdir(parents=True)
        h03_cp_dir.mkdir(parents=True)
        h03_ledger = h03_led_dir / "replay_ledger.json"
        h03_cp = h03_cp_dir / "ledger_checkpoint.jsonl"
        h03_sub: Dict[str, Any] = {}

        # Bootstrap seq=0 and seal external checkpoint seq=0
        b_h03_auth = ca_dir / "boot_h03.json"
        auth_ca.write_signed_ledger_bootstrap_auth(b_h03_auth, ledger_path=h03_ledger, ledger_id="iso_cp_chain_01")
        htc.bootstrap_replay_ledger_authorized(h03_ledger, b_h03_auth, iso_master_ctx, checkpoint_path=h03_cp)
        snap_seq0_bytes = h03_ledger.read_bytes()
        htc.append_external_checkpoint_record(h03_ledger, h03_cp, isolated_test_mode=True)

        # Same-directory checkpoint MUST be rejected!
        same_dir_cp = h03_led_dir / "bad_same_dir_checkpoint.jsonl"
        h03_sub["same_domain_cp_rejected"] = list(_expect_ledger_error(
            lambda: htc.append_external_checkpoint_record(h03_ledger, same_dir_cp, isolated_test_mode=True)
        ))

        # Execute real E2E CLI apply #1 (seq 0 -> seq 1) with independent checkpoint verified!
        a_h03_1, tb_h03_1 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h03_1", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H03-SEQ1", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_h03", preserve_raw_approval_id=True,
        )
        out_h03_1 = tdp / "out_h03" / "seq1.kicad_pcb"
        rc_31, rep_31, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h03_1), "--trusted-baseline", str(tb_h03_1),
             "--out", str(out_h03_1), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(h03_ledger), "--replay-checkpoint", str(h03_cp)],
        )
        h03_sub["e2e_seq1_apply"] = [rc_31, rep_31.get("status")]

        # Before privileged checkpoint seal of seq=1, next apply MUST fail closed (REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED rc=3)!
        a_h03_2, tb_h03_2 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h03_2", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H03-SEQ2", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_h03", preserve_raw_approval_id=True,
        )
        out_h03_2 = tdp / "out_h03" / "seq2_never.kicad_pcb"
        rc_3_sync, rep_3_sync, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h03_2), "--trusted-baseline", str(tb_h03_2),
             "--out", str(out_h03_2), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(h03_ledger), "--replay-checkpoint", str(h03_cp)],
        )
        h03_sub["unsealed_cp_blocked"] = [rc_3_sync, rep_3_sync.get("failure_code")]

        # Seal external checkpoint at seq=1, then simulate FILESYSTEM ROLLBACK of ledger back to seq=0!
        snap_seq1_bytes = h03_ledger.read_bytes()
        htc.append_external_checkpoint_record(h03_ledger, h03_cp, isolated_test_mode=True)
        h03_ledger.write_bytes(snap_seq0_bytes)
        rc_3_rb, rep_3_rb, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h03_1), "--trusted-baseline", str(tb_h03_1),
             "--out", str(out_h03_2), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(h03_ledger), "--replay-checkpoint", str(h03_cp)],
        )
        h03_sub["rollback_detected_e2e"] = [rc_3_rb, rep_3_rb.get("failure_code")]

        # Simulate LEDGER DELETION against existing checkpoint!
        h03_ledger.unlink()
        rc_3_del, rep_3_del, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h03_2), "--trusted-baseline", str(tb_h03_2),
             "--out", str(out_h03_2), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(h03_ledger), "--replay-checkpoint", str(h03_cp)],
        )
        h03_sub["deleted_ledger_vs_cp_e2e"] = [rc_3_del, rep_3_del.get("failure_code")]

        # Restore seq=1 and verify byte-tamper / whitespace mismatch against checkpoint file SHA!
        h03_ledger.write_bytes(snap_seq1_bytes + b"\n")
        h03_sub["byte_mismatch_vs_cp"] = list(_expect_ledger_error(
            lambda: htc.ReplayLedger(h03_ledger, isolated_test_mode=True, checkpoint_path=h03_cp).validate_and_load()
        ))

        ok_h03 = (
            h03_sub["same_domain_cp_rejected"] == ["REPLAY_CHECKPOINT_SAME_TRUST_DOMAIN_FORBIDDEN", 1]
            and h03_sub["e2e_seq1_apply"] == [0, "PASS"]
            and h03_sub["unsealed_cp_blocked"] == [3, "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED"]
            and h03_sub["rollback_detected_e2e"] == [1, "REPLAY_LEDGER_ROLLBACK_OR_TRUNCATION_DETECTED"]
            and h03_sub["deleted_ledger_vs_cp_e2e"] == [1, "REPLAY_LEDGER_MISSING_AGAINST_CHECKPOINT"]
            and h03_sub["byte_mismatch_vs_cp"] == ["REPLAY_LEDGER_CHECKPOINT_HASH_MISMATCH", 1]
            and not out_h03_2.exists()
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-H03_INDEPENDENT_CHECKPOINT_DOMAIN_ROLLBACK_TRUNCATION_AND_SYNC",
            "defect_id": "R1G-EDA-LEDGER-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": h03_sub,
            "passed": ok_h03,
            "verdict": "PASS" if ok_h03 else "FAIL",
        })

        # ==================================================================
        # SEC-H04: Multi-Process Concurrency + Post-Commit / Pre-Commit / Ambiguous Crash Recovery
        # ==================================================================
        h04_dir = tdp / "h04_conc_crash"
        h04_dir.mkdir(parents=True)
        h04_sub: Dict[str, Any] = {}

        # 4a. Multi-process race on SAME grant (4 workers -> exactly 1 succeeds, 3 AUTH_REPLAY_DETECTED)
        conc_same_l = h04_dir / "conc_same.json"
        ctx_mp = multiprocessing.get_context("fork")
        with ctx_mp.Pool(4) as pool:
            same_res = pool.map(
                _worker_concurrent_consume,
                [(str(conc_same_l), "TEST-CAP-RACE-SAME", "nonce_race_same_00001", "5" * 64, orig_pcb_sha)] * 4,
            )
        same_ok_cnt = sum(1 for ok_w, _ in same_res if ok_w)
        same_rep_cnt = sum(1 for ok_w, code_w in same_res if not ok_w and code_w == "AUTH_REPLAY_DETECTED")
        h04_sub["mp_same_grant_race"] = {"ok_count": same_ok_cnt, "replay_rejected_count": same_rep_cnt, "raw": same_res}

        # 4b. Multi-process race on 4 DISTINCT grants -> all 4 serialize cleanly under flock with monotonic seq 1..4!
        conc_dist_l = h04_dir / "conc_distinct.json"
        dist_jobs = [
            (str(conc_dist_l), f"TEST-CAP-RACE-D{i}", f"nonce_race_dist_0000{i}", f"{i}" * 64, orig_pcb_sha)
            for i in range(1, 5)
        ]
        with ctx_mp.Pool(4) as pool:
            dist_res = pool.map(_worker_concurrent_consume, dist_jobs)
        dist_state = htc.ReplayLedger(conc_dist_l, isolated_test_mode=True).validate_and_load()
        assert dist_state is not None
        h04_sub["mp_distinct_grants_race"] = {
            "all_succeeded": all(ok_w for ok_w, _ in dist_res),
            "final_seq": dist_state["sequence_number"],
        }

        # 4c. Real KiCad 9.0.9 E2E Post-Commit Crash (`ledger_fail_before_finalize=True`):
        #     target committed -> ledger holds pending_commit -> next call BLOCKED -> recovery PROMOTES to consumed -> replay BLOCKED!
        crash_l = h04_dir / "crash_e2e_ledger.json"
        out_crash = h04_dir / "out_crash" / "post_commit_crash.kicad_pcb"
        a_cr1, tb_cr1 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h04_cr1", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H04-POSTCRASH", allowed_operations=["apply_patch"],
            allowed_output_root=h04_dir / "out_crash", preserve_raw_approval_id=True,
        )
        rep_cr = hp3.apply_patch_v3(
            target_pcb, valid_patch, out_crash,
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_cr1, trusted_baseline_path=tb_cr1,
            replay_ledger_path=crash_l, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
            ledger_fail_before_finalize=True,
        )
        # Immediately try another call -> MUST fail closed with REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED (rc=3)!
        a_cr2, tb_cr2 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h04_cr2", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H04-WHILE-LOCKED", allowed_operations=["apply_patch"],
            allowed_output_root=h04_dir / "out_crash", preserve_raw_approval_id=True,
        )
        rep_while_uncertain = hp3.apply_patch_v3(
            target_pcb, valid_patch, h04_dir / "out_crash" / "never_while_uncertain.kicad_pcb",
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_cr2, trusted_baseline_path=tb_cr2,
            replay_ledger_path=crash_l, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
        )
        # Run conservative crash recovery -> promotes committed grant to `consumed`!
        rl_cr = htc.ReplayLedger(crash_l, isolated_test_mode=True)
        rec_post = htc.recover_replay_ledger_crash_state(rl_cr, allowed_root=h04_dir / "out_crash")
        # Replaying the committed grant `a_cr1` MUST now fail with AUTH_REPLAY_DETECTED!
        rep_replay_after_rec = hp3.apply_patch_v3(
            target_pcb, valid_patch, h04_dir / "out_crash" / "replay_never.kicad_pcb",
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_cr1, trusted_baseline_path=tb_cr1,
            replay_ledger_path=crash_l, isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
        )
        h04_sub["e2e_post_commit_crash"] = {
            "simulated_crash_code": [rep_cr.get("exit_code"), rep_cr.get("failure_code")],
            "blocked_while_uncertain": [rep_while_uncertain.get("exit_code"), rep_while_uncertain.get("failure_code")],
            "recovery_action": rec_post.get("resolved", [{}])[0].get("action"),
            "replay_after_recovery": [rep_replay_after_rec.get("exit_code"), rep_replay_after_rec.get("failure_code")],
        }

        # 4d. Mid-commit hard crash (2-file tx, journal COMMITTING after file 0 replaced & before file 1 replaced)
        #     -> recovery restores exact pre_sha256 on ALL files & clears reservation
        pre_cr_dir = h04_dir / "pre_commit_crash"
        pre_cr_dir.mkdir(parents=True)
        f_mid = pre_cr_dir / "board.kicad_pcb"
        f_mid2 = pre_cr_dir / "board.kicad_sch"
        f_mid.write_bytes(b"ORIG_MID_CRASH_PCB")
        f_mid2.write_bytes(b"ORIG_MID_CRASH_SCH")
        pre_mid_sha = sha(f_mid)
        pre_mid2_sha = sha(f_mid2)
        tx_mid = htc.AtomicMultiFileTransaction(pre_cr_dir, allowed_root=pre_cr_dir, isolated_test_mode=True)
        tx_mid.add_file_bytes(f_mid, b"MUTATED_MID_CRASH_PCB")
        tx_mid.add_file_bytes(f_mid2, b"MUTATED_MID_CRASH_SCH")
        mid_l = h04_dir / "mid_crash_ledger.json"
        rl_mid = htc.ReplayLedger(mid_l, isolated_test_mode=True)
        rl_mid.reserve_for_commit(
            transaction_id=tx_mid.tx_id, approval_id="TEST-CAP-H04-MIDCRASH", nonce="nonce_mid_crash_0001",
            auth_sha256="4" * 64, operation_type="apply_patch", target_sha256=pre_mid_sha,
            expected_files_pre_sha256={str(f_mid): pre_mid_sha, str(f_mid2): pre_mid2_sha},
            expected_files_post_sha256={
                str(f_mid): htc.sha256_bytes(b"MUTATED_MID_CRASH_PCB"),
                str(f_mid2): htc.sha256_bytes(b"MUTATED_MID_CRASH_SCH"),
            },
            journal_path=tx_mid.journal_path, approval_namespace="TEST-CAP",
            target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", admission_stage="STAGE_1_ISOLATED_TEST",
        )
        try:
            tx_mid.commit(fail_after_index=0, keep_journal_on_simulated_crash=True)
        except InterruptedError:
            pass
        rec_mid = htc.recover_replay_ledger_crash_state(rl_mid, allowed_root=pre_cr_dir)
        h04_sub["mid_commit_crash_recovery"] = {
            "status": rec_mid.get("status"),
            "action": rec_mid.get("resolved", [{}])[0].get("action"),
            "restored_exact_pre_sha": (sha(f_mid) == pre_mid_sha and sha(f_mid2) == pre_mid2_sha),
        }

        # 4e. Ambiguous tampered crash target -> stays permanently frozen fail-closed!
        amb_dir = h04_dir / "ambiguous_crash"
        amb_dir.mkdir(parents=True)
        f_amb = amb_dir / "board.kicad_pcb"
        f_amb.write_bytes(b"TAMPERED_UNKNOWN_BYTES")
        amb_l = h04_dir / "amb_ledger.json"
        rl_amb = htc.ReplayLedger(amb_l, isolated_test_mode=True)
        rl_amb.reserve_for_commit(
            transaction_id="tx_amb_001", approval_id="TEST-CAP-H04-AMB", nonce="nonce_amb_00000001",
            auth_sha256="3" * 64, operation_type="apply_patch", target_sha256="1" * 64,
            expected_files_pre_sha256={str(f_amb): "1" * 64}, expected_files_post_sha256={str(f_amb): "2" * 64},
            journal_path=amb_dir / ".halo_tx_journal_tx_amb_001.json", approval_namespace="TEST-CAP",
            target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", admission_stage="STAGE_1_ISOLATED_TEST",
        )
        rec_amb = htc.recover_replay_ledger_crash_state(rl_amb, allowed_root=amb_dir)
        still_locked_code = list(_expect_ledger_error(lambda: rl_amb.validate_and_load()))
        h04_sub["ambiguous_crash_stays_frozen"] = [rec_amb.get("failure_code"), still_locked_code]

        ok_h04 = (
            same_ok_cnt == 1 and same_rep_cnt == 3
            and h04_sub["mp_distinct_grants_race"] == {"all_succeeded": True, "final_seq": 4}
            and h04_sub["e2e_post_commit_crash"]["simulated_crash_code"] == [3, "SIMULATED_POST_COMMIT_CRASH_BEFORE_LEDGER_FINALIZE"]
            and h04_sub["e2e_post_commit_crash"]["blocked_while_uncertain"] == [3, "REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED"]
            and h04_sub["e2e_post_commit_crash"]["recovery_action"] == "PROMOTED_COMMITTED_GRANT_TO_CONSUMED"
            and h04_sub["e2e_post_commit_crash"]["replay_after_recovery"] == [1, "AUTH_REPLAY_DETECTED"]
            and h04_sub["mid_commit_crash_recovery"] == {"status": "RECOVERED", "action": "ABORTED_AFTER_EXACT_PRE_SHA_RESTORATION", "restored_exact_pre_sha": True}
            and h04_sub["ambiguous_crash_stays_frozen"] == ["REPLAY_LEDGER_UNRECOVERABLE_UNCERTAIN_STATE", ["REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED", 3]]
        )
        results.append({
            "test_id": "SEC-H04_CONCURRENCY_AND_WAL_CRASH_RECOVERY_PRE_POST_AMBIGUOUS",
            "defect_id": "R1G-EDA-LEDGER-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": h04_sub,
            "passed": ok_h04,
            "verdict": "PASS" if ok_h04 else "FAIL",
        })

        # ==================================================================
        # SEC-H05: DEC-09 Independent qa_trust_root.json Custody, Role Isolation & Pubkey Reuse Ban
        # ==================================================================
        h05_sub: Dict[str, Any] = {}
        _, q_prod_err, q_prod_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=False)
        h05_sub["prod_qa_root_undeployed"] = [q_prod_err, q_prod_rc]

        _, q_test_in_prod_err, q_test_in_prod_rc, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=False, isolated_test_qa_trust_root=auth_ca.qa_trust_root_path
        )
        h05_sub["test_qa_root_in_prod_rejected"] = [q_test_in_prod_err, q_test_in_prod_rc]

        os.environ["HALO_QA_TRUST_ROOT"] = str(auth_ca.qa_trust_root_path)
        try:
            _, q_env_err, q_env_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=False)
        finally:
            os.environ.pop("HALO_QA_TRUST_ROOT", None)
        h05_sub["qa_env_override_rejected"] = [q_env_err, q_env_rc]

        # Symlink & hardlink QA trust root rejected
        sym_qr = ca_dir / "sym_qa_root.json"
        os.symlink(str(auth_ca.qa_trust_root_path), str(sym_qr))
        _, q_sym_err, q_sym_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=True, isolated_test_qa_trust_root=sym_qr)
        hl_qr = ca_dir / "hl_qa_root.json"
        os.link(str(auth_ca.qa_trust_root_path), str(hl_qr))
        _, q_hl_err, q_hl_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=True, isolated_test_qa_trust_root=hl_qr)
        hl_qr.unlink()  # Restore st_nlink == 1 on auth_ca.qa_trust_root_path for subsequent tests!
        h05_sub["symlink_qa_root"] = [q_sym_err, q_sym_rc]
        h05_sub["hardlink_qa_root"] = [q_hl_err, q_hl_rc]

        # 00_MASTER key inside qa_trust_root rejected; 01_QA key inside master_trust_root rejected
        bad_role_qr = ca_dir / "bad_role_qa_root.json"
        d_br = json.loads(auth_ca.qa_trust_root_path.read_text(encoding="utf-8"))
        d_br["keys"][0]["signer_role"] = "00_MASTER"
        bad_role_qr.write_text(json.dumps(d_br), encoding="utf-8")
        _, br_q_err, br_q_rc, _ = htc.load_pinned_qa_trust_root(isolated_test_mode=True, isolated_test_qa_trust_root=bad_role_qr)

        bad_role_mr = ca_dir / "bad_role_master_root.json"
        d_mr = json.loads(auth_ca.trust_root_path.read_text(encoding="utf-8"))
        d_mr["keys"].append({
            "key_id": auth_ca.qa_key_id, "signer_role": "01_QA", "algorithm": "Ed25519",
            "production_allowed": False, "public_key_b64": auth_ca._pub_b64(auth_ca.qa_priv),
            "not_before_utc": "2025-01-01T00:00:00Z", "not_after_utc": "2030-01-01T00:00:00Z",
        })
        bad_role_mr.write_text(json.dumps(d_mr), encoding="utf-8")
        _, br_m_err, br_m_rc, _ = htc.load_pinned_trust_root(isolated_test_mode=True, isolated_test_trust_root=bad_role_mr)
        h05_sub["master_role_in_qa_root"] = [br_q_err, br_q_rc]
        h05_sub["qa_role_in_master_root"] = [br_m_err, br_m_rc]

        # Same 32-byte Ed25519 public key entity reused under DIFFERENT key_id across MASTER & QA roots -> REJECTED!
        reused_pk_qr = ca_dir / "reused_pubkey_qa_root.json"
        d_rp = json.loads(auth_ca.qa_trust_root_path.read_text(encoding="utf-8"))
        d_rp["keys"][0]["public_key_b64"] = auth_ca._pub_b64(auth_ca.master_priv)
        reused_pk_qr.write_text(json.dumps(d_rp), encoding="utf-8")
        _, rpk_err, rpk_rc, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=reused_pk_qr, master_trust_root=iso_master_ctx
        )
        h05_sub["same_pubkey_entity_reuse"] = [rpk_err, rpk_rc]

        # Cross-signing: QA signing MASTER auth manifest & MASTER signing QA platform admission
        pa_m_signed = ca_dir / "pa_master_signed.json"
        auth_ca.write_signed_qa_platform_admission(pa_m_signed, priv=auth_ca.master_priv, key_id=auth_ca.master_key_id, signer_role="00_MASTER")
        h05_sub["master_signing_qa_pa"] = list(htc.verify_qa_admission_credentials(
            "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", iso_master_ctx, pa_m_signed, None,
            live_target_hashes=live_hashes, canonical_target_pcb_path_sha=tp_sha,
            target_manifest_sha256=tm_sha, snapshot_version="R1H-ISO-TEST", qa_trust_root=iso_qa_ctx,
        )[:3])
        a_q_signed, tb_q_signed = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h05_qa_forged_auth", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H05-QAFORGE", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_h05", preserve_raw_approval_id=True,
            auth_priv=auth_ca.qa_priv, auth_key_id=auth_ca.qa_key_id,
        )
        ok_qf, err_qf, _ = htc.verify_signed_authorization_bundle(
            a_q_signed, tb_q_signed, signed_tm_p, signed_tm_obj, iso_master_ctx, {"apply_patch"},
            live_hashes, replay_ledger_path=tdp / "h05_l.json", target_pcb_path=target_pcb,
            output_paths=[tdp / "out_h05/never.kicad_pcb"],
        )
        h05_sub["qa_signing_master_auth"] = [ok_qf, err_qf]

        ok_h05 = (
            h05_sub["prod_qa_root_undeployed"] == ["PRODUCTION_QA_TRUST_ROOT_UNDEPLOYED", 3]
            and h05_sub["test_qa_root_in_prod_rejected"] == ["TEST_QA_TRUST_ROOT_FORBIDDEN_IN_PRODUCTION", 1]
            and h05_sub["qa_env_override_rejected"] == ["TRUST_ROOT_ENV_OVERRIDE_PROHIBITED", 1]
            and h05_sub["symlink_qa_root"] == ["SYMLINK_WRITE_TARGET_PROHIBITED", 1]
            and h05_sub["hardlink_qa_root"] == ["HARDLINK_WRITE_TARGET_PROHIBITED", 1]
            and h05_sub["master_role_in_qa_root"] == ["QA_TRUST_ROOT_INVALID_SIGNER_ROLE", 1]
            and h05_sub["qa_role_in_master_root"] == ["TRUST_ROOT_INVALID_KEY_METADATA", 1]
            and h05_sub["same_pubkey_entity_reuse"] == ["DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN", 1]
            and h05_sub["master_signing_qa_pa"] == [False, "QA_PLATFORM_ADMISSION_UNKNOWN_SIGNING_KEY_ID", 1]
            and h05_sub["qa_signing_master_auth"] == [False, "AUTH_MANIFEST_UNKNOWN_SIGNING_KEY_ID"]
        )
        results.append({
            "test_id": "SEC-H05_DEC09_INDEPENDENT_QA_ROOT_CUSTODY_ROLES_KEY_DISJOINTNESS_CROSS_SIGN",
            "defect_id": "DEC-09",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": h05_sub,
            "passed": ok_h05,
            "verdict": "PASS" if ok_h05 else "FAIL",
        })

        # ==================================================================
        # SEC-H06: DEC-09 Live Code/Dependency/Dual-Root/Evidence Binding & Zero Circular Dependency
        # ==================================================================
        h06_sub: Dict[str, Any] = {}
        pa_valid = ca_dir / "h06_pa_valid.json"
        auth_ca.write_signed_qa_platform_admission(pa_valid)
        fc_valid = ca_dir / "h06_fc_valid.json"
        auth_ca.write_signed_qa_formal_clearance(
            fc_valid, platform_admission_path=pa_valid,
            signed_target_manifest_path=signed_tm_p, signed_target_manifest_obj=signed_tm_obj,
            approved_cleanup_uuids=["uuid-h06-1"],
        )

        # 6a. Zero circular dependency: controlled non-formal test runs E2E WITHOUT qa_trust_root or Stage 4!
        a_h06_nc, tb_h06_nc = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h06_nocirc", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H06-NOCIRC", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_h06", preserve_raw_approval_id=True,
        )
        out_h06_nc = tdp / "out_h06" / "nocirc_ok.kicad_pcb"
        rc_6nc, rep_6nc, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h06_nc), "--trusted-baseline", str(tb_h06_nc),
             "--out", str(out_h06_nc), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(tdp / "h06_ledger.json")],
        )
        h06_sub["e2e_zero_circular_dep"] = [rc_6nc, rep_6nc.get("audit_record", {}).get("admission_stage")]

        # 6b. Positive Stage 4 optional test & positive dual-root Stage 7 verifier validation
        h06_sub["pos_stage7_dual_root"] = list(htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_master_ctx, pa_valid, fc_valid,
            live_target_hashes=live_hashes, canonical_target_pcb_path_sha=tp_sha,
            target_manifest_sha256=tm_sha, snapshot_version="R1H-ISO-TEST",
            requested_cleanup_uuids={"uuid-h06-1"}, allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3])

        # 6c. Negative digest / version / evidence / expiry / revoked-key / swap probes
        pa_bad_code = ca_dir / "h06_pa_bad_code.json"
        auth_ca.write_signed_qa_platform_admission(pa_bad_code, executor_code_bundle_sha256="f" * 64)
        pa_bad_dep = ca_dir / "h06_pa_bad_dep.json"
        auth_ca.write_signed_qa_platform_admission(pa_bad_dep, dependency_fingerprint_sha256="e" * 64)
        pa_bad_mtr = ca_dir / "h06_pa_bad_mtr.json"
        auth_ca.write_signed_qa_platform_admission(pa_bad_mtr, pinned_master_trust_root_sha256="d" * 64)
        pa_bad_qtr = ca_dir / "h06_pa_bad_qtr.json"
        auth_ca.write_signed_qa_platform_admission(pa_bad_qtr, pinned_qa_trust_root_sha256="c" * 64)
        pa_leg_100 = ca_dir / "h06_pa_100.json"
        auth_ca.write_signed_qa_platform_admission(pa_leg_100, schema_version="1.0.0")
        pa_exp = ca_dir / "h06_pa_exp.json"
        auth_ca.write_signed_qa_platform_admission(pa_exp, expires_utc="2020-01-01T00:00:00Z")
        pa_rev = ca_dir / "h06_pa_rev.json"
        auth_ca.write_signed_qa_platform_admission(pa_rev, priv=auth_ca.qa_revoked_priv, key_id=auth_ca.qa_revoked_key_id)
        pa_bad_ev = ca_dir / "h06_pa_bad_ev.json"
        d_bev = copy.deepcopy(json.loads(pa_valid.read_text(encoding="utf-8")))
        del d_bev["signature"]
        d_bev["controlled_test_evidence"]["controlled_test_passed"] = False
        pa_bad_ev.write_text(json.dumps(auth_ca.sign_envelope(d_bev, htc.DOMAIN_PLATFORM_CAPABILITY_ADMISSION, priv=auth_ca.qa_priv, key_id=auth_ca.qa_key_id, signer_role="01_QA")), encoding="utf-8")

        for lbl, pa_p in (
            ("wrong_code_digest", pa_bad_code),
            ("wrong_dep_digest", pa_bad_dep),
            ("wrong_master_root_sha", pa_bad_mtr),
            ("wrong_qa_root_sha", pa_bad_qtr),
            ("legacy_1_0_0_qa_schema", pa_leg_100),
            ("expired_qa_cred", pa_exp),
            ("revoked_qa_key", pa_rev),
            ("failed_test_evidence", pa_bad_ev),
        ):
            h06_sub[lbl] = list(htc.verify_qa_admission_credentials(
                "FORMAL_SNAP1", iso_master_ctx, pa_p, fc_valid,
                live_target_hashes=live_hashes, canonical_target_pcb_path_sha=tp_sha,
                target_manifest_sha256=tm_sha, snapshot_version="R1H-ISO-TEST",
                allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
            )[:3])

        # Platform-only formal attempt & credential swap & Stage 6 wrong code digest
        fc_bad_code = ca_dir / "h06_fc_bad_code.json"
        auth_ca.write_signed_qa_formal_clearance(
            fc_bad_code, platform_admission_path=pa_valid,
            signed_target_manifest_path=signed_tm_p, signed_target_manifest_obj=signed_tm_obj,
            executor_code_bundle_sha256="b" * 64,
        )
        h06_sub["fc_wrong_code_digest"] = list(htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_master_ctx, pa_valid, fc_bad_code,
            live_target_hashes=live_hashes, canonical_target_pcb_path_sha=tp_sha,
            target_manifest_sha256=tm_sha, snapshot_version="R1H-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3])
        h06_sub["platform_only_cannot_substitute_formal"] = list(htc.verify_qa_admission_credentials(
            "FORMAL_SNAP1", iso_master_ctx, pa_valid, None,
            live_target_hashes=live_hashes, canonical_target_pcb_path_sha=tp_sha,
            target_manifest_sha256=tm_sha, snapshot_version="R1H-ISO-TEST",
            allow_isolated_formal_verifier_test=True, qa_trust_root=iso_qa_ctx,
        )[:3])

        ok_h06 = (
            h06_sub["e2e_zero_circular_dep"] == [0, "STAGE_1_ISOLATED_TEST"]
            and h06_sub["pos_stage7_dual_root"] == [True, None, 0]
            and h06_sub["wrong_code_digest"] == [False, "PLATFORM_ADMISSION_EXECUTOR_CODE_DIGEST_MISMATCH", 1]
            and h06_sub["wrong_dep_digest"] == [False, "PLATFORM_ADMISSION_DEPENDENCY_DIGEST_MISMATCH", 1]
            and h06_sub["wrong_master_root_sha"] == [False, "PLATFORM_ADMISSION_MASTER_TRUST_ROOT_MISMATCH", 1]
            and h06_sub["wrong_qa_root_sha"] == [False, "PLATFORM_ADMISSION_QA_TRUST_ROOT_MISMATCH", 1]
            and h06_sub["legacy_1_0_0_qa_schema"] == [False, "UNSUPPORTED_PLATFORM_ADMISSION_SCHEMA", 1]
            and h06_sub["expired_qa_cred"] == [False, "PLATFORM_ADMISSION_EXPIRED", 1]
            and h06_sub["revoked_qa_key"] == [False, "QA_PLATFORM_ADMISSION_REVOKED_SIGNING_KEY_ID", 1]
            and h06_sub["failed_test_evidence"] == [False, "PLATFORM_ADMISSION_INVALID_TEST_EVIDENCE", 1]
            and h06_sub["fc_wrong_code_digest"] == [False, "FORMAL_CLEARANCE_EXECUTOR_CODE_DIGEST_MISMATCH", 1]
            and h06_sub["platform_only_cannot_substitute_formal"] == [False, "MISSING_FORMAL_TARGET_CLEARANCE", 1]
        )
        results.append({
            "test_id": "SEC-H06_DEC09_LIVE_CODE_DEP_DUAL_ROOT_EVIDENCE_BINDING_AND_NO_CIRCULAR_DEP",
            "defect_id": "DEC-09",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": h06_sub,
            "passed": ok_h06,
            "verdict": "PASS" if ok_h06 else "FAIL",
        })

        # ==================================================================
        # SEC-H07: All 7 CLI Entrypoints Unified Rejection + All 7 Templates + Verify-Only Runtime Audit
        # ==================================================================
        a_h07, tb_h07 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "h07_all", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-H07-ALL-EP",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=tdp / "out_h07", preserve_raw_approval_id=True,
        )
        out_h07_dir = tdp / "out_h07"
        ep_corrupt: Dict[str, Any] = {}
        ep_badcode: Dict[str, Any] = {}
        common_corrupt = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path), "--replay-ledger", str(l_corrupt)]
        common_badcode = [
            "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--isolated-test-qa-trust-root", str(auth_ca.qa_trust_root_path),
            "--platform-admission", str(pa_bad_code),
            "--replay-ledger", str(tdp / "h07_clean_ledger.json"),
        ]
        for ep_name, script_p, base_args in (
            ("v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07), "--out", str(out_h07_dir / "ep1.kicad_pcb")]),
            ("v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07), "--out", str(out_h07_dir / "ep2.kicad_pcb")]),
            ("pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07), "--out", str(out_h07_dir / "ep3.kicad_pcb")]),
            ("exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_h07_dir / "ep4.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07)]),
            ("exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_h07_dir / "ep5.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07)]),
            ("exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_h07_dir / "ep6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07)]),
            ("sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_h07_dir / "ep7.kicad_pcb"), "--workdir", str(tdp / "wd_h07"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_h07), "--trusted-baseline", str(tb_h07)]),
        ):
            rc_c, rep_c, _, _ = run_cli(script_p, base_args + common_corrupt)
            ep_corrupt[ep_name] = [rc_c, rep_c.get("failure_code")]
            rc_b, rep_b, _, _ = run_cli(script_p, base_args + common_badcode)
            ep_badcode[ep_name] = [rc_b, rep_b.get("failure_code")]

        # All 7 templates pass strict structure check and FAIL live signature verification
        tpl_dir = EDA03_ROOT / "templates"
        tm_tpl = json.loads((tpl_dir / "TARGET_MANIFEST_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        au_tpl = json.loads((tpl_dir / "MASTER_AUTH_GRANT_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        tb_tpl = json.loads((tpl_dir / "MASTER_TRUSTED_BASELINE_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        mr_tpl = json.loads((tpl_dir / "TRUST_ROOT_EXAMPLE_SCHEMA.json").read_text(encoding="utf-8"))
        qr_tpl = json.loads((tpl_dir / "QA_TRUST_ROOT_EXAMPLE_SCHEMA.json").read_text(encoding="utf-8"))
        pa_tpl = json.loads((tpl_dir / "QA_PLATFORM_CAPABILITY_ADMISSION_V1_EXAMPLE.json").read_text(encoding="utf-8"))
        fc_tpl = json.loads((tpl_dir / "QA_FORMAL_TARGET_CLEARANCE_V1_EXAMPLE.json").read_text(encoding="utf-8"))

        tpl_checks = {
            "target_manifest": hp3.validate_target_manifest_strict(tm_tpl, tm_tpl, "TPL", require_schema_version=True)[0],
            "auth_grant": htc.validate_auth_grant_schema_strict(au_tpl, allow_template_status=True)[0],
            "trusted_baseline": htc.validate_trusted_baseline_schema_strict(tb_tpl, allow_template_status=True)[0],
            "master_trust_root_non_prod": mr_tpl.get("schema") == "halo_trust_root_v2" and mr_tpl.get("deployment_status") == "UNDEPLOYED_TEMPLATE",
            "qa_trust_root_non_prod": qr_tpl.get("schema") == "halo_qa_trust_root_v1" and qr_tpl.get("schema_version") == "1.0.0" and qr_tpl.get("deployment_status") == "UNDEPLOYED_TEMPLATE" and all(k.get("signer_role") == "01_QA" for k in qr_tpl.get("keys", [])),
            "qa_platform_admission": htc.validate_qa_platform_admission_schema_strict(pa_tpl, allow_template_status=True)[0],
            "qa_formal_clearance": htc.validate_qa_formal_clearance_schema_strict(fc_tpl, allow_template_status=True)[0],
        }
        tpl_sig_rejected = all([
            not htc.verify_signed_envelope(tm_tpl, htc.DOMAIN_TARGET_MANIFEST, iso_master_ctx, "TM")[0],
            not htc.verify_signed_envelope(au_tpl, htc.DOMAIN_AUTH_GRANT, iso_master_ctx, "AU")[0],
            not htc.verify_signed_envelope(tb_tpl, htc.DOMAIN_TRUSTED_BASELINE, iso_master_ctx, "TB")[0],
            not htc.verify_signed_envelope(pa_tpl, htc.DOMAIN_PLATFORM_CAPABILITY_ADMISSION, iso_qa_ctx, "PA", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
            not htc.verify_signed_envelope(fc_tpl, htc.DOMAIN_FORMAL_TARGET_CLEARANCE, iso_qa_ctx, "FC", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
        ])

        # Verify-only static audit across ALL 10 governed runtime modules (ZERO private-key code!)
        priv_hits: Dict[str, List[str]] = {}
        for rel in htc.GOVERNED_EXECUTOR_MODULE_RELPATHS:
            txt = (EDA_ROOT / rel).read_text(encoding="utf-8")
            bad_toks = [tok for tok in ("Ed25519PrivateKey", ".sign(", "private_bytes") if tok in txt]
            if bad_toks:
                priv_hits[rel] = bad_toks

        ok_h07 = (
            all(v == [1, "REPLAY_LEDGER_CORRUPT_JSON"] for v in ep_corrupt.values())
            and all(v == [1, "PLATFORM_ADMISSION_EXECUTOR_CODE_DIGEST_MISMATCH"] for v in ep_badcode.values())
            and all(tpl_checks.values())
            and tpl_sig_rejected
            and len(priv_hits) == 0
            and not out_h07_dir.exists()
            and sha(target_pcb) == orig_pcb_sha
            and sha(target_sch) == orig_sch_sha
        )
        results.append({
            "test_id": "SEC-H07_ALL_7_CLIS_UNIFIED_REJECTION_7_TEMPLATES_AND_VERIFY_ONLY_AUDIT",
            "defect_id": "R1G-EDA-LEDGER-01 / DEC-09",
            "probe_scope": "END_TO_END_CLI_API_KICAD9",
            "before_sha256": {"target_pcb": orig_pcb_sha, "target_sch": orig_sch_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "target_sch": sha(target_sch)},
            "actual": {
                "all_7_clis_corrupt_ledger": ep_corrupt,
                "all_7_clis_wrong_code_digest": ep_badcode,
                "templates_strict_ok": tpl_checks,
                "templates_sig_rejected": tpl_sig_rejected,
                "runtime_private_key_hits": priv_hits,
            },
            "passed": ok_h07,
            "verdict": "PASS" if ok_h07 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    r2_zip_p = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    cli_ver = subprocess.check_output([shutil.which("kicad-cli") or "kicad-cli", "--version"], text=True).strip()
    report = {
        "suite": "EDA-03_IC01_R1_H_V324_LedgerAndQATrustRootMatrix",
        "task_id": "IC01-R1-H-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "platform": os.uname().sysname + "-" + os.uname().release,
            "python": sys.version.split()[0],
            "kicad_cli": cli_ver,
            "pcbnew": pcbnew.Version(),
        },
        "runtime_executor_digests": live_digests,
        "bound_input_sha256": {
            "r2_fixture_archive_sha256": sha(r2_zip_p) if r2_zip_p.exists() else None,
            "pcb2_input_sha256": orig_pcb_sha,
            "pcb2_sch_sha256": orig_sch_sha,
            "pcb2_pro_sha256": orig_pro_sha,
            "pcb2_dru_sha256": orig_dru_sha,
        },
        "production_master_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
        "production_qa_trust_root_deployed": htc.PRODUCTION_QA_TRUST_ROOT_PATH.exists(),
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if all_pass else "FAIL",
        "exit_code": 0 if all_pass else 1,
        "elapsed_s": round(time.time() - t0, 2),
        "passed_count": passed_count,
        "total_count": len(results),
        "results": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "V324_LEDGER_AND_QA_ROOT_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']} | {r['probe_scope']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v324_ledger_and_qa_root": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
