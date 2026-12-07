#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-J-06) — Candidate v3.2.6 Directory-fsync Durability & Recovery Matrix
==============================================================================================
Comprehensive 11-scenario fault/recovery verification for `R1I-EDA-DIRFSYNC-01` inside isolated
synthetic WSL2 KiCad 9.0.9 environments (ZERO writes to production paths or formal hardware):

  - SEC-J01 [LOW_LEVEL_UNIT_PROBE]: File fsync EIO failure (PRE_REPLACE_FILE_FSYNC, 0-byte change)
  - SEC-J02 [LOW_LEVEL_UNIT_PROBE]: os.replace EIO failure (PRE_REPLACE_REPLACE_FAILED & INTENT, 0-byte change)
  - SEC-J03 [LOW_LEVEL_UNIT_PROBE]: Directory-only dir_fd fsync EIO after os.replace (checkpoint & ledger)
  - SEC-J04 [LOW_LEVEL_UNIT_PROBE]: Repeated retries while dir_fd EIO persists NEVER falsely succeed
  - SEC-J05 [LOW_LEVEL_UNIT_PROBE]: Verified locked recovery after dir_fd EIO clears (checkpoint & ledger)
  - SEC-J06 [LOW_LEVEL_UNIT_PROBE]: Legitimate same-seq idempotent no-op after durability confirmed
  - SEC-J07 [BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9]: Legitimate monotonic E2E KiCad 9 append
  - SEC-J08 [LOW_LEVEL_UNIT_PROBE]: Conflicting same-seq history (confirmed & pending) + prefix discontinuity rejected
  - SEC-J09 [LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART]: Simulated crash & fresh subprocess restart (distinguished from real power loss)
  - SEC-J10 [LOW_LEVEL_UNIT_PROBE]: Multi-process concurrent lock contention during recovery & sealing
  - SEC-J11 [END_TO_END_CLI_API_KICAD9]: All 7 CLI entrypoints block consumption & 0-byte target write when unproven + DEC-09/templates/verify-only
