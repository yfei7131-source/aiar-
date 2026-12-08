#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-N-01 — Q02 Independent Deep Audit of R1M-QA-EDGE-01 & R1M-QA-EDGE-02
=====================================================================================
Tests fixed HALO EDA Executor v3.2.7 (`374018b7bfbea621a95bfebc5d33f70ca6fcb2b9`)
strictly on isolated copies (ZERO modification to 06 source tree).
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import platform
import re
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


def run_posix_edge_audit(repo: Path) -> Dict[str, Any]:
    tools_dir = repo / "engineering/eda/EDA-03/tools"
    tests_dir = repo / "engineering/eda/EDA-03/tests"
    sys.path.insert(0, str(tools_dir))
    sys.path.insert(0, str(tests_dir))
    import halo_trust_core as htc  # noqa: E402
    import halo_patch_engine_v3 as hp3  # noqa: E402
    import pcbnew  # noqa: E402
    import test_crypto_fixtures as tcf  # noqa: E402

    real_replace = os.replace
    out: Dict[str, Any] = {
        "mode": "POSIX_WSL2_KICAD_9_0_9",
        "engine_version": htc.ENGINE_VERSION,
        "python": sys.version.split()[0],
    }

    # =========================================================================
    # 1) R1M-QA-EDGE-01 Deep Audit (Ledger + Checkpoint + All 7 CLIs + Prod Gate)
    # =========================================================================
    edge01: Dict[str, Any] = {}
    r2_zip = repo / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    with tempfile.TemporaryDirectory(prefix="r1n_edge01_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(r2_zip, "r") as zf:
            zf.extractall(tdp / "r2")
        hw_root = tdp / "r2/01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
        orig_pcb_sha = sha256_file(target_pcb)

        # Create valid additive patch
        b_add = pcbnew.LoadBoard(str(target_pcb))
        z = pcbnew.ZONE(b_add)
        z.SetNet(b_add.FindNet("GND"))
        z.SetLayer(b_add.GetLayerID("In4.Cu"))
        z.SetZoneName("R1N_EDGE01_ADD")
        o = z.Outline(); o.NewOutline()
        for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b_add.Add(z)
        after_p = tdp / "after.kicad_pcb"
        pcbnew.SaveBoard(str(after_p), b_add)
        patch_p = tdp / "valid.json"
        hp3.export_patch_v3(target_pcb, after_p, patch_p, "R1N_EDGE01", explicit_lib_root=hw_root, snapshot_version="R1N-QA")

        # Setup isolated authority + ledger + checkpoint
        ca_dir = tdp / "ca"
        ca_dir.mkdir()
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        ld, cd = tdp / "led_dom", tdp / "cp_dom"
        ld.mkdir(); cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"

        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("INIT-E1-1", "nonce_e1_init", "1" * 64, "apply_patch", orig_pcb_sha, "tx_e1_init")
        # Simulate pre-v3.2.6 isolated ledger lacking .durability.json (old_sha != None, prev_proof_raw == None)
        # BEFORE sealing checkpoint so ledger & checkpoint history match 100%!
        doc_led = json.loads(led.read_text(encoding="utf-8"))
        doc_led.pop("durability_proof_required", None)
        led.write_text(json.dumps(doc_led, indent=2) + "\n", encoding="utf-8")
        htc.durability_proof_path_for(led).unlink()
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        led_sha_pre = sha256_file(led)

        # Inject Stage-2 os.replace EIO on ledger write
        os.replace = lambda s, d, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "R1N_EDGE01_REPLACE_EIO")) if str(d).endswith(led.name) else real_replace(s, d, *a, **k)
        try:
            e1_err, e1_rc, e1_det = expect_rl_err(
                htc, lambda: rl.record_consumed("CAP-E1-2", "nonce_e1_2", "2" * 64, "apply_patch", orig_pcb_sha, "tx_e1_2")
            )
        finally:
            os.replace = real_replace

        proof_p = htc.durability_proof_path_for(led)
        barrier_p = htc.durability_barrier_path_for(led)
        proof_doc = json.loads(proof_p.read_text(encoding="utf-8")) if proof_p.exists() else None
        direct_read = list(expect_rl_err(htc, lambda: rl.validate_and_load())[:2])

        # Invoke ALL 7 real KiCad 9.0.9 CLI entrypoints immediately after EDGE-01!
        eda_root = repo / "engineering/eda"
        V3_CLI = tools_dir / "halo_patch_engine_v3.py"
        V2_CLI = eda_root / "EDA-02/scripts/apply_halo_v2_patch.py"
        PE_CLI = eda_root / "tools/patch_engine.py"
        EXEC_CLI = eda_root / "tools/halo_eda_exec.py"
        SIPI_CLI = tools_dir / "halo_v3_sipi_router.py"
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

        draft_tm_p = ca_dir / "draft_tm.json"
        subprocess.run(
            [sys.executable, str(V3_CLI), "freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
             "--snapshot-version", "R1N-QA", "--target-class", htc.TARGET_CLASS_CONTROLLED_TEST],
            capture_output=True, text=True, env=env, check=True,
        )
        tm_p = ca_dir / "signed_tm.json"
        tm_obj = auth_ca.write_signed_target_manifest(tm_p, json.loads(draft_tm_p.read_text(encoding="utf-8")))
        out_dir = tdp / "cli_out"
        out_dir.mkdir()
        auth_p, tb_p = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "edge01_all7", tm_p, tm_obj,
            approval_id="TEST-CAP-R1N-EDGE01",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=out_dir, preserve_raw_approval_id=True,
        )
        common = [
            "--isolated-test-mode",
            "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(led),
            "--replay-checkpoint", str(cp),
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
        seven_cli_edge01 = {}
        for nm, scr, args in cli_specs:
            r = subprocess.run([sys.executable, str(scr)] + args, capture_output=True, text=True, env=env)
            seven_cli_edge01[nm] = {"rc": r.returncode, "blocked": r.returncode != 0}

        # Checkpoint recovery consumer while ledger is in EDGE-01 state -> MUST block!
        cp_rec_during_e1 = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])
        # Official ledger recovery consumer -> MUST cleanly recover!
        led_rec_err, led_rec_rc, led_rec_det = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl))
        # After recovery -> valid CLI apply MUST succeed (rc=0)!
        cp_after_rec = subprocess.run(
            [sys.executable, str(V3_CLI), "apply", "--target", str(target_pcb), "--patch", str(patch_p),
             "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p),
             "--out", str(out_dir / "after_edge01_rec.kicad_pcb")] + common,
            capture_output=True, text=True, env=env,
        )

        # Also verify production mode cannot enter EDGE-01 (rejects missing proof before write!)
        ld_p = tdp / "prod_check"
        ld_p.mkdir()
        led_p = ld_p / "replay_ledger.json"
        led_p.write_bytes(led.read_bytes())
        # Note: in production mode, validate_replay_ledger_path blocks non-/var/log/zyd-halo-audit path first;
        # and _inspect_durability_proof(isolated_test_mode=False) returns PROOF_MISSING!
        p_dur, p_state, _ = htc._inspect_durability_proof(led_p, led_p.read_bytes(), isolated_test_mode=False)

        edge01 = {
            "injected_fault_return": {"err": e1_err, "rc": e1_rc, "failure_stage": e1_det.get("failure_stage"), "proof_state_uncertain": e1_det.get("proof_state_uncertain"), "recovery_required": e1_det.get("recovery_required")},
            "persisted_state": {
                "target_ledger_unchanged": sha256_file(led) == led_sha_pre,
                "dangling_proof_exists": proof_p.exists(),
                "dangling_proof_phase": proof_doc.get("phase") if proof_doc else None,
                "barrier_exists": barrier_p.exists(),
            },
            "direct_read_blocked": direct_read,
            "seven_clis_all_blocked_rc3": all(v["rc"] == 3 for v in seven_cli_edge01.values()),
            "seven_clis_detail": seven_cli_edge01,
            "zero_target_or_output_written_before_recovery": (
                not any((out_dir / f).exists() for f in ("e1.kicad_pcb", "e2.kicad_pcb", "e3.kicad_pcb", "e4.kicad_pcb", "e5.kicad_sch", "e6.kicad_pcb", "e7.kicad_pcb"))
                and sha256_file(target_pcb) == orig_pcb_sha
            ),
            "checkpoint_recovery_consumer_blocked": cp_rec_during_e1,
            "official_ledger_recovery": {"err": led_rec_err, "rc": led_rec_rc, "return": led_rec_det.get("return") if led_rec_err is None else None},
            "valid_cli_apply_after_recovery": {"rc": cp_after_rec.returncode, "output_created": (out_dir / "after_edge01_rec.kicad_pcb").exists()},
            "production_missing_proof_precheck": {"is_durable": p_dur, "state": p_state},
        }
    out["R1M_QA_EDGE_01"] = edge01

    # =========================================================================
    # 2) R1M-QA-EDGE-02 Deep Audit (Static Caller Scan + Both Branches Compared)
    # =========================================================================
    caller_hits = []
    key_hits = []
    for pyf in sorted((repo / "engineering/eda").rglob("*.py")):
        rel = pyf.relative_to(repo).as_posix()
        txt = pyf.read_text(encoding="utf-8", errors="replace")
        for i, ln in enumerate(txt.splitlines(), 1):
            if "recover_replay_ledger_crash_state" in ln:
                caller_hits.append(f"{rel}:L{i}: {ln.strip()}")
            if "checkpoint_durability_recovery_required" in ln:
                key_hits.append(f"{rel}:L{i}: {ln.strip()}")

    with tempfile.TemporaryDirectory(prefix="r1n_edge02_") as td:
        tdp = Path(td)
        # Branch A: pending_commits == [] + mutual-pending
        ld_a, cd_a = tdp / "la", tdp / "ca"
        ld_a.mkdir(); cd_a.mkdir()
        la, ca = ld_a / "replay_ledger.json", cd_a / "ledger_checkpoint.jsonl"
        rla = htc.ReplayLedger(la, isolated_test_mode=True)
        rla.record_consumed("E2A-1", "nonce_e2a_1", "1" * 64, "apply_patch", "a" * 64, "tx_e2a_1")
        htc.append_external_checkpoint_record(la, ca, isolated_test_mode=True)
        for p in (la, ca):
            pp = htc.durability_proof_path_for(p)
            d = json.loads(pp.read_text(encoding="utf-8"))
            d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"; d["dir_fsync_confirmed"] = False
            pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
        rla_cp = htc.ReplayLedger(la, isolated_test_mode=True, checkpoint_path=ca)
        ret_no_pending = htc.recover_replay_ledger_crash_state(rla_cp)

        # Branch B: pending_commits != [] + mutual-pending
        ld_b, cd_b = tdp / "lb", tdp / "cb"
        ld_b.mkdir(); cd_b.mkdir()
        lb, cb = ld_b / "replay_ledger.json", cd_b / "ledger_checkpoint.jsonl"
        rlb = htc.ReplayLedger(lb, isolated_test_mode=True)
        rlb.record_consumed("E2B-1", "nonce_e2b_1", "1" * 64, "apply_patch", "a" * 64, "tx_e2b_1")
        htc.append_external_checkpoint_record(lb, cb, isolated_test_mode=True)
        rlb_cp = htc.ReplayLedger(lb, isolated_test_mode=True, checkpoint_path=cb)
        tf = tdp / "t.bin"; tf.write_bytes(b"PRE"); pre_h = sha256_file(tf)
        post_b = b"POST"; post_h = sha256_bytes(post_b)
        jp = tdp / "j/tx.json"; jp.parent.mkdir()
        rlb_cp.reserve_for_commit(
            transaction_id="tx_e2b_2", approval_id="E2B-2", nonce="nonce_e2b_2", auth_sha256="2" * 64,
            operation_type="apply_patch", target_sha256=pre_h, journal_path=jp,
            expected_files_pre_sha256={str(tf): pre_h}, expected_files_post_sha256={str(tf): post_h},
            approval_namespace=htc.NAMESPACE_TEST_CAP, target_class=htc.TARGET_CLASS_CONTROLLED_TEST,
            admission_stage="STAGE_1_ISOLATED_TEST",
        )
        tf.write_bytes(post_b)
        for p in (lb, cb):
            pp = htc.durability_proof_path_for(p)
            d = json.loads(pp.read_text(encoding="utf-8"))
            d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"; d["dir_fsync_confirmed"] = False
            pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
        ret_with_pending = htc.recover_replay_ledger_crash_state(rlb_cp)
        consume_after_b = list(expect_rl_err(htc, lambda: rlb_cp.record_consumed("E2B-3", "nonce_e2b_3", "3" * 64, "apply_patch", "a" * 64, "tx_e2b_3"))[:2])

    runtime_callers = [c for c in caller_hits if "/tests/" not in c and "def recover_replay_ledger_crash_state" not in c and '"detail":' not in c]
    runtime_key_refs = [k for k in key_hits if "/tests/" not in k]
    out["R1M_QA_EDGE_02"] = {
        "no_pending_branch_keys": sorted(ret_no_pending.keys()),
        "with_pending_branch_keys": sorted(ret_with_pending.keys()),
        "missing_keys_in_with_pending_branch": sorted(set(ret_no_pending.keys()) - set(ret_with_pending.keys())),
        "no_pending_return": ret_no_pending,
        "with_pending_return": ret_with_pending,
        "consume_after_with_pending_still_blocked": consume_after_b,
        "runtime_code_callers_of_recover_replay_ledger_crash_state": runtime_callers,
        "runtime_references_to_checkpoint_durability_recovery_required": runtime_key_refs,
        "any_runtime_cli_caller_affected": (len(runtime_callers) > 0),
    }
    return out


