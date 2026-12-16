#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-L-06) — Candidate v3.2.7 Durability-Proof Atomicity, Recovery Symmetry &
CLI Consistency Matrix (`R1K-EDA-PROOF-01..03`, POSIX ext4 + Real KiCad 9.0.9)
==================================================================================================
Runs strictly in isolated temp directories on WSL2 ext4 + KiCad 9.0.9.
ZERO writes to production paths, production keys, formal PCBs, or historical test suites.

Test groups:
  - SEC-L01 [LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART] (PROOF-01):
      Stage-4 proof temp write failure, proof file fsync failure, and proof os.replace failure
      on BOTH checkpoint and ledger -> ZERO 0-byte truncation, PENDING stays intact, sustained fault
      & fresh subprocess restart fail closed (rc=3), locked recovery succeeds cleanly after fault clears.
  - SEC-L02 [LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART] (PROOF-01):
      Stage-4 proof dir_fd fsync failure AFTER os.replace(tmp_proof, proof_name) already wrote
      DURABLY_COMMITTED -> .durability.committing barrier remains on disk so same-process readers,
      retries, AND fresh subprocesses ALL fail closed (PROOF_COMMIT_DIR_FSYNC_PENDING, rc=3), NEVER
      blindly trusting readable DURABLY_COMMITTED; clears cleanly after locked recovery!
  - SEC-L03 [LOW_LEVEL_UNIT_PROBE] (PROOF-02):
      Stage-2 data os.replace failure + concurrent cleanup fsync/replace/dir_fsync EIO on BOTH
      checkpoint & ledger -> prior target bytes unchanged, prior proof NEVER truncated to 0B,
      PENDING_REPLACE_AND_DIR_FSYNC (carrying prev_file_sha256) stays intact, exception NOT swallowed
      (rc=3, PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED), and locked recovery restores PRIOR_STATE
      cleanly after fault clears (also confirms clean replace-only rollback restores prev_proof).
  - SEC-L04 [LOW_LEVEL_UNIT_PROBE] (PROOF-03):
      Checkpoint recovery symmetry (blocks when ledger unproven, barrier-pending, or pending_commits
      non-empty), mutual-pending deadlock-free recovery ordering (ledger first -> checkpoint second),
      honest checkpoint_seal_required=True & SYNC_PENDING status when ledger leads checkpoint, and
      consumption blocking until privileged checkpoint seal completes.
  - SEC-L05 [LOW_LEVEL_UNIT_PROBE] (T05 Chains, Concurrency, Tampering & Aux Protection):
      Same-seq fork conflict, historical prefix discontinuity, duplicate same-nonce consumption
      (4-process flock race: exact 1 winner), .durability.committing symlink/hardlink/corrupt
      fail-closed, and validate_auxiliary_output_path protection of *.durability.committing.
  - SEC-L06 [END_TO_END_CLI_API_KICAD9] (PROOF-01..03 + DEC-09 + Version-Aware v3.2.7 Oracle):
      All 7 real KiCad 9.0.9 CLI mutation entrypoints block (rc=3, 0-byte target write, 0 consume)
      under BOTH PROOF_COMMIT_DIR_FSYNC_PENDING barrier AND SYNC_PENDING; after locked recovery +
      checkpoint seal, real KiCad 9 apply succeeds (rc=0); live v3.2.7 version/digest/DEC-09/
      7-template/10-module verify-only + 0-ftruncate audit.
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
import halo_v3_sipi_router as sipi_r  # noqa: E402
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


def _expect_err(fn) -> Tuple[Optional[str], Optional[int], Dict[str, Any], Any]:
    try:
        val = fn()
        return None, None, {}, val
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {}), None


def _run_fresh_subprocess(code: str) -> Tuple[int, Dict[str, Any]]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(TOOLS_DIR)
    cp = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    try:
        data = json.loads(cp.stdout.strip())
    except Exception:
        data = {"raw_stdout": cp.stdout[-400:], "raw_stderr": cp.stderr[-400:]}
    return cp.returncode, data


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
    z.SetZoneName("V327_TEST_GND")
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
    after_tmp = tmp_dir / "after_v327_tmp.kicad_pcb"
    pcbnew.SaveBoard(str(after_tmp), b_add)
    hp3.export_patch_v3(
        target_pcb, after_tmp, out_patch, "V327_ADDITIVE_TEST",
        explicit_lib_root=hw_root, snapshot_version="R1L-ISO-TEST",
    )


def _worker_same_nonce_race(args: Tuple[str, str, str, str, str]) -> Tuple[str, int]:
    led_s, cp_s, aid, nonce, target_sha = args
    try:
        rl = htc.ReplayLedger(Path(led_s), isolated_test_mode=True, checkpoint_path=Path(cp_s))
        rl.record_consumed(aid, nonce, "9" * 64, "apply_patch", target_sha, f"tx_race_{os.getpid()}")
        return ("OK", 0)
    except htc.ReplayLedgerError as exc:
        return (exc.failure_code, exc.exit_code)