"""
from __future__ import annotations

import errno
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
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
EDA03_ROOT = SCRIPT_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA_ROOT.parent.parent
TOOLS_DIR = EDA03_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import pcbnew  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def run_cli(script: Path, args: List[str]) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(cmd, capture_output=True, text=True, env=env)
    parsed: Dict[str, Any] = {}
    out = cp.stdout.strip()
    if out:
        try:
            parsed = json.loads(out)
        except Exception:
            idx = out.rfind("\n{")
            if idx != -1:
                try:
                    parsed = json.loads(out[idx + 1:])
                except Exception:
                    parsed = {"raw_stdout": out[-500:]}
            else:
                parsed = {"raw_stdout": out[-500:]}
    return cp.returncode, parsed, cp.stderr, " ".join(cmd)


def _expect_err(fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any]]:
    try:
        fn()
        return None, None, {}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, exc.detail


def _unpack_r2_fixture(tmp_dir: Path) -> Path:
    r2_zip = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    if not r2_zip.exists():
        raise FileNotFoundError(f"Missing R2 synthetic fixture archive: {r2_zip}")
    dst = tmp_dir / "r2_iso"
    with zipfile.ZipFile(r2_zip, "r") as zf:
        zf.extractall(dst)
    return dst / "01_hardware_kicad"


def _make_valid_v3_patch(target_pcb: Path, hw_root: Path, out_patch: Path, tmp_dir: Path) -> None:
    b_add = pcbnew.LoadBoard(str(target_pcb))
    gnd_net = b_add.FindNet("GND")
    z = pcbnew.ZONE(b_add)
    z.SetNet(gnd_net)
    z.SetLayer(b_add.GetLayerID("In4.Cu"))
    z.SetZoneName("V326_TEST_GND")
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
    after_tmp = tmp_dir / "after_v326_tmp.kicad_pcb"
    pcbnew.SaveBoard(str(after_tmp), b_add)
    hp3.export_patch_v3(
        target_pcb, after_tmp, out_patch, "V326_ADDITIVE_TEST",
        explicit_lib_root=hw_root, snapshot_version="R1J-ISO-TEST",
    )


def _worker_concurrent_recover_and_seal(args: Tuple[str, str]) -> Tuple[bool, Any]:
    l_path, cp_path = args
    try:
        rec = htc.append_external_checkpoint_record(Path(l_path), Path(cp_path), isolated_test_mode=True)
        return True, (rec["checkpoint_seq"], rec["ledger_sequence_number"], rec["checkpoint_entry_sha256"])
    except htc.ReplayLedgerError as exc:
        return False, exc.failure_code


def _worker_concurrent_consume(args: Tuple[str, str, str, str, str]) -> Tuple[bool, str]:
    l_path, aid, nonce, auth_sha, tsha = args
    try:
        rl = htc.ReplayLedger(Path(l_path), isolated_test_mode=True)
        rl.record_consumed(aid, nonce, auth_sha, "apply_patch", tsha, f"tx_{aid}")
        return True, "OK"
    except htc.ReplayLedgerError as exc:
        return False, exc.failure_code


def _build_custom_v4_ledger(
    ledger_id: str,
    consumed_specs: List[Tuple[str, str, str, str]],
    target_sha: str,
    bootstrap_auth_sha: Optional[str] = None,
) -> bytes:
    rl_tmp = htc.ReplayLedger(Path("/tmp/unused_v326_builder.json"), isolated_test_mode=True)
    entries = []
    prev_sha = "GENESIS"
    for idx, (aid, nonce, auth_sha, txid) in enumerate(consumed_specs, 1):
        ent = rl_tmp._make_v4_consumed_entry(
            seq=idx, prev_entry_sha256=prev_sha, approval_id=aid, nonce=nonce, auth_sha256=auth_sha,
            operation_type="apply_patch", target_sha256=target_sha, transaction_id=txid,
            approval_namespace="TEST-CAP", target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL",
            admission_stage="STAGE_1_ISOLATED_TEST", target_manifest_sha256="a" * 64,
            trusted_baseline_sha256="b" * 64, platform_capability_admission_sha256=None,
            formal_target_clearance_sha256=None, consumed_utc=f"2026-12-07T10:00:0{idx}Z",
        )
        entries.append(ent)
        prev_sha = ent["entry_sha256"]
    doc = rl_tmp._build_v4_doc(
        ledger_id=ledger_id, environment="ISOLATED_TEST_ONLY", consumed=entries,
        pending_commits=[], bootstrap_authorization_sha256=bootstrap_auth_sha,
    )
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _run_fresh_subprocess_probe(code: str) -> Tuple[int, Dict[str, Any]]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(TOOLS_DIR)
    cp = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    try:
        data = json.loads(cp.stdout.strip())
    except Exception:
        data = {"raw_stdout": cp.stdout[-400:], "raw_stderr": cp.stderr[-400:]}
    return cp.returncode, data


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []
    live_digests = htc.compute_runtime_executor_digests()

    with tempfile.TemporaryDirectory(prefix="eda03_v326_dirfsync_") as td:
        tdp = Path(td)
        hw_root = _unpack_r2_fixture(tdp / "scratch_r2")
        kproj = hw_root / "kicad_project"
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
        target_pro = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pro"
        target_dru = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_dru"
        orig_pcb_sha = sha(target_pcb)
        orig_sch_sha = sha(target_sch)
        orig_pro_sha = sha(target_pro)
        orig_dru_sha = sha(target_dru)
        assert orig_pcb_sha and orig_sch_sha

        ca_dir = tdp / "ca"
        ca_dir.mkdir(parents=True)
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        iso_master_ctx, m_err, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path
        )
        assert iso_master_ctx is not None, m_err
        iso_qa_ctx, q_err, _, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=auth_ca.qa_trust_root_path, master_trust_root=iso_master_ctx
        )
        assert iso_qa_ctx is not None, q_err

        draft_tm_p = ca_dir / "draft_tm.json"
        rc_fm, _, _, _ = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
             "--snapshot-version", "R1J-ISO-TEST", "--target-class", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"],
        )
        assert rc_fm == 0
        signed_tm_p = ca_dir / "signed_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, json.loads(draft_tm_p.read_text(encoding="utf-8")))
        valid_patch = ca_dir / "valid_v326_patch.json"
        _make_valid_v3_patch(target_pcb, hw_root, valid_patch, tdp)

        # Shared primary isolated ledger + checkpoint fixture (bootstrapped cleanly)
        l_dir = tdp / "primary_ledger_domain"
        c_dir = tdp / "primary_cp_domain"
        l_dir.mkdir(parents=True)
        c_dir.mkdir(parents=True)
        led = l_dir / "replay_ledger.json"
        cp = c_dir / "ledger_checkpoint.jsonl"
        boot_auth_p = ca_dir / "boot_j01.json"
        auth_ca.write_signed_ledger_bootstrap_auth(boot_auth_p, ledger_path=led, ledger_id="iso_r1j_primary_01")
        boot_res = htc.bootstrap_replay_ledger_authorized(led, boot_auth_p, iso_master_ctx, checkpoint_path=cp)
        boot_auth_sha = boot_res["bootstrap_authorization_sha256"]

        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-J01", "nonce_j01_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_j1")
        rl.record_consumed("TEST-CAP-J02", "nonce_j02_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_j2")
        rec_seq2 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-J03", "nonce_j03_00000003", "3" * 64, "apply_patch", orig_pcb_sha, "tx_j3")
        rec_seq3 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl.record_consumed("TEST-CAP-J04", "nonce_j04_00000004", "4" * 64, "apply_patch", orig_pcb_sha, "tx_j4")

        real_fsync = os.fsync
        real_replace = os.replace

        # ==================================================================
        # SEC-J01: Regular-file os.fsync EIO (PRE_REPLACE_FILE_FSYNC, 0-byte change)
        # ==================================================================
        cp_pre_j01 = sha(cp)
        led_pre_j01 = sha(led)
        cp_proof_pre_j01 = sha(htc.durability_proof_path_for(cp))
        led_proof_pre_j01 = sha(htc.durability_proof_path_for(led))

        def _file_only_eio_fsync(fd: int) -> None:
            if not stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, "injected_regular_file_fsync_EIO")
            return real_fsync(fd)

        os.fsync = _file_only_eio_fsync  # type: ignore[assignment]
        try:
            j01_cp_err = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            j01_led_err = _expect_err(lambda: rl.record_consumed("TEST-CAP-J01-FAIL", "nonce_j01f_000001", "9" * 64, "apply_patch", orig_pcb_sha, "tx_j1f"))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        j01_leftovers = [p.name for p in c_dir.iterdir() if ".halo_aux_" in p.name] + [p.name for p in l_dir.iterdir() if ".halo_aux_" in p.name]
        ok_j01 = (
            j01_cp_err[0] == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and j01_cp_err[1] == 1
            and j01_cp_err[2].get("failure_stage") == "PRE_REPLACE_FILE_FSYNC" and j01_cp_err[2].get("post_replace_uncertain") is False
            and j01_led_err[0] == "REPLAY_LEDGER_PERSISTENCE_FAILED" and j01_led_err[1] == 1
            and j01_led_err[2].get("failure_stage") == "PRE_REPLACE_FILE_FSYNC" and j01_led_err[2].get("post_replace_uncertain") is False
            and sha(cp) == cp_pre_j01 and sha(led) == led_pre_j01
            and sha(htc.durability_proof_path_for(cp)) == cp_proof_pre_j01
            and sha(htc.durability_proof_path_for(led)) == led_proof_pre_j01
            and len(j01_leftovers) == 0
            and htc.load_and_verify_external_checkpoint(cp)[0]["ledger_sequence_number"] == 3
            and not rl.is_replayed("TEST-CAP-J01-FAIL", "nonce_j01f_000001", "9" * 64)
        )
        results.append({
            "test_id": "SEC-J01_FILE_FSYNC_FAILURE_PRE_REPLACE",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_pre_j01, "ledger": led_pre_j01},
            "after_sha256": {"checkpoint": sha(cp), "ledger": sha(led)},
            "ledger_seq": 4,
            "target_pcb_byte_delta": 0,
            "actual": {
                "cp_err": [j01_cp_err[0], j01_cp_err[1], j01_cp_err[2].get("failure_stage")],
                "led_err": [j01_led_err[0], j01_led_err[1], j01_led_err[2].get("failure_stage")],
                "temp_leftovers": j01_leftovers,
            },
            "exit_code": 0 if ok_j01 else 1,
            "passed": ok_j01,
            "verdict": "PASS" if ok_j01 else "FAIL",
        })

        # ==================================================================
        # SEC-J02: os.replace EIO failure (target-only & all-replace, 0-byte change, proof restored)
        # ==================================================================
        cp_pre_j02 = sha(cp)
        led_pre_j02 = sha(led)

        def _target_only_replace_eio(src, dst, *args, **kwargs):
            if str(dst).endswith(cp.name) or str(dst).endswith(led.name):
                raise OSError(errno.EIO, "injected_target_os_replace_EIO")
            return real_replace(src, dst, *args, **kwargs)

        os.replace = _target_only_replace_eio  # type: ignore[assignment]
        try:
            j02_cp_tgt_err = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            j02_led_tgt_err = _expect_err(lambda: rl.record_consumed("TEST-CAP-J02-FAIL", "nonce_j02f_000001", "8" * 64, "apply_patch", orig_pcb_sha, "tx_j2f"))
        finally:
            os.replace = real_replace  # type: ignore[assignment]

        def _all_replace_eio(src, dst, *args, **kwargs):
            raise OSError(errno.EIO, "injected_all_os_replace_EIO")

        os.replace = _all_replace_eio  # type: ignore[assignment]
        try:
            j02_cp_all_err = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
        finally:
            os.replace = real_replace  # type: ignore[assignment]

        j02_leftovers = [p.name for p in c_dir.iterdir() if ".halo_aux_" in p.name] + [p.name for p in l_dir.iterdir() if ".halo_aux_" in p.name]
        ok_j02 = (
            j02_cp_tgt_err[0] == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and j02_cp_tgt_err[1] == 1
            and j02_cp_tgt_err[2].get("failure_stage") == "PRE_REPLACE_REPLACE_FAILED" and j02_cp_tgt_err[2].get("post_replace_uncertain") is False
            and j02_led_tgt_err[0] == "REPLAY_LEDGER_PERSISTENCE_FAILED" and j02_led_tgt_err[1] == 1
            and j02_led_tgt_err[2].get("failure_stage") == "PRE_REPLACE_REPLACE_FAILED"
            and j02_cp_all_err[0] == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and j02_cp_all_err[1] == 1
            and j02_cp_all_err[2].get("failure_stage") == "PRE_REPLACE_INTENT_FAILED"
            and sha(cp) == cp_pre_j02 and sha(led) == led_pre_j02
            and len(j02_leftovers) == 0
            and htc.load_and_verify_external_checkpoint(cp)[0]["ledger_sequence_number"] == 3
            and rl.validate_and_load()["sequence_number"] == 4
            and not rl.is_replayed("TEST-CAP-J02-FAIL", "nonce_j02f_000001", "8" * 64)
        )
        results.append({
            "test_id": "SEC-J02_REPLACE_FAILURE_PRE_REPLACE",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_pre_j02, "ledger": led_pre_j02},
            "after_sha256": {"checkpoint": sha(cp), "ledger": sha(led)},
            "ledger_seq": 4,
            "target_pcb_byte_delta": 0,
            "actual": {
                "cp_target_replace_err": [j02_cp_tgt_err[0], j02_cp_tgt_err[1], j02_cp_tgt_err[2].get("failure_stage")],
                "led_target_replace_err": [j02_led_tgt_err[0], j02_led_tgt_err[1], j02_led_tgt_err[2].get("failure_stage")],
                "cp_all_replace_err": [j02_cp_all_err[0], j02_cp_all_err[1], j02_cp_all_err[2].get("failure_stage")],
                "temp_leftovers": j02_leftovers,
            },
            "exit_code": 0 if ok_j02 else 1,
            "passed": ok_j02,
            "verdict": "PASS" if ok_j02 else "FAIL",
        })

        # ==================================================================
        # SEC-J03: Directory-only dir_fd fsync EIO after os.replace (checkpoint & separate ledger)
        # ==================================================================
        cp_pre_j03 = sha(cp)

        # Also prepare a separate ledger to test ledger-side dir_fd fsync EIO independently
        l2_dir = tdp / "led_dirfsync_domain"
        c2_dir = tdp / "cp2_dirfsync_domain"
        l2_dir.mkdir(parents=True)
        c2_dir.mkdir(parents=True)
        led2 = l2_dir / "replay_ledger.json"
        cp2 = c2_dir / "ledger_checkpoint.jsonl"
        rl2 = htc.ReplayLedger(led2, isolated_test_mode=True)
        rl2.record_consumed("TEST-CAP-L2-01", "nonce_l2_00000001", "a" * 64, "apply_patch", orig_pcb_sha, "tx_l2_1")
        htc.append_external_checkpoint_record(led2, cp2, isolated_test_mode=True)
        led2_pre_j03 = sha(led2)

        dir_fsync_counts = {"file": 0, "dir": 0}

        def _dir_only_eio_fsync(fd: int) -> None:
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                dir_fsync_counts["dir"] += 1
                raise OSError(errno.EIO, "injected_dir_fd_fsync_EIO")
            dir_fsync_counts["file"] += 1
            return real_fsync(fd)

        os.fsync = _dir_only_eio_fsync  # type: ignore[assignment]
        try:
            j03_cp_err = _expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))
            j03_led2_err = _expect_err(lambda: rl2.record_consumed("TEST-CAP-L2-02", "nonce_l2_00000002", "b" * 64, "apply_patch", orig_pcb_sha, "tx_l2_2"))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        cp_after_j03 = sha(cp)
        led2_after_j03 = sha(led2)
        cp_proof_j03 = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8"))
        led2_proof_j03 = json.loads(htc.durability_proof_path_for(led2).read_text(encoding="utf-8"))

        # Even with real fsync restored, READERS MUST STILL FAIL CLOSED until verified recovery!
        j03_cp_load_blocked = _expect_err(lambda: htc.load_and_verify_external_checkpoint(cp))
        j03_rl_with_cp_blocked = _expect_err(lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).validate_and_load())
        j03_led2_load_blocked = _expect_err(lambda: rl2.validate_and_load())
        j03_led2_seal_blocked = _expect_err(lambda: htc.append_external_checkpoint_record(led2, cp2, isolated_test_mode=True))

        ok_j03 = (
            dir_fsync_counts["file"] >= 2 and dir_fsync_counts["dir"] >= 2
            and j03_cp_err[0] == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and j03_cp_err[1] == 3
            and j03_cp_err[2].get("failure_stage") == "POST_REPLACE_DIR_FSYNC_FAILED" and j03_cp_err[2].get("post_replace_uncertain") is True
            and cp_after_j03 != cp_pre_j03  # replace visibly occurred; durability unproven!
            and cp_proof_j03["phase"] == "PENDING_REPLACE_AND_DIR_FSYNC" and cp_proof_j03["dir_fsync_confirmed"] is False
            and cp_proof_j03["target_file_sha256"] == cp_after_j03
            and j03_led2_err[0] == "REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED" and j03_led2_err[1] == 3
            and led2_after_j03 != led2_pre_j03
            and led2_proof_j03["phase"] == "PENDING_REPLACE_AND_DIR_FSYNC" and led2_proof_j03["dir_fsync_confirmed"] is False
            and j03_cp_load_blocked[0] == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and j03_cp_load_blocked[1] == 3
            and j03_rl_with_cp_blocked[0] == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and j03_rl_with_cp_blocked[1] == 3
            and j03_led2_load_blocked[0] == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED" and j03_led2_load_blocked[1] == 3
            and j03_led2_seal_blocked[0] == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED" and j03_led2_seal_blocked[1] == 3
        )
        results.append({
            "test_id": "SEC-J03_DIR_FSYNC_FAILURE_POST_REPLACE_CHECKPOINT_AND_LEDGER",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_pre_j03, "ledger2": led2_pre_j03},
            "after_sha256": {"checkpoint": cp_after_j03, "ledger2": led2_after_j03},
            "ledger_seq": {"primary": 4, "ledger2": 2},
            "target_pcb_byte_delta": 0,
            "actual": {
                "fsync_hook_counts": dir_fsync_counts,
                "cp_dir_fsync_err": [j03_cp_err[0], j03_cp_err[1], j03_cp_err[2].get("failure_stage")],
                "led2_dir_fsync_err": [j03_led2_err[0], j03_led2_err[1], j03_led2_err[2].get("failure_stage")],
                "cp_proof_phase": [cp_proof_j03["phase"], cp_proof_j03["dir_fsync_confirmed"]],
                "led2_proof_phase": [led2_proof_j03["phase"], led2_proof_j03["dir_fsync_confirmed"]],
                "readers_blocked": {
                    "cp_load": [j03_cp_load_blocked[0], j03_cp_load_blocked[1]],
                    "rl_with_cp": [j03_rl_with_cp_blocked[0], j03_rl_with_cp_blocked[1]],
                    "led2_load": [j03_led2_load_blocked[0], j03_led2_load_blocked[1]],
                    "led2_seal": [j03_led2_seal_blocked[0], j03_led2_seal_blocked[1]],
                },
            },
            "exit_code": 0 if ok_j03 else 1,
            "passed": ok_j03,
            "verdict": "PASS" if ok_j03 else "FAIL",
        })

        # ==================================================================
        # SEC-J04: Repeated retries while dir_fd EIO persists MUST NEVER falsely succeed!
        # ==================================================================
        os.fsync = _dir_only_eio_fsync  # type: ignore[assignment]
        try:
            j04_retries_cp = [
                list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))[:2])
                for _ in range(3)
            ]
            j04_rec_cp_while_fault = list(_expect_err(lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
            j04_rec_led2_while_fault = list(_expect_err(lambda: htc.recover_replay_ledger_crash_state(rl2))[:2])
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        # Test proof deletion defense (temporarily move proof aside and verify fail-closed, then restore)
        cp_proof_p = htc.durability_proof_path_for(cp)
        saved_cp_proof = cp_proof_p.read_bytes()
        cp_proof_p.unlink()
        try:
            j04_deleted_proof_load = list(_expect_err(lambda: htc.load_and_verify_external_checkpoint(cp))[:2])
            j04_deleted_proof_seal = list(_expect_err(lambda: htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True))[:2])
        finally:
            cp_proof_p.write_bytes(saved_cp_proof)

        ok_j04 = (
            all(r == ["REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED", 3] for r in j04_retries_cp)
            and j04_rec_cp_while_fault == ["REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED", 3]
            and j04_rec_led2_while_fault == ["REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED", 3]
            and j04_deleted_proof_load == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j04_deleted_proof_seal == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and sha(cp) == cp_after_j03
        )
        results.append({
            "test_id": "SEC-J04_PERSISTENT_DIR_FSYNC_FAULT_RETRIES_NEVER_FALSE_SUCCEED",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_after_j03},
            "after_sha256": {"checkpoint": sha(cp)},
            "ledger_seq": 4,
            "target_pcb_byte_delta": 0,
            "actual": {
                "3x_retries_while_eio_active": j04_retries_cp,
                "recover_cp_while_eio_active": j04_rec_cp_while_fault,
                "recover_led2_while_eio_active": j04_rec_led2_while_fault,
                "deleted_proof_load_blocked": j04_deleted_proof_load,
                "deleted_proof_seal_blocked": j04_deleted_proof_seal,
            },
            "exit_code": 0 if ok_j04 else 1,
            "passed": ok_j04,
            "verdict": "PASS" if ok_j04 else "FAIL",
        })

        # ==================================================================
        # SEC-J11 (RUN BEFORE RECOVERY while cp AND led2 are BOTH unproven!) + SEC-J09 Restart Probe BEFORE recovery
        # Wait: let's run J09-pre and J11-unproven right here while cp and led2 are in genuine PENDING_REPLACE_AND_DIR_FSYNC,
        # then run J05 recovery -> J06 -> J07 -> J08 -> J09-post -> J10 so we use the EXACT faulted artifacts!
        # ==================================================================
        # Fresh subprocess restart BEFORE recovery (proves process restart NEVER counts as durability proof!)
        j09_pre_cp_rc, j09_pre_cp = _run_fresh_subprocess_probe(f"""