def run_windows_edge01_audit(repo: Path) -> Dict[str, Any]:
    assert os.name == "nt"
    sys.path.insert(0, str(repo / "engineering/eda/EDA-03/tools"))
    import halo_trust_core as htc  # noqa: E402
    real_replace = os.replace
    with tempfile.TemporaryDirectory(prefix="r1n_win_edge01_") as td:
        tdp = Path(td)
        ld = tdp / "led_dom"
        ld.mkdir()
        led = ld / "replay_ledger.json"
        rl = htc.ReplayLedger(led, isolated_test_mode=True)
        rl.record_consumed("W-E1-1", "nonce_we1_1", "1" * 64, "apply_patch", "a" * 64, "tx_we1_1")
        doc = json.loads(led.read_text(encoding="utf-8"))
        doc.pop("durability_proof_required", None)
        led.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        htc.durability_proof_path_for(led).unlink()
        led_sha = sha256_file(led)

        os.replace = lambda s, d, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "WIN_EDGE01")) if str(d).endswith(led.name) else real_replace(s, d, *a, **k)
        try:
            err, rc, det = expect_rl_err(htc, lambda: rl.record_consumed("W-E1-2", "nonce_we1_2", "2" * 64, "apply_patch", "a" * 64, "tx_we1_2"))
        finally:
            os.replace = real_replace
        read_after = list(expect_rl_err(htc, lambda: rl.validate_and_load())[:2])
        rec_err, rec_rc, rec_det = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl))
        read_post = list(expect_rl_err(htc, lambda: rl.validate_and_load())[:2])
        return {
            "mode": "WINDOWS_NATIVE_NTFS",
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "err": [err, rc, det.get("failure_stage")],
            "reported_recovery_required": det.get("recovery_required"),
            "target_unchanged": sha256_file(led) == led_sha,
            "dangling_proof_exists": htc.durability_proof_path_for(led).exists(),
            "read_blocked_fail_closed": read_after,
            "recover_rc": rec_rc,
            "read_after_recovery": read_post,
        }


def main() -> int:
    mode = sys.argv[1]
    out_p = Path(sys.argv[2])
    t0 = time.time()
    if mode == "posix":
        res = run_posix_edge_audit(Path("/tmp/qa_r1m_work/repo_v327"))
    else:
        res = run_windows_edge01_audit(Path(r"C:\Users\Admin（无密码）\AppData\Local\Temp\zyd_ic01_r1_m_verify\repo_v327"))
    res["elapsed_s"] = round(time.time() - t0, 2)
    out_p.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
