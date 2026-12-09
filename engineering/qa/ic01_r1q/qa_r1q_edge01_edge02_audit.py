#!/usr/bin/env python3
"""
IC01-R1-Q-01 | QQ3: R1N-GPT-QA-02 Fix (Multi-Timepoint EDGE-01 Hash Sampling)
& R1M-QA-EDGE-02 Retention Audit
=============================================================================
Self-contained: uses ONLY local offline_v327_verify_kit runtime & fixtures.
Records target_pcb and replay_ledger.json SHA-256 at 5 strictly separated
timepoints (NEVER mixing post-recovery/post-tx hashes with pre-recovery state):
  - t0_pre_fault
  - t1_immediately_after_fault_before_recovery
  - t1b_after_7_cli_blocked_attempts_before_recovery
  - t2_after_official_recovery_before_valid_tx
  - t3_after_post_recovery_valid_cli_apply
"""
from __future__ import annotations

import ast
import errno
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, Tuple

HERE = Path(__file__).resolve().parent
KIT_ROOT = HERE / "offline_v327_verify_kit"
RUNTIME_ROOT = KIT_ROOT / "runtime"
TOOLS_DIR = RUNTIME_ROOT / "engineering/eda/EDA-03/tools"
FIXTURES_DIR = KIT_ROOT / "fixtures"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expect_rl_err(htc: Any, fn: Callable[[], Any]) -> Tuple[str | None, int, Dict[str, Any]]:
    try:
        v = fn()
        return None, 0, {"return": v}
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code, dict(exc.detail or {})