import json
from pathlib import Path
import halo_trust_core as htc
cp = Path({str(cp)!r})
led = Path({str(led)!r})
out = {{}}
for nm, fn in [
    ("load_cp", lambda: htc.load_and_verify_external_checkpoint(cp)),
    ("is_replayed", lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).is_replayed("TEST-CAP-J01", "n"*20, "1"*64)),
    ("record_consumed", lambda: htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp).record_consumed("TEST-CAP-J09-X", "n"*20, "f"*64, "apply_patch", "a"*64, "tx_x")),
]:
    try:
        fn()
        out[nm] = ["UNEXPECTED_OK", 0]
    except htc.ReplayLedgerError as e:
        out[nm] = [e.failure_code, e.exit_code]
print(json.dumps(out))
""")
        j09_pre_led_rc, j09_pre_led = _run_fresh_subprocess_probe(f"""
import json
from pathlib import Path
import halo_trust_core as htc
led2 = Path({str(led2)!r})
cp2 = Path({str(cp2)!r})
out = {{}}
for nm, fn in [
    ("validate_led2", lambda: htc.ReplayLedger(led2, isolated_test_mode=True).validate_and_load()),
    ("seal_unproven_led2", lambda: htc.append_external_checkpoint_record(led2, cp2, isolated_test_mode=True)),
]:
    try:
        fn()
        out[nm] = ["UNEXPECTED_OK", 0]
    except htc.ReplayLedgerError as e:
        out[nm] = [e.failure_code, e.exit_code]