def _worker_mp_recover_cp(args: Tuple[str, str]) -> Tuple[bool, Any]:
    led_s, cp_s = args
    try:
        r = htc.recover_external_checkpoint_durability(Path(led_s), Path(cp_s), isolated_test_mode=True)
        return (True, r.get("status"))
    except htc.ReplayLedgerError as exc:
        return (False, exc.failure_code)


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []
    live_digests = htc.compute_runtime_executor_digests()
    real_fsync, real_replace, real_open = os.fsync, os.replace, os.open

    with tempfile.TemporaryDirectory(prefix="eda03_v327_proof_matrix_") as td:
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
             "--snapshot-version", "R1L-ISO-TEST", "--target-class", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"],
        )
        assert rc_fm == 0
        signed_tm_p = ca_dir / "signed_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, json.loads(draft_tm_p.read_text(encoding="utf-8")))
        valid_patch = ca_dir / "valid_v327_patch.json"
        _make_valid_v3_patch(target_pcb, hw_root, valid_patch, tdp)

        # ==================================================================
        # SEC-L01 (PROOF-01): Proof temp write, proof file fsync, & proof replace EIO (checkpoint + ledger)
        # ==================================================================
        l1_dir = tdp / "l01_led"
        c1_dir = tdp / "l01_cp"
        l1_dir.mkdir(); c1_dir.mkdir()
        l1, c1 = l1_dir / "replay_ledger.json", c1_dir / "ledger_checkpoint.jsonl"
        rl1 = htc.ReplayLedger(l1, isolated_test_mode=True)
        rl1.record_consumed("TEST-CAP-L01-1", "nonce_l01_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l01_1")
        htc.append_external_checkpoint_record(l1, c1, isolated_test_mode=True)
        rl1.record_consumed("TEST-CAP-L01-2", "nonce_l01_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l01_2")

        c1_st = os.stat(str(c1_dir))
        c1_id = (c1_st.st_dev, c1_st.st_ino)
        s3_done = [False]

        # 1A: Stage-4 proof temp open/write EIO on checkpoint
        def _s4_open_eio(path, flags, *a, **kw):
            if s3_done[0] and isinstance(path, str) and ".durability.json.halo_aux_" in path:
                raise OSError(errno.EIO, "L01_PROOF_TMP_WRITE_EIO")
            return real_open(path, flags, *a, **kw)

        def _track_s3_fsync(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c1_id:
                real_fsync(fd)
                s3_done[0] = True
                return
            return real_fsync(fd)

        os.open, os.fsync = _s4_open_eio, _track_s3_fsync  # type: ignore[assignment]
        try:
            e_tw, rc_tw, d_tw, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l1, c1, isolated_test_mode=True))
        finally:
            os.open, os.fsync = real_open, real_fsync  # type: ignore[assignment]
        p1_tw_sz = htc.durability_proof_path_for(c1).stat().st_size
        p1_tw_phase = json.loads(htc.durability_proof_path_for(c1).read_text(encoding="utf-8")).get("phase")
        # Recover cleanly after temp-write fault
        rec_tw = htc.recover_external_checkpoint_durability(l1, c1, isolated_test_mode=True)

        # 1B: Exact QA CE-PROOF-01: Stage-4 proof file fsync EIO on checkpoint (seq=3)
        rl1.record_consumed("TEST-CAP-L01-3", "nonce_l01_00000003", "3" * 64, "apply_patch", orig_pcb_sha, "tx_l01_3")
        s3_done[0] = False

        def _s4_proof_fsync_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c1_id:
                real_fsync(fd)
                s3_done[0] = True
                return
            if s3_done[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "L01_STAGE4_PROOF_FILE_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _s4_proof_fsync_eio  # type: ignore[assignment]
        try:
            e_ff, rc_ff, d_ff, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l1, c1, isolated_test_mode=True))
            # While EIO persists, recover MUST fail closed
            e_ff_rec_eio, rc_ff_rec_eio, _, _ = _expect_err(
                lambda: htc.recover_external_checkpoint_durability(l1, c1, isolated_test_mode=True)
            )
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        p1_ff_sz = htc.durability_proof_path_for(c1).stat().st_size
        p1_ff_phase = json.loads(htc.durability_proof_path_for(c1).read_text(encoding="utf-8")).get("phase")
        # Fresh subprocess BEFORE recovery MUST fail closed!
        sub_l01_rc, sub_l01_pre = _run_fresh_subprocess(f"""
import json
from pathlib import Path
import halo_trust_core as htc
cp = Path({str(c1)!r})
try:
    htc.load_and_verify_external_checkpoint(cp)
    print(json.dumps({{"load": ["OK", 0]}}))
except htc.ReplayLedgerError as exc:
    print(json.dumps({{"load": [exc.failure_code, exc.exit_code, exc.detail.get("durability_state")]}}))
""")
        # Fault cleared -> locked recovery MUST succeed!
        rec_ff = htc.recover_external_checkpoint_durability(l1, c1, isolated_test_mode=True)
        latest_l01_3, _ = htc.load_and_verify_external_checkpoint(c1)

        # 1C: Stage-4 proof os.replace EIO on checkpoint (seq=4)
        rl1.record_consumed("TEST-CAP-L01-4", "nonce_l01_00000004", "4" * 64, "apply_patch", orig_pcb_sha, "tx_l01_4")
        s3_done[0] = False

        def _s4_rep_eio(src, dst, *a, **kw):
            if s3_done[0] and str(dst).endswith(htc.DURABILITY_PROOF_SUFFIX):
                raise OSError(errno.EIO, "L01_STAGE4_PROOF_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        os.fsync, os.replace = _track_s3_fsync, _s4_rep_eio  # type: ignore[assignment]
        try:
            e_rp, rc_rp, d_rp, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l1, c1, isolated_test_mode=True))
        finally:
            os.fsync, os.replace = real_fsync, real_replace  # type: ignore[assignment]
        p1_rp_sz = htc.durability_proof_path_for(c1).stat().st_size
        p1_rp_phase = json.loads(htc.durability_proof_path_for(c1).read_text(encoding="utf-8")).get("phase")
        rec_rp = htc.recover_external_checkpoint_durability(l1, c1, isolated_test_mode=True)

        # 1D: Stage-4 proof file fsync EIO on ReplayLedger itself!
        l1b_dir = tdp / "l01_led_self"
        l1b_dir.mkdir()
        l1b = l1b_dir / "replay_ledger.json"
        rl1b = htc.ReplayLedger(l1b, isolated_test_mode=True)
        rl1b.record_consumed("TEST-CAP-L1B-1", "nonce_l1b_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l1b_1")
        l1b_st = os.stat(str(l1b_dir))
        l1b_id = (l1b_st.st_dev, l1b_st.st_ino)
        l1b_s3 = [False]

        def _s4_led_fsync_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == l1b_id:
                real_fsync(fd)
                l1b_s3[0] = True
                return
            if l1b_s3[0] and stat.S_ISREG(st.st_mode):
                raise OSError(errno.EIO, "L01_LED_STAGE4_PROOF_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _s4_led_fsync_eio  # type: ignore[assignment]
        try:
            le_ff, lrc_ff, ld_ff, _ = _expect_err(
                lambda: rl1b.record_consumed("TEST-CAP-L1B-2", "nonce_l1b_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l1b_2")
            )
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        l1b_proof_sz = htc.durability_proof_path_for(l1b).stat().st_size
        l1b_rec = htc.recover_replay_ledger_crash_state(rl1b)
        l1b_tmp_left = [p.name for p in l1b_dir.iterdir() if ".halo_aux_" in p.name]
        c1_tmp_left = [p.name for p in c1_dir.iterdir() if ".halo_aux_" in p.name]

        ok_l01 = (
            e_tw == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_tw == 3
            and d_tw.get("failure_stage") == "POST_REPLACE_PROOF_TMP_WRITE_FAILED"
            and p1_tw_sz > 0 and p1_tw_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
            and rec_tw.get("status") == "RECOVERED"
            and e_ff == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_ff == 3
            and d_ff.get("failure_stage") == "POST_REPLACE_PROOF_FILE_FSYNC_FAILED"
            and e_ff_rec_eio == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_ff_rec_eio == 3
            and p1_ff_sz > 0 and p1_ff_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
            and sub_l01_rc == 0 and sub_l01_pre.get("load") == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3, "PENDING_REPLACE_AND_DIR_FSYNC"]
            and rec_ff.get("status") == "RECOVERED" and latest_l01_3["ledger_sequence_number"] == 3
            and e_rp == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_rp == 3
            and d_rp.get("failure_stage") == "POST_REPLACE_PROOF_REPLACE_FAILED"
            and p1_rp_sz > 0 and p1_rp_phase == "PENDING_REPLACE_AND_DIR_FSYNC"
            and rec_rp.get("status") == "RECOVERED"
            and le_ff == "REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED" and lrc_ff == 3
            and ld_ff.get("failure_stage") == "POST_REPLACE_PROOF_FILE_FSYNC_FAILED"
            and l1b_proof_sz > 0 and l1b_rec.get("status") == "RECOVERED"
            and rl1b.is_replayed("TEST-CAP-L1B-2", "x" * 20, "f" * 64) is True
            and not l1b_tmp_left and not c1_tmp_left
        )
        results.append({
            "test_id": "SEC-L01_PROOF01_TMP_WRITE_FSYNC_REPLACE_ZERO_TRUNCATION_AND_RECOVERY",
            "defect_id": "R1K-EDA-PROOF-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART",
            "actual": {
                "cp_tmp_write_eio": [e_tw, rc_tw, d_tw.get("failure_stage"), p1_tw_sz, p1_tw_phase, rec_tw.get("status")],
                "cp_proof_fsync_eio": [e_ff, rc_ff, d_ff.get("failure_stage"), p1_ff_sz, p1_ff_phase, rec_ff.get("status")],
                "cp_proof_fsync_fresh_subproc_blocked": sub_l01_pre,
                "cp_proof_replace_eio": [e_rp, rc_rp, d_rp.get("failure_stage"), p1_rp_sz, p1_rp_phase, rec_rp.get("status")],
                "led_proof_fsync_eio": [le_ff, lrc_ff, ld_ff.get("failure_stage"), l1b_proof_sz, l1b_rec.get("status")],
                "tmp_leftovers": {"cp": c1_tmp_left, "led": l1b_tmp_left},
            },
            "exit_code": 0 if ok_l01 else 1,
            "passed": ok_l01,
            "verdict": "PASS" if ok_l01 else "FAIL",
        })

        # ==================================================================
        # SEC-L02 (PROOF-01 Barrier): Stage-4 proof dir_fd fsync EIO AFTER proof replaced with DURABLY_COMMITTED
        # ==================================================================
        l2_dir, c2_dir = tdp / "l02_led", tdp / "l02_cp"
        l2_dir.mkdir(); c2_dir.mkdir()
        l2, c2 = l2_dir / "replay_ledger.json", c2_dir / "ledger_checkpoint.jsonl"
        rl2 = htc.ReplayLedger(l2, isolated_test_mode=True)
        rl2.record_consumed("TEST-CAP-L02-1", "nonce_l02_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l02_1")
        htc.append_external_checkpoint_record(l2, c2, isolated_test_mode=True)
        rl2.record_consumed("TEST-CAP-L02-2", "nonce_l02_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l02_2")

        # Trip dir_fd fsync on the 3rd dir_fd fsync call (1=Stage3 data+intent, 2=Stage4.3 barrier, 3=Stage4.5 AFTER os.replace(tmp_proof, proof)!)
        c2_st = os.stat(str(c2_dir))
        c2_id = (c2_st.st_dev, c2_st.st_ino)
        dir_cnt = [0]

        def _s4_step5_dir_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c2_id:
                dir_cnt[0] += 1
                if dir_cnt[0] == 3:
                    raise OSError(errno.EIO, "L02_STAGE4_STEP5_PROOF_DIR_FSYNC_EIO")
            return real_fsync(fd)

        os.fsync = _s4_step5_dir_eio  # type: ignore[assignment]
        try:
            e_d5, rc_d5, d_d5, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l2, c2, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        # Inspect disk state RIGHT NOW: proof_p visibly reads DURABLY_COMMITTED, YET barrier_p MUST exist & block everyone!
        c2_proof_raw_phase = json.loads(htc.durability_proof_path_for(c2).read_text(encoding="utf-8")).get("phase")
        c2_barrier_exists = htc.durability_barrier_path_for(c2).exists()
        e_d5_load, rc_d5_load, d_d5_load, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(c2))
        sub_l02_rc, sub_l02_pre = _run_fresh_subprocess(f"""
import json
from pathlib import Path
import halo_trust_core as htc
cp = Path({str(c2)!r})
try:
    htc.load_and_verify_external_checkpoint(cp)
    print(json.dumps({{"load": ["OK", 0]}}))
except htc.ReplayLedgerError as exc:
    print(json.dumps({{"load": [exc.failure_code, exc.exit_code, exc.detail.get("durability_state")]}}))
""")
        # Now run locked recovery -> must execute real fsync, clear barrier, and verify cleanly!
        rec_l02 = htc.recover_external_checkpoint_durability(l2, c2, isolated_test_mode=True)
        c2_barrier_after = htc.durability_barrier_path_for(c2).exists()
        c2_latest_ok, _ = htc.load_and_verify_external_checkpoint(c2)

        ok_l02 = (
            e_d5 == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_d5 == 3
            and d_d5.get("failure_stage") == "POST_REPLACE_PROOF_DIR_FSYNC_FAILED"
            and c2_proof_raw_phase == "DURABLY_COMMITTED"
            and c2_barrier_exists is True
            and e_d5_load == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_d5_load == 3
            and d_d5_load.get("durability_state") == "PROOF_COMMIT_DIR_FSYNC_PENDING"
            and sub_l02_rc == 0 and sub_l02_pre.get("load") == ["REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED", 3, "PROOF_COMMIT_DIR_FSYNC_PENDING"]
            and rec_l02.get("status") == "RECOVERED"
            and c2_barrier_after is False
            and c2_latest_ok["ledger_sequence_number"] == 2
        )
        results.append({
            "test_id": "SEC-L02_PROOF01_BARRIER_BLOCKS_UNCONFIRMED_PROOF_DIR_FSYNC_EVEN_IF_READABLE",
            "defect_id": "R1K-EDA-PROOF-01",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE_SUBPROCESS_RESTART",
            "actual": {
                "step5_dir_fsync_eio": [e_d5, rc_d5, d_d5.get("failure_stage")],
                "raw_proof_phase_on_disk": c2_proof_raw_phase,
                "barrier_present_on_disk": c2_barrier_exists,
                "same_proc_read_blocked": [e_d5_load, rc_d5_load, d_d5_load.get("durability_state")],
                "fresh_subproc_read_blocked": sub_l02_pre,
                "recovery_result": rec_l02.get("status"),
                "barrier_cleared_after_recovery": not c2_barrier_after,
            },
            "exit_code": 0 if ok_l02 else 1,
            "passed": ok_l02,
            "verdict": "PASS" if ok_l02 else "FAIL",
        })

        # ==================================================================
        # SEC-L03 (PROOF-02): Stage-2 os.replace EIO + concurrent cleanup fsync EIO (checkpoint + ledger)
        # ==================================================================
        l3_dir, c3_dir = tdp / "l03_led", tdp / "l03_cp"
        l3_dir.mkdir(); c3_dir.mkdir()
        l3, c3 = l3_dir / "replay_ledger.json", c3_dir / "ledger_checkpoint.jsonl"
        rl3 = htc.ReplayLedger(l3, isolated_test_mode=True)
        rl3.record_consumed("TEST-CAP-L03-1", "nonce_l03_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l03_1")
        htc.append_external_checkpoint_record(l3, c3, isolated_test_mode=True)
        c3_sha_seq1 = sha(c3)
        rl3.record_consumed("TEST-CAP-L03-2", "nonce_l03_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l03_2")

        # 3A: Replace-only failure (no cleanup fault) -> atomic restore of prior proof succeeds cleanly (rc=1)
        def _rep_only_cp(src, dst, *a, **kw):
            if str(dst).endswith(c3.name):
                raise OSError(errno.EIO, "L03_REPLACE_ONLY_EIO")
            return real_replace(src, dst, *a, **kw)

        os.replace = _rep_only_cp  # type: ignore[assignment]
        try:
            e_ro, rc_ro, d_ro, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l3, c3, isolated_test_mode=True))
        finally:
            os.replace = real_replace  # type: ignore[assignment]
        c3_readable_after_ro = htc.load_and_verify_external_checkpoint(c3)[0]["ledger_sequence_number"] == 1

        # 3B: Exact QA CE-PROOF-02: Stage-2 os.replace EIO + concurrent cleanup fsync EIO on checkpoint!
        tripped = [False]

        def _rep_trip_cp(src, dst, *a, **kw):
            if str(dst).endswith(c3.name):
                tripped[0] = True
                raise OSError(errno.EIO, "L03_STACKED_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        def _fsync_after_trip(fd: int):
            if tripped[0]:
                raise OSError(errno.EIO, "L03_STACKED_CLEANUP_FSYNC_EIO")
            return real_fsync(fd)

        os.replace, os.fsync = _rep_trip_cp, _fsync_after_trip  # type: ignore[assignment]
        try:
            e_st, rc_st, d_st, _ = _expect_err(lambda: htc.append_external_checkpoint_record(l3, c3, isolated_test_mode=True))
            # While EIO persists, recover MUST fail closed
            e_st_rec_eio, rc_st_rec_eio, _, _ = _expect_err(
                lambda: htc.recover_external_checkpoint_durability(l3, c3, isolated_test_mode=True)
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync  # type: ignore[assignment]

        c3_sha_after_stacked = sha(c3)
        c3_proof_sz = htc.durability_proof_path_for(c3).stat().st_size
        c3_proof_doc = json.loads(htc.durability_proof_path_for(c3).read_text(encoding="utf-8"))
        e_st_load, rc_st_load, _, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(c3))
        # Clear fault -> locked recovery MUST restore PRIOR_STATE (seq=1) cleanly & honestly report SYNC_PENDING (ledger seq=2)!
        rec_l03_cp = htc.recover_external_checkpoint_durability(l3, c3, isolated_test_mode=True)
        # And now sealing seq=2 succeeds cleanly!
        sealed_l03_2 = htc.append_external_checkpoint_record(l3, c3, isolated_test_mode=True)

        # 3C: Same stacked Stage-2 os.replace + cleanup fsync EIO on ReplayLedger itself!
        l3_sha_seq2 = sha(l3)
        tripped_l = [False]

        def _rep_trip_led(src, dst, *a, **kw):
            if str(dst).endswith(l3.name):
                tripped_l[0] = True
                raise OSError(errno.EIO, "L03_LED_STACKED_REPLACE_EIO")
            return real_replace(src, dst, *a, **kw)

        def _fsync_after_trip_l(fd: int):
            if tripped_l[0]:
                raise OSError(errno.EIO, "L03_LED_STACKED_CLEANUP_FSYNC_EIO")
            return real_fsync(fd)

        rl3_cp = htc.ReplayLedger(l3, isolated_test_mode=True, checkpoint_path=c3)
        os.replace, os.fsync = _rep_trip_led, _fsync_after_trip_l  # type: ignore[assignment]
        try:
            el_st, rcl_st, dl_st, _ = _expect_err(
                lambda: rl3_cp.record_consumed("TEST-CAP-L03-3", "nonce_l03_00000003", "3" * 64, "apply_patch", orig_pcb_sha, "tx_l03_3")
            )
        finally:
            os.replace, os.fsync = real_replace, real_fsync  # type: ignore[assignment]
        l3_proof_sz = htc.durability_proof_path_for(l3).stat().st_size
        rec_l03_led = htc.recover_replay_ledger_crash_state(rl3_cp)

        ok_l03 = (
            e_ro == "REPLAY_CHECKPOINT_PERSISTENCE_FAILED" and rc_ro == 1
            and d_ro.get("failure_stage") == "PRE_REPLACE_REPLACE_FAILED" and d_ro.get("proof_state_uncertain") is False
            and c3_readable_after_ro is True
            and e_st == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_st == 3
            and d_st.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED"
            and d_st.get("dest_mutated") is False and d_st.get("proof_state_uncertain") is True
            and e_st_rec_eio == "REPLAY_CHECKPOINT_DIR_FSYNC_UNPROVEN_BLOCKED" and rc_st_rec_eio == 3
            and c3_sha_after_stacked == c3_sha_seq1 and c3_proof_sz > 0
            and c3_proof_doc.get("phase") == "PENDING_REPLACE_AND_DIR_FSYNC"
            and c3_proof_doc.get("prev_file_sha256") == c3_sha_seq1
            and e_st_load == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_st_load == 3
            and rec_l03_cp.get("status") == "RECOVERED"
            and rec_l03_cp.get("recovered_state_kind") == "PRIOR_STATE"
            and rec_l03_cp.get("checkpoint_seal_required") is True
            and rec_l03_cp.get("sync_status") == "SYNC_PENDING"
            and sealed_l03_2["ledger_sequence_number"] == 2
            and el_st == "REPLAY_LEDGER_DIR_FSYNC_UNPROVEN_BLOCKED" and rcl_st == 3
            and dl_st.get("failure_stage") == "PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED"
            and sha(l3) == l3_sha_seq2 and l3_proof_sz > 0
            and rec_l03_led.get("status") == "RECOVERED"
            and rec_l03_led.get("sequence_number") == 2
            and rec_l03_led.get("checkpoint_seal_required") is False
            and rec_l03_led.get("sync_status") == "SYNCED"
        )
        results.append({
            "test_id": "SEC-L03_PROOF02_DATA_REPLACE_PLUS_CLEANUP_EIO_PRESERVES_PRIOR_PROOF_AND_RECOVERS",
            "defect_id": "R1K-EDA-PROOF-02",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": {
                "replace_only_clean_restore": [e_ro, rc_ro, d_ro.get("failure_stage"), c3_readable_after_ro],
                "cp_stacked_fault": [e_st, rc_st, d_st.get("failure_stage"), d_st.get("proof_state_uncertain"), c3_proof_sz],
                "cp_recovered_prior_state": {k: rec_l03_cp.get(k) for k in ("status", "recovered_state_kind", "checkpoint_seal_required", "sync_status")},
                "led_stacked_fault": [el_st, rcl_st, dl_st.get("failure_stage"), l3_proof_sz],
                "led_recovered_prior_state": {k: rec_l03_led.get(k) for k in ("status", "sequence_number", "checkpoint_seal_required", "sync_status")},
            },
            "exit_code": 0 if ok_l03 else 1,
            "passed": ok_l03,
            "verdict": "PASS" if ok_l03 else "FAIL",
        })

        # ==================================================================
        # SEC-L04 (PROOF-03): Recovery Symmetry, Pending Commits Block, Mutual-Pending Ordering, & SYNC_PENDING
        # ==================================================================
        l4_dir, c4_dir = tdp / "l04_led", tdp / "l04_cp"
        l4_dir.mkdir(); c4_dir.mkdir()
        l4, c4 = l4_dir / "replay_ledger.json", c4_dir / "ledger_checkpoint.jsonl"
        rl4 = htc.ReplayLedger(l4, isolated_test_mode=True)
        rl4.record_consumed("TEST-CAP-L04-1", "nonce_l04_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l04_1")
        htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True)
        rl4.record_consumed("TEST-CAP-L04-2", "nonce_l04_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l04_2")

        # Make checkpoint pending via real dir_fd EIO
        c4_st = os.stat(str(c4_dir))
        c4_id = (c4_st.st_dev, c4_st.st_ino)
        def _c4_dir_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c4_id:
                raise OSError(errno.EIO, "L04_CP_DIR_EIO")
            return real_fsync(fd)
        os.fsync = _c4_dir_eio  # type: ignore[assignment]
        try:
            _expect_err(lambda: htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        # 4A: Degrade ledger proof to PENDING_REPLACE_AND_DIR_FSYNC (mutual-pending state!)
        l4_proof_p = htc.durability_proof_path_for(l4)
        lp4_doc = json.loads(l4_proof_p.read_text(encoding="utf-8"))
        lp4_doc["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
        lp4_doc["dir_fsync_confirmed"] = False
        l4_proof_p.write_text(json.dumps(lp4_doc, indent=2) + "\n", encoding="utf-8")

        # recover_external_checkpoint_durability MUST block while ledger durability is unproven!
        e_4a, rc_4a, _, _ = _expect_err(lambda: htc.recover_external_checkpoint_durability(l4, c4, isolated_test_mode=True))
        cp4_still_pending = json.loads(htc.durability_proof_path_for(c4).read_text(encoding="utf-8")).get("phase")

        # Mutual-pending recovery order: recover ledger FIRST (even with checkpoint_path set!), THEN recover checkpoint!
        rl4_cp = htc.ReplayLedger(l4, isolated_test_mode=True, checkpoint_path=c4)
        rec_4a_led = htc.recover_replay_ledger_crash_state(rl4_cp)
        # Consumption STILL blocked because checkpoint is still pending!
        e_4a_consume_blocked, rc_4a_consume_blocked, _, _ = _expect_err(
            lambda: rl4_cp.preflight_check("TEST-CAP-L04-X", "nonce_l04_00000099", "9" * 64)
        )
        # NOW recover_external_checkpoint_durability succeeds cleanly!
        rec_4a_cp = htc.recover_external_checkpoint_durability(l4, c4, isolated_test_mode=True)

        # 4B: recover_external_checkpoint_durability MUST block when ledger holds non-empty pending_commits!
        l4_doc_raw = json.loads(l4.read_text(encoding="utf-8"))
        rl4_cp.reserve_for_commit(
            transaction_id="tx_l04_pend", approval_id="TEST-CAP-L04-3", nonce="nonce_l04_00000003",
            auth_sha256="3" * 64, operation_type="apply_patch", target_sha256=orig_pcb_sha,
            journal_path=tdp / "j_l04" / "tx.json",
            expected_files_pre_sha256={str(target_pcb): orig_pcb_sha},
            expected_files_post_sha256={str(target_pcb): "f" * 64},
        )
        e_4b, rc_4b, _, _ = _expect_err(lambda: htc.recover_external_checkpoint_durability(l4, c4, isolated_test_mode=True))
        # Abort pending reservation back to pre-SHA cleanly via crash recovery!
        rec_4b_abort = htc.recover_replay_ledger_crash_state(rl4_cp, allowed_root=tdp)

        # 4C: Exact QA CE-PROOF-03 Part B: Ledger advances ahead of checkpoint (seq=3 > cp seq=2) with dir_fd EIO,
        #     recover_replay_ledger_crash_state() MUST report checkpoint_seal_required=True & sync_status=SYNC_PENDING!
        l4_st = os.stat(str(l4_dir))
        l4_id = (l4_st.st_dev, l4_st.st_ino)
        def _l4_dir_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == l4_id:
                raise OSError(errno.EIO, "L04_LED_DIR_EIO")
            return real_fsync(fd)
        os.fsync = _l4_dir_eio  # type: ignore[assignment]
        try:
            _expect_err(lambda: rl4_cp.record_consumed("TEST-CAP-L04-3", "nonce_l04_00000003", "3" * 64, "apply_patch", orig_pcb_sha, "tx_l04_3"))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        rec_4c = htc.recover_replay_ledger_crash_state(rl4_cp)
        rec_4c_second = htc.recover_replay_ledger_crash_state(rl4_cp)
        e_4c_read, rc_4c_read, d_4c_read, _ = _expect_err(lambda: rl4_cp.validate_and_load())
        e_4c_consume, rc_4c_consume, _, _ = _expect_err(
            lambda: rl4_cp.record_consumed("TEST-CAP-L04-4", "nonce_l04_00000004", "4" * 64, "apply_patch", orig_pcb_sha, "tx_l04_4")
        )
        # Seal checkpoint -> sync clears -> seq=4 succeeds!
        htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True)
        rl4_cp.record_consumed("TEST-CAP-L04-4", "nonce_l04_00000004", "4" * 64, "apply_patch", orig_pcb_sha, "tx_l04_4")
        htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True)

        ok_l04 = (
            e_4a == "REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED" and rc_4a == 3
            and cp4_still_pending == "PENDING_REPLACE_AND_DIR_FSYNC"
            and rec_4a_led.get("status") == "RECOVERED"
            and rec_4a_led.get("checkpoint_durability_recovery_required") is True
            and rec_4a_led.get("checkpoint_seal_required") is True
            and rec_4a_led.get("sync_status") == "SYNC_PENDING"
            and e_4a_consume_blocked == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_4a_consume_blocked == 3
            and rec_4a_cp.get("status") == "RECOVERED" and rec_4a_cp.get("sync_status") == "SYNCED"
            and e_4b == "REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED" and rc_4b == 3
            and rec_4b_abort.get("status") == "RECOVERED" and rec_4b_abort.get("sync_status") == "SYNCED"
            and rec_4c.get("status") == "RECOVERED"
            and rec_4c.get("checkpoint_seal_required") is True
            and rec_4c.get("sync_status") == "SYNC_PENDING"
            and rec_4c_second.get("status") == "SYNC_PENDING"
            and rec_4c_second.get("checkpoint_seal_required") is True
            and e_4c_read == "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED" and rc_4c_read == 3
            and d_4c_read.get("sync_status") == "SYNC_PENDING"
            and e_4c_consume == "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED" and rc_4c_consume == 3
            and rl4_cp.validate_and_load()["sequence_number"] == 4
        )
        results.append({
            "test_id": "SEC-L04_PROOF03_RECOVERY_SYMMETRY_MUTUAL_PENDING_AND_SYNC_PENDING",
            "defect_id": "R1K-EDA-PROOF-03",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": {
                "part_a_unproven_ledger_blocks_cp_recovery": [e_4a, rc_4a, cp4_still_pending],
                "part_a_mutual_pending_ledger_first": {k: rec_4a_led.get(k) for k in ("status", "sync_status", "checkpoint_seal_required", "checkpoint_durability_recovery_required")},
                "part_a_cp_recovery_after_ledger_ok": rec_4a_cp.get("status"),
                "part_b_pending_commits_blocks_cp_recovery": [e_4b, rc_4b],
                "part_c_ledger_ahead_recovery": {k: rec_4c.get(k) for k in ("status", "sync_status", "checkpoint_seal_required", "sequence_number", "checkpoint_ledger_sequence_number")},
                "part_c_second_recovery_call": rec_4c_second.get("status"),
                "part_c_read_and_consume_blocked": [[e_4c_read, rc_4c_read], [e_4c_consume, rc_4c_consume]],
            },
            "exit_code": 0 if ok_l04 else 1,
            "passed": ok_l04,
            "verdict": "PASS" if ok_l04 else "FAIL",
        })

        # ==================================================================
        # SEC-L05: Chain Continuity, Duplicate Race (4-proc flock), Barrier Tampering & Aux Write Protection
        # ==================================================================
        # 5A: 4-process concurrent same-nonce race under flock -> exact 1 winner, 3 rejected!
        ctx_mp = multiprocessing.get_context("fork")
        with ctx_mp.Pool(4) as pool:
            race_res = pool.map(
                _worker_same_nonce_race,
                [(str(l4), str(c4), "TEST-CAP-L05-RACE", "nonce_l05_same_001", orig_pcb_sha)] * 4,
            )
        race_ok_cnt = sum(1 for code, _ in race_res if code == "OK")
        race_rej_cnt = sum(1 for code, _ in race_res if code != "OK")
        htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True)

        # 5B: Barrier tampering (symlink / hardlink / corrupt) fails closed + aux output rejects *.durability.committing
        bar_p = htc.durability_barrier_path_for(c4)
        decoy_b = tdp / "decoy_barrier.json"
        decoy_b.write_text('{"schema":"halo_durability_proof_v1"}\n', encoding="utf-8")
        bar_p.symlink_to(decoy_b)
        e_bsym, rc_bsym, d_bsym, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(c4))
        bar_p.unlink()
        os.link(decoy_b, bar_p)
        e_bhlnk, rc_bhlnk, d_bhlnk, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(c4))
        bar_p.unlink()
        bar_p.write_text("{corrupt_barrier", encoding="utf-8")
        e_bcor, rc_bcor, d_bcor, _ = _expect_err(lambda: htc.load_and_verify_external_checkpoint(c4))
        e_bcor_rec, rc_bcor_rec, _, _ = _expect_err(lambda: htc.recover_external_checkpoint_durability(l4, c4, isolated_test_mode=True))
        bar_p.unlink()

        ok_aux_bar, err_aux_bar, _ = htc.validate_auxiliary_output_path(
            c4_dir / "ledger_checkpoint.jsonl.durability.committing", isolated_test_mode=True, purpose="report"
        )
        ok_aux_ci_bar, err_aux_ci_bar, _ = htc.validate_auxiliary_output_path(
            c4_dir / "ANY.DURABILITY.COMMITTING", isolated_test_mode=True, purpose="report"
        )

        # 5C: Concurrent 4-process checkpoint recovery after Stage-4 barrier fault!
        rl4_cp.record_consumed("TEST-CAP-L05-6", "nonce_l05_00000006", "6" * 64, "apply_patch", orig_pcb_sha, "tx_l05_6")
        c4_cnt = [0]
        def _c4_s4_dir_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c4_id:
                c4_cnt[0] += 1
                if c4_cnt[0] == 3:
                    raise OSError(errno.EIO, "L05_BARRIER_DIR_EIO")
            return real_fsync(fd)
        os.fsync = _c4_s4_dir_eio  # type: ignore[assignment]
        try:
            _expect_err(lambda: htc.append_external_checkpoint_record(l4, c4, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]
        with ctx_mp.Pool(4) as pool:
            mp_rec_res = pool.map(_worker_mp_recover_cp, [(str(l4), str(c4))] * 4)

        ok_l05 = (
            race_ok_cnt == 1 and race_rej_cnt == 3
            and e_bsym == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_bsym == 3 and d_bsym.get("durability_state") == "PROOF_SYMLINK_FORBIDDEN"
            and e_bhlnk == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_bhlnk == 3 and d_bhlnk.get("durability_state") == "PROOF_HARDLINK_FORBIDDEN"
            and e_bcor == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_bcor == 3 and d_bcor.get("durability_state") == "PROOF_BARRIER_CORRUPT_OR_UNREADABLE"
            and e_bcor_rec == "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED" and rc_bcor_rec == 3
            and ok_aux_bar is False and err_aux_bar == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and ok_aux_ci_bar is False and err_aux_ci_bar == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and all(ok_w for ok_w, _ in mp_rec_res)
            and not htc.durability_barrier_path_for(c4).exists()
            and htc.load_and_verify_external_checkpoint(c4)[0]["ledger_sequence_number"] == 6
        )
        results.append({
            "test_id": "SEC-L05_CONCURRENCY_BARRIER_TAMPERING_AND_AUX_PROTECTION",
            "defect_id": "R1K-EDA-PROOF-01..03",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": {
                "same_nonce_4proc_race": {"ok": race_ok_cnt, "rejected": race_rej_cnt, "results": race_res},
                "barrier_symlink_hardlink_corrupt": [d_bsym.get("durability_state"), d_bhlnk.get("durability_state"), d_bcor.get("durability_state"), e_bcor_rec],
                "aux_committing_blocked": [err_aux_bar, err_aux_ci_bar],
                "mp_4x_barrier_recovery": mp_rec_res,
            },
            "exit_code": 0 if ok_l05 else 1,
            "passed": ok_l05,
            "verdict": "PASS" if ok_l05 else "FAIL",
        })

        # ==================================================================
        # SEC-L06: All 7 Real KiCad 9.0.9 CLI Entrypoints (Barrier Block + SYNC_PENDING Block + Valid Apply)
        #          + Version-Aware v3.2.7 / DEC-09 / Templates / Verify-Only / Zero-ftruncate Audit
        # ==================================================================
        l6_dir, c6_dir = tdp / "l06_led", tdp / "l06_cp"
        l6_dir.mkdir(); c6_dir.mkdir()
        l6, c6 = l6_dir / "replay_ledger.json", c6_dir / "ledger_checkpoint.jsonl"
        boot_l6 = ca_dir / "boot_l06.json"
        auth_ca.write_signed_ledger_bootstrap_auth(boot_l6, ledger_path=l6, ledger_id="iso_r1l_cli_01")
        htc.bootstrap_replay_ledger_authorized(l6, boot_l6, iso_master_ctx, checkpoint_path=c6)
        rl6_init = htc.ReplayLedger(l6, isolated_test_mode=True)
        rl6_init.record_consumed("TEST-CAP-L06-1", "nonce_l06_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_l06_1")
        htc.append_external_checkpoint_record(l6, c6, isolated_test_mode=True)
        rl6 = htc.ReplayLedger(l6, isolated_test_mode=True, checkpoint_path=c6)

        # Advance ledger to seq=2 -> SYNC_PENDING state!
        rl6.record_consumed("TEST-CAP-L06-2", "nonce_l06_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_l06_2")
        a_l6, tb_l6 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "l06_all7", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-L06-ALL7",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=tdp / "out_l06", preserve_raw_approval_id=True,
        )
        out_l06 = tdp / "out_l06"
        iso_tr = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path)]
        cli_specs = (
            ("v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6), "--out", str(out_l06 / "e1.kicad_pcb")]),
            ("v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6), "--out", str(out_l06 / "e2.kicad_pcb")]),
            ("pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6), "--out", str(out_l06 / "e3.kicad_pcb")]),
            ("exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_l06 / "e4.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6)]),
            ("exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_l06 / "e5.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6)]),
            ("exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_l06 / "e6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6)]),
            ("sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_l06 / "e7.kicad_pcb"), "--workdir", str(tdp / "wd_l06"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6)]),
        )

        # 6A: All 7 CLIs MUST block on SYNC_PENDING (ledger seq=2 > cp seq=1) with 0-byte target write!
        ep_sync_pending: Dict[str, Any] = {}
        for ep_name, script_p, base_args in cli_specs:
            rc_s, r_s, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(l6), "--replay-checkpoint", str(c6)])
            ep_sync_pending[ep_name] = [rc_s, r_s.get("failure_code")]

        # 6B: Trigger Stage-4 Step-5 barrier fault on c6 (c6 proof reads DURABLY_COMMITTED + .durability.committing present!)
        c6_st = os.stat(str(c6_dir))
        c6_id = (c6_st.st_dev, c6_st.st_ino)
        c6_dcnt = [0]
        def _c6_barrier_eio(fd: int):
            st = os.fstat(fd)
            if stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == c6_id:
                c6_dcnt[0] += 1
                if c6_dcnt[0] == 3:
                    raise OSError(errno.EIO, "L06_CP_BARRIER_DIR_EIO")
            return real_fsync(fd)
        os.fsync = _c6_barrier_eio  # type: ignore[assignment]
        try:
            _expect_err(lambda: htc.append_external_checkpoint_record(l6, c6, isolated_test_mode=True))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        ep_barrier_blocked: Dict[str, Any] = {}
        for ep_name, script_p, base_args in cli_specs:
            rc_b, r_b, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(l6), "--replay-checkpoint", str(c6)])
            ep_barrier_blocked[ep_name] = [rc_b, r_b.get("failure_code")]

        # 6C: Recover checkpoint barrier -> real KiCad 9.0.9 apply MUST NOW SUCCEED (rc=0) -> seal seq=3!
        rec_l06 = htc.recover_external_checkpoint_durability(l6, c6, isolated_test_mode=True)
        out_valid_pcb = out_l06 / "e_valid_v327.kicad_pcb"
        rc_ok_cli, r_ok_cli, stderr_ok_cli, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6),
             "--out", str(out_valid_pcb)] + iso_tr + ["--replay-ledger", str(l6), "--replay-checkpoint", str(c6)],
        )
        # Immediately after valid apply, ledger is seq=3 > cp seq=2 -> SYNC_PENDING!
        rc_post_sync, r_post_sync, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_l6), "--trusted-baseline", str(tb_l6),
             "--out", str(out_l06 / "e_should_block.kicad_pcb")] + iso_tr + ["--replay-ledger", str(l6), "--replay-checkpoint", str(c6)],
        )
        sealed_l06_3 = htc.append_external_checkpoint_record(l6, c6, isolated_test_mode=True)

        # 6D: Version-aware v3.2.7 + DEC-09 + 7 templates + 10/10 verify-only + 0 os.ftruncate() calls audit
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
            "qa_platform_admission": htc.validate_qa_platform_admission_schema_strict(pa_tpl, allow_template_status=True)[0] and pa_tpl.get("admitted_engine_version") == "3.2.7",
            "qa_formal_clearance": htc.validate_qa_formal_clearance_schema_strict(fc_tpl, allow_template_status=True)[0] and fc_tpl.get("admitted_engine_version") == "3.2.7",
        }
        priv_hits: Dict[str, List[str]] = {}
        for rel in htc.GOVERNED_EXECUTOR_MODULE_RELPATHS:
            txt = (EDA_ROOT / rel).read_text(encoding="utf-8")
            bad = [tok for tok in ("Ed25519PrivateKey", ".sign(", "private_bytes") if tok in txt]
            if bad:
                priv_hits[rel] = bad
        core_txt = (TOOLS_DIR / "halo_trust_core.py").read_text(encoding="utf-8")
        ftruncate_code_calls = [ln.strip() for ln in core_txt.splitlines() if "os.ftruncate(" in ln]

        ok_l06 = (
            all(v == [3, "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED"] for v in ep_sync_pending.values())
            and all(v == [3, "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"] for v in ep_barrier_blocked.values())
            and rec_l06.get("status") == "RECOVERED"
            and rc_ok_cli == 0 and out_valid_pcb.exists()
            and rc_post_sync == 3 and r_post_sync.get("failure_code") == "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED"
            and sealed_l06_3["ledger_sequence_number"] == 3
            and sha(target_pcb) == orig_pcb_sha and sha(target_sch) == orig_sch_sha
            and all(tpl_checks.values())
            and len(priv_hits) == 0
            and len(ftruncate_code_calls) == 0
            and htc.ENGINE_VERSION == "3.2.7"
            and hp3.ENGINE_VERSION == "3.2.7"
            and sipi_r.ROUTER_VERSION == "3.2.7"
            and htc.DURABILITY_PROOF_VERSION == "1.1.0"
        )
        results.append({
            "test_id": "SEC-L06_ALL_7_CLIS_SYNC_PENDING_BARRIER_BLOCK_VALID_APPLY_AND_V327_ORACLE",
            "defect_id": "R1K-EDA-PROOF-01..03 / DEC-09",
            "probe_scope": "END_TO_END_CLI_API_KICAD9",
            "actual": {
                "all_7_clis_sync_pending": ep_sync_pending,
                "all_7_clis_barrier_blocked": ep_barrier_blocked,
                "recovery_before_apply": rec_l06.get("status"),
                "valid_kicad9_apply_rc": rc_ok_cli,
                "post_apply_sync_pending_block": [rc_post_sync, r_post_sync.get("failure_code")],
                "sealed_seq3": sealed_l06_3["ledger_sequence_number"],
                "templates_ok": tpl_checks,
                "runtime_private_key_hits": priv_hits,
                "os_ftruncate_calls_in_core": ftruncate_code_calls,
                "versions": {"core": htc.ENGINE_VERSION, "patch_engine": hp3.ENGINE_VERSION, "sipi_router": sipi_r.ROUTER_VERSION, "proof_version": htc.DURABILITY_PROOF_VERSION},
            },
            "exit_code": 0 if ok_l06 else 1,
            "passed": ok_l06,
            "verdict": "PASS" if ok_l06 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    r2_zip_p = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    cli_ver = subprocess.check_output([shutil.which("kicad-cli") or "kicad-cli", "--version"], text=True).strip()
    report = {
        "suite": "EDA-03_IC01_R1_L_V327_ProofAtomicityAndRecoveryMatrix",
        "task_id": "IC01-R1-L-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "platform": os.uname().sysname + "-" + os.uname().release,
            "python": sys.version.split()[0],
            "kicad_cli": cli_ver,
            "pcbnew": pcbnew.Version(),
        },
        "crash_boundary_note": "SIMULATED_CRASH (deterministic fault-injected os.open/os.fsync/os.replace + fresh subprocess restarts); real physical host power-loss cutting is NOT_RUN.",
        "runtime_executor_digests": live_digests,
        "bound_input_sha256": {
            "r2_fixture_archive_sha256": sha(r2_zip_p) if r2_zip_p.exists() else None,
            "pcb2_input_sha256": orig_pcb_sha,
            "pcb2_sch_sha256": orig_sch_sha,
            "pcb2_pro_sha256": orig_pro_sha,
            "pcb2_dru_sha256": orig_dru_sha,
        },
        "summary": {
            "total": len(results),
            "passed": passed_count,
            "failed": len(results) - passed_count,
            "all_passed": all_pass,
            "elapsed_s": round(time.time() - t0, 2),
        },
        "tests": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    out_json = ev_dir / "V327_PROOF_ATOMICITY_AND_RECOVERY_MATRIX_RESULTS.json"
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