def run_audit() -> Dict[str, Any]:
    t0 = time.time()
    sys.path.insert(0, str(TOOLS_DIR))
    sys.path.insert(0, str(FIXTURES_DIR))
    import halo_trust_core as htc  # noqa: E402

    real_replace = os.replace
    out: Dict[str, Any] = {
        "audit": "IC01_R1_Q_01_QQ3_EDGE01_MULTI_TIMEPOINT_AND_EDGE02",
        "fixes_defect": "R1N-GPT-QA-02",
        "os_name": os.name,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "engine_version": htc.ENGINE_VERSION,
    }

    # -------------------------------------------------------------------------
    # 1) R1M-QA-EDGE-01 with STRICT 5-TIMEPOINT HASH SAMPLING
    # -------------------------------------------------------------------------
    if os.name == "posix":
        import pcbnew  # noqa: F401
        import halo_patch_engine_v3 as hp3  # noqa: E402
        import test_crypto_fixtures as tcf  # noqa: E402

        with tempfile.TemporaryDirectory(prefix="r1q_qq3_edge01_") as td:
            tdp = Path(td)
            hw_iso = tdp / "hw_root"
            shutil.copytree(FIXTURES_DIR / "minimal_r2_hw", hw_iso)
            kproj = hw_iso / "kicad_project"
            target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
            target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"

            # Valid additive patch
            b_add = pcbnew.LoadBoard(str(target_pcb))
            z = pcbnew.ZONE(b_add)
            z.SetNet(b_add.FindNet("GND"))
            z.SetLayer(b_add.GetLayerID("In4.Cu"))
            z.SetZoneName("R1Q_EDGE01_ADD")
            o = z.Outline()
            o.NewOutline()
            for px, py in [(0.5, 0.5), (10.0, 0.5), (10.0, 5.0), (0.5, 5.0)]:
                o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
            b_add.Add(z)
            after_p = tdp / "after.kicad_pcb"
            pcbnew.SaveBoard(str(after_p), b_add)
            patch_p = tdp / "valid.json"
            hp3.export_patch_v3(target_pcb, after_p, patch_p, "R1Q_EDGE01", explicit_lib_root=hw_iso, snapshot_version="R1Q-QA")

            ca_dir = tdp / "ca"
            ca_dir.mkdir()
            auth_ca = tcf.IsolatedTestAuthority(ca_dir)
            ld, cd = tdp / "led_dom", tdp / "cp_dom"
            ld.mkdir()
            cd.mkdir()
            led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"

            orig_pcb_sha = sha256_file(target_pcb)
            rl = htc.ReplayLedger(led, isolated_test_mode=True)
            rl.record_consumed("INIT-E1-1", "nonce_e1_init", "1" * 64, "apply_patch", orig_pcb_sha, "tx_e1_init")
            # Simulate pre-v3.2.6 isolated ledger without .durability.json BEFORE sealing checkpoint
            doc_led = json.loads(led.read_text(encoding="utf-8"))
            doc_led.pop("durability_proof_required", None)
            led.write_text(json.dumps(doc_led, indent=2) + "\n", encoding="utf-8")
            htc.durability_proof_path_for(led).unlink()
            htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

            # TIMEPOINT T0: Pre-fault baseline
            t0_hashes = {
                "target_pcb_sha256": sha256_file(target_pcb),
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "ledger_proof_exists": htc.durability_proof_path_for(led).exists(),
            }

            # Inject Stage-2 os.replace EIO on ledger write
            def _eio_rep(s, d, *a, **k):
                if str(d).endswith(led.name):
                    raise OSError(errno.EIO, "R1Q_EDGE01_REPLACE_EIO")
                return real_replace(s, d, *a, **k)

            os.replace = _eio_rep
            try:
                e1_err, e1_rc, e1_det = expect_rl_err(
                    htc, lambda: rl.record_consumed("CAP-E1-2", "nonce_e1_2", "2" * 64, "apply_patch", orig_pcb_sha, "tx_e1_2")
                )
            finally:
                os.replace = real_replace

            # TIMEPOINT T1: IMMEDIATELY AFTER FAULT, BEFORE ANY RECOVERY OR CLI CALL!
            proof_p = htc.durability_proof_path_for(led)
            proof_doc_t1 = json.loads(proof_p.read_text(encoding="utf-8")) if proof_p.exists() else None
            t1_hashes = {
                "target_pcb_sha256": sha256_file(target_pcb),
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "ledger_proof_exists": proof_p.exists(),
                "ledger_proof_phase": proof_doc_t1.get("phase") if proof_doc_t1 else None,
            }
            direct_read_t1 = list(expect_rl_err(htc, lambda: rl.validate_and_load())[:2])

            # Invoke ALL 7 real KiCad 9.0.9 CLIs BEFORE recovery
            eda_root = RUNTIME_ROOT / "engineering/eda"
            V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
            V2_CLI = eda_root / "EDA-02/scripts/apply_halo_v2_patch.py"
            PE_CLI = eda_root / "tools/patch_engine.py"
            EXEC_CLI = eda_root / "tools/halo_eda_exec.py"
            SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"
            env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

            draft_tm_p = ca_dir / "draft_tm.json"
            subprocess.run(
                [sys.executable, str(V3_CLI), "freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
                 "--snapshot-version", "R1Q-QA", "--target-class", htc.TARGET_CLASS_CONTROLLED_TEST],
                capture_output=True, text=True, env=env, check=True,
            )
            tm_p = ca_dir / "signed_tm.json"
            tm_obj = auth_ca.write_signed_target_manifest(tm_p, json.loads(draft_tm_p.read_text(encoding="utf-8")))
            out_dir = tdp / "cli_out"
            out_dir.mkdir()
            auth_p, tb_p = auth_ca.write_signed_auth_and_baseline(
                ca_dir, "edge01_all7", tm_p, tm_obj,
                approval_id="TEST-CAP-R1O-EDGE01",
                allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
                place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
                schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
                allowed_output_root=out_dir, preserve_raw_approval_id=True,
            )
            common = [
                "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
                "--replay-ledger", str(led), "--replay-checkpoint", str(cp),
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
            seven_cli = {}
            for nm, scr, args in cli_specs:
                r = subprocess.run([sys.executable, str(scr)] + args, capture_output=True, text=True, env=env)
                seven_cli[nm] = {"rc": r.returncode, "blocked": r.returncode == 3}

            # TIMEPOINT T1b: AFTER ALL 7 CLI BLOCKED ATTEMPTS, STILL BEFORE RECOVERY
            t1b_hashes = {
                "target_pcb_sha256": sha256_file(target_pcb),
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "output_files_created_count": len(list(out_dir.iterdir())),
            }
            cp_rec_during_e1 = list(expect_rl_err(htc, lambda: htc.recover_external_checkpoint_durability(led, cp, isolated_test_mode=True))[:2])

            # Official recovery
            led_rec_err, led_rec_rc, led_rec_det = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl))
            proof_doc_t2 = json.loads(proof_p.read_text(encoding="utf-8")) if proof_p.exists() else None

            # TIMEPOINT T2: IMMEDIATELY AFTER OFFICIAL RECOVERY, BEFORE SUBSEQUENT VALID TX
            t2_hashes = {
                "target_pcb_sha256": sha256_file(target_pcb),
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "ledger_proof_exists": proof_p.exists(),
                "ledger_proof_phase": proof_doc_t2.get("phase") if proof_doc_t2 else None,
            }

            # Subsequent valid CLI apply
            post_tx = subprocess.run(
                [sys.executable, str(V3_CLI), "apply", "--target", str(target_pcb), "--patch", str(patch_p),
                 "--target-manifest", str(tm_p), "--auth-manifest", str(auth_p), "--trusted-baseline", str(tb_p),
                 "--out", str(out_dir / "after_edge01_rec.kicad_pcb")] + common,
                capture_output=True, text=True, env=env,
            )

            # TIMEPOINT T3: AFTER SUBSEQUENT VALID TRANSACTION
            out_pcb = out_dir / "after_edge01_rec.kicad_pcb"
            t3_hashes = {
                "target_pcb_sha256": sha256_file(target_pcb),
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "valid_tx_output_created": out_pcb.exists(),
                "valid_tx_output_sha256": sha256_file(out_pcb) if out_pcb.exists() else None,
            }

            out["R1M_QA_EDGE_01"] = {
                "injected_fault_return": {
                    "err": e1_err, "rc": e1_rc,
                    "failure_stage": e1_det.get("failure_stage"),
                    "proof_state_uncertain": e1_det.get("proof_state_uncertain"),
                    "recovery_required": e1_det.get("recovery_required"),
                },
                "hash_timeline_strict_separation": {
                    "t0_pre_fault": t0_hashes,
                    "t1_immediately_after_fault_before_recovery": t1_hashes,
                    "t1b_after_7_cli_blocked_attempts_before_recovery": t1b_hashes,
                    "t2_after_official_recovery_before_valid_tx": t2_hashes,
                    "t3_after_post_recovery_valid_cli_apply": t3_hashes,
                },
                "invariants": {
                    "t1_ledger_byte_identical_to_t0": t1_hashes["replay_ledger_sha256"] == t0_hashes["replay_ledger_sha256"],
                    "t1_target_pcb_byte_identical_to_t0": t1_hashes["target_pcb_sha256"] == t0_hashes["target_pcb_sha256"],
                    "t1b_ledger_still_identical_after_7_clis": t1b_hashes["replay_ledger_sha256"] == t0_hashes["replay_ledger_sha256"],
                    "t1b_zero_output_files_before_recovery": t1b_hashes["output_files_created_count"] == 0,
                    "t2_ledger_content_preserved_after_recovery": t2_hashes["replay_ledger_sha256"] == t0_hashes["replay_ledger_sha256"],
                    "t3_ledger_mutated_only_on_valid_post_recovery_tx": t3_hashes["replay_ledger_sha256"] != t2_hashes["replay_ledger_sha256"],
                    "t3_source_target_pcb_never_mutated": t3_hashes["target_pcb_sha256"] == t0_hashes["target_pcb_sha256"],
                },
                "direct_read_blocked_at_t1": direct_read_t1,
                "seven_clis_all_blocked_rc3": all(v["rc"] == 3 for v in seven_cli.values()),
                "seven_clis_detail": seven_cli,
                "checkpoint_recovery_consumer_blocked_at_t1b": cp_rec_during_e1,
                "official_ledger_recovery": {"err": led_rec_err, "rc": led_rec_rc, "return": led_rec_det.get("return") if led_rec_err is None else None},
                "valid_cli_apply_after_recovery_rc": post_tx.returncode,
            }
    else:
        # Native Windows 11 NTFS EDGE-01 strict multi-timepoint hash sampling
        with tempfile.TemporaryDirectory(prefix="r1p_pq3_win_edge01_") as td:
            tdp = Path(td)
            ld, cd = tdp / "ld", tdp / "cd"
            ld.mkdir()
            cd.mkdir()
            led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
            rl = htc.ReplayLedger(led, isolated_test_mode=True)
            rl.record_consumed("W-E1-1", "nonce_we1_1", "1" * 64, "apply_patch", "a" * 64, "tx_we1_1")
            doc = json.loads(led.read_text(encoding="utf-8"))
            doc.pop("durability_proof_required", None)
            led.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
            htc.durability_proof_path_for(led).unlink()
            htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)

            t0_h = {"replay_ledger_sha256": sha256_file(led), "checkpoint_sha256": sha256_file(cp)}

            def _win_rep(s, d, *a, **k):
                if str(d).endswith(led.name):
                    raise OSError(errno.EIO, "R1O_WIN_EDGE01_EIO")
                return real_replace(s, d, *a, **k)

            os.replace = _win_rep
            try:
                e1_err, e1_rc, e1_det = expect_rl_err(
                    htc, lambda: rl.record_consumed("W-E1-2", "nonce_we1_2", "2" * 64, "apply_patch", "a" * 64, "tx_we1_2")
                )
            finally:
                os.replace = real_replace

            t1_h = {
                "replay_ledger_sha256": sha256_file(led),
                "checkpoint_sha256": sha256_file(cp),
                "dangling_proof_exists": htc.durability_proof_path_for(led).exists(),
            }
            read_t1 = list(expect_rl_err(htc, lambda: rl.validate_and_load())[:2])
            rec_err, rec_rc, _ = expect_rl_err(htc, lambda: htc.recover_replay_ledger_crash_state(rl))
            t2_h = {"replay_ledger_sha256": sha256_file(led), "checkpoint_sha256": sha256_file(cp)}
            rl.record_consumed("W-E1-3", "nonce_we1_3", "3" * 64, "apply_patch", "a" * 64, "tx_we1_3")
            t3_h = {"replay_ledger_sha256": sha256_file(led), "checkpoint_sha256": sha256_file(cp)}
            out["R1M_QA_EDGE_01"] = {
                "injected_fault_return": {"err": e1_err, "rc": e1_rc, "recovery_required": e1_det.get("recovery_required")},
                "hash_timeline_strict_separation": {
                    "t0_pre_fault": t0_h,
                    "t1_immediately_after_fault_before_recovery": t1_h,
                    "t2_after_official_recovery_before_valid_tx": t2_h,
                    "t3_after_post_recovery_valid_tx": t3_h,
                },
                "invariants": {
                    "t1_ledger_byte_identical_to_t0": t1_h["replay_ledger_sha256"] == t0_h["replay_ledger_sha256"],
                    "t2_ledger_content_preserved_after_recovery": t2_h["replay_ledger_sha256"] == t0_h["replay_ledger_sha256"],
                    "t3_ledger_mutated_only_on_valid_post_recovery_tx": t3_h["replay_ledger_sha256"] != t2_h["replay_ledger_sha256"],
                },
                "direct_read_blocked_at_t1": read_t1,
                "official_ledger_recovery_rc": rec_rc,
            }

    # -------------------------------------------------------------------------
    # 2) R1M-QA-EDGE-02 Retention Audit (both branches + AST caller scan)
    # -------------------------------------------------------------------------
    ast_callers, doc_mentions, key_refs = [], [], []
    for pyf in sorted((RUNTIME_ROOT / "engineering/eda").rglob("*.py")):
        rel = pyf.relative_to(RUNTIME_ROOT).as_posix()
        txt = pyf.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(txt, filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                if (isinstance(fn, ast.Name) and fn.id == "recover_replay_ledger_crash_state") or (
                    isinstance(fn, ast.Attribute) and fn.attr == "recover_replay_ledger_crash_state"
                ):
                    ast_callers.append(f"{rel}:{node.lineno}")
        for idx, ln in enumerate(txt.splitlines(), 1):
            if "recover_replay_ledger_crash_state(" in ln and not ln.strip().startswith("def "):
                doc_mentions.append(f"{rel}:{idx}")
            if "checkpoint_durability_recovery_required" in ln:
                key_refs.append(f"{rel}:{idx}")

    with tempfile.TemporaryDirectory(prefix="r1p_pq3_edge02_") as td:
        tdp = Path(td)
        ld, cd = tdp / "ld", tdp / "cd"
        ld.mkdir()
        cd.mkdir()
        led, cp = ld / "replay_ledger.json", cd / "ledger_checkpoint.jsonl"
        rl_init = htc.ReplayLedger(led, isolated_test_mode=True)
        rl_init.record_consumed("E2-1", "nonce_e2_1", "1" * 64, "apply_patch", "a" * 64, "tx_e2_1")
        htc.append_external_checkpoint_record(led, cp, isolated_test_mode=True)
        rl = htc.ReplayLedger(led, isolated_test_mode=True, checkpoint_path=cp)
        no_pend = htc.recover_replay_ledger_crash_state(rl)
        rl_init.record_consumed("E2-2", "nonce_e2_2", "2" * 64, "apply_patch", "a" * 64, "tx_e2_2")
        for p in (led, cp):
            pp = htc.durability_proof_path_for(p)
            d = json.loads(pp.read_text(encoding="utf-8"))
            d["phase"] = "PENDING_REPLACE_AND_DIR_FSYNC"
            d["dir_fsync_confirmed"] = False
            pp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
        with_pend = htc.recover_replay_ledger_crash_state(rl)
        out["R1M_QA_EDGE_02"] = {
            "no_pending_branch_keys": sorted(no_pend.keys()),
            "with_pending_branch_keys": sorted(with_pend.keys()),
            "missing_keys_in_with_pending_branch": sorted(set(no_pend.keys()) - set(with_pend.keys())),
            "runtime_cli_ast_callers": ast_callers,
            "runtime_cli_caller_count": len(ast_callers),
            "runtime_error_string_mentions": doc_mentions,
            "runtime_key_references": key_refs,
            "any_runtime_cli_caller_affected": len(ast_callers) > 0,
        }

    out["elapsed_s"] = round(time.time() - t0, 2)
    return out


def main() -> int:
    res = run_audit()
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