print(json.dumps(out))
""")

        # SEC-J11: All 7 actual CLI mutation entrypoints block consumption & 0-byte target write when cp OR led2 is unproven!
        a_j11, tb_j11 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "j11_all7", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-J11-ALL7",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=tdp / "out_j11", preserve_raw_approval_id=True,
        )
        out_j11_dir = tdp / "out_j11"
        ep_cp_unproven: Dict[str, Any] = {}
        ep_led_unproven: Dict[str, Any] = {}
        for ep_name, script_p, base_args in (
            ("v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11), "--out", str(out_j11_dir / "e1.kicad_pcb")]),
            ("v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11), "--out", str(out_j11_dir / "e2.kicad_pcb")]),
            ("pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11), "--out", str(out_j11_dir / "e3.kicad_pcb")]),
            ("exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_j11_dir / "e4.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11)]),
            ("exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_j11_dir / "e5.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11)]),
            ("exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_j11_dir / "e6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11)]),
            ("sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_j11_dir / "e7.kicad_pcb"), "--workdir", str(tdp / "wd_j11"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j11), "--trusted-baseline", str(tb_j11)]),
        ):
            iso_tr = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path)]
            rc1, r1, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(led), "--replay-checkpoint", str(cp)])
            ep_cp_unproven[ep_name] = [rc1, r1.get("failure_code")]
            rc2, r2, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(led2)])
            ep_led_unproven[ep_name] = [rc2, r2.get("failure_code")]

        # SEC-J08 part A (while cp is STILL pending): alt chain at same seq=4 MUST NOT hijack recovery!
        alt_seq4_led = l_dir / "alt_seq4_hijack.json"
        alt_seq4_led.write_bytes(_build_custom_v4_ledger(
            "iso_r1j_primary_01",
            [
                ("TEST-CAP-J01", "nonce_j01_00000001", "1" * 64, "tx_j1"),
                ("TEST-CAP-J02", "nonce_j02_00000002", "2" * 64, "tx_j2"),
                ("TEST-CAP-J03", "nonce_j03_00000003", "3" * 64, "tx_j3"),
                ("TEST-CAP-J04-ALT", "nonce_j04a_000001", "e" * 64, "tx_j4a"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        ))
        j08_hijack_pending_err = list(_expect_err(
            lambda: htc.append_external_checkpoint_record(alt_seq4_led, cp, isolated_test_mode=True)
        )[:2])

        # ==================================================================
        # SEC-J05: Verified recovery after fault clears (checkpoint via append & explicit helper, ledger via recover)
        # ==================================================================
        rec_seq4_recovered = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        cp_proof_post_j05 = json.loads(htc.durability_proof_path_for(cp).read_text(encoding="utf-8"))
        cp_load_post_j05, _ = htc.load_and_verify_external_checkpoint(cp)
        rl_with_cp = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
        all_4_preserved = all([
            rl_with_cp.is_replayed("TEST-CAP-J01", "x" * 20, "f" * 64),
            rl_with_cp.is_replayed("TEST-CAP-J02", "x" * 20, "f" * 64),
            rl_with_cp.is_replayed("TEST-CAP-J03", "x" * 20, "f" * 64),
            rl_with_cp.is_replayed("TEST-CAP-J04", "x" * 20, "f" * 64),
        ])

        # Recover led2 via recover_replay_ledger_crash_state() + test explicit recover_external_checkpoint_durability()
        rec_led2_j05 = htc.recover_replay_ledger_crash_state(rl2)
        led2_proof_post_j05 = json.loads(htc.durability_proof_path_for(led2).read_text(encoding="utf-8"))
        rec_cp2_clean = htc.append_external_checkpoint_record(led2, cp2, isolated_test_mode=True)
        # Also test explicit recover_external_checkpoint_durability() on a fresh dir_fd fault!
        os.fsync = _dir_only_eio_fsync  # type: ignore[assignment]
        try:
            rl2.record_consumed("TEST-CAP-L2-03", "nonce_l2_00000003", "c" * 64, "apply_patch", orig_pcb_sha, "tx_l2_3")
        except htc.ReplayLedgerError:
            pass
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        htc.recover_replay_ledger_crash_state(rl2)
        os.fsync = _dir_only_eio_fsync  # type: ignore[assignment]
        try:
            _expect_err(lambda: htc.append_external_checkpoint_record(led2, cp2, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        rec_cp2_explicit = htc.recover_external_checkpoint_durability(led2, cp2, isolated_test_mode=True)

        ok_j05 = (
            rec_seq4_recovered["ledger_sequence_number"] == 4
            and cp_proof_post_j05["phase"] == "DURABLY_COMMITTED" and cp_proof_post_j05["dir_fsync_confirmed"] is True
            and cp_load_post_j05["ledger_sequence_number"] == 4
            and all_4_preserved is True
            and rec_led2_j05["status"] == "RECOVERED"
            and rec_led2_j05["resolved"][0]["action"] == "CONFIRMED_PENDING_LEDGER_DIR_FSYNC"
            and led2_proof_post_j05["phase"] == "DURABLY_COMMITTED" and led2_proof_post_j05["dir_fsync_confirmed"] is True
            and rec_cp2_clean["ledger_sequence_number"] == 2
            and rec_cp2_explicit["status"] == "RECOVERED"
            and rec_cp2_explicit["action"] == "CONFIRMED_PENDING_CHECKPOINT_DIR_FSYNC"
            and rec_cp2_explicit["durability_proof"]["dir_fsync_confirmed"] is True
            and rl2.is_replayed("TEST-CAP-L2-01", "x" * 20, "f" * 64)
            and rl2.is_replayed("TEST-CAP-L2-02", "x" * 20, "f" * 64)
            and rl2.is_replayed("TEST-CAP-L2-03", "x" * 20, "f" * 64)
        )
        results.append({
            "test_id": "SEC-J05_VERIFIED_RECOVERY_AFTER_FAULT_CLEARS",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_after_j03, "ledger2": led2_after_j03},
            "after_sha256": {"checkpoint": sha(cp), "ledger2": sha(led2)},
            "ledger_seq": {"primary": 4, "ledger2": 3},
            "target_pcb_byte_delta": 0,
            "actual": {
                "cp_recovered_seq": rec_seq4_recovered["ledger_sequence_number"],
                "cp_proof_post": [cp_proof_post_j05["phase"], cp_proof_post_j05["dir_fsync_confirmed"]],
                "all_4_primary_grants_preserved": all_4_preserved,
                "led2_recovery": [rec_led2_j05["status"], rec_led2_j05["resolved"][0]["action"]],
                "explicit_cp2_recovery": [rec_cp2_explicit["status"], rec_cp2_explicit["action"]],
            },
            "exit_code": 0 if ok_j05 else 1,
            "passed": ok_j05,
            "verdict": "PASS" if ok_j05 else "FAIL",
        })

        # ==================================================================
        # SEC-J06: Legitimate same-seq idempotent no-op after durability confirmed
        # ==================================================================
        cp_pre_j06 = sha(cp)
        cp_lines_j06 = len(cp.read_text(encoding="utf-8").splitlines())
        idem_1 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        idem_2 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        ok_j06 = (
            idem_1 == rec_seq4_recovered and idem_2 == rec_seq4_recovered
            and sha(cp) == cp_pre_j06
            and len(cp.read_text(encoding="utf-8").splitlines()) == cp_lines_j06
        )
        results.append({
            "test_id": "SEC-J06_LEGITIMATE_SAME_SEQ_IDEMPOTENT_NOOP",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_pre_j06},
            "after_sha256": {"checkpoint": sha(cp)},
            "ledger_seq": 4,
            "target_pcb_byte_delta": 0,
            "actual": {"idem_records_equal": (idem_1 == idem_2 == rec_seq4_recovered), "line_count": cp_lines_j06},
            "exit_code": 0 if ok_j06 else 1,
            "passed": ok_j06,
            "verdict": "PASS" if ok_j06 else "FAIL",
        })

        # ==================================================================
        # SEC-J07: Legitimate new-seq monotonic E2E KiCad 9 CLI append (seq=4 -> seq=5) + replay blocked
        # ==================================================================
        a_j07, tb_j07 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "j07_seq5", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-J07-SEQ5", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_j07", preserve_raw_approval_id=True,
        )
        out_j07 = tdp / "out_j07" / "seq5_ok.kicad_pcb"
        rc_j07_apply, rep_j07_apply, _, cmd_j07 = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j07), "--trusted-baseline", str(tb_j07),
             "--out", str(out_j07), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(led), "--replay-checkpoint", str(cp)],
        )
        rec_seq5 = htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rc_j07_rep, rep_j07_rep, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_j07), "--trusted-baseline", str(tb_j07),
             "--out", str(tdp / "out_j07" / "replay_never.kicad_pcb"), "--isolated-test-mode",
             "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(led), "--replay-checkpoint", str(cp)],
        )
        ok_j07 = (
            [rc_j07_apply, rep_j07_apply.get("status")] == [0, "PASS"]
            and rec_seq5["schema_version"] == "1.1.0"
            and rec_seq5["ledger_sequence_number"] == 5
            and rec_seq5["prev_sealed_ledger_sequence_number"] == 4
            and rec_seq5["prev_sealed_ledger_chain_tip_sha256"] == rec_seq4_recovered["ledger_chain_tip_sha256"]
            and [rc_j07_rep, rep_j07_rep.get("failure_code")] == [1, "AUTH_REPLAY_DETECTED"]
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-J07_LEGITIMATE_NEW_SEQ_MONOTONIC_APPEND",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "command": cmd_j07,
            "before_sha256": {"checkpoint": cp_pre_j06, "target_pcb": orig_pcb_sha},
            "after_sha256": {"checkpoint": sha(cp), "target_pcb": sha(target_pcb)},
            "ledger_seq": 5,
            "target_pcb_byte_delta": 0,
            "actual": {
                "e2e_seq5_apply": [rc_j07_apply, rep_j07_apply.get("status")],
                "sealed_seq5": [rec_seq5["schema_version"], rec_seq5["ledger_sequence_number"], rec_seq5["prev_sealed_ledger_sequence_number"]],
                "e2e_replay_blocked": [rc_j07_rep, rep_j07_rep.get("failure_code")],
            },
            "exit_code": 0 if ok_j07 else 1,
            "passed": ok_j07,
            "verdict": "PASS" if ok_j07 else "FAIL",
        })

        # ==================================================================
        # SEC-J08: Conflicting same-seq history (pending + confirmed) & prefix discontinuity rejected
        # ==================================================================
        cp_pre_j08 = sha(cp)
        alt_seq5_led = l_dir / "alt_seq5.json"
        alt_seq5_led.write_bytes(_build_custom_v4_ledger(
            "iso_r1j_primary_01",
            [
                ("TEST-CAP-J01", "nonce_j01_00000001", "1" * 64, "tx_j1"),
                ("TEST-CAP-J02", "nonce_j02_00000002", "2" * 64, "tx_j2"),
                ("TEST-CAP-J03", "nonce_j03_00000003", "3" * 64, "tx_j3"),
                ("TEST-CAP-J04", "nonce_j04_00000004", "4" * 64, "tx_j4"),
                ("TEST-CAP-J05-ALT", "nonce_j05a_000001", "d" * 64, "tx_j5a"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        ))
        j08_same_seq_conf_err = list(_expect_err(lambda: htc.append_external_checkpoint_record(alt_seq5_led, cp, isolated_test_mode=True))[:2])

        disc_seq6_led = l_dir / "disc_seq6.json"
        disc_seq6_led.write_bytes(_build_custom_v4_ledger(
            "iso_r1j_primary_01",
            [
                ("TEST-CAP-J01", "nonce_j01_00000001", "1" * 64, "tx_j1"),
                ("TEST-CAP-J02-REWRITTEN", "nonce_j02r_000001", "c" * 64, "tx_j2r"),
                ("TEST-CAP-J03", "nonce_j03_00000003", "3" * 64, "tx_j3"),
                ("TEST-CAP-J04", "nonce_j04_00000004", "4" * 64, "tx_j4"),
                ("TEST-CAP-J05", "nonce_j05_00000005", "5" * 64, "tx_j5"),
                ("TEST-CAP-J06", "nonce_j06_00000006", "6" * 64, "tx_j6"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        ))
        j08_disc_err = list(_expect_err(lambda: htc.append_external_checkpoint_record(disc_seq6_led, cp, isolated_test_mode=True))[:2])
        ok_j08 = (
            j08_hijack_pending_err == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and j08_same_seq_conf_err == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and j08_disc_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and sha(cp) == cp_pre_j08
        )
        results.append({
            "test_id": "SEC-J08_CONFLICTING_HISTORY_AND_PREFIX_DISCONTINUITY_REJECTED",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "before_sha256": {"checkpoint": cp_pre_j08},
            "after_sha256": {"checkpoint": sha(cp)},
            "ledger_seq": 5,
            "target_pcb_byte_delta": 0,
            "actual": {
                "pending_recovery_hijack_rejected": j08_hijack_pending_err,
                "confirmed_same_seq_conflict_rejected": j08_same_seq_conf_err,
                "new_seq_prefix_discontinuity_rejected": j08_disc_err,
            },
            "exit_code": 0 if ok_j08 else 1,
            "passed": ok_j08,
            "verdict": "PASS" if ok_j08 else "FAIL",
        })

        # ==================================================================
        # SEC-J09: Simulated Crash & Fresh Subprocess Restart (Before & After Recovery)
        # ==================================================================
        j09_post_rc, j09_post = _run_fresh_subprocess_probe(f"""
import json
from pathlib import Path
import halo_trust_core as htc
cp = Path({str(cp)!r})
led = Path({str(led)!r})
latest, _ = htc.load_and_verify_external_checkpoint(cp)
rl = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
print(json.dumps({{
    "cp_seq": latest["ledger_sequence_number"],
    "j01_replayed": rl.is_replayed("TEST-CAP-J01", "x"*20, "f"*64),
    "j04_replayed": rl.is_replayed("TEST-CAP-J04", "x"*20, "f"*64),
    "j07_replayed": rl.is_replayed("TEST-CAP-J07-SEQ5", "x"*20, "f"*64),
}}))
""")
        ok_j09 = (
            j09_pre_cp_rc == 0
            and j09_pre_cp.get("load_cp") == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j09_pre_cp.get("is_replayed") == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j09_pre_cp.get("record_consumed") == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j09_pre_led_rc == 0
            and j09_pre_led.get("validate_led2") == ["REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j09_pre_led.get("seal_unproven_led2") == ["REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED", 3]
            and j09_post_rc == 0
            and j09_post == {"cp_seq": 5, "j01_replayed": True, "j04_replayed": True, "j07_replayed": True}
        )
        results.append({
            "test_id": "SEC-J09_SIMULATED_CRASH_AND_FRESH_SUBPROCESS_RESTART",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART",
            "crash_model": "SIMULATED_CRASH_AND_FRESH_SUBPROCESS_RESTART__NOT_REAL_HARDWARE_POWER_LOSS",
            "ledger_seq": 5,
            "target_pcb_byte_delta": 0,
            "actual": {
                "fresh_restart_before_recovery_cp": j09_pre_cp,
                "fresh_restart_before_recovery_led2": j09_pre_led,
                "fresh_restart_after_recovery": j09_post,
            },
            "exit_code": 0 if ok_j09 else 1,
            "passed": ok_j09,
            "verdict": "PASS" if ok_j09 else "FAIL",
        })

        # ==================================================================
        # SEC-J10: Concurrent Lock Contention During Pending Recovery & Multi-Process Writes
        # ==================================================================
        c10_l_dir = tdp / "j10_conc_led"
        c10_c_dir = tdp / "j10_conc_cp"
        c10_l_dir.mkdir(parents=True)
        c10_c_dir.mkdir(parents=True)
        c10_led = c10_l_dir / "replay_ledger.json"
        c10_cp = c10_c_dir / "ledger_checkpoint.jsonl"
        rl10 = htc.ReplayLedger(c10_led, isolated_test_mode=True)
        rl10.record_consumed("TEST-CAP-C10-01", "nonce_c10_0000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_c10_1")
        htc.append_external_checkpoint_record(c10_led, c10_cp, isolated_test_mode=True)
        rl10.record_consumed("TEST-CAP-C10-02", "nonce_c10_0000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_c10_2")

        # Induce genuine POST_REPLACE_DIR_FSYNC_FAILED on c10_cp at seq=2, then race 4 processes on recovery!
        os.fsync = _dir_only_eio_fsync  # type: ignore[assignment]
        try:
            _expect_err(lambda: htc.append_external_checkpoint_record(c10_led, c10_cp, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        ctx_mp = multiprocessing.get_context("fork")
        with ctx_mp.Pool(4) as pool:
            rec_race = pool.map(_worker_concurrent_recover_and_seal, [(str(c10_led), str(c10_cp))] * 4)
        c10_recs, c10_latest, _ = htc._load_and_verify_external_checkpoint_full(c10_cp)

        # Also race 4 distinct ledger consumes with durability proof tracking!
        c10_dist_led = c10_l_dir / "dist_led.json"
        with ctx_mp.Pool(4) as pool:
            dist_race = pool.map(
                _worker_concurrent_consume,
                [(str(c10_dist_led), f"TEST-CAP-D10-{i}", f"nonce_d10_000000{i}", f"{i}" * 64, orig_pcb_sha) for i in range(1, 5)],
            )
        dist_state = htc.ReplayLedger(c10_dist_led, isolated_test_mode=True).validate_and_load()
        assert dist_state is not None

        ok_j10 = (
            all(ok_w for ok_w, _ in rec_race)
            and len({val for _, val in rec_race}) == 1
            and len(c10_recs) == 2 and c10_latest["ledger_sequence_number"] == 2
            and json.loads(htc.durability_proof_path_for(c10_cp).read_text(encoding="utf-8"))["dir_fsync_confirmed"] is True
            and all(ok_w for ok_w, _ in dist_race)
            and dist_state["sequence_number"] == 4
            and json.loads(htc.durability_proof_path_for(c10_dist_led).read_text(encoding="utf-8"))["dir_fsync_confirmed"] is True
        )
        results.append({
            "test_id": "SEC-J10_CONCURRENT_LOCK_CONTENTION_RECOVERY_AND_SEALING",
            "defect_id": "R1I-EDA-DIRFSYNC-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "ledger_seq": {"conc_cp": 2, "conc_dist": dist_state["sequence_number"]},
            "target_pcb_byte_delta": 0,
            "actual": {
                "mp_4x_recovery_seal_all_ok": all(ok_w for ok_w, _ in rec_race),
                "mp_4x_identical_record": len({val for _, val in rec_race}) == 1,
                "exact_2_checkpoint_lines": len(c10_recs) == 2,
                "mp_4x_distinct_consumes_final_seq": dist_state["sequence_number"],
            },
            "exit_code": 0 if ok_j10 else 1,
            "passed": ok_j10,
            "verdict": "PASS" if ok_j10 else "FAIL",
        })

        # ==================================================================
        # SEC-J11: All 7 CLI Entrypoints Block Unproven CP & Ledger + DEC-09 Templates + Verify-Only Audit
        # ==================================================================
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
            "qa_trust_root_non_prod": qr_tpl.get("schema") == "halo_qa_trust_root_v1" and qr_tpl.get("deployment_status") == "UNDEPLOYED_TEMPLATE",
            "qa_platform_admission": htc.validate_qa_platform_admission_schema_strict(pa_tpl, allow_template_status=True)[0],
            "qa_formal_clearance": htc.validate_qa_formal_clearance_schema_strict(fc_tpl, allow_template_status=True)[0],
        }
        priv_hits: Dict[str, List[str]] = {}
        for rel in htc.GOVERNED_EXECUTOR_MODULE_RELPATHS:
            txt = (EDA_ROOT / rel).read_text(encoding="utf-8")
            bad = [tok for tok in ("Ed25519PrivateKey", ".sign(", "private_bytes") if tok in txt]
            if bad:
                priv_hits[rel] = bad

        ok_j11 = (
            all(v == [3, "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"] for v in ep_cp_unproven.values())
            and all(v == [3, "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED"] for v in ep_led_unproven.values())
            and not out_j11_dir.exists()
            and sha(target_pcb) == orig_pcb_sha
            and sha(target_sch) == orig_sch_sha
            and all(tpl_checks.values())
            and len(priv_hits) == 0
            and htc.ENGINE_VERSION == "3.2.6"
        )
        results.append({
            "test_id": "SEC-J11_ALL_7_CLIS_BLOCK_CONSUMPTION_AND_ZERO_TARGET_WRITE_WHEN_UNPROVEN",
            "defect_id": "R1I-EDA-DIRFSYNC-01 / DEC-09",
            "probe_scope": "END_TO_END_CLI_API_KICAD9",
            "before_sha256": {"target_pcb": orig_pcb_sha, "target_sch": orig_sch_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "target_sch": sha(target_sch)},
            "target_pcb_byte_delta": 0,
            "target_sch_byte_delta": 0,
            "actual": {
                "all_7_clis_unproven_checkpoint": ep_cp_unproven,
                "all_7_clis_unproven_ledger": ep_led_unproven,
                "templates_strict_ok": tpl_checks,
                "runtime_private_key_hits": priv_hits,
            },
            "exit_code": 0 if ok_j11 else 1,
            "passed": ok_j11,
            "verdict": "PASS" if ok_j11 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    r2_zip_p = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    cli_ver = subprocess.check_output([shutil.which("kicad-cli") or "kicad-cli", "--version"], text=True).strip()
    report = {
        "suite": "EDA-03_IC01_R1_J_V326_DirFsyncDurabilityMatrix",
        "task_id": "IC01-R1-J-06",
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
        "real_power_loss_tested": False,
        "crash_verification_boundary": "Tested via fault-injected os.fsync / os.replace and fresh subprocess restarts (simulated crash), NOT physical hardware power-loss cutting.",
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
    (ev_dir / "V326_DIRFSYNC_DURABILITY_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']} | {r['probe_scope']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v326_dirfsync_durability": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
